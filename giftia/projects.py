"""从确实读过的页面出发的个人项目。与书房同一把写锁，独处时无模型和网络调用。"""
from __future__ import annotations

from datetime import timedelta
import re
from uuid import uuid4

from . import project_material as material, reading_path
from .appraisal import perceive
from .growth import quiet_context
from .life_journal import parse_time
from .library import LIBRARY
from .mood import personal_text
from .provenance import Source, fingerprint
from .psyche import Decision
from .reading_room import LENSES, lenses, pages


# 一篇作品最多留下一条主线。所有引用都指向书房的一个阅读版本。
KINDS = {"collection": "摘句册", "puzzle": "字谜", "study": "观察札记", "sketch": "故事小稿"}
STATES = {"active": "进行中", "waiting": "等新线索", "paused": "已暂停",
          "shelved": "暂时搁下", "finished": "已完成", "abandoned": "已放下"}
LABELS = {
    "idea": "留了个问题", "keep": "收藏", "clue": "找到一处呼应", "contrast": "换个角度",
    "sort": "整理摘句", "observe": "比着读了一遍", "wait": "缺一条线索", "rest": "歇一歇", "shelf": "先搁下",
    "rediscover": "重新翻开", "resume": "重新拿起", "draft": "初稿", "revise": "再改一稿",
    "join": "你接的一句", "reply": "汐音接着写", "finish": "收好了", "abandon": "放下了",
}
RESULTS = {"draft", "revise", "reply", "finish"}
CONTROL = {"join", "resume"}
TERMINAL = {"finished", "abandoned"}
LOCKED = {"pause", "mute", "abandon"}
ASK = re.compile(r"(?:个人|自己的|你的小|手头的?|手上(?:的)?|那个|接力的?)项目|"
                 r"(?:你|我们|最近).{0,8}(?:摘句册|观察札记|接力稿|故事小稿|做什么项目|有什么小项目)|"
                 r"(?:项目|接力稿).{0,8}(?:怎么样|到哪|进展|接上|有下文|新线索|搁下|完成|还在)")
CASUAL = re.compile(r"^(?:汐音[，, ]*)?(?:你|你自己)(?:最近|这(?:几|两)天|这段时间|近来)(?:都|又|有)?"
                    r"(?:在忙什么|忙什么|做了什么|干了什么|有什么新鲜事|有什么发现|有什么想分享的)[呢呀啦吗啊，。！？!? ]*$")

NOTE_LIMIT = 24


def asks_project(text):
    return bool(ASK.search(text) and re.search(r"你|汐音|接力|项目呢|进展|如何|怎么样|看看|进度|哪个|什么|还在|完成|[？?]", text)
                and not re.search(r"我(?:自己的?|的|有个|做的|手头的)(?:个人)?项目", text))


def state(project):
    if project["paused"]:
        return "paused"
    last = project["steps"][-1]["kind"]
    return {"shelf": "shelved", "wait": "waiting", "finish": "finished",
            "abandon": "abandoned"}.get(last, "active")


def find_step(project, *kinds):
    return next((e for e in reversed(project["steps"]) if e["kind"] in kinds), None)


def authorized(item):
    """外部文稿沿用书架上的逐篇授权。内置作品还要核对原版，不能挪用已替换的正文。"""
    if not item.get("origin"):
        return True
    work = LIBRARY.get(item["origin"])
    return bool(work and work.topic == "book" and item["text"] == "\n".join(p.text for p in work.pages))


def form(project):
    return (find_step(project, "draft") or {}).get("genre", project["kind"])


def sources(project):
    return {step["ref"]["id"] for step in project["steps"] if "ref" in step}


def pending_terms(project):
    followed = {s.get("via") for s in project["steps"]}
    return [s["follow"] for s in project["steps"] if s.get("follow") and s["follow"] not in followed]


def title_for(kind, category):
    return category + " · " + KINDS[kind]


def plan(project):
    status = state(project)
    if status != "active":
        return {"waiting": "读过的几页还不够。等有别的材料再核对。",
                "paused": "等你恢复后再动笔。",
                "shelved": "先不赶进度。以后再碰到相近的事物，也许会想翻开它。",
                "finished": "这份已经收好，先不添新的段落。",
                "abandoned": "不打算再继续，留着以前做过的部分。"}[status]
    if project["steps"][-1]["kind"] == "join":
        return "下一次想沿着你写的这一句，试试我自己的接法。"
    if not find_step(project, "keep"):
        return "回到原页，再挑一句值得留下来的话。"
    if pending_terms(project) and len(sources(project)) < 4:
        return "刚刚遇到一个新说法。想在别的已读页里看看它还出现过没有。"
    if not find_step(project, "sort"):
        return "再看一眼手里的摘句，分清哪几句能放在一起。"
    if not find_step(project, "draft"):
        return {"sketch": "试着把这个细节留给故事里的另一个人。",
                "study": "把能从材料里读到的和还想问的分开。",
                "collection": "给这些句子换个次序，听听读起来的感觉。",
                "puzzle": "试着藏掉几个字，看原句能不能给出线索。"}[form(project)]
    return "隔一阵子再读，看看有哪些地方舍不得改。"


class Portfolio:
    """私人草稿和公开项目共用本地日志，展示与对话都从经过复核的公开投影开始。"""

    def __init__(self, studio, withdrawn=()):
        self.s = studio
        self.now = studio.now
        self.character = getattr(studio.mind, "character", None)
        saved = studio._data.get("projectsV1")
        if saved is None:
            saved = {"enabled": True, "tracks": [], "removed": []}
        elif (not isinstance(saved, dict) or not isinstance(saved.get("tracks"), list)
              or not isinstance(saved.get("removed"), list)):
            saved = {"enabled": False, "tracks": [], "removed": []}
        self.data = saved
        self.blocked = {key for key, mode in studio.rules.items() if mode in LOCKED}
        self.corpus = {}
        self.recent = None
        self.maintain(withdrawn)

    @property
    def paused(self):
        return bool(self.blocked & {"all", "projects", "book", "margins", "story"})

    @property
    def enabled(self):
        return self.data.get("enabled") is True

    def save(self):
        # 对没有使用过本功能的旧书架，不需要写迁移记录。
        self.maintain()
        if "projectsV1" in self.s.data or not self.enabled or self.data["tracks"] or self.data["removed"]:
            self.s.data["projectsV1"] = self.data

    def scores(self):
        return self.character.scores(self.now) if self.character else {}

    def signature(self, project, previous, step):
        body = {k: v for k, v in step.items() if k != "seal"}
        return fingerprint(self.s.key, project["id"], project["kind"], project["private"], previous, body)

    def record(self, project, action, note, *, basis=(), **fields):
        previous = project["steps"][-1]["seal"] if project["steps"] else ""
        row = dict(at=self.now.isoformat(), kind=action, note=note, **fields)
        if basis and self.character:
            row["basis"] = list(self.character.tokens(self.now, *basis))
        row["seal"] = self.signature(project, previous, row)
        project["steps"].append(row)

    def messages(self, pairs):
        """一次核验中分批读取原消息，原文只在本次调用中使用。下一次重验必须重新读取撤回状态。"""
        self.s.require_access()
        return self._messages(pairs)

    def _messages(self, pairs):
        j = self.s.journal
        unique = {
            tuple(pair) for pair in pairs
            if isinstance(pair, (tuple, list)) and len(pair) == 2 and all(type(i) is int for i in pair)
            and j.floor < pair[0] < pair[1] <= 2**63 - 1
        }
        if not unique:
            return {}
        blocked = set(getattr(self.s.mind, "superseded", ())) | set(j.store.forgotten_sources(j.instance, "private", ""))
        ids = sorted({i for pair in unique for i in pair} - blocked)
        rows = {r["id"]: r for k in range(0, len(ids), 200) for r in j.store.messages_by_ids(ids[k:k+200])}
        return {
            (a, b): result for a, b in unique
            if a in rows and b in rows and (result := self._checked_pair((rows[a], rows[b])))
        }

    def message(self, pair):
        """只用双方已交付、未被撤回的对话，只记成对 ID 和版本。"""
        self.s.require_access()
        return self._message(pair)

    def _message(self, pair):
        return next(iter(self._messages([pair]).values()), None)

    def _checked_pair(self, rows):
        j = self.s.journal
        a, b = rows
        start, end = (parse_time(row["ts"], self.now) for row in rows)
        if (a["role"] != "user" or a["speaker_id"] != j.owner or b["role"] != "assistant"
                or a["session_id"] != b["session_id"] or not a["session_id"].startswith(f"i{j.instance}-m-")
                or not start or not end or not start <= end <= self.now or
                any(r["instance_no"] != j.instance or r["scope"] != "private" or r["subject_id"]
                    or r["recalled"] or not r["content"].strip() for r in rows)):
            return None
        return Source.build(j.state, "project", a, b), a, b

    def validate(self, project, withdrawn=()):
        """上游失效时截断派生链。暂停只影响可见性，删除、改版、撤回才会移除依赖。"""
        if not (isinstance(project, dict) and project["kind"] in KINDS and
                type(project["private"]) is bool and type(project["paused"]) is bool and
                re.fullmatch(r"[0-9a-f]{32}", project["id"]) and isinstance(project["steps"], list)):
            return False
        last = ""
        valid = []
        for i, row in enumerate(project["steps"][:NOTE_LIMIT]):
            if (not isinstance(row, dict) or row.get("kind") not in LABELS or
                    row.get("seal") != self.signature(project, last, row) or
                    not parse_time(row.get("at"), self.now)):
                break
            if not i and (row["kind"] != "idea" or "ref" not in row):
                break
            if ref := row.get("ref"):
                result = reading_path.live(self.index, ref)
                if not result:
                    break
                item, page, note = result
                if (item["state"] == "abandon" or item["id"] in withdrawn or not authorized(item)
                        or note.get("lens") not in LENSES or not note.get("quote")
                        or note["quote"] not in page or not row.get("quote") or row["quote"] not in page):
                    break
            if (row.get("basis") and self.character and self.character.active and
                    not set(row["basis"]).issubset(self.character.valid_tokens)):
                break
            if wake := row.get("wake"):
                check = self._message(wake[:2])
                if not check or check[0].token != wake[2]:
                    break
            valid.append(row)
            last = row["seal"]
        project["steps"] = valid
        return bool(valid)

    def maintain(self, withdrawn=()):
        self.index = {item["id"]: item for item in self.s._items}
        # 旧版对它能看到的项目已经逐步复核。兼容分区只需额外处理旧版看不到的长篇引用。
        hidden = {k for k, item in self.index.items() if len(item["text"]) > reading_path.SHORT} if withdrawn else set()
        kept, reserved = [], set()
        removed = {r for r in self.data.get("removed", []) if isinstance(r, str) and r in self.index}
        for project in self.data.get("tracks", []):
            try:
                root = project["steps"][0]["ref"]["id"]
                if root in reserved or root in removed:
                    continue
                affected = withdrawn if hidden and hidden & sources(project) else ()
                if self.validate(project, affected):
                    kept.append(project)
                    reserved.add(root)
                elif root in self.index:
                    # 失效的私人作品也不会按同一个起点重新生成可见版本。
                    removed.add(root)
            except (KeyError, TypeError, IndexError, ValueError):
                continue
        self.data.update(tracks=kept, removed=sorted(removed))

    def available(self, project):
        if not self.enabled or self.paused:
            return False
        if any({"study": "learn", "puzzle": "play"}.get(kind) in self.blocked
               for kind in (project["kind"], form(project))):
            return False
        refs = sources(project)
        if len(refs) > 1 and not self.s.links:
            return False
        if ((not self.character or not self.character.active or self.s.mind.notebook.mode != "active")
                and any(r.get("basis") for r in project["steps"])):
            return False
        if ((not self.s.mind.relationship_context or not self.s.links)
                and any("wake" in r for r in project["steps"])):
            return False
        return (all(self.index[k]["state"] in reading_path.OPEN for k in refs) and
                parse_time(project["steps"][-1]["at"], self.now) <= self.now)

    def public(self):
        self.s.require_access()
        return self._public()

    def _public(self):
        return [p for p in self.data["tracks"] if not p["private"] and self.available(p)]

    def origin(self, project):
        self.s.require_access()
        return self._origin(project)

    def _origin(self, project):
        return reading_path.live(self.index, project["steps"][0]["ref"])

    def topic(self, project):
        self.s.require_access()
        return self._topic(project)

    def _topic(self, project):
        _, page, note = self._origin(project)
        return material.subject(page, note)

    def can_join(self, project):
        return (state(project) in {"active", "waiting", "shelved"} and
                not find_step(project, "join") and len(project["steps"]) < NOTE_LIMIT - 4)

    def change(self, payload, clean, stale):
        action = payload["action"]
        if action == "projects":
            if set(payload) != {"version", "action", "allow"} or type(payload.get("allow")) is not bool:
                raise ValueError
            self.data["enabled"] = payload["allow"]
            return
        fields = {"version", "action", "id"}
        if action == "project_join":
            fields.update(("text", "consent"))
        if set(payload) != fields or not isinstance(payload["id"], str):
            raise ValueError
        project = next((p for p in self.public() if p["id"] == payload["id"]), None)
        if not project:
            raise stale
        status = state(project)
        if action == "project_remove":
            self.data["removed"].append(project["steps"][0]["ref"]["id"])
            self.data["tracks"].remove(project)
        elif action == "project_pause" and status not in TERMINAL | {"paused"}:
            project["paused"] = True
        elif action == "project_resume" and status in {"paused", "shelved"}:
            project["paused"] = False
            if state(project) == "shelved":
                self.record(project, "resume", "你把它重新放到了桌上。")
        elif action == "project_join" and self.can_join(project) and payload.get("consent") is True:
            line = clean(payload["text"], 1, 80)
            if re.search(r"[\n\t\u0085\u2028\u2029\u200b-\u200f\ufeff]", line):
                raise ValueError
            self.record(project, "join", "只留在这份接力里。", text=line)
        elif action == "project_withdraw" and (entry := find_step(project, "join")):
            del project["steps"][project["steps"].index(entry):]
        else:
            raise ValueError

    def seed(self, item, note):
        """初读时留一个问题，不同时产出第二份稿件。旧书架可以在空闲日重新拿起一页。"""
        if (not self.enabled or self.paused or item["state"] not in reading_path.OPEN or not authorized(item)
                or not (at := parse_time(note.get("at"), self.now)) or at > self.now
                or item["id"] in self.data["removed"] or
                any(p["steps"][0]["ref"]["id"] == item["id"] for p in self.data["tracks"])):
            return False
        page = pages(item["text"])[note["page"] - 1]
        if not note["quote"] or note["quote"] not in page:
            return False
        scores = self.scores()
        kind = material.choose(page, note, scores, self.blocked)
        if not kind:
            return False
        # 私人作品从选题起就没有公开入口，后续即使倾向改变也不翻为公开。
        private = bool(material.ALONE.search(page)) or (note["lens"] == "absence" and scores.get("candor", 0) < -.25)
        basis = []
        if scores and kind != material.choose(page, note, {}, self.blocked):
            basis.extend(("curiosity", "play", "craft"))
        if private and not material.ALONE.search(page):
            basis.append("candor")
        project = dict(id=uuid4().hex, kind=kind, private=private, paused=False, steps=[])
        category, _, question = material.subject(page, note)
        own = material.own_question(category, note["lens"], kind)
        idea = "我想从这一句往下找。" if question == own else own
        self.record(project, "idea", idea, ref=reading_path.source(item, note),
                    quote=note["quote"], basis=basis)
        self.data["tracks"].append(project)
        return True

    def search(self, project):
        if not self.s.links:
            return None
        _, page, note = self._origin(project)
        problem = material.inquiry(page, note)
        used = sources(project)
        if len(used) >= 4:
            return None
        interests = pending_terms(project)
        excerpts = [r["quote"] for r in project["steps"] if "quote" in r]
        found = []
        for other in self.s.items:
            if other["state"] not in reading_path.OPEN or other["id"] in used or not authorized(other):
                continue
            if other["id"] not in self.corpus:
                passages = []
                for entry, passage in zip(reading_path.read_rows(other), pages(other["text"])):
                    if (not entry.get("quote") or entry["quote"] not in passage or
                            not (at := parse_time(entry.get("at"), self.now)) or at > self.now):
                        continue
                    passages.extend((entry, line, reading_path.words(line))
                                    for line in reading_path.excerpts(passage) if line in passage)
                self.corpus[other["id"]] = passages
            for entry, sentence, keys in self.corpus[other["id"]]:
                if sentence in page or sentence in excerpts:
                    continue
                via = next((t for t in interests if t in sentence), "")
                score = material.match(problem, sentence, keys)
                if via:
                    score = max(score, 6 + 3 * bool(reading_path.LINK.search(sentence)))
                if score:
                    found.append((score, other, entry, sentence, via))
        if not found:
            return None
        _, item, entry, sentence, via = max(found, key=lambda c: c[0])
        result = dict(ref=reading_path.source(item, entry), quote=sentence)
        if via:
            result["via"] = via
        if (len(used) < 3 and self.s.rules.get("learn") not in LOCKED and
                (word := material.followup(sentence, page + "\n".join(excerpts)))):
            result["follow"] = word
        return result

    def encounters(self):
        """只用心理记录已确认交付的最近对话。后来的否认、纠正或边界会阻止追溯旧提及。"""
        self.s.require_access()
        events = getattr(self.s.mind, "delivered", ()) or [self.s.mind.previous]
        for event in reversed(events[-12:]):
            if not event or len(event.sources) != 2 or not timedelta() <= self.now-event.at < timedelta(days=3):
                continue
            if quiet_context(event.user):
                break
            checked = self._message(event.sources)
            if not checked:
                continue
            source, user, _ = checked
            line = personal_text(user["content"], keep_negation=True)
            if not line or quiet_context(perceive(user["content"], event.at)):
                continue
            if re.search(r"别提|不聊|不要|别再|不想|别说|不喜欢|不爱|不是|否认|没想|假如|假设|举例|比如说|[「“”」]", line):
                break
            yield event.at, source, line

    def encounter(self, project):
        if not self.s.mind.relationship_context or not self.s.links:
            return None
        if self.recent is None:
            self.recent = list(self.encounters())
        _, page, note = self._origin(project)
        problem = material.inquiry(page, note)
        for at, source, line in self.recent:
            if at <= parse_time(project["steps"][-1]["at"], self.now):
                break
            if (material.match(problem, line, reading_path.words(line)) or
                    any(t in line for t in pending_terms(project))):
                return [*source.pair, source.token]
        return None

    def continuation(self):
        """接力不必排在数周的内置读书日程之后。一次维护仍只占一个书房时段。"""
        for p in self.public():
            if state(p) in TERMINAL | {"paused"} or len(p["steps"]) >= NOTE_LIMIT - 1:
                continue
            last = p["steps"][-1]
            if parse_time(last["at"], self.now).date() >= self.now.date():
                continue
            if last["kind"] == "join":
                self.enact(p, "reply", {})
                return True
            if state(p) in {"waiting", "shelved"} and (wake := self.encounter(p)):
                self.enact(p, "rediscover", {"wake": wake})
                return True
        return False

    def propose(self, project):
        """候选动作只由目前的证据、经过的日子和可用精力决定。返回优先级，不在这里写进度。"""
        status = state(project)
        if status in TERMINAL | {"paused"} or not self.available(project):
            return None
        steps = project["steps"]
        last = steps[-1]
        age = (self.now.date() - parse_time(steps[0]["at"], self.now).date()).days
        gap = (self.now.date() - parse_time(last["at"], self.now).date()).days
        if gap < 1:
            return None
        if len(steps) >= NOTE_LIMIT - 1:
            return 1, "finish" if find_step(project, *RESULTS) else "abandon", {}
        if last["kind"] == "join":
            return 100, "reply", {}
        if not find_step(project, "keep"):
            return 8 + gap, "keep", {}
        if link := self.search(project):
            if status in {"waiting", "shelved"}:
                return 68, "rediscover", link
            kind = "contrast" if reading_path.CONTRAST.search(link["quote"]) else "clue"
            return 20 + gap, kind, link
        if status in {"waiting", "shelved"}:
            if wake := self.encounter(project):
                return 65, "rediscover", {"wake": wake}
            if status == "waiting" and gap >= 12:
                return gap, "shelf", {}
            if status == "shelved" and gap >= 84:
                return gap, "abandon", {}
            return None
        if (project["kind"] == "study" and self.s.links and
                not find_step(project, "clue", "contrast", "wait", "join", "rediscover", "resume")):
            return (gap, "wait", {}) if gap >= 4 else None
        if not find_step(project, "sort"):
            return (gap, "sort", {}) if gap >= 2 else None
        draft = find_step(project, "draft")
        if not draft:
            fields = {}
            if project["kind"] == "study" and len(sources(project)) > 1:
                _, page, _ = self._origin(project)
                if genre := material.direction(page, steps[0]["quote"], self.blocked):
                    fields["genre"] = genre
                if fields and not find_step(project, "observe"):
                    return (gap + 3, "observe", {}) if gap >= 2 else None
            return (gap + 2, "draft", fields) if gap >= 3 else None
        # 缺乏新的着力点，允许把已经开头的故事先搁下。是否能接上取决于后来遇见了什么。
        if (form(project) == "sketch" and not project["private"]
                and not find_step(project, "shelf", "join", "rediscover", "resume")
                and ("genre" in draft or not find_step(project, "clue", "contrast"))):
            return (gap, "shelf", {}) if gap >= 9 else None
        if (not find_step(project, "rest") and gap < 10 and
                (project["kind"] == "collection" or self.now.hour >= 20)):
            return gap, "rest", {}
        revision = find_step(project, "revise")
        if not revision:
            if gap < 12:
                return None
            patience = self.scores().get("patience", 0)
            if gap < 18 + round(6 * patience):
                return None
            return gap, "revise", {"basis": ("patience",) if patience and gap < 18 else ()}
        if age >= 65 and gap >= 20:
            return gap, "finish", {}
        return None

    def enact(self, project, action, fields):
        category, word, question = self._topic(project)
        item, page, note = self._origin(project)
        lines = list(dict.fromkeys(row["quote"] for row in project["steps"] if "quote" in row))
        if action == "keep":
            fields.update(quote=material.part(page, note, lines), ref=reading_path.source(item, note))
            reason = "这一句我也舍不得划掉。"
        elif action in {"clue", "contrast", "rediscover"}:
            if fields.get("wake"):
                reason = "聊天时又碰到这个话题，我把先前的问题翻了出来。"
            elif fields.get("via"):
                reason = f"顺着上一处的「{fields['via']}」找到这一句。这里用的还是同一个意思吗？"
            elif reading_path.CONTRAST.search(fields["quote"]):
                reason = "这里换了个说法。我还想核对，两处说的是不是同一个条件？"
            elif reading_path.LINK.search(fields["quote"]):
                reason = "这处写到了一种联系。要是换个条件，还能这样解释吗？"
            else:
                reason = "读到相近的意象了。只是呼应，还是能说明原先的问题？"
            if fields.get("follow"):
                lead = f"顺着「{fields['via']}」，" if fields.get("via") else ""
                reason = lead + f"这句又提到了「{fields['follow']}」。换一篇材料，它会怎么解释？"
        elif action == "sort":
            groups = {}
            for line in lines:
                label = material.theme(line, next((k for k in LENSES if k in lenses(line)), "detail"))
                groups.setdefault(label, []).append(line)
            fields["text"] = "\n".join(f"{k}　" + " / ".join(v) for k, v in groups.items())
            reason = "把读到的几句按意象分开放了。"
        elif action in {"draft", "revise", "observe"}:
            kind = fields.get("genre", form(project))
            fields.update(material.compose(kind, category, word, question, lines, rewrite=action == "revise"))
            reason = fields.pop("note")
            if action == "draft" and "genre" in fields:
                reason = ("从这张札记里冒出了一小段虚构的故事。" if kind == "sketch" else
                          "想到一个用原句出谜的办法，先试一道。")
        elif action == "reply":
            given = find_step(project, "join")["text"]
            # 只编排这句和现有摘句。接句中的指令、承诺和身份一概不解释。
            fields["text"] = material.relay(given, lines)
            reason = "首句是你的。我写了中间一行，末尾接回读过的句子。"
        elif action == "finish":
            final = find_step(project, *RESULTS)
            fields.update({k: final[k] for k in ("text", "answer") if k in final})
            relay = find_step(project, "reply")
            if relay and relay is not final:
                fields["text"] += "\n\n一起接的几行\n" + relay["text"]
            reason = "重新看过最后一稿，这次就停在这里。"
        else:
            reason = {"wait": "还没在别的已读材料里找到合适的句子。",
                      "rest": "今天想让这几页自己待一会儿。",
                      "shelf": "想不到合适的下一步，先把这几页收起来。",
                      "abandon": "放得有点久了，现在不太想再继续。这一份就停在这里吧。"}[action]
        self.record(project, action, reason, **fields)

    def advance(self, *, spare):
        if not self.enabled or self.paused:
            return False
        # 搭档新交的材料、正在反馈的稿件和原有问题夹优先。只有内置作品连续占用时才匀出一日。
        if not spare:
            latest = max((s["at"] for p in self.data["tracks"] for s in p["steps"]
                          if s["kind"] not in CONTROL), default="")
            if latest and (self.now.date() - parse_time(latest, self.now).date()).days < 2:
                return False
        candidates = []
        for project in self.data["tracks"]:
            if proposal := self.propose(project):
                priority, kind, fields = proposal
                if not self._origin(project)[0].get("origin") and not find_step(project, "draft"):
                    priority += 24
                candidates.append((priority, kind, fields, project))
        if candidates:
            _, kind, fields, project = max(candidates, key=lambda x: x[0])
            self.enact(project, kind, fields)
            return True
        if spare:
            for item in self.s.items:
                for note in reading_path.read_rows(item):
                    if self.seed(item, note):
                        return True
        return False

    def view(self):
        out = []
        for project in self.public():
            topic, _, question = self._topic(project)
            status = state(project)
            entries = []
            for row in project["steps"]:
                entry = {k: row[k] for k in ("at", "kind", "note", "text", "quote", "answer") if k in row}
                entry["label"] = LABELS[row["kind"]]
                if ref := row.get("ref"):
                    entry.update(sourceId=ref["id"], sourceTitle=self.index[ref["id"]]["title"], page=ref["page"])
                entries.append(entry)
            out.append(dict(id=project["id"], title=title_for(form(project), topic),
                            kind=form(project), kindLabel=KINDS[form(project)], state=status,
                            status=STATES[status], created=entries[0]["at"], updated=entries[-1]["at"],
                            question=question, next=plan(project), steps=entries, canJoin=self.can_join(project),
                            joined=bool(find_step(project, "join")), canPause=status not in TERMINAL | {"paused"},
                            canResume=status in {"paused", "shelved"}))
        out.sort(key=lambda p: p["updated"], reverse=True)
        return dict(projectsEnabled=self.enabled, projectsPaused=self.paused, projects=out)

    def summary(self):
        """只算真实有过个人工作的日子，不按离线时长、暂停、手动操作或私人作品加分。"""
        days, topics = set(), set()
        for day, topic, _ in (*self.s.trials._facts(), *self.s.inquiries._facts()):
            days.add(day)
            topics.add(topic)
        for project in self.public():
            if state(project) == "paused":
                continue
            made = {s["at"][:10] for s in project["steps"] if s["kind"] in
                    RESULTS | {"keep", "sort", "clue", "contrast", "rediscover", "observe"}}
            if made:
                days.update(made)
                topics.add(self._topic(project)[0])
        for p in self.s.hobbies.public():
            made = {r["at"][:10] for r in p["steps"] if r["kind"] in ("draft", "revise", "compare", "keep")}
            if made:
                days.update(made)
                topics.add(p["kind"])
        return len(days), len(topics)

    def version(self):
        return fingerprint(self.s.key, self.enabled, self.paused, self.s.links,
                           [(p["id"], p["paused"], p["steps"][-1]["seal"]) for p in self._public()])

    def source_ids(self, project):
        """普通阅读依据、重开对话和改变体裁的取舍都随本轮决定复核。书页另走项目版本。"""
        ids = []
        for row in project["steps"]:
            if ref := row.get("ref"):
                _, _, note = reading_path.live(self.index, ref)
                ids.extend(i for k in note.get("proof", ()) for i in self.s.points[k])
            if wake := row.get("wake"):
                ids.extend(wake[:2])
            if row.get("basis") and self.character:
                ids.extend(i for sample in self.character.samples if sample.source.token in row["basis"]
                           for i in sample.source.pair)
        return tuple(dict.fromkeys(ids))

    def detail(self, p):
        """公开进度只带出可核对的一个发现。接力原文、书名和自由输入留在书房。"""
        if state(p) not in {"active", "finished", "waiting"} or find_step(p, "join"):
            return None
        kept = find_step(p, "keep")
        if not kept:
            return None
        category, _, question = self._topic(p)
        own = material.own_question(category, self._origin(p)[2]["lens"], p["kind"])
        first = p["steps"][0]
        if own not in (first["note"], question):
            return None
        second = next((r["quote"] for r in reversed(p["steps"])
                       if "ref" in r and r["ref"]["id"] != first["ref"]["id"]), "")
        fact = material.observation(form(p), category, first["quote"], kept["quote"], second, find_step(p, "draft"))
        if fact:
            return own, fact

    def opening(self):
        """自由开场只用可打开的题目和确实做过的事。没有合适的材料就不推荐。"""
        if self.s.mind.busy or self.s.mind.pending_repair or self.s.mind.growth.unresolved(self.now):
            return None
        options = []
        for p in self.public():
            if detail := self.detail(p):
                own, fact = detail
                title = title_for(form(p), self._topic(p)[0])
                cue = f"书房里有我之前做的「{title}」。{fact}当时我还在想，{own}"
                options.append((p["steps"][-1]["at"], cue, own, self.source_ids(p), p["steps"][-1]["seal"]))
        options.extend((at, cue, question, self.s.hobbies.source_ids(p), p["steps"][-1]["seal"])
                       for at, cue, question, p in self.s.hobbies.openings())
        options.extend(self.s.hobbies.duets.openings(with_proof=True))
        if not options:
            return None
        # 候选不算说过。只在真实交付的回复里找相同问题，换题依据也要随本轮重新核对。
        recent, skipped = [], []
        for event in reversed(getattr(self.s.mind, "delivered", ())[-6:]):
            if not timedelta() <= self.now-event.at < timedelta(days=7):
                continue
            if checked := self._message(event.sources):
                source, _, reply = checked
                body = reply["content"][:600]
                recent.append((source.pair, body, reading_path.words(body)))
        def rank(option):
            stamp, _, _, ids, _ = option
            at = parse_time(stamp, self.now)
            # 刚围绕真实互动取得进展的作品，多留两天开口的机会；同一个问题说过仍要让位。
            return at + timedelta(days=2 if ids and self.now-at < timedelta(days=3) else 0)

        for _, cue, question, ids, proof in sorted(options, key=rank, reverse=True):
            hints = {w for w in reading_path.words(question) if len(w) >= 3}
            repeated = next((pair for pair, line, words in recent
                             if question in line or len(hints & words) >= 3), None)
            if repeated:
                skipped.extend(repeated)
                continue
            evidence = tuple(dict.fromkeys([*ids, *skipped]))
            return Decision("explore_alone", cue, evidence, studio_proofs=(proof,))
        return None

    def cue(self, text, user, decision):
        if (quiet_context(user) or self.s.mind.pending_repair or self.s.mind.busy or
                self.s.mind.growth.unresolved(self.now) or
                decision.action not in ("", "motive", "future", "uncertain", "activity", "daily", "no_activity") or
                re.search(r"暂停|恢复|关闭|删除|移除|放弃|算了|别|不要|先停|不想|不用", text)):
            return decision
        casual, explicit = CASUAL.fullmatch(text), asks_project(text)
        candidates = [p for p in self.public() if state(p) != "paused"]
        if casual:
            candidates = [p for p in candidates if p["steps"][-1]["kind"] in RESULTS
                          and self.now - parse_time(p["steps"][-1]["at"], self.now) < timedelta(days=3)]
        if explicit:
            for name, label in KINDS.items():
                if label in text:
                    candidates = [p for p in candidates if form(p) == name]
            if "接力" in text:
                candidates = [p for p in candidates if find_step(p, "join")]
        previous = max((p["steps"][-1]["at"] for p in candidates), default="")
        if hobby := self.s.hobbies.cue(text, casual, explicit, previous):
            return hobby
        if not casual and not explicit:
            return decision
        if not candidates:
            if explicit and self.enabled and not self.paused:
                return Decision("project", "书房里没有这项可核对的公开进展。说眼下没有能分享的消息，"
                                "不要编造内容、数量、原因或完成日期。")
            return decision
        project = max(candidates, key=lambda p: (self._topic(p)[0] in text, p["steps"][-1]["at"]))
        latest = project["steps"][-1]
        title = title_for(form(project), self._topic(project)[0])
        joined = find_step(project, "join")
        progress = {"join": "搭档接了一句，你还没有续写。", "reply": "你们各自接了一句。",
                    "finish": "已经收笔。", "abandon": "决定放下，不再继续。",
                    "rediscover": "又碰到相关话题，把搁下的页翻了出来。"}
        happened = progress.get(latest["kind"], f"上次做的事是「{LABELS[latest['kind']]}」。")
        if detail := self.detail(project):
            happened += "可以聊这一小处。" + detail[1]
        if form(project) != project["kind"] and len(sources(project)) > 1:
            happened += "最早是把两篇读过的材料放在一起做了对照。"
        if not joined:
            happened += "这是你自己的事，不当作两人的共同经历。"
        if not find_step(project, "draft"):
            happened += "还没有成稿。"
        lead = "最近自己做过的一件小事" if casual else "书房里可核对的个人项目"
        intended = "" if state(project) in TERMINAL else "接下来只是打算。" + plan(project)
        cue = (f"{lead}「{title}」。{happened}{intended}"
               "不编造原文、谜底或出处，不暗示查过网络或搭档已经看过。用一两句话自然回答。")
        return Decision("project", cue, self.source_ids(project), studio_proofs=(latest["seal"],))

    def room(self, rhythm, book_actions):
        """桌面只显示近期做过的事与可打开的物件。当前没在活动时不把旧稿说成正在写。"""
        month = self.now.month
        season = ("winter", "spring", "summer", "autumn", "winter")[month // 3]
        outfit = ("night" if self.now.hour >= 20 or self.now.hour < 7 else
                  "spring" if season == "spring" else "tide")
        objects = {"collection": "leaf", "study": "ticket", "sketch": "pencil", "puzzle": "riddle"}
        activity = {"read": "read", "again": "read", "poem": "write", "story": "write", "write": "write",
                    "keep": "sort", "sort": "sort", "clue": "think", "contrast": "think", "rediscover": "think",
                    "draft": "write", "reply": "write", "revise": "write", "finish": "sort", "shelf": "sort",
                    "rest": "rest", "lesson": "think", "observe": "think", "practice": "think",
                    "reflect": "think", "workshop": "think"}
        labels = {"read": "翻过一页", "write": "写了几行", "think": "想了想", "rest": "歇一会儿",
                  "play": "琢磨谜题", "sort": "整理书桌", **self.s.hobbies.action_labels}
        events = list(book_actions)
        if "all" not in self.blocked:
            for row in self.s.journal.visible(self.s.mind):
                if row["kind"] in activity and row.get("topic") not in self.blocked:
                    k = "play" if row.get("topic") == "play" else activity[row["kind"]]
                    events.append((row.get("slot"), k))
        visible = [p for p in self.public() if state(p) in ("active", "waiting", "finished")]
        project, decor = None, "none"
        if visible:
            current = max(visible, key=lambda p: p["steps"][-1]["at"])
            project = dict(id=current["id"], title=title_for(form(current), self._topic(current)[0]),
                           hint=STATES[state(current)])
            decor = objects[form(current)]
            for p in visible:
                last = p["steps"][-1]
                if k := activity.get(last["kind"]):
                    if form(p) == "puzzle" and k == "write":
                        k = "play"
                    events.append((last["at"], k))
        project, decor = self.s.hobbies.decorate(current["steps"][-1]["at"] if visible else "", project, decor)
        events.extend(self.s.hobbies.events())
        now = self.now
        latest = max(((at, k) for stamp, k in events if (at := parse_time(stamp, now))
                      and timedelta() <= now - at <= timedelta(hours=2)), default=(now, "rest"), key=lambda t: t[0])
        doing = "rest" if rhythm.resting or "all" in self.blocked else latest[1]
        return dict(project=project, desk=dict(activity=doing, label=labels[doing], season=season,
                                              outfit=outfit, object=decor))
