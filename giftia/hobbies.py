"""先有确实做过的练习，再有独处时的打算。与原书房一起写入、撤回、校验。

机会只改变今天愿不愿意做这一步。制作和修改的细节取自可核对的来源和旧稿，
不能从账号、随机种子、聊天原句或模型输出直接得到一件作品。
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from datetime import timedelta
import re

from . import aesthetics, crafts, figures
from .library import LIBRARY, read_page
from .life_journal import parse_time
from .projects import STATES, TERMINAL, find_step, form, state, title_for
from .provenance import fingerprint
from .psyche import Decision
from .workshop import project_step


MAX_STEPS = 16
MAX_SOURCE_DEPTH = 2
# 异常存档的核验保护与日常检索窗口分开。超出核验预算整份原样保留，绝不只写回前几项。
MAX_INSPECTION_TRACKS = 2048
WEEKLY_COST = 6
WEEKLY_VISITS = 3
COST = {
    "idea": 1,
    "draft": 3,
    "revise": 2,
    "compare": 1,
    "keep": 1,
    "shelf": 1,
    "rediscover": 1,
    "finish": 1,
    "abandon": 1,
    "duet_make": 2,
    "duet_decide": 1,
    "duet_give": 2,
    "rest": 0,
}
LABELS = {
    "idea": "有了念头",
    "draft": "第一次试做",
    "revise": "换一种做法",
    "compare": "对照两稿",
    "keep": "挑了一稿",
    "shelf": "先收起来",
    "rediscover": "又遇见了",
    "resume": "重新拿起",
    "abandon": "不再继续",
    "finish": "收好了",
}
STATUS = {**STATES, "interested": "有个想法"}
OBJECTS = {"melody": "score", "weave": "cloth", "nonogram": "grid"}
ACTIVITY = {"melody": "compose", "weave": "weave", "nonogram": "solve"}
ACTION_LABELS = {"compose": "写了段旋律", "weave": "排了几行织纹", "solve": "验算了数织"}
_NAMES = {
    "melody": r"小曲|曲子|乐曲|旋律|作曲|曲谱|写的歌",
    "weave": r"织纹|编织|织的|花纹|像素图案",
    "nonogram": r"数织|方格谜|格子谜|填格题",
}
_HOBBY = re.compile(
    "|".join(_NAMES.values()) + r"|兴趣练习|(?:新|什么|自己|你的)(?:爱好|兴趣)|你最近.{0,4}在学什么"
)
_MY_CHOICE = re.compile(r"选(?:了|的|哪)|挑(?:了|哪)|喜欢(?:哪|第)|偏爱|为什么.{0,12}(?:留|选|挑|喜欢)|"
                        r"想留下|更喜欢|保留(?:哪|第)|选稿|怎么取舍|宁愿|收藏")
_ELSEWHERE = re.compile(r"我(?:的|喜欢|想要|选了|更想|写的)|[他她](?:的|喜欢|选|说)|假如|如果|假设|"
                         r"帮我|介绍|代码|怎么写|怎么做|推荐|[「」“”]|暂停|关闭|移除|不要|不想|不用")
_OTHER = re.compile(
    r"我(?:的|写的|编的|画的|最近|在学|自己|有个)|[他她](?:的|写的|画的|做的)|帮我|教我|推荐|"
    r"怎么(?:写|画|编|玩|学|做)|翻译|代码|介绍一下|是什么(?:意思)?[？?]|举个例子|假设|如果|[「」“”]|"
    r"你(?:认为|觉得|听过|看过|会不会|喜欢|能不能|擅长)(?!自己)|这(?:一)?(?:首|幅|段(?!时间)|个(?!月|周|星期|礼拜))|"
    r"(?:给我|替我|帮忙|请你)(?:做|写|编|画|谱)|版权|原唱|演奏者|歌词"
)
_PERIOD = re.compile(
    r"(?P<day>今天|昨天|前天)|(?P<week>(?:上上|上|这|本)(?:个)?(?:周|星期|礼拜))"
    r"(?P<weekday>[一二三四五六日天1-7])?|(?P<month>(?:上上|上|这|本)(?:个)?月)"
)
_OTHER_TIME = re.compile(
    r"昨晚|今晚|今早|明天|后天|早上|上午|中午|下午|晚上|夜里|凌晨|清晨|傍晚|"
    r"年初|年底|假期|下(?:个)?(?:星期|礼拜|月|周)|[今去明前后]年|"
    r"(?:周|礼拜|星期)[一二三四五六日天1-7]|(?:[0-9二两三四五六七八九十几]|在一)点|一点(?:钟|半|整)|"
    r"[0-9零〇一二两三四五六七八九十几半]+(?:个)?(?:月|年|日|号|小时|周|星期|礼拜|天前|天后|天里|天内)|"
    r"\d{1,4}[-/:：]\d"
)
_TASKS = (
    (r"改过|改了|改写|改动|改稿|改的|修改|重写|修过|又改|换了.{0,4}做法", ("revise",)),
    (r"完成|收尾|收好|写完|编完|做好|做完|写好", ("finish",)),
    (r"重开|重新拿起|重新拾起|又拿起来", ("rediscover", "resume")),
    (r"搁下|搁置|暂时放下", ("shelf",)),
    (r"放弃|放下", ("abandon",)),
    (r"收藏|保留|留[下了].{0,4}稿|偏爱|(?:喜欢|选|挑).{0,4}稿", ("keep",)),
    (r"写过|写了|做过|做了|谱过|谱了|编过|编了|画过|画了", ("draft", "revise")),
)


def asks_hobby(text):
    return bool(
        _HOBBY.search(text)
        and not _OTHER.search(text)
        and re.search(r"你|汐音|那个|那首|那段|那份|练得|做得|写得|进度|还在|有下文|有后续", text)
        and re.search(
            r"怎么|怎样|如何|到哪|试过|做好|成了|进展|最近|想听|看看|什么|哪(?:首|件|个|稿)|吗|呢|[？?]", text
        )
    )


def period(text, today):
    """按角色当地日历解析一个区间。周从周一算起，遇到未支持的精确限定就不套用近况。"""
    matches = list(_PERIOD.finditer(text))
    if (
        len(matches) > 1
        or _OTHER_TIME.search(_PERIOD.sub("", text))
        or re.search(r"大前天|周末|月初|月底|月中|月末|这时候", text)
    ):
        raise ValueError
    if not matches:
        return None
    match = matches[0]
    if match["day"]:
        day = today - timedelta(days=("今天", "昨天", "前天").index(match[0]))
        return day, day
    ago = 2 if match[0].startswith("上上") else int(match[0].startswith("上"))
    if match["week"]:
        monday = today - timedelta(days=today.weekday() + 7 * ago)
        if weekday := match["weekday"]:
            number = int(weekday) - 1 if weekday.isdigit() else min(6, "一二三四五六日天".index(weekday))
            day = monday + timedelta(days=number)
            return day, day
        return monday, monday + timedelta(days=6)
    start, end = today.replace(day=1), today
    for _ in range(ago):
        end = start - timedelta(days=1)
        start = end.replace(day=1)
    return start, end


def status(p):
    if p["paused"]:
        return "paused"
    return {"idea": "interested", "shelf": "shelved", "finish": "finished", "abandon": "abandoned"}.get(
        p["steps"][-1]["kind"], "active"
    )


def versions(p):
    return [row for row in p["steps"] if "artifact" in row]


def selected(p):
    return (find_step(p, "keep") or {}).get("number", 0)


def focused(p):
    """收过旧稿又重做时，桌上先摊开正在比较的新稿。旧收藏仍由上一回选择决定。"""
    last = p["steps"][-1]
    if last.get("reprise") and last["kind"] in ("revise", "compare"):
        return len(versions(p))
    return selected(p) or len(versions(p))


def can_revisit(p):
    if (status(p) != "finished" or len(p["steps"]) + 5 > MAX_STEPS or len(versions(p)) != 2
            or any("reprise" in r for r in p["steps"])):
        return False
    choice = find_step(p, "keep")
    return bool(choice and (choice.get("lean") or find_step(p, "rediscover")))


def question(p):
    kind = p["kind"]
    made = versions(p)
    if not made:
        return crafts.QUESTIONS[kind]
    version = made[focused(p) - 1]
    if version["after"] == 0:
        return {
            "melody": "全都接得平顺了，会不会反而想留一个突然跳高的音？",
            "weave": "长色块都拆开了，再看这块花纹，会不会觉得太碎？",
            "nonogram": "没有一行能直接填完的话，你会从哪一格开始？",
        }[kind]
    if version["technique"] == crafts.ALTERNATIVES[kind] and version["before"] > version["after"]:
        return {
            "melody": "拍子没变，只换几个音，你会认出原来的曲子吗？",
            "weave": "一样多的颜色，换个位置就能让人先看到另一种颜色吗？",
            "nonogram": "黑格一样多，只换个排法，两道题会差多远？",
        }[kind]
    return crafts.QUESTIONS[kind]


def next_step(p):
    state_now = status(p)
    if state_now in ("shelved", "finished", "paused", "abandoned"):
        return {
            "shelved": "还没想好怎么改，先让它放一阵。",
            "finished": "这一份先收好。",
            "paused": "恢复后再考虑下一步。",
            "abandoned": "以前做过的还在，这回不接着做了。",
        }[state_now]
    last = p["steps"][-1]
    if last.get("reprise"):
        return {"rediscover": "等有空，想从上次那一稿里挑个地方重写。",
                "revise": "想把刚改的这一稿跟上次收好的放在一起看看。",
                "compare": "下一次再挑，原来那一稿也有可能留下来。"}[last["kind"]]
    if selected(p):
        return "隔几天再看一眼，决定要不要收尾。"
    made = versions(p)
    if not made:
        return {
            "melody": "想先写八小节，留一点停顿。",
            "weave": "想先排一小块对称的纹样。",
            "nonogram": "想做一道只靠行列提示就能推完的小题。",
        }[p["kind"]]
    if p["steps"][-1]["kind"] == "revise":
        return "下一次把两稿放在一起，比比改动有没有用。"
    if find_step(p, "compare"):
        return "想挑一稿留下来，也可能再试一种改法。"
    if not made[-1]["after"]:
        return "眼下这一点已经做到了。还想换个办法对照一遍。"
    return "想试试" + crafts.TECHNIQUES[p["kind"]] + "。"


def reference(p, row, kind="piece", *, picked=None):
    result = {"type": kind, "id": p["id"], "step": p["steps"].index(row) + 1, "seal": row["seal"]}
    if picked:
        result["choice"] = [p["steps"].index(picked) + 1, picked["seal"]]
    return result


def root_key(ref):
    # 从同一份作品长出的新方向只开一次。移除不会因原稿后来又改过而自动重建。
    return fingerprint(ref["type"], ref["id"]) if "id" in ref else fingerprint(ref)


def exercise(index):
    return {"type": "exercise", "index": index, "seal": fingerprint(project_step("learn", index))}


@dataclass(frozen=True)
class Basis:
    pattern: tuple
    title: str
    text: str = ""
    visible: bool = True
    sources: tuple = ()
    key: str = ""
    kind: str = ""
    depth: int = 0
    remaining: int = 0


class Hobbies:
    action_labels = ACTION_LABELS

    @staticmethod
    def inspectable(data):
        if (
            not isinstance(data, dict)
            or not isinstance(data.get("tracks"), list)
            or not isinstance(data.get("tried", ""), str)
            or not isinstance(data.get("seed", ""), str)
        ):
            return False
        for key, limit in (
            ("tracks", MAX_INSPECTION_TRACKS),
            ("retired", 4 * MAX_INSPECTION_TRACKS),
            ("trace", 400),
            ("budget", 7),
        ):
            group = data.get(key, [])
            if not isinstance(group, list) or len(group) > limit:
                return False
        return all(
            isinstance(p, dict) and isinstance(p.get("steps"), list) and len(p["steps"]) <= MAX_STEPS
            for p in data["tracks"]
        )

    def __init__(self, studio):
        from .duet import Duets
        from .keepsakes import Corner
        self.s, self.p = studio, studio.portfolio
        self.now, self.today = studio.now, studio.today
        self.dirty = False
        data = studio._data.get("hobbiesV1")
        self.quarantined = data is not None and not self.inspectable(data)
        if data is None:
            data = {"enabled": True, "tracks": []}
        elif self.quarantined:
            data = {"enabled": False, "tracks": []}
        self.data = data
        self.duets = Duets(self)
        self.corner = Corner(self)
        self.maintain()

    @property
    def enabled(self):
        return self.data.get("enabled") is True

    @property
    def paused(self):
        return (
            self.quarantined
            or self.p.paused
            or self.s.mind.notebook.mode != "active"
            or bool({"learn", "hobbies"} & self.p.blocked)
        )

    @property
    def available(self):
        return self.enabled and self.p.enabled and not self.paused

    def blocked(self, kind):
        return kind in self.p.blocked or (kind == "nonogram" and "play" in self.p.blocked)

    def record(self, p, kind, note, **fields):
        previous = p["steps"][-1]["seal"] if p["steps"] else ""
        row = dict(at=self.now.isoformat(), kind=kind, note=note, **fields)
        row["seal"] = self.signature(p, previous, row)
        p["steps"].append(row)

    def signature(self, p, previous, row):
        body = {k: v for k, v in row.items() if k != "seal"}
        return fingerprint(self.s.key, p["id"], p["key"], p["kind"], previous, body)

    def progress(self, key):
        record = self.s.journal.data["progress"].get(key, {})
        work = LIBRARY.get(key)
        if (
            not work
            or work.topic not in ("learn", "tea")
            or not isinstance(record, dict)
            or record.get("version") != work.version
            or type(record.get("page")) is not int
            or not 1 <= record["page"] <= len(work.pages)
        ):
            return 0
        return record["page"]

    def exercises(self):
        current = self.s.journal.data["projects"].get("learn", 0)
        return current // 3 if type(current) is int and 0 <= current <= 10**7 else 0

    def resolve(self, ref):
        """来源消失返回 None，暂时不许使用只关闭 visible。只读已验证项目的指定旧版。"""
        self.s.require_access()
        return self._resolve(ref)

    def _resolve(self, ref):
        kind = ref["type"]
        if kind == "reading":
            if found := self.s.reading._resolve(ref):
                title, shown, ids = found
                return Basis((), title, visible=shown, sources=ids, kind="reading")
            return None
        if kind == "practice":
            key, page = ref["name"], ref["page"]
            if type(page) is not int or not 1 <= page <= self.progress(key) or ref["seal"] != LIBRARY[key].version:
                return None
            work = LIBRARY[key]
            text = read_page(key, page - 1)["excerpt"]
            return Basis(
                crafts.phrasing(text), f"{work.title} · 第 {page} 段", text, work.topic not in self.p.blocked
            )
        if kind == "exercise":
            index = ref["index"]
            if (
                type(index) is not int
                or not 0 <= index < self.exercises() * 3
                or index % 3 != 2
                or ref != exercise(index)
            ):
                return None
            work = project_step("learn", index)
            return Basis(crafts.phrasing(work["note"], exercise=True), work["project"], work["note"])
        if kind not in ("project", "piece"):
            return None
        p = (self.books if kind == "project" else self.index).get(ref["id"])
        step = ref["step"]
        if not p or type(step) is not int or not 1 <= step <= len(p["steps"]):
            return None
        row = p["steps"][step - 1]
        if row["seal"] != ref["seal"]:
            return None
        if kind == "project":
            if p["private"] or row["kind"] not in ("draft", "observe", "keep"):
                return None
            part = dict(p, steps=p["steps"][:step])
            if find_step(part, "join"):
                return None
            ok = self.s.links and self.p.available(p) and state(p) != "paused" and not find_step(p, "join")
            text = row.get("text") or row["quote"]
            if "phrases" in ref:
                # 只取开题时确实读过、且现在还允许使用的一页。项目首步已经核对原书和页码。
                item, text, note = self.p._origin(part)
                if type(ref["phrases"]) is not int or ref["phrases"] != note["page"]:
                    return None
                ok = ok and self.s.reading.available(item)
            return Basis(
                crafts.phrasing(text),
                title_for(form(part), self.p._topic(part)[0]),
                visible=ok,
                sources=self.p.source_ids(part),
                kind=form(part),
            )
        if "artifact" not in row:
            return None
        data = self.bases[p["id"]]
        # 用过这份作品，不等于用过她挑中的版本。后者还要核验作出选择的那一步。
        through = step
        if "choice" in ref:
            through, seal = ref["choice"]
            if type(through) is not int or not step < through <= len(data):
                return None
            decision = p["steps"][through-1]
            if (decision["seal"] != seal or decision["kind"] not in ("keep", "compare")
                    or decision["kind"] == "keep" and decision["number"] != row["version"]):
                return None
        return Basis(
            crafts.contour(row["artifact"]),
            self.title(p),
            visible=self.disclose(p) and not p["paused"],
            sources=tuple(dict.fromkeys(i for _, b in data[:through] if b for i in b.sources)),
            key=p["key"],
            kind=p["kind"],
            depth=data[0][1].depth + 1,
            remaining=row["after"],
        )

    def title(self, p):
        return crafts.title(p["kind"], self.bases[p["id"]][0][1].pattern)

    def named(self, text, titles):
        """显式书名号限定完整作品名。未用书名号时兼容题名加上或省去分类的说法。"""
        selected = []
        for p in self.public():
            title = self.title(p)
            short = title.split(" · ")[0]
            if title in titles or short in titles or (not titles and short in text):
                selected.append(p)
        return selected

    def valid_study(self, row, basis):
        """动机可以沿用，也可以落空。不能给没选过的稿子补上一次迁移。"""
        ref = row["source"]
        if row.get("study") != ("move" if basis.key else "try"):
            return False
        shape = row.get("figure")
        if "phrases" in ref:
            return bool(shape and shape == figures.notice(basis.pattern))
        if shape is None:
            return True
        if ref["type"] != "piece" or "choice" not in ref:
            return False
        parent = self.index[ref["id"]]
        picked = parent["steps"][ref["choice"][0]-1]
        sample = parent["steps"][ref["step"]-1]
        return (picked["kind"] == "keep"
                and shape == figures.transfer(sample["artifact"], parent["steps"][0].get("figure")))

    @staticmethod
    def valid_reprise(rows, row):
        """旧稿重做只认这份作品里亲自挑过的位置。不得把改过的指定小节称为保留。"""
        info = row["reprise"]
        kind = row["kind"]
        earlier = [r for r, _ in rows]
        if (not earlier or not isinstance(info, dict) or set(info) != {"number", "spot"}
                or any(type(v) is not int for v in info.values())
                or kind not in ("rediscover", "revise", "compare")):
            return False
        last = earlier[-1]
        if kind == "rediscover":
            if last["kind"] != "finish" or any("reprise" in r for r in earlier):
                return False
        elif (last["kind"] != ("rediscover" if kind == "revise" else "revise") or last.get("reprise") != info):
            return False
        drafts = [r["artifact"] for r in earlier if "artifact" in r]
        n, spot = info["number"], info["spot"]
        if not (1 <= n <= len(drafts) and n == selected({"steps": earlier})):
            return False
        old = crafts.units(drafts[n-1])
        if not 1 <= spot <= len(old):
            return False
        if kind == "revise":
            work = row["artifact"]
            return (work not in drafts and row.get("before") == crafts.measure(drafts[n-1])
                    and crafts.units(work)[spot-1] == old[spot-1])
        return True

    def validate(self, p):
        if (
            p["kind"] not in crafts.KINDS
            or type(p["paused"]) is not bool
            or not isinstance(p["steps"], list)
            or not all(re.fullmatch(r"[0-9a-f]{32}", p[k]) for k in ("id", "key"))
        ):
            return []
        previous, last_time, results = "", None, []
        number = 0
        for row in p["steps"]:
            if (
                not isinstance(row, dict)
                or row.get("kind") not in LABELS
                or row.get("seal") != self.signature(p, previous, row)
                or not (at := parse_time(row.get("at"), self.now))
                or last_time
                and at < last_time
            ):
                break
            if not results and (row["kind"] != "idea" or "source" not in row):
                break
            if type(row.get("goal", 0)) is not int or row.get("goal", 0) not in (-1, 0, 1):
                break
            source = None
            if "source" in row:
                source = self._resolve(row["source"])
                if not source or (not results and source.depth > MAX_SOURCE_DEPTH):
                    break
                if source.kind == "reading" and row["kind"] != "keep":
                    break
            if ("study" in row or "figure" in row) and (results or not self.valid_study(row, source)):
                break
            if row["kind"] in ("draft", "revise"):
                number += 1
                work = row.get("artifact")
                if (
                    number > 3
                    or row.get("version") != number
                    or not crafts.valid(work, p["kind"])
                    or row.get("after") != crafts.measure(work)
                ):
                    break
            elif "artifact" in row:
                break
            if row["kind"] == "keep" and (type(row.get("number")) is not int or not 1 <= row["number"] <= number):
                break
            if "reprise" in row and not self.valid_reprise(results, row):
                break
            if "offer" in row and (row["kind"] != "finish" or not isinstance(row["offer"], str)):
                break
            results.append((row, source))
            previous, last_time = row["seal"], at
        return results

    def maintain(self):
        self.books = {p["id"]: p for p in self.p.data["tracks"]}
        self.index, self.bases = {}, {}
        retired = self.data.get("retired", [])
        self.retired = {v for v in retired if isinstance(v, str) and re.fullmatch("[0-9a-f]{32}", v)}
        roots = set()
        # 只能依赖之前已经验过的项目，不接受环、跨身份引用和来源改版后的旧作品。
        for p in self.data["tracks"]:
            try:
                root = root_key(p["steps"][0]["source"])
                if root in roots or root in self.retired or p["id"] in self.index:
                    continue
                rows = self.validate(p)
                if not rows:
                    self.retired.add(root)
                    continue
                p["steps"] = [r for r, _ in rows]
                self.duets.validate(p)
                self.index[p["id"]] = p
                self.bases[p["id"]] = rows
                roots.add(root)
            except (KeyError, IndexError, TypeError, AttributeError, ValueError):
                continue
        self.data["tracks"] = list(self.index.values())
        self.corner.maintain()
        pin = self.data.get("pin")
        if pin and not (
            isinstance(pin, list)
            and len(pin) == 2
            and isinstance(pin[0], str)
            and pin[0] in self.index
            and type(pin[1]) is int
            and 1 <= pin[1] <= len(versions(self.index[pin[0]]))
        ):
            self.data.pop("pin", None)

    def disclose(self, p):
        return (
            not self.blocked(p["kind"])
            and parse_time(p["steps"][-1]["at"], self.now) <= self.now
            and all(b is None or b.visible for _, b in self.bases[p["id"]])
        )

    def public(self, *, show_paused=False):
        self.s.require_access()
        return self._public(show_paused=show_paused)

    def _public(self, *, show_paused=False):
        if not self.available:
            return []
        return [p for p in self.index.values() if (show_paused or not p["paused"]) and self.disclose(p)]

    def save(self):
        if self.quarantined:
            return
        self.maintain()
        if self.retired:
            self.data["retired"] = sorted(self.retired)
        if self.dirty or "hobbiesV1" in self.s.data or self.index:
            self.s.data["hobbiesV1"] = self.data
        self.dirty = False

    def pin(self, p):
        pin = self.data.get("pin")
        return pin[1] if pin and pin[0] == p["id"] else 0

    def handles(self, payload):
        return (
            payload.get("action") in ("project_pin", "project_hobbies")
            or isinstance(payload.get("id"), str)
            and payload["id"] in self.index
        )

    def change(self, payload, stale):
        if self.quarantined:
            raise ValueError
        action = payload["action"]
        if action == "project_hobbies":
            if set(payload) != {"version", "action", "allow"} or type(payload["allow"]) is not bool:
                raise ValueError
            self.data["enabled"] = payload["allow"]
            self.dirty = True
            return
        if action in ("project_duet", "project_withdraw"):
            p = next((p for p in self.public(show_paused=True) if p["id"] == payload.get("id")), None)
            if not p:
                raise stale
            self.duets.change(p, payload)
            self.dirty = True
            return
        expected = {"version", "action", "id"}
        if action == "project_pin":
            expected.add("number")
        elif action == "project_revisit":
            expected.add("allow")
        if set(payload) != expected or not isinstance(payload["id"], str):
            raise ValueError
        project = next((p for p in self.public(show_paused=True) if p["id"] == payload["id"]), None)
        if not project:
            raise stale
        current = status(project)
        if action == "project_revisit":
            if not can_revisit(project) or type(payload["allow"]) is not bool:
                raise ValueError
            project["revisitEnabled"] = payload["allow"]
        elif action == "project_pin":
            number = payload["number"]
            if type(number) is not int:
                raise ValueError
            if number == 0 and self.pin(project):
                self.data.pop("pin")
            elif current != "paused" and 1 <= number <= len(versions(project)):
                self.data["pin"] = [project["id"], number]
            else:
                raise ValueError
        elif action == "project_remove":
            self.data["retired"] = sorted(self.retired | {root_key(project["steps"][0]["source"])})
            self.data["tracks"].remove(project)
        elif action == "project_pause" and current not in TERMINAL | {"paused"}:
            project["paused"] = True
        elif action == "project_resume" and current in ("paused", "shelved"):
            project["paused"] = False
            if status(project) == "shelved":
                self.record(project, "resume", "你把它重新放回了桌上，还没动手改。")
        else:
            raise ValueError
        self.dirty = True

    def version(self):
        shared = any(p.get("duetV1") for p in self.index.values()) and self.duets.enabled
        return fingerprint(
            self.available,
            self.enabled,
            self.paused,
            self.duets.enabled,
            self.duets.occupied() if shared else 0,
            [(axis, value, self.s.mind.later.sources(axis))
             for axis in ("draft", "opinion") if shared and (value := self.duets.bias(axis))],
            [(p["id"], p["paused"], p["steps"][-1]["seal"], self.duets.version(p))
             for p in self._public(show_paused=True)],
        )

    def source_ids(self, p):
        return tuple(
            dict.fromkeys(i for _, basis in self.bases[p["id"]][: len(p["steps"])] if basis for i in basis.sources)
        )

    def history(self):
        """供回放和自传体反思使用。只取已做的事，不含原文、选项、身份和未选中的分支。"""
        out = []
        for p in self.public():
            kind = p["kind"]
            ids = []
            parent = self.bases[p["id"]][0][1]
            for row, basis in self.bases[p["id"]]:
                if basis:
                    ids.extend(basis.sources)
                before, after = row.get("before"), row.get("after")
                piece = row.get("artifact")
                out.append(
                    dict(
                        key=p["key"],
                        kind=kind,
                        kindLabel=crafts.KINDS[kind],
                        title=self.title(p),
                        at=row["at"],
                        action=row["kind"],
                        note=row["note"],
                        version=row.get("version", 0),
                        artifact=fingerprint(piece) if piece else "",
                        metric=crafts.describe(piece) if piece else "",
                        technique=row.get("technique", ""),
                        before=before,
                        after=after,
                        improved=after < before if before is not None and after is not None else None,
                        origin=parent.key,
                        originKind=parent.kind,
                        learnedFrom=basis.key if basis and piece else "",
                        kept=row.get("number", 0),
                        sources=tuple(dict.fromkeys(ids)),
                    )
                )
        return sorted(out, key=lambda r: r["at"])

    def living_history(self):
        """旧档没有记录当时的目标，不能用今天的解释替过去的她重新选一次。"""
        from .interests import history
        for p in self.public():
            yield from self.duets.history(p)
            yield from history(self, p)
            key, kind = p["key"], p["kind"]
            first = p["steps"][0]
            if "goal" not in first:
                continue
            common = dict(key=key, kind=kind, page=0, motif=aesthetics.THEME[kind], joint=False, domain="taste")
            yield dict(**common, action="goal", at=first["at"], version=0, note=aesthetics.aim(kind, first["goal"]),
                       lean=0, direction=0, token=first["seal"], sources=self.source_ids(dict(p, steps=[first])))
            if (chosen := find_step(p, "keep")) and "lean" in chosen:
                end = p["steps"].index(chosen) + 1
                yield dict(**common, action="keep", at=chosen["at"], version=chosen["number"], note=chosen["note"],
                           lean=chosen["lean"], direction=chosen["lean"], token=chosen["seal"],
                           sources=self.source_ids(dict(p, steps=p["steps"][:end])))

    def view(self):
        from .interests import progress
        out = []
        pending = self.duets.occupied()
        for p in self.public(show_paused=True):
            kind, current = p["kind"], status(p)
            steps = []
            for row, basis in self.bases[p["id"]]:
                entry = {k: row[k] for k in ("at", "kind", "note", "version", "technique") if row.get(k)}
                entry["label"] = LABELS[row["kind"]]
                if row.get("reprise"):
                    entry["reprise"] = dict(row["reprise"])
                    if row["kind"] == "rediscover":
                        entry["label"] = "翻出旧稿"
                if basis:
                    entry.update(sourceId="", sourceTitle=basis.title)
                    if basis.text:
                        entry["text"] = basis.text
                    if basis.kind == "reading":
                        ref = row["source"]
                        entry.update(sourceId=ref["id"], page=ref["page"])
                    elif "id" in row["source"]:
                        ref = row["source"]
                        entry["origin"] = dict(id=ref["id"], title=basis.title, step=ref["step"])
                if piece := row.get("artifact"):
                    entry.update(artifact=deepcopy(piece), metric=crafts.describe(piece))
                steps.append(entry)
            project = dict(
                id=p["id"],
                kind=kind,
                title=self.title(p),
                kindLabel=crafts.KINDS[kind],
                state=current,
                status=STATUS[current],
                created=steps[0]["at"],
                updated=steps[-1]["at"],
                steps=steps,
                canJoin=False,
                joined=False,
                canPause=current not in TERMINAL | {"paused"},
                canResume=current in ("paused", "shelved"),
                pinned=self.pin(p),
                kept=selected(p),
                question=question(p),
                next=next_step(p),
                duet=self.duets.view(p, pending),
            )
            if "goal" in p["steps"][0]:
                project["aim"] = aesthetics.aim(kind, p["steps"][0]["goal"])
            if choice := find_step(p, "keep"):
                project["taste"] = choice["note"]
            if offer := self.corner.offer(p):
                project["keepsakeOffer"] = offer
            if can_revisit(p):
                project["revisitEnabled"] = p.get("revisitEnabled", True) is True
            if progress_view := progress(self, p):
                project["trail"] = progress_view
            if recent := self.duets.latest(p):
                project["updated"] = max(recent["at"], project["updated"])
            if origin := steps[0].get("origin"):
                project["origin"] = origin
            out.append(project)
        return out

    def events(self):
        for p in self.public():
            if latest := self.duets.latest(p):
                yield latest["at"], "think" if latest["kind"] == "decide" else ACTIVITY[p["kind"]]
            last = p["steps"][-1]
            if "artifact" in last:
                yield last["at"], ACTIVITY[p["kind"]]
            elif last["kind"] in ("idea", "rediscover", "compare"):
                yield last["at"], "think"
            elif last["kind"] in ("keep", "finish", "shelf"):
                yield last["at"], "sort"

    def decorate(self, latest, project, decor):
        """置顶只选择展示稿。桌面活动仍取实际时间，不以置顶、翻页或试听代替工作。"""
        for p in self.public():
            pin = self.pin(p)
            updated = p["steps"][-1]["at"]
            shared = None if pin else self.duets.latest(p)
            if shared and shared["at"] > updated:
                updated = shared["at"]
            else:
                shared = None
            if not pin and (status(p) in ("shelved", "abandoned") or updated <= latest):
                continue
            drafts = versions(p)
            number = pin or focused(p)
            latest = updated
            project = dict(
                id=p["id"],
                title=self.title(p),
                hint=STATUS[status(p)],
                kind=p["kind"],
                pinned=bool(pin),
                number=number,
            )
            decor = "none"
            if number:
                project["artifact"] = deepcopy(drafts[number - 1]["artifact"])
                decor = OBJECTS[p["kind"]]
            if shared:
                gift = shared["kind"] == "give"
                branch = p["duetV1"]
                piece = shared if gift else branch["steps"][0]
                project.update(variant="gift" if gift else "joint", hint="留给你的心意" if gift else "两人合稿",
                               number=branch["version"], artifact=deepcopy(piece["artifact"]))
            if pin:
                break
        return project, decor

    def progress_note(self, p):
        kind = p["kind"]
        drafts = versions(p)
        if not drafts:
            return "只有想法，还没有做出第一稿。"
        result = drafts[focused(p) - 1]
        number = result["version"]
        made = {
            "melody": "写成了八小节，可以在书房点试听。",
            "weave": "排好了一块对称的织纹。",
            "nonogram": "只用行列提示就能一步一步推完，已经验算过。",
        }[kind]
        if p["steps"][-1].get("reprise"):
            return f"上次收好的是第 {selected(p)} 稿。" + p["steps"][-1]["note"]
        if selected(p):
            made += f"一共试过 {len(drafts)} 稿，留下的是第 {number} 稿。"
        if result.get("before") is not None and result["before"] > result["after"]:
            made += f"试过{result['technique']}，{crafts.METRICS[kind]}从 {result['before']} 处减到了 {result['after']} 处。"
        elif len(drafts) == 1:
            made += crafts.describe(result["artifact"])
        elif not selected(p):
            made += f"已经试到第 {number} 稿。"
        return made

    def openings(self):
        for p in self.public():
            if status(p) not in ("active", "finished") or not versions(p):
                continue
            if self.now - parse_time(p["steps"][-1]["at"], self.now) > timedelta(days=30):
                continue
            drafts = versions(p)
            keep = 0 if p["steps"][-1].get("reprise") else selected(p)
            index = (keep or len(drafts)) - 1
            old = drafts[index - 1]["artifact"] if index else None
            fact, query = crafts.talking_point(old, drafts[index]["artifact"], kept=bool(keep))
            cue = (
                f"自己做过「{self.title(p)}」。{fact}现在可以想想，{query}"
                "挑最有意思的一处开口，可以先说自己的猜想。一次只讲这一件，不用向他提问，也不声称听过实物。"
            )
            yield (p["steps"][-1]["at"], cue, query, p)

    def preference(self, text):
        """问的是她选过的稿子，不能用最近的某个练习回答搭档或第三人的偏好。"""
        if (not self.available or not _MY_CHOICE.search(text) or _ELSEWHERE.search(text)
                or not re.search(r"你|汐音|为什么|哪一稿|第[123一二三]稿", text)):
            return None
        titles = re.findall(r"《([^《》]+)》", text)
        kinds = [k for k, name in _NAMES.items() if re.search(name, text)]
        named = self.named(text, titles)
        if len(titles) > 1 and named:
            return Decision("project", "提到了几份不同的作品。先确认问的是哪一份。", missing="ambiguous")
        if (titles and not named or len(kinds) > 1 or not named and not (
                kinds and re.search(r"稿|收藏|你(?:写|做|织|自己)|你(?:那|的).{0,5}(曲子|小曲|织纹|数织)", text))):
            return None
        if kinds and self.blocked(kinds[0]):
            return None
        try:
            when = period(text, self.now.date())
        except (ValueError, OverflowError):
            return Decision("project", "没法核对这个日期，不用别的时间代答。", missing="period")
        picks = []
        for p in named or self.public():
            if kinds and p["kind"] != kinds[0] or status(p) == "abandoned":
                continue
            step = find_step(p, "keep")
            if when and (not step or not when[0] <= parse_time(step["at"], self.now).date() <= when[1]):
                continue
            picks.append((p, step))
        if not picks:
            return Decision("project", "没找到这次公开的取舍，不编选过的稿子。", missing="work")
        first = re.search(r"最早|最初|第一首|头一份", text)
        if len(picks) > 1 and not first and not re.search(r"最近|最新|最后|刚才|上次|上一首|前一份", text):
            if len({self.title(p) for p, _ in picks}) == 1:
                return Decision("project", "有几份同名作品，先分清是哪一次。", missing="ambiguous")
            return Decision("project", "有几份可能对得上。先确认他说的是哪一份，不代替他决定。")
        p, choice = (min if first else max)(picks, key=lambda pair: pair[0]["steps"][0]["at"])
        if choice is None:
            fact = "还没有挑好要留哪一稿。"
            if "goal" in p["steps"][0]:
                fact += aesthetics.aim(p["kind"], p["steps"][0]["goal"])
        else:
            fact = choice["note"]
            if when:
                at = parse_time(choice["at"], self.now)
                fact = f"{at.year} 年 {at.month} 月 {at.day} 日，" + fact
        cue = f"只谈你自己做的「{self.title(p)}」。{fact}不把搭档的收藏、置顶或共同试稿当成你的选择。"
        return Decision("project", cue, self.source_ids(p), studio_proofs=((choice or p["steps"][-1])["seal"],))

    def cue(self, text, casual, explicit, previous):
        direct = asks_hobby(text)
        if not self.available:
            return None
        if together := self.duets.cue(text) or self.preference(text):
            return together
        named = []
        titles = re.findall(r"《([^《》]+)》", text)
        if not _OTHER.search(text) and re.search(r"你|进展|进度|还在|怎么样|写完|做完|听听|看看|[《》]", text):
            named = self.named(text, titles)
        if not (named or direct or casual or explicit):
            return None
        if not direct and re.search(r"接力|摘句|字谜|故事小稿|观察札记", text):
            return None
        kinds = [k for k, name in _NAMES.items() if re.search(name, text)]
        if len(titles) > 1:
            return Decision("project", "提到了几份作品。先弄清问的是哪一份。", missing="ambiguous")
        if titles and not named:
            if direct and kinds and not any(self.blocked(k) for k in kinds):
                return Decision("project", "没找到这个标题的作品。不借用别的稿子作答。", missing="work")
            return None
        candidates = named or [p for p in self.public() if not kinds or p["kind"] in kinds]
        direct = direct or bool(named)
        if direct and any(self.blocked(k) for k in kinds):
            return None
        try:
            when = period(text, self.now.date()) if direct else None
        except (ValueError, OverflowError):
            return Decision(
                "project", "没有把握核对他问的具体时间。说明时间对不上，别用最近的稿子代答。", missing="period"
            )
        actions = next((names for pattern, names in _TASKS if direct and re.search(pattern, text)), ())
        first = bool(re.search(r"最早|最初|第一次|第一首|头一份", text))
        if when or actions:
            matched = []
            for p in candidates:
                # 找到的那一步就是事实边界。同一周后来收好的稿子不算那天的修改。
                indexes = [
                    i
                    for i, row in enumerate(p["steps"])
                    if (not actions or row["kind"] in actions)
                    and (not when or when[0] <= parse_time(row["at"], self.now).date() <= when[1])
                ]
                if indexes:
                    end = indexes[0 if first else -1]
                    matched.append(dict(p, steps=p["steps"][: end + 1]))
            candidates = matched
        if casual:
            candidates = [
                p
                for p in candidates
                if p["steps"][-1]["kind"] in ("draft", "revise", "keep", "finish")
                and self.now - parse_time(p["steps"][-1]["at"], self.now) < timedelta(days=3)
            ]
        if not candidates:
            if direct and (kinds or named or when):
                return Decision(
                    "project", "没有可核对的记录能说明这一项进展。不要补上别的时间、稿子或原因。", missing="work"
                )
            return None
        order = 0 if first and not (when or actions) else -1
        p = (min if first else max)(candidates, key=lambda t: t["steps"][order]["at"])
        if (
            direct
            and not first
            and not re.search(r"最近|最新|最后|刚才|上次|上一首|上一份|前一首", text)
            and sum(self.title(q) == self.title(p) for q in candidates) > 1
        ):
            return Decision(
                "project", "有几份同名作品。先确认他指的是哪一次，不拿某一稿的进度代答。", missing="ambiguous"
            )
        if not direct and p["steps"][-1]["at"] <= previous:
            return None
        row = p["steps"][-1]
        action = row["kind"]
        if when or actions:
            at = parse_time(row["at"], self.now)
            fact = f"{at.year} 年 {at.month} 月 {at.day} 日，自己的「{self.title(p)}」有这一步，{LABELS[action]}。"
            if piece := row.get("artifact"):
                fact += f"第 {row['version']} 稿。" + crafts.describe(piece)
            return Decision(
                "project", fact + row["note"] + "只说核实到的这一步，不补后来的事。", self.source_ids(p),
                studio_proofs=(row["seal"],)
            )
        reason = row["note"] if action in ("rediscover", "shelf", "abandon", "resume") else ""
        if re.search(r"灵感|怎么想|从哪|来历|为什么做", text):
            reason = p["steps"][0]["note"] + reason
        label = STATUS[status(p)]
        plan = "" if status(p) in TERMINAL else "接下来只是打算。" + next_step(p)
        body = f"你自己做的「{self.title(p)}」{label}。{self.progress_note(p)}{reason}{plan}"
        return Decision(
            "project",
            body + "只选一处自然地说。不要声称听过、实物做过、已展示给他或他参与过。",
            self.source_ids(p),
            studio_proofs=(row["seal"],),
        )
