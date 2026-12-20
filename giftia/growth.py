"""汐音怎样改变主意。每次从已核实的对话重建，不存聊天副本，也不从沉默推断态度。"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
import re

from .appraisal import TOPICS
from .inner_life import UNEASY
from .mood import personal_text


@dataclass(frozen=True)
class Encounter:
    welcomed: tuple[str, ...] = ()
    tried: tuple[str, ...] = ()
    limit: tuple[str, ...] = ()
    explanation: str = ""
    question: str = ""


@dataclass(frozen=True)
class Learning:
    at: datetime
    sources: tuple[int, ...]
    reason: str
    support: bool


@dataclass(frozen=True)
class Inclination:
    key: str
    evidence: tuple[Learning, ...]
    weight: float

    @property
    def sources(self):
        return tuple(dict.fromkeys(i for item in self.evidence for i in item.sources))


@dataclass
class Realization:
    topic: str
    at: datetime
    sources: tuple[int, ...]
    reason: str
    resolved: str = ""
    settled: datetime | None = None


DRAFT = r"草稿|初稿|半成品|没写完|还没写好|写到一半|未完成|没改好|没写好"
DISCOVER = r"没试过|第一次试|不熟悉|新题材|新东西|新爱好|新方向|换个方向|换个题材|没读过|没看过|陌生的|新的东西"
QUOTE = re.compile(r"[「」『』“”\"<>]|(?:他|她|别人|朋友|同学|书里|故事里|假如|假设|想象).{0,4}(?:说|觉得|写|希望)|(?:扮演|台词|假装|如果|举例说)")
QUESTIONS = {
    "draft": r"拿出|半成品|草稿|初稿|愿意给我看|没写完",
    "voice": r"直说|直白|坚持|反对|不同意|不同看法|不同意见|异议|分歧",
    "explore": r"探索|新东西|新题材|新方向|尝试|陌生|好奇",
    "promise": r"约定|失落|落空|失约|没赶上|没能来|错过|期待",
}
EXPERIENCE = {
    "draft": ("你给他看过还没完成的东西，他表示愿意看", "他希望以后等到更完整再看", "更愿意拿出还没修好的部分"),
    "voice": ("你表达了选择，他愿意听不同的看法", "那次关于不同意见的理解需要收回", "更敢在意见不同时保留自己的选择"),
    "explore": ("你提出尝试不熟悉的东西，他也有兴趣", "他希望先回到熟悉的东西", "更愿意给陌生的题材一点时间"),
}


def notice(text, reply, user, own):
    if user.blocked or len(text) > 600 or QUOTE.search(text):
        return Encounter()
    line = personal_text(text, keep_negation=True)
    if not line:
        return Encounter()
    label = next((name for name, test in QUESTIONS.items() if re.search(test, line)), "")
    if not (user.ask_self or user.ask_proof or re.search(r"为什么|怎么(?:会|想|发现|看|更|慢慢|开始)|后来呢|为啥|改主意|怎么变|后来.{0,4}改变", line)):
        label = ""
    if user.ask_proof and not label:
        label = "follow"
    good, tried, limits = [], [], []
    if re.search(r"(?:不想|别|不用|不要|不愿意|不喜欢).{0,8}(?:" + DRAFT + r")|(?:写完|改好|定稿|完稿)(?:了|以后|之后)?再(?:给我)?看", line):
        limits.append("draft")
    if re.search(r"不想再?试|别再?尝试|还是.{0,6}熟悉的|先别.{0,5}(?:新题材|探索)|不喜欢.{0,5}(?:新东西|新方向)", line):
        limits.append("explore")
    if user.pressure or "反证" in user.tags or re.search(r"别再反驳|不想听.{0,6}不同意见|不同意见.{0,5}别说", line):
        limits.append("voice")
    if "收回" in user.tags or re.search(r"别据此判断|别拿那次做例子|那次不算|我收回.*(?:鼓励|说法)", line):
        limits.extend(EXPERIENCE)
    resolved = ""
    if (re.search(r"我(?:昨天|那天|昨晚|刚才|之前|当时|上次|那晚)?.{0,3}(?:在加班|加班了|临时有事|有事没|没赶上|没能来|有急事|忙忘了|耽搁了|来晚了|睡着了|忘了时间|迟到了)", line)
            or re.match(r"^(?:昨晚|刚才|当时|临时|突然|那天|之前|今天){0,2}(?:加班了|有急事|有事没赶上|忙忘了|没能来)[，,。 !！]*(?:刚|才|现在|$)", line)):
        if not re.search(r"没(?:有)?加班|并不|并非|不是|不是我|是不是|[?？]", text):
            resolved = "他后来提到自己当时有事或没赶上"
    if (user.pressure or user.hurt or user.act in ("correct", "dismiss", "defer") or user.quiet
            or user.ask_self or user.ask_proof or UNEASY.intersection(user.affects)):
        return Encounter(limit=tuple(dict.fromkeys(limits)), explanation=resolved, question=label)
    # 正反馈只与同轮或紧邻、实际说过的内容相配。提问、否定和引用不表示认可。
    if not (re.search(r"并不|不愿|不想|不尊重|不希望|没说|没想|不喜欢|未必|从没|不是|不可以|不要给|不能|不打算|[?？]|吗$", line)
            or re.search(r"[?？]", text)):
        if re.search(DRAFT, line) and re.search(r"也想看|想看看|想看|愿意看|喜欢看|很喜欢|肯给我看|也可以给我看|给我看看|放心给我看|就很好|也很好|欢迎|喜欢这", line):
            good.append("draft")
        if (user.respectful and re.search(r"不同|意见|选择|坚持|看法|反对|直说|主意", line)
                or re.search(r"喜欢你.{0,6}(?:直说|敢说|坚持)|很高兴你.{0,5}(?:反驳|直说|坚持)|谢谢你.{0,6}(?:直说|反驳|不同意见)|有分歧也没关系", line)):
            good.append("voice")
        if re.search(DISCOVER, line) and re.search(r"一起|喜欢|想试|支持|想看|好呀|愿意|感兴趣|试试看|去试试|可以试", line):
            good.append("explore")
    answer = personal_text(reply, keep_negation=True)
    if answer and len(answer) <= 800 and not re.search(r"不(?:打算|愿意|想|给|会|能|敢)|下次再|先不|还没给|并没有|如果你|假如|假装", answer):
        if re.search(DRAFT, answer) and re.search(r"给你看|读给你|念给你|我写的|这(?:是|一段|几行)|我先发|开头是|我写了|我写到", answer):
            tried.append("draft")
        if own and own.opinion:
            tried.append("voice")
        if re.search(DISCOVER, answer) and re.search(r"我.{0,6}(?:想|试|选|读|挑|打算|决定|愿意|好奇)|要不要.{0,8}试", answer):
            tried.append("explore")
    return Encounter(tuple(k for k in good if k not in limits), tuple(tried),
                     tuple(dict.fromkeys(limits)), resolved, label)


def quiet_context(u):
    return (u.blocked or u.hurt or u.pressure or u.quiet or u.repair or u.ask_plan
            or u.act in ("dismiss", "correct", "defer", "finish") or "放下" in u.tags
            or bool(UNEASY.intersection(u.affects) and not u.resolved))


@dataclass
class Growth:
    samples: dict[str, list[Learning]] = field(default_factory=dict)
    reflections: dict[str, Realization] = field(default_factory=dict)
    follow: tuple[str, datetime] | None = None

    def consider(self, wish, at):
        """时钟只推进有双方依据的预期，不把没有消息当成谁的过错。"""
        if not (wish.own and wish.confirmed and not wish.paused):
            return
        topic = TOPICS[wish.topic]
        reason = "对那个结局的不同理解" if wish.ending else topic.reason
        self.reflections[wish.topic] = Realization(wish.topic, at, wish.sources, reason)

    def learn(self, mind, event):
        at, u, marks = event.at, event.user, event.encounter
        prev, target = mind.recent(at), mind.target(u, at)
        if u.blocked:
            self.follow = None
            return
        if u.act in ("correct", "dismiss") or "放下" in u.tags or (u.act == "propose" and u.topic):
            if u.topic or target:
                self.reflections.pop(u.topic or target.topic, None)
            elif len(self.reflections) == 1:
                self.reflections.clear()
        if marks.explanation:
            candidates = [r for r in self.reflections.values() if not r.resolved
                          and timedelta() <= at - r.at <= timedelta(days=3)
                          and (not u.topic or u.topic == r.topic)]
            if len(candidates) == 1:
                item = candidates[0]
                wish = mind.wishes.get(item.topic)
                if wish and wish.status == "elapsed":
                    item.resolved, item.settled = marks.explanation, at
                    item.sources += event.sources
                    for key in ("失落", "期待", "担心"):
                        if key in mind.emotions and mind.emotions[key].cause == item.topic:
                            mind.emotions.pop(key)
                    mind.feel("安心", at, item.sources, item.topic, .56)
                    # 保留约定的历史，既不改写成赴约，也不再按未处理的失落催问。
                    wish.paused = True
                    wish.touch(event)
        if marks.question != "follow" or not prev:
            self.follow = (marks.question, at) if marks.question and marks.question != "follow" else None
        for key, (yes, no, _) in EXPERIENCE.items():
            if key in marks.limit:
                sample = Learning(at, event.sources, no, False)
            elif key in marks.welcomed and (key in marks.tried or (prev and key in prev.encounter.tried)):
                prior = prev.sources if key not in marks.tried else ()
                detail = (prev.own.point if prior else event.own.point) if key == "voice" else ""
                sample = Learning(at, prior + event.sources, yes + ("，" + detail if detail else ""), True)
            else:
                continue
            rows = self.samples.setdefault(key, [])
            if rows and rows[-1].at.date() == at.date():
                if not sample.support:
                    rows[-1] = sample
            else:
                rows.append(sample)

    def leaning(self, key, now):
        rows = self.samples.get(key, ())
        evidence = []
        for row in reversed(rows):
            if row.at > now:
                continue
            if not row.support or now - row.at > timedelta(days=150):
                break
            evidence.append(row)
            if len(evidence) >= 6 and (evidence[0].at - row.at).days >= 6:
                break
        # 跨周、跨日且仍有近期支撑，才改变实际的行动顺序。
        weight = sum(2 ** (-(now - item.at).days / 55) for item in evidence)
        if len(evidence) >= 3 and (evidence[0].at - evidence[-1].at).days >= 6 and weight >= 2:
            return Inclination(key, tuple(evidence), weight)
        return None

    def inclination(self, now):
        options = (self.leaning(k, now) for k in EXPERIENCE)
        return max((x for x in options if x), key=lambda x: (x.weight, x.evidence[0].at), default=None)

    def unresolved(self, now):
        return max((item for item in self.reflections.values()
                    if not item.resolved and timedelta() <= now - item.at < timedelta(hours=18)),
                   key=lambda item: item.at, default=None)

    def answer(self, text, u, now, decision):
        from .psyche import Decision
        if quiet_context(u) or decision.action in ("boundary", "resume", "recall", "clarify", "reconsider"):
            return decision
        current = notice(text, "", u, None)
        if current.limit or current.explanation:
            return decision
        key = current.question
        if key == "follow":
            key = self.follow[0] if self.follow and now - self.follow[1] <= timedelta(hours=6) else ""
        if key == "promise" or (u.ask_feeling and u.topic in self.reflections):
            items = [r for r in self.reflections.values() if (not u.topic or r.topic == u.topic)
                     and now - r.at <= timedelta(days=60)]
            if len(items) == 1:
                r = items[0]
                cue = (f"在{TOPICS[r.topic].activity}的约定时间过去后，才意识到自己很期待，尤其在意{r.reason}。"
                       "只说自己的感受，别说等了多久、谁没来或需要补偿。")
                if r.resolved:
                    cue += r.resolved + "，你已经释然。不猜具体原因，不暗示需要道歉。"
                elif now - r.at > timedelta(hours=18):
                    cue += "这是回想，情绪已经淡了，不重提邀约。"
                else:
                    cue += "有一点落空，原因仍不确定。"
                return Decision("realize", cue, r.sources)
        if key in EXPERIENCE:
            learned = self.leaning(key, now)
            if learned:
                a, b = learned.evidence[-1], learned.evidence[0]
                cue = (f"你注意到自己{EXPERIENCE[key][2]}。可以举两次已核对的例子。"
                       f"{a.at:%m月%d日}，{a.reason}。{b.at:%m月%d日}，{b.reason}。"
                       "这是目前的理解，别编原话或说对方一直如此。")
                return Decision("growth", cue, learned.sources)
            rows = self.samples.get(key, ())
            if rows and not rows[-1].support:
                return Decision("reconsider", rows[-1].reason + "。不再沿用之前的概括，只说此刻的打算。", rows[-1].sources)
            if rows:
                return Decision("impression", rows[-1].reason + "。只谈一次印象，尚不足以说自己已经改变。", rows[-1].sources)
            return Decision("uncertain", "这件事没有足够的相处依据。别把他提问里的假设当成自己的过去。")
        return decision
