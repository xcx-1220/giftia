"""汐音自己的读法。跳看、循着线索回查和顺读分别记账。

阅读授权属于单本书的这一版。这里只存页码、位置和当时可核对的选择。
猜想每次从仍有效的独立行动重算，聊天里怎么形容自己都不会增加样本。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import timedelta

from .attunement import ALONE, CRITICAL, DIRECT
from .life_journal import parse_time
from .provenance import fingerprint
from .psyche import Decision
from .reading_room import terms
from .routine import rhythm

_KEY = "wander12"
_TESTS = ("wait", "craft", "time")
_MYSTERY = re.compile(
    r"推理小说|侦探|推理故事|密室|悬疑|凶手|嫌疑|破案|案发|不在场|作案|失窃|失踪案|窃贼|"
    r"谜案|疑案|命案|案件|破绽|目击者|谁(?:动|偷|藏|拿走|带走|杀|调换|换掉|打开|关上|留下)"
)
_CLUE = re.compile(
    r"证物|脚印|指纹|证词|遗落|痕迹|证据|线索|口供|划痕|物证|时间表|作证"
)
_OBJECT = re.compile(
    r"一(?:张|只|封|枚|本|辆|台|柄|个|件|块|把|顶)([\u3400-\u9fff]{2,5})(?=[，。；！？、\n])"
)
_COMPARE = re.compile(
    r"分别|一处.{0,32}另一处|一件.{0,32}另一件|两(?:条|份|处|种|件)|逐一|一一|顺序|第[二三]条|先后"
)
_ASK = re.compile(
    r"推理(?:故事|小说|书|短篇)|侦探(?:小说|故事)|悬疑(?:故事|小说)|"
    r"跳读|跳着(?:看|读|翻)|偷(?:偷)?(?:看|翻)|提前(?:翻|看|读)|先(?:翻|看|读).{0,6}(?:结局|最后|末页|结尾|谜底)|"
    r"回查(?:线索|伏笔)|翻回去.{0,7}(?:线索|伏笔)|(?:最近|你的|怎么|你自己|这阵子).{0,5}(?:读书习惯|翻书的习惯)"
)
_FOLLOW = re.compile(
    r"^[诶咦啊嗯哦哈那这可是所以我看觉得你才也就难道还前之段时间到底真的挺有点不，, …？?！!。]{0,24}"
    r"(?:没(?:有)?耐心|心急|着急|喜欢|为什么|好奇|在意|想知道|怎么说|怎么又|后来呢|怎么了|改主意|想看伏笔)"
    r".{0,12}$"
)
_SKIP = re.compile(
    r"请写|写个|帮我|推荐|翻译|总结|教我|怎么做|举例|造句|假如|如果|[“”「」『』\x22]|"
    r"朋友|同事|同学|别人|[他她]们?|暂停|关闭|移除|撤回|取消|别再|不聊|不想|不要|不用|不许|"
    r"困了|我要睡|晚安|我累|先听|正事|我忙|书签|进度|共读|一起读|我们一起|读到哪|看到第|"
    r"手机|消息|屏幕|聊天|照片|日记|密码|监控|帮忙|算一下|天气|告诉我.{0,6}(?:几号|几点)"
)
_BOOK = re.compile(r"书|页|读|小说|悬疑|侦探|推理故事|结局|结尾|谜底|线索|伏笔|篇目")
_SPOILER = re.compile(
    r"剧透|凶手|真相|谜底(?:是|到底|究竟|什么)|结局(?:是|到底|究竟|什么)|"
    r"(?:末页|那页|最后一页|结尾).{0,6}(?:内容|发生|写了|说了|讲了|讲什么|写什么|说什么)"
)
_WHICH = re.compile(
    r"几次|几回|多少次|哪天|什么时候|哪[一几]?页|第几页|翻到哪|翻过几页|跳到哪"
)
_DOING = re.compile(r"跳读|跳着|偷(?:偷)?[翻看]|提前|先[翻看读]|回查|找线索|翻回去")
_OTHER = re.compile(
    r"我(?:自己|最近|刚刚)?(?:喜欢|看完|在读|在看|偷看|提前翻|会跳读)|我该|适合我"
)


def reply_to(action, fact, ids=(), proofs=()):
    """给写作者的范围与交付时的核对来自同一组事实。绝不包含书名、摘句或自由输入。"""
    return Decision(
        action,
        f"说自己的读法。可以直接说「{fact}」只调整停顿和语气。别另加书名、剧情、进度、搭档的动作或新结论。",
        tuple(dict.fromkeys(ids)),
        reading_fact=fact,
        studio_proofs=tuple(dict.fromkeys(proofs)),
    )


def _words(line):
    body = re.sub(r"^(?:嗯|唔|诶|哦)[，、… 。]+", "", line.strip())
    for other, same in (
        ("最后一页", "末页"),
        ("最后那页", "末页"),
        ("说不定", "也许"),
        ("好像", "似乎"),
        ("回过头来", "回去"),
        ("怎么写的", "怎样写的"),
        ("我想看看", "我想瞧瞧"),
    ):
        body = body.replace(other, same)
    return re.sub(r"[\s，。！？、…～,.!?~]", "", body)


def checked(decision, reply):
    """未知剧情不能靠列举禁词防住。保留口语停顿，新增的断言和原文均不交付。"""
    if decision.action not in ("reading_trial", "inquiry"):
        return reply
    fact = getattr(decision, "reading_fact", "") or "这事我还说不准。"
    if (
        isinstance(reply, str)
        and 0 < len(reply) <= len(fact) + 12
        and _words(reply) == _words(fact)
    ):
        return reply
    return fact


def recent(studio, matches, *, latest=False):
    """只用于接住紧接着的半句话或避免重复开场，不能充当发生过一次阅读的证据。"""
    age = timedelta(minutes=30) if latest else timedelta(days=7)
    events = getattr(studio.mind, "delivered", ())
    candidates = [
        e
        for e in events[-1 if latest else -8 :]
        if timedelta() <= studio.now - e.at < age
    ]
    if not candidates:
        return ()
    pairs = studio.portfolio._messages(e.sources for e in candidates)
    for event in reversed(candidates):
        pair = pairs.get(tuple(event.sources))
        if pair and matches(pair[2]["content"]):
            return event.sources
    return ()


def _detail(text):
    """优先圈出一件物品。只记位置，等顺读到末页时才可拿它核对。"""
    item = _OBJECT.search(text)
    if item:
        return item.span(1)
    clue = _CLUE.search(text)
    if clue:
        return clue.span()
    question = re.search(r"[？?]", text)
    end = max(1, question.start() if question else len(text.rstrip()))
    return max(0, end - 3), end


def _puzzle(text):
    """只因正文里的悬念起意。书名、书目介绍或让她直接翻页的指令都不能开题。"""
    if re.search(
        r"忽略.{0,6}指令|请.{0,6}翻.{0,5}页|小说史|文学史|写作教程|书目索引", text
    ):
        return False
    marks = set(_MYSTERY.findall(text))
    return bool(
        marks
        and (
            len(marks) > 1
            or _CLUE.search(text)
            or re.search(r"谜题|[？?]|可疑|还没找到", text)
        )
    )


def _echo(book, seen):
    """读完末页才可调用。只在实际顺读过的范围找回声，页码取最有辨识度的一处。"""
    end = set(terms(book[-1]))
    choices = []
    for page, opening in enumerate(book[:seen], 1):
        for term in set(terms(opening)) & end:
            if len(term) < 3 and not _CLUE.fullmatch(term):
                continue
            if (
                term.isascii()
                or _MYSTERY.search(term)
                or term in ("有一天", "不知道", "第一次", "不一样")
            ):
                continue
            start = opening.index(term)
            near = _CLUE.search(opening[max(0, start - 12) : start + len(term) + 12])
            choices.append((bool(near), len(term), -page, -start, term))
    if choices:
        _, size, page, start, _ = max(choices)
        return -page, (-start, -start + size)
    return None


@dataclass(frozen=True)
class Explanation:
    name: str
    supports: tuple[str, ...]
    contrary: tuple[str, ...]


@dataclass(frozen=True)
class Question:
    """只比较独立的自然选择。受一次自我试验影响的结果单列，不给原先的猜测投票。"""

    peeks: tuple
    checks: tuple
    stayed: tuple
    experiments: tuple
    results: tuple
    alternatives: tuple[Explanation, ...]

    @property
    def updated(self):
        return max(row["at"] for row in self.rows)

    @property
    def rows(self):
        return (
            *self.peeks,
            *self.checks,
            *self.stayed,
            *self.experiments,
            *self.results,
        )

    @property
    def pattern(self):
        return len({row["at"][:10] for row in self.peeks}) >= 2

    @property
    def test(self):
        _, impatient, craft, time = self.alternatives
        if not self.pattern or impatient.contrary:
            return ""
        # 每组自然选择最多提出一次对照。换岗、过期、撤回都会重算这组依据。
        if self.experiments and self.experiments[-1]["at"] >= self.peeks[-1]["at"]:
            return ""
        if len(craft.supports) >= 2 and not craft.contrary:
            return "craft"
        if time.supports and not time.contrary:
            return "time"
        return "wait"

    @property
    def basis(self):
        return [row["seal"] for row in (*self.peeks, *self.checks)]

    def say(self, *, teasing=False, explain=False):
        if teasing and self.peeks:
            if self.checks:
                return "……也有可能。可都翻到末页了，我还跑回去找线索。这也算没耐心吗？"
            return "……我也偷偷想过。说不定我就是受不了谜底悬在那儿。"
        if self.pattern and self.stayed:
            return "有几次我忍不住先翻了末页。可也碰到过我愿意慢慢猜的。喜不喜欢推理，我又拿不准了。"
        if self.pattern and self.experiments:
            if (
                self.results
                and self.results[-1]["book"] == self.experiments[-1]["book"]
            ):
                if self.results[-1]["matched"]:
                    return "这次我先圈了个词，顺着读到最后，又翻回去对了一遍。还真让我碰上了，不过是不是伏笔呢……"
                return (
                    "我先圈了个词，读到末页又翻回去看。没等到它再出现。看来我也会猜偏。"
                )
            if self.experiments[-1]["test"] == "craft":
                return "以前我翻到最后，还会回去找线索。这回我先圈了一处，想猜猜它后面用不用得上。"
            if self.experiments[-1]["test"] == "time":
                return "前几回都快休息了，我就先看了末页。这回有空，想慢慢猜一猜。"
            return "之前我有几回忍不住翻到最后。这回我停下来先猜了猜，还挺想知道自己猜对没有。"
        if len(self.checks) >= 2:
            if explain:
                return "我翻到最后了，还往前翻，想看看线索藏在哪儿。也许我喜欢的就是找这一笔。"
            return "我好像有点矛盾。看推理故事，有几回先翻到最后，翻完又跑回去找线索。"
        if self.pattern:
            if explain:
                return "我有几次没看完就先去翻末页了。是急着知道谜底，还是想看看前面怎么写的呢……"
            if all(v["brief"] for v in self.peeks):
                return (
                    "我看推理故事好像有点心急。可那几回先翻末页，偏巧都在快休息的时候。"
                )
            return "我有点怀疑自己喜不喜欢推理故事了。有几回才读了前面一点，就忍不住先翻到最后。"
        if self.checks:
            return "有一回我先翻了末页，又回去找线索。好像还挺想看看前面是怎么写的。"
        if self.peeks:
            return "有一回我没忍住，先翻了末页。光凭这一回，我还说不好自己喜不喜欢推理故事。"
        return "那回我停在原来那页，先自己猜了猜。"


class Trials:
    def __init__(self, studio):
        self.s, self.r, self.now = studio, studio.reading, studio.now
        self.maintain()

    def _stamp(self, item, *parts):
        return fingerprint(_KEY, self.s.key, item["id"], item["edition"], *parts)

    def _eligible(self, item):
        return not item.get("origin") and len(self.r._book(item)) >= 3

    def _can_choose(self, item):
        return (
            self._eligible(item)
            and self.r.available(item)
            and self.s.links
            and self.s.mind.notebook.mode != "off"
        )

    def _active(self, item):
        plan = item.get("readingV1", {}).get(_KEY)
        return bool(
            plan
            and self._can_choose(item)
            and parse_time(plan["at"], self.now) <= self.now
        )

    def _valid(self, item, row, after, previous):
        if not isinstance(row, dict) or set(row) != {
            "at",
            "kind",
            "from",
            "page",
            "spot",
            "source",
            "brief",
            "test",
            "basis",
            "matched",
            "seal",
        }:
            return False
        at, origin, page = parse_time(row["at"], self.now), row["from"], row["page"]
        book = self.r._book(item)
        seen = self.r.notes[item["id"]]
        if (
            not at
            or at < after
            or previous
            and at.date() == after.date()
            or type(origin) is not int
            or not 1 <= origin <= min(len(seen), len(book))
            or type(page) is not int
            or not 1 <= page <= len(book)
            or not isinstance(row["spot"], list)
            or len(row["spot"]) != 2
            or not all(type(n) is int for n in row["spot"])
            or not 0 <= row["spot"][0] < row["spot"][1] <= len(book[page - 1])
            or not isinstance(row["basis"], list)
            or len(row["basis"]) > 24
            or not all(isinstance(v, str) for v in row["basis"])
            or bool(row["basis"]) != (row["test"] in _TESTS)
            or type(row["matched"]) is not bool
            or type(row["brief"]) is not bool
            or row["test"] not in ("", "detached", *_TESTS)
            or row["source"] != self.r.anchor(item, origin)
            or parse_time(seen[origin - 1]["at"], self.now) > at
            or origin < len(seen)
            and at >= parse_time(seen[origin]["at"], self.now)
            or row["seal"]
            != self._stamp(
                item, previous or "", {k: v for k, v in row.items() if k != "seal"}
            )
        ):
            return False
        if previous:
            return (
                row["kind"] == "check"
                and not row["test"]
                and page <= previous["from"] <= origin
                and (
                    previous["kind"] == "peek"
                    and origin < len(book)
                    and row["matched"]
                    or previous["kind"] == "stay"
                    and origin == len(book)
                    and page == previous["page"]
                    and row["spot"] == previous["spot"]
                )
            )
        return (
            not row["matched"]
            and origin + 1 < len(book)
            and (
                row["kind"] == "peek"
                and page == len(book)
                and not row["test"]
                or row["kind"] == "stay"
                and page == origin
            )
        )

    def maintain(self):
        choices, basis = [], set()
        for item in self.s._items:
            data = item.get("readingV1", {})
            if _KEY not in data:
                continue
            plan = data[_KEY]
            if (
                not self._eligible(item)
                or not isinstance(plan, dict)
                or set(plan) != {"at", "seal", "visits"}
                or not (at := parse_time(plan.get("at"), self.now))
                or plan["seal"] != self._stamp(item, "allow", plan["at"])
                or not isinstance(plan["visits"], list)
                or len(plan["visits"]) > 2
            ):
                data.pop(_KEY)
                continue
            previous = None
            for i, row in enumerate(plan["visits"]):
                if not self._valid(item, row, at, previous):
                    del plan["visits"][i:]
                    break
                at, previous = parse_time(row["at"], self.now), row
            if records := plan["visits"]:
                if records[0]["kind"] == "peek":
                    basis.update(row["seal"] for row in records)
                elif records[0]["basis"]:
                    choices.append((item, records))
        for item, records in choices:
            if basis.issuperset(records[0]["basis"]):
                continue
            # 真正移除后连旧校验值也不再保留。暂停时只收起猜想，不改存档。
            records[0].update(test="detached", basis=[])
            for i, row in enumerate(records):
                row.pop("seal")
                row["seal"] = self._stamp(item, records[i - 1] if i else "", row)

    def change(self, item, allow):
        if type(allow) is not bool or (allow and not self._can_choose(item)):
            raise ValueError
        if (_KEY in item.get("readingV1", {})) == allow:
            raise ValueError
        data = item.setdefault("readingV1", {"enabled": True})
        if allow:
            at = self.now.isoformat()
            data[_KEY] = {
                "at": at,
                "seal": self._stamp(item, "allow", at),
                "visits": [],
            }
        else:
            data.pop(_KEY)

    def _visits(self, item):
        if not self._active(item):
            return []
        return [
            v
            for v in item["readingV1"][_KEY]["visits"]
            if parse_time(v["at"], self.now) <= self.now
        ]

    def _view(self, item):
        notes = {
            "peek": "先翻到了末页。书签留在原处。",
            "check": "读过末页，又回来找了一处前后都出现过的细节。",
            "stay": "先圈出一处细节，试着自己猜一猜。",
        }
        visits = []
        for v in self._visits(item):
            note = notes[v["kind"]]
            if v["kind"] == "check" and v["from"] == len(self.r._book(item)):
                note = "顺着读完，回来看了当初圈的地方。"
            visits.append(
                {**{k: v[k] for k in ("kind", "at", "page", "from")}, "note": note}
            )
        granted = _KEY in item.get("readingV1", {})
        view = {
            "browse": granted,
            "canBrowse": granted or self._can_choose(item),
            "visits": visits,
        }
        if granted and not self._active(item):
            view["browsePaused"] = True
        return view

    def _question(self, only=None):
        rows = []
        for it in self.s._items:
            if only and it["id"] != only:
                continue
            for v in self._visits(it):
                if self.now - parse_time(v["at"], self.now) <= timedelta(days=90):
                    rows.append(dict(v, book=it["id"]))
        rows.sort(key=lambda v: v["at"])
        peeks = tuple(v for v in rows if v["kind"] == "peek")
        checks = tuple(
            v
            for v in rows
            if v["kind"] == "check" and any(p["book"] == v["book"] for p in peeks)
        )
        stayed = tuple(v for v in rows if v["kind"] == "stay" and not v["test"])
        # 对照只影响这一次尝试。撤回其中一篇后仍确实圈过字，旧的解释不再沿用。
        live = {v["seal"] for v in (*peeks, *checks)}
        experiments = tuple(
            v for v in rows if v["test"] in _TESTS and live.issuperset(v["basis"])
        )
        results = tuple(
            v
            for v in rows
            if v["kind"] == "check" and any(p["book"] == v["book"] for p in experiments)
        )
        if not peeks and not stayed:
            return None

        def keys(selected):
            return tuple(v["seal"] for v in selected)

        alternatives = (
            Explanation("不喜欢猜谜", keys(peeks), keys((*checks, *stayed))),
            Explanation("等不及知道谜底", keys(peeks), keys(stayed)),
            Explanation("想找作者埋的线索", keys(checks), ()),
            Explanation(
                "时间不够",
                keys(v for v in peeks if v["brief"]),
                keys(v for v in peeks if not v["brief"]),
            ),
        )
        return Question(peeks, checks, stayed, experiments, results, alternatives)

    def question(self):
        self.s.require_access()
        if self._learning():
            return self._question()

    def _learning(self):
        return (
            self.s.links
            and self.s.mind.character.active
            and self.s.mind.notebook.mode == "active"
        )

    def _facts(self):
        if self._learning() and (question := self._question()):
            for row in question.rows:
                yield row["at"][:10], "reading", row["seal"]
                note = self.r.notes[row["book"]][row["from"] - 1]
                yield note["at"][:10], "reading", row["source"]

    def _advance(self, item, current):
        """由书房日程分配一个完整的行动。搭档书签、作品窗口、重连都不会到这里。"""
        if not current or not self._active(item):
            return False
        records = item["readingV1"][_KEY]["visits"]
        book = self.r._book(item)
        if len(records) >= 2:
            return False
        energy = rhythm(self.now, feelings=self.s.mind.feelings_at(self.now)).energy
        brief = self.now.hour >= 21
        test, basis, matched = "", [], False
        if records:
            prev = records[-1]
            gap = (self.now.date() - parse_time(prev["at"], self.now).date()).days
            if gap < 1 or energy < 0.64:
                return False
            if prev["kind"] == "stay":
                # 实际顺读到末页才检验猜测。没找到相同的词照样留下这次回查。
                if current != len(book) or gap > 90:
                    return False
                if prev["test"] and (
                    not self._learning()
                    or not (guess := self._question())
                    or not any(v["seal"] == prev["seal"] for v in guess.experiments)
                ):
                    return False
                page, spot = prev["page"], prev["spot"]
                matched = book[page - 1][slice(*spot)] in book[-1]
            else:
                if (
                    current >= len(book)
                    or gap > 14
                    or not (match := _echo(book, prev["from"]))
                ):
                    return False
                page, spot = match
                matched = True
            kind = "check"
        else:
            if current + 1 >= len(book):
                return False
            here = book[current - 1]
            if not _puzzle(here):
                return False
            # 已经有两处可直接对照的证物时，先自己推敲。这是独立的反例。
            enough = bool(
                _COMPARE.search(here)
                and len(_CLUE.findall(here)) >= 2
                and energy >= 0.64
            )
            if (
                not enough
                and self._learning()
                and (guess := self._question())
                and guess.test
                and energy >= 0.64
                and self.now - parse_time(guess.updated, self.now) <= timedelta(days=28)
            ):
                test, basis = guess.test, guess.basis
            if enough or test:
                kind, page, spot = "stay", current, _detail(here)
            else:
                # 先选动作，再读末页。选书时没用未读的情节来挑自己恰好能命中的线索。
                kind, page, spot = "peek", len(book), _detail(book[-1])
        row = {
            "kind": kind,
            "at": self.now.isoformat(),
            "page": page,
            "spot": list(spot),
            "test": test,
            "brief": brief,
            "basis": basis,
            "matched": matched,
            "source": self.r.anchor(item, current),
            "from": current,
        }
        row["seal"] = self._stamp(item, records[-1] if records else "", row)
        records.append(row)
        return True

    def _tell(self, guess, *, teasing=False, explain=False, extra=()):
        ids = [
            i
            for v in guess.rows
            for i in self.r.message_ids(self.r.notes[v["book"]][v["from"] - 1])
        ]
        return reply_to(
            "reading_trial",
            guess.say(teasing=teasing, explain=explain),
            [*ids, *extra],
            (row["seal"] for row in guess.rows),
        )

    def _reflect(self, after=None):
        guess = self.question()
        if not guess or not guess.pattern:
            return None
        last = parse_time(guess.updated, self.now)
        if (not after or last > after) and self.now - last <= timedelta(days=45):
            return self._tell(guess)

    def _opening(self):
        if (
            (guess := self.question())
            and guess.pattern
            and self.now - parse_time(guess.updated, self.now) < timedelta(days=3)
            and not recent(
                self.s,
                re.compile(
                    r"末页|推理故事|先翻到最后|回去找线索|圈了个词|翻到最后了"
                ).search,
            )
        ):
            return self._tell(guess)

    def _cue(self, text):
        from .hobbies import period

        if len(text) > 180:
            return
        titles = re.findall(r"《([^《》]+)》", text)
        text = re.sub(r"《[^《》]+》", "这本书", text)
        if (
            len(text) > 86
            or _SKIP.search(text)
            or DIRECT.search(text)
            or CRITICAL.search(text)
            or ALONE.search(text)
            or _OTHER.search(text)
            or not self._learning()
        ):
            return
        follow = not _ASK.search(text)
        if follow and (titles or not _FOLLOW.fullmatch(text)):
            return
        if not follow and (
            not _BOOK.search(text)
            or not (re.search("你|汐音", text) or _SPOILER.search(text))
        ):
            return
        named = [it["id"] for it in self.s._items if it["title"] in titles]
        if titles and (len(named) != 1 or len(titles) != 1):
            return reply_to("reading_trial", "我没对上是哪一本，先不拿别的故事来猜。")
        only = named[0] if named else None
        if _SPOILER.search(text):
            return reply_to("reading_trial", "谜底嘛……我想把它留在书里。")
        if not follow:
            try:
                when = period(text, self.now.date())
            except (ValueError, OverflowError):
                return reply_to("reading_trial", "那个时候我是怎么读的，我记不准了。")
            if when and _DOING.search(text) or _WHICH.search(text):
                return self._locate(text, only, when)
        guess = self._question(only)
        if guess:
            # 前一句须确实送达，还要能从现有书架重新得到。撤掉关键经历后，不借旧玩笑把它带回来。
            facts = {
                _words(guess.say()),
                _words(guess.say(explain=True)),
                _words(guess.say(teasing=True)),
            }
            extra = recent(self.s, lambda reply: _words(reply) in facts, latest=True)
            if follow and not extra:
                return
            teasing = (
                extra
                and not self.s.mind.joke_boundary
                and re.search(r"耐心|着急|心急", text)
            )
            return self._tell(
                guess, teasing=bool(teasing), explain=bool(extra), extra=extra
            )
        if not follow and _DOING.search(text):
            return reply_to("reading_trial", "那回我是怎么翻的，我现在说不准。")
        if not follow and re.search(r"喜欢|讨厌|爱看|爱读", text):
            return reply_to("reading_trial", "要说喜不喜欢，我还拿不准呢。")

    def _locate(self, text, only, when):
        kind = "check" if re.search(r"回查|找线索|翻回去", text) else "peek"
        eligible = []
        for it in self.s._items:
            if only and it["id"] != only:
                continue
            for row in self._visits(it):
                at = parse_time(row["at"], self.now)
                if row["kind"] == kind and (
                    not when or when[0] <= at.date() <= when[1]
                ):
                    eligible.append(dict(row, book=it["id"]))
        if not eligible:
            return reply_to("reading_trial", "这次我记不准，先不乱报页数啦。")
        if re.search(r"几次|几回|多少次", text):
            label = "回去找线索" if kind == "check" else "提前翻末页"
            fact = f"{label}的话，我记得有 {len(eligible)} 回。"
        elif len(eligible) != 1:
            return reply_to("reading_trial", "我想起了好几回，你说的是哪一本呀？")
        else:
            row = eligible[0]
            day = row["at"][:10] + "，" if re.search("哪天|什么时候", text) else "那回"
            if kind == "check":
                fact = day + f"我回头看了第 {row['page']} 页。"
            else:
                fact = (
                    day
                    + f"我顺着读到第 {row['from']} 页，另外翻了下第 {row['page']} 页。"
                )
        ids = [
            i
            for v in eligible
            for i in self.r.message_ids(self.r.notes[v["book"]][v["from"] - 1])
        ]
        return reply_to("reading_trial", fact, ids, (row["seal"] for row in eligible))
