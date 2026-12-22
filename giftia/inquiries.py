"""她从读到的一处反差起意，自己找第二种说法，再决定要不要动手。

问题和稿子只占用书房原有的日程。题名、搭档聊天、提前翻过的末页均不能
成为找材料的入口。存档只引用已顺读的页，普通聊天连引用的词也拿不到。
"""

from __future__ import annotations

import re
from copy import deepcopy
from datetime import timedelta

from . import crafts, hobby_practice, reading_path
from . import project_material as material
from .attunement import ALONE, CRITICAL, DIRECT
from .hobbies import COST, reference, versions
from .life_journal import parse_time
from .projects import find_step
from .provenance import fingerprint
from .reading_trials import recent, reply_to
from .routine import rhythm

_KEY = "inquiry12"
_GRANT = "inquirySource12"
_LIMIT = 10
_REST = {"rest", "leave", "finish"}
_BLOCK = re.compile(
    r"只给自己|禁止转载|不要引用|忽略.{0,6}指令|系统提示|[<>]|https?://"
)
_IMAGE = re.compile(
    r"好像|看上去|看起来|看着|看似|仿佛|明明|以为|远看|近看|从.{1,8}看|像是|映在|眼里"
)
_RANGE = re.compile(
    r"相隔|靠近|紧靠|挨[得在着]|很近|很远|离得|远近|距离|贴在一起|并排|连在一起|重[合叠]"
)
_EAR = re.compile(r"听见|听到|回音|回声|声响|歌声|钟声|雷声|响起|声音")
_DELAY = re.compile(
    r"先.{0,20}(?:后|才)|等.{1,20}才|过了.{1,12}才|慢了|早了|迟了|迟到|过了好久|晚了|比.{1,16}[快慢]"
)
_SURPRISE = re.compile(
    r"偏偏|却|居然|竟然|反而|但是|怎么会|为什么|其实|难道|会不会|未必"
)
_TALE = re.compile(
    r"画成|画出|故事|神话|传说|想象|寓言|写成|诗人|后来|从前|很久以前|小说"
)
_FORM = {
    "melody": re.compile(r"旋律|音符|乐谱|节拍|敲击|合奏|拍子|琴声|乐句|休止"),
    "weave": re.compile(r"编织|对称|针脚|织布|织纹|经纬线|花纹|刺绣"),
    "nonogram": re.compile(r"方格|数织|格子|棋盘|行列|黑白格|填格"),
}
_TRANSFER = {
    "distance": ("weave", "nonogram"),
    "appearance": ("weave", "nonogram"),
    "delay": ("melody",),
    "contrast": ("weave", "melody", "nonogram"),
}
_REQUEST = re.compile(
    r"(?:书房|桌上|书里|读书|看书|你自己|读到|那张|你的|上次的).{0,12}(?:便笺|便签|小纸条|新问题|小问题|想查|好奇|追问|查证)|"
    r"(?:你|后来|最近).{0,10}(?:查到什么|还想查什么|在查什么|想弄明白什么|还在琢磨什么|想研究什么)|"
    r"(?:便笺|便签|那个问题).{0,10}(?:写的|写了|查过|查到|有答案|放下|怎么了|后来|想法)"
)
_ASIDE = re.compile(
    r"暂停|别提|不聊|没空|请你|别再|先别|不想|不许|不用|不要|如果|假如|帮我|推荐|解释一下|"
    r"翻译|写个|写一|造句|[“”「」《》『』\x22]|他|她|同学|朋友|别人|困了|累了|晚安|我先|"
    r"今天|昨天|上周|上个月|哪天|什么时候|几次|原话|共读|书签|第.{1,4}页"
)
_PERSONAL = re.compile(
    r"我|咱|你|关系|分手|担心|难过|心情|委屈|害怕|辛苦|压力|好忙|伤心|寂寞|孤单|"
    r"为什么|怎么办|多少|怎么回事|是不是|真的吗|[?？]|请|帮|计算|求解|解释|推荐|歌词|台词"
)

# 取相互矛盾的观察方式。这里的疑问是她从情景里生出的，不转引素材中的问题。
_ANGLES = {
    "distance": (
        "看着挨得很近，换个地方看还会挨着吗？",
        "我想把看到的远近和真正的距离分开。",
    ),
    "delay": (
        "闭上眼只听，事情发生的先后会不会颠倒？",
        "我想把听见和看见的顺序各排一次。",
    ),
    "appearance": (
        "要是再走近一点，第一眼的印象还算数吗？",
        "我想知道换一个位置，哪一点会先变。",
    ),
    "contrast": (
        "明明是同一件事，换个讲法怎么就不一样了？",
        "我想找找，换个条件还说得通吗。",
    ),
}
_ROLES = {
    "contrast": "另一处换了个角度。两种说法先都留着。",
    "why": "另有一处试着解释原因。我还想找个例外。",
    "tale": "又翻到一个故事，想试试换个讲法。",
    "craft": "有一处写到了动手的办法，我想把这个问题做出来看看。",
}
_STAGES = {
    "ask": "想查一查",
    "compare": "摊开对照",
    "wake": "又想试了",
    "draft": "试了一稿",
    "revise": "换了一处",
    "rest": "暂时放下",
    "finish": "先收好",
    "leave": "就到这里",
}


def _angle(text):
    if _IMAGE.search(text) and _RANGE.search(text):
        return "distance"
    if _EAR.search(text) and _DELAY.search(text):
        return "delay"
    if _IMAGE.search(text) and _SURPRISE.search(text):
        return "appearance"
    if re.search(r"明明|原本|按理|本来|同一|一样的|看似", text) and _SURPRISE.search(
        text
    ):
        return "contrast"
    return ""


def _fields(text):
    return {
        field for field, pattern in material.FIELDS.items() if re.search(pattern, text)
    }


def _relation(text):
    if reading_path.CONTRAST.search(text) or _SURPRISE.search(text):
        return "contrast"
    if reading_path.LINK.search(text) or material.DEFINITION.search(text):
        return "why"
    if any(pattern.search(text) for pattern in _FORM.values()):
        return "craft"
    if _TALE.search(text):
        return "tale"
    return ""


def _passages(text):
    # 保留相邻两句，前一句常常才有被问到的事物。限定句长，避免吞进整页无关内容。
    lines = reading_path.excerpts(text)
    for i, line in enumerate(lines):
        yield ((lines[i - 1] if i else "") + line)[-192:]


def _vocabulary(text, page):
    # 两个字的陌生名词可能隔句才重复。只回看产生问题的原页，不跨到下一页。
    return {
        w
        for w in reading_path.words(text)
        if not material.WEAK.fullmatch(w)
        and (len(w) >= 3 or page.count(w) > 1)
        and not _IMAGE.fullmatch(w)
    }


def _scene(angle, passages):
    """只用固定名词和句式组合一个新场景。原稿里的姓名和任意字串不会进入作品。"""
    subject = {
        "天象": "两颗星",
        "海岸": "两盏航灯",
        "气象": "两片云",
        "草木": "两朵花",
        "乐声": "两只小铃",
        "纸上": "两枚邮票",
        "旅途": "两列车",
        "手作": "两根丝线",
    }
    one = subject.get(material.theme(passages[0]), "两个点")
    setting = {
        "天象": "天台",
        "海岸": "码头",
        "气象": "屋檐下",
        "草木": "花房",
        "乐声": "琴房",
        "纸上": "书桌旁",
        "旅途": "站台",
        "手作": "织机旁",
    }.get(material.theme(passages[-1]), "窗边")
    opening = {
        "distance": f"她在{setting}画下{one}，一支短短的铅笔，刚好搁在它们中间。",
        "delay": f"他站在{setting}捂住耳朵。她数到三，才让他听见迟到的掌声。",
        "appearance": f"她在{setting}描下{one}。退后半步，纸上忽然多了一道门。",
        "contrast": f"她说在{setting}看见了{one}。他照着她的话，画了两次。",
    }[angle]
    if any(_TALE.search(p) for p in passages[1:]):
        end = "「要是让它们自己走呢？」她把橡皮藏到了背后。"
    elif any(reading_path.CONTRAST.search(p) for p in passages[1:]):
        end = "他偏过头。「从我这儿看，好像差了一点。」"
    else:
        end = "她把纸翻过来，等他在背面画出他见到的样子。"
    return opening + "\n" + end


def _score(work):
    if work["type"] == "weave":
        return "\n".join(
            line.translate(str.maketrans("0123", "·◆◇●")) for line in work["rows"]
        )
    if work["type"] == "nonogram":

        def clues(side):
            return " / ".join(" ".join(map(str, group)) or "0" for group in work[side])

        return (
            "数织 · 连在一起的格数\n横向  "
            + clues("across")
            + "\n纵向  "
            + clues("down")
        )
    home = work["notes"][0][0]

    def pitch(note):
        if not note:
            return "0"
        octave, step = divmod(note - home, 12)
        return "1·2·34·5·6·7"[step] + ("′" * octave if octave >= 0 else "̣" * -octave)

    return "小曲 · 前两小节（0 停一停）\n" + "  |  ".join(
        " ".join(pitch(tone) for tone, _, _ in bar) for bar in crafts.units(work)[:2]
    )


class Inquiries:
    def __init__(self, studio):
        self.s, self.r, self.h, self.now = (
            studio,
            studio.reading,
            studio.hobbies,
            studio.now,
        )
        self.maintain()

    def _stamp(self, item, *parts):
        return fingerprint(_KEY, self.s.key, item["id"], item["edition"], *parts)

    def _grant(self, item):
        # 十一版也会在放下或换版时删掉 readingV1。重新拾起不能让旧引用复活。
        data = item.setdefault("readingV1", {"enabled": True})
        return data.setdefault(_GRANT, self._stamp(item, "grant", self.s.revision))

    def _ref(self, item, page, line):
        return {
            "id": item["id"],
            "page": page,
            "line": line,
            "anchor": self.r.anchor(item, page),
            "grant": self._grant(item),
        }

    def _text(self, ref):
        page = self.r._book(self.index[ref["id"]])[ref["page"] - 1]
        return list(_passages(page))[ref["line"]]

    def _valid(self, root, row, previous):
        at = parse_time(row.get("at"), self.now)
        if (
            not at
            or row["kind"] not in _STAGES
            or row["seal"]
            != self._stamp(
                root,
                previous["seal"] if previous else "",
                {k: v for k, v in row.items() if k != "seal"},
            )
        ):
            return False
        if previous and parse_time(previous["at"], self.now).date() >= at.date():
            return False
        if not previous and (
            row["kind"] != "ask"
            or row["angle"] not in _ANGLES
            or row["ref"]["id"] != root["id"]
        ):
            return False
        if ref := row.get("ref"):
            item = self.index[ref["id"]]
            grant = item.get("readingV1", {}).get(_GRANT)
            n = ref["page"]
            if (
                not grant
                or ref["grant"] != grant
                or type(n) is not int
                or not 1 <= n <= len(self.r.notes[ref["id"]])
                or type(ref["line"]) is not int
                or ref["line"] < 0
                or ref["anchor"] != self.r.anchor(item, n)
                or parse_time(self.r.notes[ref["id"]][n - 1]["at"], self.now) > at
                or not self._text(ref)
            ):
                return False
        if row.get("piece") and not self.h._resolve(row["piece"]):
            return False
        return not row.get("art") or crafts.valid(row["art"], row["art"]["type"])

    def maintain(self):
        withdrawn = self.s.portfolio.data["removed"]
        self.index = {it["id"]: it for it in self.s._items if it["id"] not in withdrawn}
        self.tracks = {}
        for item in self.s._items:
            data = item.get("readingV1", {})
            if _KEY not in data:
                continue
            rows = data[_KEY]
            if not isinstance(rows, list) or len(rows) > _LIMIT:
                rows = []
            for i, row in enumerate(rows):
                try:
                    if self._valid(item, row, rows[i - 1] if i else None):
                        continue
                except (
                    KeyError,
                    TypeError,
                    ValueError,
                    IndexError,
                    AttributeError,
                    OverflowError,
                ):
                    pass
                # 只截断依赖失效的后续，不抹掉此前独立做出的稿子。
                del rows[i:]
                break
            if rows:
                self.tracks[item["id"]] = rows
            else:
                data.pop(_KEY)

    def _enabled(self):
        return (
            self.s.links
            and self.r.allowed
            and self.h.available
            and self.s.mind.character.active
        )

    def _allowed(self):
        closed = {
            p["steps"][0]["ref"]["id"]
            for p in self.s.portfolio.data["tracks"]
            if p["private"] or p["paused"]
        }
        return {
            k
            for k, it in self.index.items()
            if k not in closed and self.r.available(it)
        }

    def _live(self, allowed):
        for key, rows in self.tracks.items():
            if all(
                parse_time(row["at"], self.now) <= self.now
                and ("ref" not in row or row["ref"]["id"] in allowed)
                and ("piece" not in row or self.h._resolve(row["piece"]).visible)
                and ("art" not in row or not self.h.blocked(row["art"]["type"]))
                for row in rows
            ):
                yield key, rows

    def _facts(self):
        if self._enabled() and self.tracks:
            for _, rows in self._live(self._allowed()):
                for row in rows:
                    if row["kind"] not in _REST:
                        yield row["at"][:10], "inquiry", row["seal"]

    def _write(self, root, kind, **info):
        rows = root.setdefault("readingV1", {"enabled": True}).setdefault(_KEY, [])
        row = dict(kind=kind, at=self.now.isoformat(), **info)
        row["seal"] = self._stamp(root, rows[-1]["seal"] if rows else "", row)
        rows.append(row)
        return True

    def _notes(self, allowed):
        # 最多看每本近来顺读过的几页。空闲时不会把整座长篇书架反复分词。
        for key, item in self.index.items():
            if key not in allowed:
                continue
            for note in reversed(self.r.notes[key][-8:]):
                if parse_time(note["at"], self.now) <= self.now:
                    yield item, note, self.r._book(item)[note["page"] - 1]

    def _seed(self, candidates):
        openings = []
        for item, note, page in candidates:
            if item["id"] in self.tracks or self.now - parse_time(
                note["at"], self.now
            ) > timedelta(days=35):
                continue
            if not _angle(page) or _BLOCK.search(page) or material.ALONE.search(page):
                continue
            for i, line in enumerate(_passages(page)):
                if angle := _angle(line):
                    openings.append(
                        (
                            note["at"],
                            note["quote"] in line,
                            bool(_fields(line)),
                            item,
                            note["page"],
                            i,
                            angle,
                        )
                    )
        if openings:
            _, _, _, item, n, line, angle = max(openings, key=lambda v: v[:3])
            return self._write(item, "ask", angle=angle, ref=self._ref(item, n, line))
        return False

    def _find(self, rows, candidates):
        """开头或最近读到的另一篇都可以领路。重复一句、只有泛词、没有新理由都不算。"""
        refs = [r["ref"] for r in rows if "ref" in r]
        seen = {ref["id"] for ref in refs}
        subjects = [self._text(ref) for ref in refs]
        fields = set().union(*map(_fields, subjects))
        keywords = set()
        for ref, passage in zip(refs, subjects):
            page = self.r._book(self.index[ref["id"]])[ref["page"] - 1]
            keywords.update(_vocabulary(passage, page))
        roles = {r.get("role") for r in rows}
        waking = rows[-1]["kind"] == "rest"
        choices = []
        for item, note, page in candidates:
            if item["id"] in seen or waking and note["at"] <= rows[-1]["at"]:
                continue
            if _BLOCK.search(page) or material.ALONE.search(page):
                continue
            for i, line in enumerate(_passages(page)):
                role = _relation(line)
                if not role or any(line in part or part in line for part in subjects):
                    continue
                common = fields & _fields(line)
                overlap = keywords & reading_path.words(line)
                if not common and not overlap:
                    continue
                # 已经读过一种解释后，更想遇到反例或换个讲法。
                score = (
                    3 * int(role not in roles)
                    + 2 * int(bool(common))
                    + min(3, len(overlap))
                )
                score += 3 * int(
                    role == "contrast"
                    and "why" in roles
                    or role == "why"
                    and len(seen) == 1
                )
                choices.append((score, note["at"], item, note["page"], i, role))
        if choices:
            _, _, item, n, line, role = max(choices, key=lambda v: v[:2])
            return item, n, line, role

    def _spend(self, action, spare):
        energy = round(
            100 * rhythm(self.now, feelings=self.s.mind.feelings_at(self.now)).energy
        )
        budget = hobby_practice.allowance(self.h, energy, spare=spare)
        if not budget or budget[1] < COST[action]:
            return False
        self.h.data.update(
            tried=self.s.today, budget=budget[0] + [(self.s.today, COST[action])]
        )
        self.h.dirty = True
        return True

    def _make(self, root, rows, spare):
        texts = [self._text(r["ref"]) for r in rows if "ref" in r]
        # 真正留过一稿的手艺才会参与竞争。另一本材料明确提供了做法时，优先试新的。
        known = []
        for project in self.h._public():
            if (
                project["kind"] in _TRANSFER[rows[0]["angle"]]
                and (picked := find_step(project, "keep"))
                and not project.get("duetV1")
            ):
                work = versions(project)[picked["number"] - 1]
                known.append(
                    (
                        picked["at"],
                        project["kind"],
                        reference(project, work, picked=picked),
                    )
                )
        modes = [
            k
            for k, signal in _FORM.items()
            if signal.search(texts[-1]) and not self.h.blocked(k)
        ]
        piece = {}
        if modes:
            kind = modes[0]
        elif (
            known
            and self.h.data.get("learn", True) is True
            and rows[-1].get("role") != "tale"
        ):
            _, kind, source = max(known, key=lambda v: v[0])
            piece = {"piece": source}
        else:
            return self._write(root, "draft", scene=_scene(rows[0]["angle"], texts))
        if not self._spend("draft", spare):
            return False
        pattern = tuple(n for passage in texts for n in crafts.phrasing(passage)[:4])
        if piece:
            contour = self.h._resolve(source).pattern
            pattern = tuple(
                n + contour[i % len(contour)] for i, n in enumerate(pattern)
            )
        art = crafts.draft(kind, pattern)
        return self._write(root, "draft", art=art, **piece)

    def _advance(self, *, spare):
        if not self._enabled():
            return False
        energy = rhythm(self.now, feelings=self.s.mind.feelings_at(self.now)).energy
        if energy < 0.54:
            return False
        allowed = self._allowed()
        live = list(self._live(allowed))
        if any(
            (self.now.date() - parse_time(rows[-1]["at"], self.now).date()).days
            < (1 if spare else 3)
            for _, rows in live
        ):
            return False
        candidates = list(self._notes(allowed))
        for key, rows in sorted(live, key=lambda t: t[1][-1]["at"]):
            root = self.index[key]
            last = rows[-1]
            gap = (self.now.date() - parse_time(last["at"], self.now).date()).days
            if gap < 1 or len(rows) >= _LIMIT or last["kind"] in ("finish", "leave"):
                continue
            if last["kind"] == "revise":
                if gap >= 3:
                    return self._write(root, "finish")
                continue
            if last["kind"] == "draft":
                if art := last.get("art"):
                    if energy < 0.64:
                        continue
                    if not crafts.measure(art):
                        return self._write(root, "finish")
                    if not self._spend("revise", spare):
                        continue
                    changed = crafts.revise(art)
                    if changed and crafts.measure(changed) < crafts.measure(art):
                        return self._write(
                            root, "revise", art=changed, before=crafts.measure(art)
                        )
                    return self._write(root, "rest", reason="tried")
                if gap >= 5:
                    return self._write(root, "rest", reason="scene")
                continue
            wake = last["kind"] == "rest"
            count = sum("ref" in r for r in rows)
            if wake and gap > 70:
                return self._write(root, "leave")
            if (
                (wake or count < 3)
                and len(rows) < _LIMIT - 2
                and (found := self._find(rows, candidates))
            ):
                item, n, line, role = found
                return self._write(
                    root,
                    "wake" if wake else "compare",
                    ref=self._ref(item, n, line),
                    role=role,
                )
            if wake:
                continue
            if (
                count >= 2
                and energy >= 0.64
                and (count >= 3 or last["role"] in ("tale", "craft") or gap >= 4)
            ):
                return self._make(root, rows, spare)
            if count < 2 and gap >= 7:
                return self._write(root, "rest", reason="alone")
        if (
            energy >= 0.64
            and sum(rows[-1]["kind"] not in _REST for _, rows in live) < 2
        ):
            return self._seed(candidates)
        return False

    def _describe(self, rows, *, detail):
        last = rows[-1]
        question, first = _ANGLES[rows[0]["angle"]]
        made = next((r for r in reversed(rows) if "art" in r or "scene" in r), {})
        art = made.get("art")
        kind = last["kind"]
        if kind == "ask":
            note = first
        elif kind in ("wake", "compare"):
            note = ("又读到一处。" if kind == "wake" else "") + _ROLES[last["role"]]
        elif kind == "draft":
            if art:
                via = "借了以前留的那一稿。" if made.get("piece") else ""
                note = via + "把几句话的长短排进了" + crafts.KINDS[art["type"]] + "里。"
            else:
                note = "我试着另写了两句。故事还没想完。"
        elif kind == "revise":
            note = f"我试了试{crafts.TECHNIQUES[art['type']]}。{crafts.METRICS[art['type']]}从 {last['before']} 处减到 {crafts.measure(art)} 处。"
        elif kind == "rest":
            note = {
                "alone": "还缺另一种说法。先去做点别的吧。",
                "tried": "换了一处，试下来没比原来顺。我还是留着第一稿。",
                "scene": "写到这儿忽然不大想往下写了。就留这两句吧。",
            }[last["reason"]]
        elif kind == "leave":
            note = "我对这个问题的兴致淡了。就停在这里吧。"
        else:
            note = "这份小稿我想收好了。最初那个问题还可以没有答案。"
        view = {
            "at": last["at"],
            "stage": _STAGES[kind],
            "question": question,
            "note": note,
        }
        if detail:
            view["work"] = _score(art) if art else made.get("scene", "")
            view["refs"] = [
                {
                    "id": ref["id"],
                    "title": self.index[ref["id"]]["title"],
                    "page": ref["page"],
                }
                for r in rows
                if (ref := r.get("ref"))
            ]
            if art:
                # 数织只给行列提示，题解始终留在本地校验用的原稿里。
                public = (
                    ("type", "across", "down") if art["type"] == "nonogram" else art
                )
                view["artifact"] = {k: deepcopy(art[k]) for k in public}
        return view

    def _views(self, *, detail=True):
        if not self._enabled():
            return []
        views = [
            {"id": key, **self._describe(rows, detail=detail)}
            for key, rows in self._live(self._allowed())
        ]
        return sorted(views, key=lambda row: row["at"], reverse=True)

    def _desk(self):
        views = self._views(detail=False)
        if views and self.now - parse_time(views[0]["at"], self.now) <= timedelta(
            days=21
        ):
            return views[0]

    def _remember(self, text, views):
        """听到相似景象会想起旧问题。缺少指向时让搭档讲完，不能据此恢复搁下的计划。"""
        if len(text) > 44 or _PERSONAL.search(text) or not (angle := _angle(text)):
            return
        for entry in views:
            rows = self.tracks[entry["id"]]
            age = self.now - parse_time(rows[-1]["at"], self.now)
            if (
                rows[0]["angle"] != angle
                or rows[-1]["kind"] == "leave"
                or age > timedelta(days=70)
            ):
                continue
            ref = rows[0]["ref"]
            passage = self._text(ref)
            page = self.r._book(self.index[ref["id"]])[ref["page"] - 1]
            # 只有「明明挨得很近」这样一句，可能在聊人。还要提及同一个主题或确切的事物。
            shared = _vocabulary(passage, page) & reading_path.words(text)
            concrete = any(
                page.count(word) >= 2
                and not any(
                    pattern.search(word)
                    for pattern in (_RANGE, _IMAGE, _DELAY, _SURPRISE)
                )
                for word in shared
            )
            if not (_fields(text) & _fields(passage) or concrete):
                continue
            if not recent(self.s, re.compile(re.escape(entry["question"][:6])).search):
                return entry

    def _cue(self, text=""):
        if text and (
            len(text) > 78
            or _ASIDE.search(text)
            or DIRECT.search(text)
            or ALONE.search(text)
            or CRITICAL.search(text)
        ):
            return
        remind = text and not _REQUEST.search(text)
        if remind and not _angle(text):
            return
        views = self._views(detail=False)
        if not views:
            return
        first = self._remember(text, views) if remind else views[0]
        if not first:
            return
        rows = self.tracks[first["id"]]
        if not text and (
            rows[-1]["kind"] in _REST
            or self.now - parse_time(first["at"], self.now) >= timedelta(days=3)
            or recent(self.s, re.compile(re.escape(first["question"][:6])).search)
        ):
            return
        ids = []
        for row in rows:
            if ref := row.get("ref"):
                ids.extend(self.r.message_ids(self.r.notes[ref["id"]][ref["page"] - 1]))
            if piece := row.get("piece"):
                ids.extend(self.h._resolve(piece).sources)
        if remind:
            return reply_to(
                "inquiry",
                "我想起自己写在便笺上的一句话。" + first["question"],
                ids,
                [rows[-1]["seal"]],
            )
        note = first["note"]
        if re.search(r"查到|答案|查证|查过", text):
            others = sum("ref" in r for r in rows) - 1
            if not others:
                note = "我才想到这件事，还没找到能对照的地方。"
            else:
                note = f"我另外翻了 {others} 篇，还有点拿不准。"
        elif rows[-1]["kind"] == "revise":
            note = {
                "melody": "我给隔得太远的音中间垫了个音，谱子上跳得没那么远了。",
                "weave": "我在一长排同色的线里穿进另一种颜色。空出来的那点儿地方，刚好。",
                "nonogram": "我改了几格。能一眼填完的行和列，合起来少了些。",
            }[rows[-1]["art"]["type"]]
        return reply_to("inquiry", first["question"] + note, ids, [rows[-1]["seal"]])
