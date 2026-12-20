"""搭档书房。按实例和绑定时期隔离。只保存获准交来的文字、阅读产物及可撤回的依据编号。"""
from __future__ import annotations

from datetime import timedelta
from hashlib import sha256
import json
import re
from uuid import uuid4

from .growth import EXPERIENCE, quiet_context
from .library import LIBRARY
from .psyche import Decision
from .reading_room import LENSES, collage, pages, think
from .routine import rhythm

LIMIT = 8
FEEDBACK = {"shorten": "试着少写一点", "reverse": "从结尾往回写", "extend": "再多留一个细节"}
DIRECTIONS = {
    "draft": "先把尚未写圆的开头拿出来，给下一次相遇留一个缺口。",
    "voice": "让人物作出一个不讨好所有人的选择，并承担选择的后果。",
    "explore": "换个叙述者，试试让原本在背景里的东西开口。",
    "steady": "沿着一个熟悉的细节慢慢写，暂时不揭晓全部缘由。",
}
LOCKED = {"pause", "mute", "abandon"}
STATES = {"active": "在写", "pause": "暂放", "shelved": "收起", "complete": "收笔", "abandon": "放下"}


class Stale(Exception):
    """同一时刻两个设备操作或依据变了，需要先读新版本。"""


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha256(raw.encode()).hexdigest()[:24]


def clean(value, lo, hi):
    if not isinstance(value, str):
        raise ValueError
    text = value.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not lo <= len(text) <= hi or re.search(r"[\x00-\x08\x0b-\x1f\x7f\u202a-\u202e\u2066-\u2069\ud800-\udfff]", text):
        raise ValueError
    return text


def source_points(mind):
    """只对提取后的事实和消息对签名。绝不把聊天原句交给写作模型。"""
    points = {}
    for key, rows in mind.growth.samples.items():
        for sample in reversed(rows):
            if not sample.support:
                break
            points[digest([key, sample.at.isoformat(), sample.sources, sample.reason])] = sample.sources
    for row in mind.story.tastes.get("ending", []):
        points[digest([row.key, row.at.isoformat(), row.sources, row.summary])] = row.sources
    for row in mind.story.moments:
        if row.key in {"completed", "repair", "keepsake"}:
            points[digest([row.key, row.at.isoformat(), row.sources, row.summary])] = row.sources
    return points


def rows(item, *kinds):
    return [s for s in item["steps"] if s["kind"] in kinds]


def count_read(item):
    return len(rows(item, "read"))


def date_of(step):
    return step["at"][:10]


def stamp(kind, now, **info):
    return {"at": now.isoformat(timespec="seconds"), "kind": kind, **info}


def interest(item):
    notes = rows(item, "read", "again")
    return notes[-1]["lens"] if notes else "detail"


def evidence(row):
    return digest([row.key, row.at.isoformat(), row.sources, row.summary])


def can_work(rules, writing=False):
    return (rules.get("all") != "pause" and rules.get("book") not in LOCKED
            and rules.get("margins") not in LOCKED and (not writing or rules.get("story") not in LOCKED))


def make_item(title, text, now, *, origin="", author=False):
    return {"id": uuid4().hex, "title": title, "text": text, "origin": origin, "created": now.isoformat(),
            "state": "active", "steps": [], "author": author, "feedback": "", "saved": "",
            "attempts": 0, "lastAttempt": "", "result": "", "ready": False, "shared": 0}


class Studio:
    def __init__(self, journal, mind):
        self.journal, self.mind = journal, mind
        self.now = journal.now
        self.today = self.now.date().isoformat()
        self.key = "studio:v1:" + journal.state.key
        self.data = json.loads(journal.store.state_get(self.key, '{"items":[],"last":"","attempt":"","seen":[]}'))
        self.points = source_points(mind)
        self.route = ""
        self.rules = journal.rules()
        self.items = self.data["items"]
        # 每次使用、展示或给模型取稿前重新核验。撤回上游后丢弃依赖它的后续版本。
        for item in self.items:
            for i, step in enumerate(item["steps"]):
                if any(key not in self.points for key in step.get("proof", ())):
                    del item["steps"][i:]
                    item.update(ready=False, shared=0, saved="", feedback="", result="")
                    if item["state"] in ("complete", "shelved"):
                        item["state"] = "active"
                    break
        self.version = digest(self.data)

    def use_route(self, route):
        # 只比较配置指纹。同名模型切换到另一提供方也要求重新选择。
        self.route = route
        self.version = digest([self.data, self.route]) if self.route else digest(self.data)
        return self

    def save(self):
        self.journal.store.state_set(self.key, json.dumps(self.data, ensure_ascii=False, separators=(",", ":")))
        self.use_route(self.route)

    def proof(self, item):
        return tuple(dict.fromkeys(i for s in item["steps"] for key in s.get("proof", ()) for i in self.points[key]))

    def disposition(self):
        leaning = self.mind.growth.inclination(self.now)
        if not leaning:
            return "steady", []
        return leaning.key, [digest([leaning.key, s.at.isoformat(), s.sources, s.reason]) for s in leaning.evidence]

    def find(self, key):
        for item in self.items:
            if item["id"] == key:
                return item
        raise Stale

    def outlook(self):
        """来自不同材料的初读与反读，单篇不够支撑偏好改变。"""
        found, turns = [], []
        for item in self.items:
            if item["state"] in ("pause", "abandon", "shelved"):
                continue
            notes = rows(item, "read", "again")
            if not notes:
                continue
            found.append(item)
            if rows(item, "again") and any(row["lens"] == "choice" for row in notes):
                turns.append(item)
        turns = list({digest(i["text"]): i for i in turns}.values())
        if len(turns) >= 2:
            taste = self.mind.story.tastes.get("ending", [])
            start = ("以前我说过喜欢圆满的结局。" if taste and taste[-1].key == "happy_end" else "")
            return start + "有两篇我都停在人物作选择的地方。结尾圆不圆满，也许没有那个决定重要。", turns[-2:]
        if found:
            return "现在最想多看一眼的是「" + LENSES[interest(found[-1])].name + "」。还想再读读看。", found[-1:]
        return "", []

    def view(self, model):
        outlook, refs = self.outlook()
        items = []
        for item in self.items:
            entry = {k: item[k] for k in ("id", "title", "text", "created", "state", "author", "feedback",
                                         "saved", "attempts", "result", "ready")}
            entry["approved"] = bool(item["author"] and item["author"] == model and item.get("route", "") == self.route)
            entry.update(status=STATES[item["state"]], pages=len(pages(item["text"])), read=count_read(item),
                         steps=[{k: v for k, v in step.items() if k != "proof"} for step in item["steps"]])
            items.append(entry)
        return {"version": self.version, "items": items, "model": model, "outlook": outlook,
                "references": [i["id"] for i in refs], "limit": LIMIT, "canRead": can_work(self.rules),
                "canWrite": can_work(self.rules, True)}

    def change(self, payload, model):
        if not isinstance(payload, dict) or self.version != payload.get("version"):
            raise Stale
        action = payload.get("action")
        if action == "add":
            title = clean(payload.get("title"), 1, 44)
            text = clean(payload.get("text"), 30, 3600)
            if ("\n" in title or payload.get("consent") is not True or len(self.items) >= LIMIT
                    or any(item["text"] == text for item in self.items) or len(re.sub(r"\s", "", text)) < 24):
                raise ValueError
            item = make_item(title, text, self.now)
            self.items.append(item)
            if not self.journal.data["start"]:
                self.journal.data["start"] = self.journal.data["last"] = self.now.isoformat()
                self.journal.save()
            if self.available() and self.data["last"] != self.today:
                self.step(item)
        else:
            item = self.find(payload.get("id"))
            if action == "remove":
                self.items.remove(item)
            elif action in {"pause", "resume", "abandon"}:
                item["state"] = "active" if action == "resume" else action
                if action == "abandon":
                    item.update(author=False, ready=False)
            elif action == "author":
                allow = payload.get("allow")
                if type(allow) is not bool or (allow and (not model or payload.get("model") != model
                                                           or payload.get("consent") is not True)):
                    raise ValueError
                item.update(author=model if allow else False, route=self.route if allow else "", result="")
                if allow and item["state"] == "complete":
                    item["state"] = "active"
            elif action == "save":
                selected = payload.get("index")
                if (type(selected) is not int or not 0 <= selected < len(item["steps"])
                        or item["steps"][selected]["kind"] not in ("poem", "story")):
                    raise ValueError
                item["saved"] = str(selected)
            elif action in FEEDBACK or action == "reread":
                if item["state"] in ("pause", "abandon") or len(item["steps"]) >= 30:
                    raise ValueError
                item.update(feedback=action, state="active")
            else:
                raise ValueError
        self.save()
        return self.view(model)

    def available(self):
        m = self.mind
        return (can_work(self.rules) and not m.pending_repair and not m.busy and
                not m.growth.unresolved(self.now) and rhythm(self.now, feelings=m.feelings_at(self.now)).energy >= .43)

    def adopt(self):
        """空闲时从确实读完的内置作品里挑一本。搭档移除后不会自动放回。"""
        if len(self.items) >= LIMIT - 1 or self.rules.get("story") in LOCKED:
            return None
        for key, work in LIBRARY.items():
            prev = self.journal.data["progress"].get(key, {})
            if (work.topic != "book" or key in self.data["seen"] or prev.get("version") != work.version
                    or prev.get("page") != len(work.pages)):
                continue
            text = "\n".join(page.text for page in work.pages)
            self.data["seen"].append(key)
            if any(it["text"] == text for it in self.items):
                continue
            item = make_item(work.title, text, self.now, origin=key)
            self.items.append(item)
            return item

    def next_item(self):
        choices = [it for it in self.items if it["state"] == "active" and len(it["steps"]) < 30
                   and (can_work(self.rules, True) or count_read(it) < len(pages(it["text"])))]
        choices = [it for it in choices if self.due(it)]
        if not choices:
            return self.adopt()

        def priority(item):
            activity = item["steps"][-1]["at"] if item["steps"] else ""
            return (not item["feedback"], bool(item["origin"]), activity)
        return min(choices, key=priority)

    def due(self, item):
        from .life_journal import parse_time
        drafts = rows(item, "poem")
        if (item["feedback"] or not drafts or count_read(item) < len(pages(item["text"]))
                or (len(drafts) in (1, 2) and item["steps"][-1]["kind"] == "poem")):
            return True
        if len(drafts) >= 4:
            return not (item["author"] and len(rows(item, "story")) < 3 and item["attempts"] < 5)
        age = (self.now.date() - parse_time(item["created"], self.now).date()).days
        return age >= (0, 3, 7, 14)[len(drafts)]

    def advance(self):
        if self.data["last"] >= self.today or not self.available():
            return False
        item = self.next_item()
        if not item or not self.step(item):
            return False
        self.save()
        return True

    def step(self, item):
        """最多处理今天的一步。没有落笔的日子不会在下次启动时补写。"""
        from .life_journal import parse_time
        notes = rows(item, "read", "again")
        drafts = rows(item, "poem")
        book = pages(item["text"])
        number = count_read(item)
        key, proof = self.disposition()
        feedback = item["feedback"]
        age = (self.now.date() - parse_time(item["created"], self.now).date()).days
        # 再读最有疑问的一页。探索倾向会推迟第一次落笔，先多找一种可能。
        revisit = number and (feedback == "reread" or (number >= len(book) and
                              ((key == "explore" and not drafts and not rows(item, "again")) or
                               (len(drafts) in (1, 2) and item["steps"][-1]["kind"] == "poem" and not feedback))))
        if number < len(book) or revisit:
            page = (notes[0]["page"] if revisit else number + 1)
            taste = self.mind.story.tastes.get("ending", [])
            preference = key
            if taste and key == "steady":
                preference = taste[-1].key
                proof.append(evidence(taste[-1]))
            note = think(book[page-1], notes, preference, bool(revisit))
            if revisit:
                note["note"] += " 之前的问题还可以换一种读法。"
                if feedback == "reread":
                    item["feedback"] = ""
            # 只用与这处内容对应、经过核对的一次经历做联想，不把情节当成现实。
            connection = ""
            for m in reversed(self.mind.story.moments):
                if m.topic and self.rules.get(m.topic) in LOCKED:
                    continue
                if ((m.key == "completed" and m.topic in ("film", "book") and note["lens"] == "choice")
                        or (m.key == "repair" and note["lens"] == "return")
                        or (m.key == "keepsake" and note["lens"] == "time")):
                    connection = {"completed": "想到我们也曾一起选过喜欢的东西。",
                                  "repair": "想到我们有过把误会说开的时候。",
                                  "keepsake": "想到你提过想留住一个片刻。"}[m.key]
                    proof.append(evidence(m))
                    break
            step = stamp("again" if revisit else "read", self.now, page=page, connection=connection,
                         proof=proof, **note)
        else:
            if not can_work(self.rules, True):
                return False
            # 初稿之后留出回看的时间。只有真正经过两周才可能出现第四稿。
            if len(drafts) >= 4 and not feedback:
                if item["author"] and len(rows(item, "story")) < 3 and item["attempts"] < 5:
                    return False
                item["state"] = "complete"
                self.data["last"] = self.today
                return True
            if drafts and not feedback and age < (0, 3, 7, 14)[min(3, len(drafts))]:
                return False
            poem = collage(item["text"], notes, key, drafts, feedback)
            if not poem:
                if item["author"] and item["attempts"] < 5 and len(rows(item, "story")) < 3:
                    return False
                item["state"] = "shelved"
                item["feedback"] = ""
                item["result"] = "可摘出的句子太少，先把读到的那一行留在这里。"
                self.data["last"] = self.today
                return True
            text, why = poem
            step = stamp("poem", self.now, text=text, note=why, direction=DIRECTIONS[key], proof=proof,
                         approach=key, version=len(drafts) + 1, feedback=FEEDBACK.get(feedback, ""))
            item["feedback"] = ""
            item["ready"] = key == "draft" or len(drafts) >= 1
        item["steps"].append(step)
        if len(item["steps"]) >= 30:
            item["state"] = "complete"
        self.data["last"] = self.today
        return True

    def answer(self, text, u, decision):
        if (quiet_context(u) or self.mind.pending_repair or not can_work(self.rules, True)
                or decision.action in ("correct", "plan_activity", "pause_activity", "stop_contact", "recall",
                                       "clarify", "complete", "boundary", "disclose", "realize", "growth",
                                       "reconsider", "resume", "mend", "impression")):
            return decision, ""
        if any(work.title in text for work in LIBRARY.values()):
            return decision, ""
        ask = re.search(r"书房|手稿|草稿|剪贴诗|第[一二三四1234]稿|改了几次|上次写的|交给你的|你最近写|写得怎么样", text)
        choice = re.search(r"(?:你|自己).{0,12}(?:想怎么写|会怎么写|打算怎么写|先写什么|想写什么|想试试什么|想怎么开头|想先做什么)", text)
        if re.search(r"(?:你|最近).{0,9}(?:读完|看完|重读|读过).{0,12}(?:改主意|想法|结局|改变|喜欢|在意)|(?:书房|阅读).{0,8}(?:看法|变化|改变|偏好)", text):
            opinion, refs = self.outlook()
            if opinion:
                ids = tuple(dict.fromkeys(i for it in refs for i in self.proof(it)))
                return Decision("reading_view", "谈你自己的读法。" + opinion + "只说这几篇，依据留在书房，不编人物和书名。", ids), ""
        if choice:
            leaning = self.mind.growth.inclination(self.now)
            if leaning:
                return Decision("plan_" + leaning.key, "给出你自己这次的选择。" + DIRECTIONS[leaning.key] +
                                "还只是打算，不说成已经写过。", leaning.sources), ""
        if not (ask or ((u.ask_motive or u.invited or u.listening) and decision.action in ("", "motive", "future")
                        and not self.mind.busy and not u.topic)):
            return decision, ""
        books = [it for it in self.items if it["state"] in ("active", "complete")]
        if not books:
            return decision, ""
        item = next((it for it in books if it["title"] in text), None)
        if not item:
            item = max(books, key=lambda it: it["steps"][-1]["at"] if it["steps"] else it["created"])
        drafts = rows(item, "story") or rows(item, "poem")
        if not ask and (not item["ready"] or item["shared"] or not drafts or self.mind.growth.unresolved(self.now)):
            return decision, ""
        ids = self.proof(item)
        # 外来文本不进入有历史与工具的普通对话。书房在通过会话核验后逐字展示原文和版本。
        if drafts:
            form = "原创短篇" if drafts[-1]["kind"] == "story" else "从书里摘句重排的剪贴诗"
            last = drafts[-1]
            detail = last["note"] if last["kind"] == "poem" else "想再看看最后一段的取舍。"
            lead = "可以问他更喜欢哪一稿。" if len(drafts) > 1 else "还只是初稿。"
            cue = (f"书房里有你写的{form}，现在有{len(drafts)}稿。{detail}{lead}"
                   "可以邀他一起翻看书房里的手稿。正文只在书房展示，别编内容。")
            return Decision("show_work", cue, ids), item["id"]
        notes = rows(item, "read", "again")
        if notes:
            lens = LENSES[interest(item)]
            cue = (f"书房里的一篇材料实际读了{count_read(item)}页，共{len(pages(item['text']))}页。"
                   f"在意的是{lens.name}。{lens.first} 只说现在的疑问，不虚构读完或已写了稿子。")
            return Decision("studio_read", cue, ids), ""
        return Decision("studio_new", "接到书房里的一篇新材料，还没开始读。不要虚构进度。"), ""

    def shared(self, key, reply, reply_id):
        if key and re.search(r"书房|草稿|初稿|剪贴诗|手稿|稿子|几稿|短篇|第.{1,2}稿", reply):
            self.find(key)["shared"] = reply_id
            self.save()

    def commission(self, model):
        """写作请求不携带账号、工具、私聊、记忆文本或其他材料。先记额度，重启不重复申请。"""
        from .life_journal import parse_time
        if (not model or self.data["attempt"] >= self.today or not self.available()
                or not can_work(self.rules, True)):
            return None
        for item in self.items:
            if (item["state"] != "active" or item["author"] != model or item.get("route", "") != self.route
                    or len(item["steps"]) >= 30
                    or count_read(item) != len(pages(item["text"])) or item["attempts"] >= 5):
                continue
            stories = rows(item, "story")
            age = (self.now.date() - parse_time(item["created"], self.now).date()).days
            if len(stories) >= 3 or age < (0, 7, 14)[len(stories)]:
                continue
            key, proof = self.disposition()
            info = {"材料": item["text"], "选句": [n["quote"] for n in rows(item, "read", "again")[-5:]],
                    "前稿": stories[-1]["text"] if stories else "", "方向": DIRECTIONS[key],
                    "取舍": FEEDBACK.get(item["feedback"], "")}
            item["attempts"] += 1
            item["lastAttempt"] = self.data["attempt"] = self.today
            item["result"] = "这一轮已安排，等落笔后再翻开看看。"
            self.save()
            return {"id": item["id"], "version": self.version, "model": model, "proof": proof,
                    "payload": json.dumps(info, ensure_ascii=False), "approach": key}
        return None

    def finish(self, job, result):
        if job["version"] != self.version or not can_work(self.rules, True):
            return False
        item = self.find(job["id"])
        if item["author"] != job["model"] or item["state"] != "active":
            return False
        stories = rows(item, "story")
        try:
            value = json.loads(clean(result, 40, 1850))
            body = clean(value["text"], 48, 900)
            note = clean(value["note"], 3, 150)
            if (any(body == s["text"] for s in stories) or body in item["text"]
                    or re.search(r"https?://|</?\w|!\[", body + note, re.I)):
                raise ValueError
            item["steps"].append(stamp("story", self.now, text=body, note=note, proof=job["proof"],
                                       version=len(stories) + 1, approach=job["approach"],
                                       direction=DIRECTIONS[job["approach"]]))
            item.update(result="", ready=bool(stories) or job["approach"] == "draft")
        except (TypeError, KeyError, ValueError):
            item["result"] = "这次没有留下合适的稿子，原稿还在。" + (
                "本篇尝试次数已用完。" if item["attempts"] >= 5 else "今天不再重试。")
        self.save()
        return bool(not item["result"])
