"""陪伴方式从已送达的话和下一轮明确反馈中重建。没有单独保存用户画像。"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
import re

from .conversation import asks_question
from .identity import without_address
from .mood import personal_text


# 两个人认可过的具体做法。沉默、继续聊天、单独一个笑脸都不能作肯定。
@dataclass(frozen=True)
class Approach:
    name: str
    situations: tuple[str, ...]
    said: str
    mentioned: str
    cue: str


WAYS = {
    "space": Approach("安静听他说完", ("着急", "心疼", "失落", "不平"),
                      r"我.{0,4}(?:听着|在听|等你说|陪着你)|你慢慢(?:说|讲)|不着急说|不用急着说|说到哪.{0,2}算哪|先陪你",
                      r"听我|听着|陪我待|安静|不追问|不催我|没催我",
                      "留点空白给他。顺着他刚刚说的细节短短接一句，不追问、不讲道理，也不需要重复说你在。"),
    "step": Approach("一起把眼前的事拆小", ("着急",),
                     r"(?:先|只|就).{0,4}(?:试|练|做|写|想|看|说|读|挑|选|理|弄|走).{0,4}(?:一句|一个|一件|一点|一小|开头|第一)|"
                     r"拆成.{0,3}小步|先.{0,6}第一步",
                     r"拆小|小步|第一步|一步步|拆成|从开头|分成|先做一",
                     "可以和他把眼前这件事缩成一个很小、容易开始的尝试。只给一个选择，不列清单，不替他决定。"),
    "stand": Approach("把不公平之处说清", ("不平",),
                      r"不公平|不该.{0,6}怪你|不该.{0,7}你来|换成我也|我也.{0,4}(?:生气|不服|来气)|你有理由",
                      r"站在我|替我生气|替我说|懂我气|不公平|理解我为",
                      "说清你自己觉得哪一点让人不平。别代他骂人、替旁人编动机或催他马上和解。"),
    "effort": Approach("替他高兴时也看到花过的心思", ("雀跃",),
                       r"你.{0,8}(?:一次次|一遍遍|坚持|没放弃|没有放弃|一直在|练了|熬了|终于敢|下了功夫)|"
                       r"最.{0,3}(?:高兴|喜欢|开心)的.{0,10}你",
                       r"努力|那点心思|过程|付出|用心|一路|看见我|坚持|下的功夫",
                       "把高兴落在他亲自做成的那一点上。不凭空补一段努力史，也不用给下一次定目标。"),
}
_CONTEXTS = {"心疼": "有点撑不住", "失落": "有些失望", "不平": "觉得不公平", "着急": "有些紧张", "雀跃": "很高兴"}
_ADDRESS = re.compile(r"(?:你|刚才|刚刚|方才|刚那|刚这).{0,16}(?:这样|这么|那样|那句|这句|那段|这段|你说|你讲|"
                      r"陪我|听我|你安慰|你帮)|听你(?:这么|这样|刚才|说完)|你刚才|你刚刚")
_YES = re.compile(r"好受(?:了|多|一些|一点)|舒服多了|轻松(?:多了|了|一点)|踏实(?:多了|了|一点)|"
                  r"没那么(?:怕|慌|紧张|难受|委屈|生气)|安心多了|心里.{0,4}松了|松了口气|很受用|"
                  r"真(?:的)?(?:有用|管用|帮到我)|正是我(?:想|需要)|就是我(?:想|需要)|更开心了|觉得被(?:听见|理解|看见)|"
                  r"我(?:很|真的|特别|挺|就)?喜欢你(?:刚才|这样|这么|那样)|很有帮助")
_NO = re.compile(r"更(?:有压力|紧张|慌|委屈|累|烦|难受|难过|不安)|压力更大|没(?:有)?(?:什么)?(?:用|好受|帮助|帮到我)|"
                 r"不(?:太|怎么)?(?:舒服|喜欢|管用|合适|需要|受用)|别再这样|不要再这样|让我有压力|越听越|不想你这样")
_CLEAR = re.compile(r"(?:以后|今后|下次|请|先)?(?:别|不要|不用|停止).{0,8}(?:照|按|沿用|再用|再拿).{0,12}"
                    r"(?:安慰|陪我|哄我|回应我|开导)|忘掉.{0,10}(?:安慰|陪我|哄我).{0,6}(?:方式|办法|习惯)")
_QUOTE = re.compile(r"举例|假如|如果|例如|转述|台词|小说里|朋友说|他说|她说|[“”「」『』\x22\x60]")
_HANDS_OFF = re.compile(r"不需要|不想|不要|别|不用|请你|先听|听我|只想|只是想|我想要|能不能|怎么|建议|教我|帮我|"
                        r"你猜|开玩笑|先让我|去世|离世|告别|丧|分手|受伤|住院|生病|[?？]|吗[呀。！! ]*$")
_EXPLAIN = re.compile(r"你(?:是)?(?:为什么|怎么知道|怎么会|凭什么|凭哪|从哪).{0,26}"
                      r"(?:这样|这么|那样|安慰|陪我|有用|管用|好受|喜欢)|为什么.{0,12}你.{0,8}(?:这样|这么|那样)(?:陪|说|安慰)")


@dataclass(frozen=True)
class Exchange:
    situation: str = ""
    way: str = ""
    feedback: int = 0
    named: tuple[str, ...] = ()
    clear: bool = False


def situation(signals):
    keys = [k for k in signals.affects if k in _CONTEXTS]
    return keys[0] if len(keys) == 1 else ""


def clears(text):
    return bool(_CLEAR.search(text) and not _QUOTE.search(text))


def observe(text, reply, signals):
    if signals.blocked or _QUOTE.search(text) or len(text) > 180:
        return Exchange()
    raw = without_address(text)
    line = personal_text(raw, keep_negation=True)
    if not line or re.match(r"^(?:他|她|你们|我(?:朋友|同事|同学)|假设)", line):
        return Exchange()
    if clears(line):
        return Exchange(clear=True)
    if _ADDRESS.search(line) and not re.search(r"[?？]|吗[。！! ]*$|也许|并不是|不是说|未必|不一定|要是", raw):
        feedback = -1 if _NO.search(line) else 1 if _YES.search(line) else 0
        if feedback:
            named = tuple(key for key, way in WAYS.items() if re.search(way.mentioned, line))
            from .afterwards import feedback as specific
            if (specific(line) and not named):
                return Exchange()
            return Exchange(feedback=feedback, named=named)
    context = situation(signals)
    if (not context or not reply or len(reply) > 180 or _QUOTE.search(reply) or asks_question(reply)
            or signals.resolved or signals.act or signals.pressure or signals.hurt or signals.repair
            or re.search(r"去世|分手|我不想听|怎么办|给我建议|帮我|你说我该|[?？]", raw)):
        return Exchange()
    actual = [k for k, way in WAYS.items() if context in way.situations and re.search(way.said, reply)]
    if len(actual) != 1 or re.search(r"你必须|我没在听|我没听|我不想听|我不会听|不想陪|不能陪|不陪你|这有什么", reply):
        return Exchange(context)
    if actual[0] == "space" and (len(reply) > 60 or re.search(r"建议|你应该|可以先|第一步", reply)):
        return Exchange()
    return Exchange(context, actual[0])


@dataclass(frozen=True)
class Lesson:
    at: datetime
    way: str
    sources: tuple[int, ...]


def connects(previous, now, response):
    if not previous or not previous.exchange.situation or not response.feedback:
        return False
    if not timedelta() <= now - previous.at <= timedelta(minutes=20):
        return False
    if response.feedback < 0 and not previous.exchange.way:
        return True
    return bool(previous.exchange.way and (not response.named or previous.exchange.way in response.named))


@dataclass
class Support:
    # 每种情境最多保留两天的肯定。换做法、反例、重置都让原推断失效。
    lessons: dict[str, list[Lesson]] = field(default_factory=dict)
    recent: dict[str, tuple[datetime, str]] = field(default_factory=dict)

    def learn(self, previous, event):
        response = event.exchange
        if response.clear:
            self.lessons.clear()
            self.recent.clear()
            return
        if response.way:
            self.recent[response.situation] = (event.at, response.way)
        if not connects(previous, event.at, response):
            return
        key, way = previous.exchange.situation, previous.exchange.way
        if response.feedback < 0:
            self.lessons.pop(key, None)
            return
        records = self.lessons.get(key, [])
        past = [r for r in records if r.way == way and r.at.date() < event.at.date()]
        proof = Lesson(event.at, way, previous.sources + event.sources[:1])
        self.lessons[key] = past[-1:] + [proof]

    def answer(self, text, signals, now, previous, decision, *, avoid_advice=False):
        from .psyche import Decision, evidence
        if (signals.blocked or signals.pressure or signals.hurt or signals.repair or signals.ask_plan
                or decision.action not in ("", "uncertain") or _QUOTE.search(text)):
            return decision
        current = observe(text, "", signals)
        if current.clear and not signals.act:
            return Decision("adjust", "他希望换一种相处方式。直接尊重这个变化，不搬出以前的反馈，不要求他解释。")
        if connects(previous, now, current):
            if current.feedback < 0:
                return Decision("adjust", "刚才那种回应让他不舒服，先停下来，承认没接好。不辩解、不追问，也别马上换一套建议。")
            return Decision("received", "他明确说刚才的陪伴帮到了他。可以让他知道你也松了口气，不总结经验或照搬刚才的话。"
                            if previous.exchange.situation != "雀跃" else
                            "他喜欢你刚才那样和他高兴。收下这句话，别重新表扬一遍。")
        key = situation(signals)
        records = [r for r in self.lessons.get(key, []) if timedelta() <= now - r.at <= timedelta(days=90)]
        if not key or signals.resolved:
            return decision
        explain = _EXPLAIN.search(text)
        if len(records) < 2:
            if explain:
                return Decision("uncertain", "别说自己已经摸清他的习惯。可以说说刚刚为什么这样回应，承认自己也可能会猜错。")
            return decision
        way = WAYS[records[-1].way]
        proof = evidence(*(r.sources for r in records))
        if explain:
            return Decision("reflect", "可以解释，你试过" + way.name + "。在他" + _CONTEXTS[key] +
                            "时，曾在不同日子收到过明确肯定。说成自己的体会，别编台词，今天仍听他的。", proof)
        if key in self.recent:
            at, used = self.recent[key]
            if used == records[-1].way and timedelta() <= now - at <= timedelta(hours=2):
                return decision
        if (decision.cue or signals.act or signals.joint or signals.quiet or signals.invited
                or signals.ask_opinion or signals.ask_self or signals.ask_past or signals.ask_feeling
                or _HANDS_OFF.search(text) or (avoid_advice and records[-1].way == "step")
                or re.match(r"^(?:你|他|她|我(?:朋友|同事|同学))", without_address(text))):
            return decision
        return Decision("familiar", way.cue + "自然接这一次，不必提起以前，也别断言他总喜欢这样。", proof)
