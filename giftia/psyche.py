"""搭档私聊的心理状态。输入是有出处的对话事件和时钟，不读库、不调用模型。"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .familiarity import Link

from .appraisal import Expression, Signals, TOPICS
from .inner_life import UNEASY
from .motivation import NEEDS, Motive, choose
from .experience import Story
from .growth import Encounter, Growth
from .formation import Notebook
from .support import Exchange, Support
from .character import Character
from .afterwards import SharedPast
from .encounters import Later, DIRECTED
from . import afterglow


@dataclass(frozen=True)
class Event:
    at: datetime
    sources: tuple[int, ...]
    user: Signals
    own: Expression
    exchange: Exchange = Exchange()
    encounter: Encounter = Encounter()


@dataclass(frozen=True)
class Trace:
    at: datetime
    sources: tuple[int, ...]
    cause: str
    level: float

    def strength(self, now, half_life):
        hours = max(0, (now - self.at).total_seconds() / 3600)
        return self.level * 2 ** (-hours / half_life)


@dataclass
class Wish:
    topic: str
    status: str
    updated: datetime
    sources: tuple[int, ...]
    due: datetime | None = None
    paused: bool = False
    ending: bool = False
    own: bool = False
    confirmed: bool = False
    day_only: str = ""

    @property
    def active(self):
        return self.status not in {"dismissed", "completed", "expired", "expressed", "abandoned"}

    def touch(self, event):
        self.updated = event.at
        self.sources = tuple(dict.fromkeys(self.sources + event.sources))


@dataclass(frozen=True)
class Decision:
    action: str = ""
    cue: str = ""
    sources: tuple[int, ...] = ()
    missing: str = ""  # A named gap needs an honest answer even if the writer embellishes.
    order: tuple[str, int] | None = None  # 本次已选中的交流顺序，不解析模型转述或提示词。
    comparison: str = ""  # 仅当轮使用的短比喻。保持用户角色，禁止混入系统提示。
    rework: str = ""  # 能够核对的改动，用于分清先后与因果。
    reading_fact: str = ""  # 当轮可披露的阅读事实，不含未读原文或剧情。
    formatted: str = ""  # 只保留这一轮已经明确指定的格式结果。
    work: Link | None = None  # 当前可核验的稿次，不能按作品名跨稿继承。
    studio_proofs: tuple[str, ...] = ()  # 支持这次回答的书房步骤，撤回后不再重用。
    people: tuple[str, ...] = ()  # 只在当轮区分并列的两个当事人，不记猜测。

    @property
    def text_only(self):
        # Self-review uses already verified observations. It cannot turn a guess into a tool write.
        return bool(self.missing) or self.action in DIRECTED or self.action in (
            "open_choice", "try_choice", "release_choice", "remember_change", "practice_review")


# 半衰期按小时。这里只决定余韵的长短，不修改长期关系。
HALF_LIFE = {"遗憾": 4, "自豪": 15, "顾虑": 3, "愉悦": 5, "悲伤": 12, "担心": 7, "好奇": 16, "期待": 12, "羞涩": 2, "嫉妒": 2, "勇气": 12,
             "安心": 9, "失落": 6, "生气": 3, "满足": 7, "恐惧": 9, "怀念": 18, "愧疚": 5, "亲近": 9}
AFFECTS = {"失落": "悲伤", "心疼": "担心", "着急": "担心", "不平": "生气", "雀跃": "愉悦",
           "害羞": "羞涩", "柔软": "亲近", "安心": "安心", "盼望": "期待", "玩心": "愉悦", "好奇": "好奇"}
RELATIONS = ("熟悉", "信任", "安全感", "依恋", "默契", "尊重", "好感", "共同经历", "修复")
OBSERVATIONS = {
    "opinion": "你有过几次在分歧中照样说出自己选择的经历。可以谈这种自在，别断言从前一定不敢。",
    "open": "你曾在对方耐心听时，几次把原本犹豫的话说下去。可以说自己在这种时候更敢开口。",
    "repair": "你们有过把误会说开再继续聊的经历。可以谈自己怎样学着承认听错了。",
    "initiate": "你曾主动提出一起做点什么，对方也接过你的邀请。可以谈你怎样看待先开口这件事。",
}


def evidence(*parts):
    return tuple(dict.fromkeys(i for part in parts for i in part))


@dataclass
class Mind:
    notebook: Notebook = field(default_factory=Notebook)
    character: Character = field(default_factory=Character)
    after: SharedPast = field(default_factory=SharedPast)
    later: Later = field(default_factory=Later)
    delivered: list[Event] = field(default_factory=list)
    superseded: frozenset[int] = frozenset()
    reading_links: bool = True
    relationship_context: bool = True
    joke_boundary: tuple[int, ...] = ()
    pause_play: datetime | None = None
    story: Story = field(default_factory=Story)
    growth: Growth = field(default_factory=Growth)
    support: Support = field(default_factory=Support)
    emotions: dict[str, Trace] = field(default_factory=dict)
    wishes: dict[str, Wish] = field(default_factory=dict)
    motives: dict[str, Motive] = field(default_factory=dict)
    relations: dict[str, list[Trace]] = field(default_factory=lambda: {k: [] for k in RELATIONS})
    observations: dict[str, list[Trace]] = field(default_factory=dict)
    previous: Event | None = None
    pending_repair: Trace | None = None
    busy: bool = False
    focus: str = ""

    def feel(self, key, at, sources, cause, level=.75):
        self.emotions[key] = Trace(at, sources, cause, level)

    def feelings_at(self, now):
        values = {key: trace.strength(now, HALF_LIFE[key]) for key, trace in self.emotions.items()}
        return {key: round(value, 3) for key, value in values.items() if value >= .12}

    def advance(self, now):
        if self.pause_play and now.date() > self.pause_play.date():
            self.joke_boundary = ()
            self.pause_play = None
        for wish in self.wishes.values():
            if not wish.active:
                continue
            base = wish.due or wish.updated
            limit = timedelta(days=14 if wish.status in ("agreed", "started", "wanted") else 3)
            if wish.topic == "quiet":
                limit = timedelta(hours=2)
            if now - base > limit or (wish.status == "agreed" and wish.due and now - base > timedelta(days=3)):
                wish.status = "expired"
            elif wish.status == "agreed" and wish.due and now - wish.due >= timedelta(hours=2):
                # 只能知道约定的时刻过去了，不能据此断言谁没来。
                wish.status = "elapsed"
                if wish.own and not wish.paused:
                    when = wish.due + timedelta(hours=2)
                    self.feel("失落", when, wish.sources, wish.topic, .64)
                    if self.relationship_context and wish.confirmed and "担心" not in self.emotions:
                        self.feel("担心", when, wish.sources, wish.topic, .31)
                    self.growth.consider(wish, when)
        if self.previous and now - self.previous.at > timedelta(hours=6):
            self.busy = False
        if self.pending_repair and now - self.pending_repair.at > timedelta(days=2):
            self.pending_repair = None
        self.motives = {key: m for key, m in self.motives.items() if m.strength(now)}

    def recent(self, now):
        return self.previous if self.previous and timedelta() <= now - self.previous.at <= timedelta(hours=6) else None

    def target(self, user, now):
        if user.topic:
            return self.wishes.get(user.topic)
        active = [w for w in self.wishes.values() if w.active]
        if not active:
            return None
        if (self.focus in self.wishes and self.wishes[self.focus].active
                and (self.recent(now) or user.ask_plan or user.ask_feeling or "提及" in user.tags
                     or user.act in ("correct", "resume", "finish", "dismiss", "defer"))):
            return self.wishes[self.focus]
        if len(active) == 1 and (user.ask_plan or user.ask_feeling or user.act in ("correct", "resume", "defer")
                                 or "提及" in user.tags):
            return active[0]
        return None

    def _learn(self, event, completed):
        user, own, ids = event.user, event.own, event.sources
        prev = self.recent(event.at)
        pair = evidence(prev.sources, ids) if prev else ids

        def mark(bucket, key, why, sources=ids, value=1):
            rows = bucket.setdefault(key, [])
            # 每种观察每天最多贡献一次。反证会截断此前的概括。
            point = Trace(event.at, sources, why, value)
            if rows and rows[-1].at.date() == event.at.date():
                if value <= rows[-1].level:
                    rows[-1] = point
            else:
                rows.append(point)

        def bond(key, why, sources=ids, value=1):
            mark(self.relations, key, why, sources, value)

        def observe(key, why, sources=ids, value=1):
            mark(self.observations, key, why, sources, value)

        if user.pressure:
            bond("安全感", "要求服从", value=-1)
            bond("尊重", "拒绝不同意见", value=-1)
            observe("opinion", "被要求附和", value=-1)
            observe("open", "不愿继续倾诉", value=-1)
        if "反证" in user.tags:
            observe("opinion", "搭档纠正", value=-1)
        if "收回" in user.tags:
            observe("open", "搭档收回邀请", value=-1)
        if user.hurt or user.pressure or "理解错了" in user.tags and own.apologize:
            self.pending_repair = Trace(event.at, pair, "摩擦", 1)
        elif user.repair and (self.pending_repair or (prev and prev.own.apologize)):
            support = evidence(self.pending_repair.sources, ids) if self.pending_repair else pair
            bond("修复", "澄清后和解", support)
            observe("repair", "承认误会后和解", support)
            self.pending_repair = None
            self.emotions.pop("愧疚", None)
            self.emotions.pop("生气", None)
            self.feel("安心", event.at, support, "和解")
        if user.respectful and not user.pressure:
            bond("尊重", "接纳不同", pair)
            if prev and prev.own.opinion and "反证" not in user.tags:
                bond("安全感", "意见被听见", pair)
        if user.listening and prev and prev.own.vulnerable and not user.pressure:
            bond("信任", "愿意听犹豫的事", pair)
            bond("安全感", "袒露被接住", pair)
            self.feel("安心", event.at, pair, "被倾听")
            if own.vulnerable or own.opinion:
                observe("open", "受鼓励后继续说", pair)
        if ("分歧" in user.tags or "鼓励" in user.tags) and own.opinion and not user.pressure and "反证" not in user.tags:
            observe("opinion", "表达选择")
        if (prev and prev.own.offer and user.act == "accept" and prev.own.topic in self.wishes
                and self.wishes[prev.own.topic].status == "agreed" and ids[0] in self.wishes[prev.own.topic].sources):
            observe("initiate", "邀请被接受", pair)
            bond("熟悉", "回应邀请", pair)
        if completed:
            bond("共同经历", "共同活动有了结果", completed.sources)
            bond("熟悉", "完成共同活动", completed.sources)
        if "默契" in user.tags and prev:
            bond("默契", "确认理解", pair)
        if "依恋" in user.tags and "亲近" in own.stated:
            bond("依恋", "双向珍惜")
        if "柔软" in user.affects and ("愉悦" in own.stated or "羞涩" in own.stated or "亲近" in own.stated):
            bond("好感", "回应好感")

    def _wishes(self, event):
        user, own, at, ids = event.user, event.own, event.at, event.sources
        prev = self.recent(at)
        w = self.target(user, at)
        if (user.act in ("dismiss", "correct") or "放下" in user.tags) and w and w.active:
            w.touch(event)
            if user.corrected_day and w.confirmed and self.relationship_context:
                w.status, w.due, w.paused = "agreed", user.due, False
                w.day_only = user.corrected_day if not user.due else ""
            else:
                w.status = "tentative" if user.act == "correct" else "dismissed"
                w.due, w.paused, w.confirmed, w.day_only = None, False, False, ""
            self.focus = w.topic if w.active else ""
            for name in ("期待", "失落", "担心", "遗憾"):
                if name in self.emotions and self.emotions[name].cause == w.topic:
                    self.emotions.pop(name)
            return None
        if user.act == "defer" or (UNEASY.intersection(user.affects) and not user.resolved
                                  and user.act not in ("finish", "propose", "accept")):
            self.busy = True
            for wish in self.wishes.values():
                if wish.active and not wish.paused and (wish is w or wish.status == "wanted"):
                    wish.paused = True
                    wish.touch(event)
            return None
        if user.act == "finish" and w and w.active and (w.confirmed or w.status == "started"):
            w.status = "completed"
            w.paused = False
            w.touch(event)
            self.focus = ""
            afterglow.settle(self, w, event, completed=True)
            self.feel("满足", at, w.sources, w.topic)
            return w if w.confirmed else None
        self.busy = False
        if user.resolved or user.invited or user.listening:
            for wish in self.wishes.values():
                if wish.status == "wanted" and wish.paused:
                    wish.paused = False
                    wish.touch(event)
        if w and w.active and own.abandoned and (not own.topic or own.topic == w.topic):
            w.status = "abandoned"
            w.touch(event)
            self.focus = ""
            return None
        if (w and w.status == "wanted" and own.developed and (not own.topic or own.topic == w.topic)
                and (user.ask_feeling or user.invited or user.listening or user.act == "resume")):
            w.status = "expressed"
            w.touch(event)
            self.focus = ""
            self.feel("满足", at, w.sources, w.topic)
            return None
        if (user.act == "resume" or afterglow.arrived(self, user, at)) and w and w.active and not own.refuse:
            if w.status == "wanted" and not own.developed:
                w.paused = False
                return None
            w.confirmed = w.confirmed or w.status == "offered"
            w.status, w.paused = "started", False
            w.touch(event)
            afterglow.settle(self, w, event)
            self.focus = w.topic
            return None
        if (user.act == "accept" and prev and prev.own.offer and w and w.status == "offered"
                and prev.own.topic == w.topic and not own.refuse):
            w.status, w.paused, w.confirmed = "agreed", False, True
            w.touch(event)
            self.feel("期待", at, w.sources, w.topic)
            return None
        topic = user.topic or own.topic
        status = ""
        if user.act == "propose" and topic and not own.refuse and (not own.topic or own.topic == topic):
            if user.tentative:
                status = "tentative"
            elif own.accept:
                status = "agreed"
            elif own.offer:
                status = "offered"
            else:
                status = "proposed"
        elif own.topic and (own.offer or own.want) and not own.refuse and not own.developed:
            topic = own.topic
            if not w or w.topic != topic:
                w = self.wishes.get(topic)
            if w and w.status in ("dismissed", "completed", "agreed", "started", "elapsed", "abandoned"):
                return None
            status = "offered" if own.offer else "wanted"
        if status:
            w = Wish(topic, status, at, ids, due=user.due if status == "agreed" else None,
                     ending=own.ending, own=own.want or own.offer, confirmed=status == "agreed")
            self.wishes[topic] = w
            self.focus = topic
            if w.own and status not in ("tentative", "proposed"):
                self.feel("期待", at, ids, topic)
        elif user.topic or own.topic:
            self.focus = topic
        elif not (user.ask_plan or user.ask_feeling or user.act == "recall" or "提及" in user.tags):
            self.focus = ""
        return None

    def apply(self, event):
        self.advance(event.at)
        self.support.learn(self.previous, event)
        prior = self.emotions.get("失落")
        self.growth.learn(self, event)
        afterglow.resolve(self, event, prior)
        u = event.user
        if u.blocked:
            self.previous = None
            self.focus = ""
            return
        if self.relationship_context:
            if "玩笑边界" in u.tags:
                self.joke_boundary = event.sources
                self.pause_play = None
            elif "这次收住" in u.tags and (not self.joke_boundary or self.pause_play):
                self.joke_boundary = event.sources
                self.pause_play = event.at
            elif "允许玩笑" in u.tags:
                self.joke_boundary = ()
                self.pause_play = None
            if "放下" in u.tags:
                self.pending_repair = None
                self.emotions.pop("愧疚", None)
            if "害羞" in u.affects or "夸作品" in u.tags:
                self.feel("愉悦", event.at, event.sources, "被认可", .58)
                self.feel("羞涩", event.at, event.sources, "被认可", .52)
        if u.resolved:
            for key in ("担心", "悲伤", "恐惧"):
                self.emotions.pop(key, None)
            self.feel("安心", event.at, event.sources, "缓解")
        for key in u.affects:
            if key in AFFECTS:
                self.feel(AFFECTS[key], event.at, event.sources, "回应")
        for key in ("怀念", "满足", "恐惧"):
            if key in u.tags:
                self.feel(key, event.at, event.sources, "相处")
        if u.pressure:
            self.feel("生气", event.at, event.sources, "边界")
        if (u.hurt or "理解错了" in u.tags) and event.own.apologize:
            self.feel("愧疚", event.at, event.sources, "误解")
        for key in event.own.stated:
            self.feel(key, event.at, event.sources, "自述")
        completed = self._wishes(event)
        self._learn(event, completed)
        afterglow.response(self, event)
        self._motives(event)
        self.previous = event

    def _motives(self, event):
        u, own = event.user, event.own
        if u.act == "dismiss" or "放下" in u.tags or "收回" in u.tags:
            self.motives = {k: m for k, m in self.motives.items() if u.topic and m.topic != u.topic}
            return
        if u.repair and not self.pending_repair:
            self.motives.pop("repair", None)
        if u.listening and (own.vulnerable or own.opinion):
            self.motives.pop("confide", None)
            if self.previous and self.previous.own.vulnerable:
                self.feel("勇气", event.at, evidence(self.previous.sources, event.sources), "继续倾诉")
        for key, motive in list(self.motives.items()):
            if motive.topic in self.wishes and not self.wishes[motive.topic].active:
                self.motives.pop(key)
            elif (own.developed or own.abandoned) and (not own.topic or motive.topic == own.topic):
                self.motives.pop(key)
        if not own.developed and not own.abandoned and u.act != "correct":
            for key in own.needs:
                self.motives[key] = Motive(key, event.at, event.sources, own.topic)

    def learned(self, key):
        rows = []
        for row in reversed(self.observations.get(key, [])):
            if row.level < 0:
                break
            rows.append(row)
        return rows if len(rows) >= 2 else []

    def confidence(self, key):
        """未知与明确反证分开，不从旧亲密度推算新维度。"""
        rows = self.relations[key]
        return sum(r.level for r in rows) if rows else None

    def relationship(self) -> Decision:
        # 只回答有证据的方面。发生分歧不取消以前一起完成的事。
        if self.pending_repair:
            return Decision("mend", "你们还有一次摩擦没说开。先承认这一点，别替他宣布已经和好。",
                            self.pending_repair.sources)
        for key, cue, threshold in (
            ("信任", "你犹豫着说心事时，他愿意听下去。可以说这件事让你更放心了一点。", 1),
            ("修复", "你们有过把误会说开的经历。可以谈那一次重新理解对方的感受。", 1),
            ("共同经历", "你们一起把一件事做到了收尾。可以说说你对一起完成小事的感受。", 1),
            ("依恋", "你们都表达过对彼此的珍惜。说清你自己愿意靠近的部分，不要求排他。", 2),
            ("默契", "有过几次他明确说你听懂了他。可以谈这种合拍，不说你总能猜中。", 2),
            ("尊重", "你们可以把不同想法摆出来。可以谈保留差异时的自在。", 2),
        ):
            if (self.confidence(key) or 0) >= threshold:
                rows = self.relations[key][-threshold:]
                return Decision("relate", cue + "别编具体情节，也不替他定义关系。", evidence(*(r.sources for r in rows)))
        return Decision("uncertain", "只说眼前相处给你的感受。不替他定义关系，没把握的地方可以承认。")

    def decide(self, user: Signals, now: datetime) -> Decision:
        """只读候选。当前用户消息还未被提交，不把想说的话当成说过的话。"""
        if user.blocked:
            return Decision()
        w = self.target(user, now)
        recent = self.recent(now)
        active = w is not None and w.active
        if user.pressure:
            return Decision("boundary", "保留不同意的权利。可以直说被要求服从时的不舒服，平静地说自己的想法，不回击。")
        if user.hurt and user.act != "correct":
            return Decision()
        if w and w.status == "completed" and user.ask_plan:
            return Decision("settled", "这件事后来已经有了收尾。按他确认的结果回答，不再当成待办。", w.sources)
        if active:
            topic = TOPICS[w.topic]
            reason = "你提过的那个有争议的结局" if w.ending else topic.reason
            if user.act == "correct":
                if user.corrected_day and w.confirmed and self.relationship_context:
                    when = user.due.strftime("%m月%d日 %H:%M") if user.due else user.corrected_day + "，具体时刻未定"
                    return Decision("correct", f"他更正了{topic.activity}的时间为{when}。撤回之前的落空判断。"
                                    "如果你把时间说错了，就为此简短道歉。以更正为准，不擅自沿用原时刻。", w.sources)
                return Decision("correct", "接受他对约定的更正。原来的时间作废，有空再说，别再当成失约。", w.sources)
            if user.act == "dismiss" or "放下" in user.tags:
                return Decision("dismiss", "收住刚才的提议，自然放下。不要重述内容，以后由他决定是否重开。", w.sources)
            if user.act == "defer" or user.quiet:
                return Decision("rest", "暂缓自己的打算，不提未完的安排。顺着他此刻的精力，安静陪一会儿，不留作业。", w.sources)
            if UNEASY.intersection(user.affects) and not user.resolved:
                return Decision()
            if user.act == "finish" and w.status in ("agreed", "elapsed", "started"):
                return Decision("complete", "他给出了收尾。跟着他确认的结果说，不再催进度，也不替他补经历。", w.sources)
            if user.ask_plan or user.act == "recall":
                if not w.confirmed:
                    return Decision("clarify", f"关于{topic.activity}，目前只有想法，双方尚未确定。不把它说成约定。", w.sources)
                when = w.due.strftime("%m月%d日 %H:%M") if w.due else (w.day_only + "，具体时刻未定" if w.day_only else "没有确定时间")
                return Decision("recall", f"当时双方说好的是{topic.activity}（{when}）。只知道有过约定，完成情况按原话确认。", w.sources)
            if (afterglow.arrived(self, user, now) or (user.act == "resume" and w.status != "wanted") or
                    (user.act == "accept" and w.status == "offered" and recent and recent.own.offer
                     and recent.own.topic == w.topic)):
                if w.status == "offered" and user.act == "accept":
                    return Decision("resume", "他接住了你刚才的提议，接着做第一步，不再征求一次同意。", w.sources)
                return Decision("resume", f"继续{topic.activity}，先给你的选择和理由。可以从{reason}说起。"
                                "只用已知选项，缺少作品资料就只谈偏好，不虚构看过或做完。", w.sources)
        if user.repair or user.act in ("correct", "dismiss", "defer") or "放下" in user.tags:
            return Decision()
        if user.ask_relation:
            return self.relationship()
        if "吃醋" in user.tags or "告别" in user.tags:
            return Decision()  # 沿用尊重彼此独立性的专门回应
        if user.ask_self:
            if "反证" in user.tags:
                return Decision("reconsider", "听清他指出的反例，别急着给自己的变化下结论。")
            for key in ("opinion", "open", "repair", "initiate"):
                support = self.learned(key)
                if support:
                    return Decision("reflect", OBSERVATIONS[key] + "只谈观察到的变化，别编日期、台词或承诺。",
                                    evidence(*(r.sources for r in support[:3])))
            return Decision("uncertain", "还没有足够多的经历证明稳定变化。说眼下能确定的感受，别编共同历史。")
        if UNEASY.intersection(user.affects) and not user.resolved:
            return Decision()
        if user.ask_motive:
            selected = choose(self.motives.values(), now, busy=self.busy and not user.resolved,
                              repair=self.pending_repair, topic=user.topic)
            if selected:
                return Decision("motive", NEEDS[selected.key].cue + "只说愿望，不暗示已经完成。", selected.sources)
        if user.ask_feeling and active and w.own and w.status not in ("tentative", "proposed", "wanted"):
            openness = (self.confidence("安全感") or 0) >= 2 and (self.confidence("信任") or 0) >= 1
            lead = "可以坦白期待背后的私人理由。" if openness else "先说出自己期待的一点，留出余地。"
            support = w.sources
            if openness:
                support = evidence(support, *(r.sources for key in ("信任", "安全感") for r in self.relations[key]))
            if (w.status == "elapsed" and "失落" in self.feelings_at(now)
                    and self.emotions["失落"].cause == w.topic):
                lead += "可以承认一点落空，不指责、不推断他为什么离开。"
            return Decision("disclose", lead + f"之前在意的是{topic.activity}，可以从{reason}说起。"
                            "不要编造等待、错过或看过的经历。", support)
        if user.ask_opinion and not user.invited:
            secure = self.confidence("安全感") or 0
            respect = self.confidence("尊重") or 0
            if secure >= 2 or respect >= 2:
                history = self.relations["安全感"] if secure >= 2 else self.relations["尊重"]
                return Decision("frank", "之前有被认真听完的经验。可以开门见山说自己的选择，再解释最在意的理由。"
                                "即使和他不同也不用改口。", evidence(*(r.sources for r in history[-2:])))
            if secure < 0:
                return Decision("boundary", "保留你的选择，先说一个能确定的理由。不同意见也可以温和坚定，不用讨好。",
                                self.relations["安全感"][-1].sources)
        if (user.invited or user.ask_feeling or user.listening or user.act == "resume") and not user.quiet:
            candidates = [wish for wish in self.wishes.values()
                          if wish.status == "wanted" and wish.own and (not user.topic or user.topic == wish.topic)
                          and (not wish.paused or user.resolved or user.listening or user.act == "resume")
                          and (user.act != "resume" or wish is w)]
            if candidates:
                wish = max(candidates, key=lambda item: item.updated)
                activity = TOPICS[wish.topic]
                if wish.topic == "quiet":
                    return Decision("quiet", "你刚才想安静待一会儿。可以说明你现在想要的节奏，温和而简短，别要求他来哄。", wish.sources)
                return Decision("share", f"你之前有个还没展开的想法，关于{activity.activity}。"
                                f"他现在愿意听，可以从{activity.reason}开头，带来一个新的猜想。只说自己的想法，不说他答应过。",
                                wish.sources)
        if user.invited and (self.busy or any(w.paused and w.active for w in self.wishes.values())):
            return Decision("light", "选件现在就能说完的小事，先放下被搁置的提议，不催他继续。")
        if user.ask_feeling and not user.resolved:
            mood = self.feelings_at(now)
            if mood:
                keys = sorted(mood, key=mood.get, reverse=True)[:2]
                return Decision("mood", "你眼下还留着一点" + "和".join(keys) +
                                "。选最贴合这句话的感受，用自己的口吻说，不列标签，不猜发生过什么。",
                                evidence(*(self.emotions[k].sources for k in keys)))
        if user.invited and any(x.status == "dismissed" for x in self.wishes.values()):
            return Decision("new_topic", "由你先开头，换一个全新的、轻松的话题，避开已经被拒绝或取消的提议。")
        return Decision()
