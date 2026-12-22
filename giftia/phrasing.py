"""听到改口时先核对谁说了什么。排序只在安全的候选中选择，不给模型添加事实或操作权限。"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

RETRACT = re.compile(
    r"(?:我|那句|前面|上句|刚才|刚刚|其实|是|在|只|只是|不过|跟你|说|说了|嘴上|有点|光|就|还|讲|嗯|哈|啊|哎|算了|欸|诶|，|,|…| )*"
    r"(?:开(?:个|个小)?玩笑|说笑|逗你(?:玩)?|嘴硬|闹着玩|说着玩|说反话|气话|瞎说|随口一说|装的|骗你的|说反了|说错了|认真的|其实|说真的|说实话)"
    r"(?:的|啦|罢了|了|嘛|呢|呢嘛|呀|啊|而已|哦|哈|嘿|，|,|。|！|!|…| )*"
)
# 主体和程度是槽位，末尾必须是完整谓语。语气、反转与否定分别处理。
WANT = (
    r"想(?:上场|上台|再去|出去|回去|过去|留下来|留下|报名|再来一次|参加|再试一次|试试|再试|继续|见面|见他|见她|"
    r"看看|看|听|学|唱|演|留|去|来|回家|回|要|说|走|养|试)|舍得|舍不得|在意|期待|难受|委屈|失望|遗憾|"
    r"想念|喜欢|难过|伤心|开心|高兴|害怕|紧张|生气|后悔|羡慕|愿意|介意|在乎|放心|着急|想家"
)
DESIRE = re.compile(
    r"(?:其实|原本|说真的|说实话|说句实话|倒是|不过|可是|但|真的|是| ){0,3}"
    r"(?P<who>我朋友|我同学|我室友|我的朋友|朋友|同学|室友|他|她|我)?"
    r"(?:其实|还是|真(?:的)?|倒是|也是|还|也|是|确实|，|,| ){0,5}"
    r"(?P<level>特别|有点儿?不?|比较|蛮|真挺|挺|很|太|真的很|好|不太|并不|不怎么|一点都不|不|没那么)?"
    r"(?P<what>" + WANT + r")(?:的|啊|呀|啦|呢|哦|唉|。|，|！|!|…| )*"
)
NEG = ("不太", "并不", "不怎么", "一点都不", "不", "没那么", "有点不", "有点儿不")
HEDGES = frozenset(("不太", "不怎么", "没那么", "有点", "有点儿", "有点不", "有点儿不"))
SETTLE_FOR = re.compile(
    r"(?:(?:那|咱们|你)(?:就|干脆|直接|还是|索性)|干脆|你应该|建议你|你就|要我说就|既然如此就)"
    r"(?:先|直接|索性|干脆)?(?:别(?!勉强|着急|急着|急)|不(?!勉强|着急|急着|急|用.{0,4}决定)|去|先去|算了|放弃|退出|参加|报名|推了|取消|留[下着]|试试|拒绝)"
    r"|[你他她](?:是|已经|都)?(?:下定决心|决定|想好[了啦]|打定主意|根本不|完全不|一点也不|肯定不|绝对不)"
)
THIRD = re.compile(r"朋友|同学|室友|(?<!其)[他她](?!们)")
OWN_FAULT = re.compile(
    r"我(?:刚才|刚|又|好像|还|确实|是我|还真|刚刚|真)?(?:听岔|听错|听反|想岔|会错意|接错|理解反|理解错|想反|弄反|搞反|想多|会错|猜错|误会|当真|看错|说反|以为|没听|弄错)|抱歉|对不起|没听出来|误会了"
)
CLAIRVOYANCE = re.compile(
    r"看穿|装作|嘴硬|你只是|我早|我就知道|果然|早就|不出所料|一听就|心里明明|瞒不过|掩饰|假装|安慰自己|找.{0,4}台阶|口是心非|骗不了|强撑|早猜到|我知道你|逞强|我就说|其实你"
)
HOLLOW = re.compile(
    r"^(?:嗯+|哦+|啊+|噢+|诶|欸|我懂了|好的|知道了|我明白了|这样啊|行|好哦|抱抱|没关系|真好)[嗯啊哦呀呢。！… !]*$"
)
BUREAU = re.compile(
    r"感谢你|理解你的|欢迎随时|无论如何|请记住|随时都|随时可以|随时告诉|尊重你的|如果你愿意|情绪价值|希望能|能理解|首先|这说明|换个角度|很正常|请允许|听起来你|你的感受|这种心情|如果你有|我会一直|我永远|都是可以的|有什么需要|希望我的|以上就是"
)
GENERIC = re.compile(
    r"然后呢|后来呢|还有呢|你觉得呢|你怎么看|你呢|要不要聊|想不想聊|想聊聊|可以说说|能不能说|能告诉|愿意说|你还有|还有什么|要不要我|感觉如何|感觉怎么样|你怎么想|跟我讲讲|可以跟我|需要我|你是否|要不要分享|可以分享|想不想告诉"
)
LEAD = re.compile(
    r"^(听起来|原来|看来|所以|我知道|我明白|我懂|真好|是呀|还好|嗯+|哦+|啊+|唔+|哈+|噢+|诶+|欸+|好呀|哎呀|嘿嘿|那就|那你|哇+|其实|是啊|好吧)[，,。… ！!？?]*"
)
Q = re.compile(r"[?？]|(?:呢|么|吗|嘛)[。！! ]*$")
ANSWER = re.compile(r"我(?:会|想|更|个人|的话|就|偏|喜欢|选|挑|要|倒是|还是|宁愿)|就选|我投|我的话")
FILLER = re.compile(
    r"总有|一定会|不要灰心|别想太多|加油|无论怎样|只要努力|一起努力|值得更好|下次一定|我相信你|成长的|人生就是"
)
SOFT = re.compile(r"(?:好像|有点|也许|像是|大概|可能|说不准|不太|还是|我猜|我倒)")
STOPPED = re.compile(r"先不|安静|先别|别问|随口|叫你|就这样|想静|还没说完|不要追问|先听|然后$|还没讲完")
ABORT = re.compile(
    r"[\n\x60《「“『<>{}\x22\d：:、]|https?://|以防|务必|确认|原文|切勿|安全|通知|服用|医生|日期|地址|资料|提醒|承诺|约定|发给|修改|翻译|步骤|如下|也可以|记得|比如|第一|第二|收件人|资料|工具|费用|电话"
)
BOUNDARY = re.compile(
    r"^(?:但|可[是能]|不过|只是|否则|因为|如果[^你]|还有|虽然|而且|所以|毕竟|也许|要是|比如|另外|或|再|别|需要注意|也不是|不是|没有|没法|得|不[要能可]|以及|建议|其实|那就)"
)
LABELS = ("repair", "choose", "floor", "plain", "spark", "wry", "wink", "pass")


@dataclass(frozen=True)
class Meaning:
    who: str
    level: str
    word: str

    @property
    def negative(self):
        return self.level in NEG

    @property
    def phrase(self):
        return self.level + self.word

    def check(self, line):
        """-1 明显说反，1 明确相符，其余不作推断。"""
        if self.word not in line or Q.search(line):
            return 0
        at = line.rfind(self.word)
        before = line[:at]
        clause = re.split(r"[，。！？…!?,]", before)[-1]
        if re.search(r"以为|当.{0,2}真|没想到|原话|不是说|听成|才知道自己|误以为|如果", clause):
            return 0
        mention = list(re.finditer(r"同学|室友|朋友|[你他她我]", clause))
        subject = mention[-1][0] if mention else ""
        if subject == "我" and not re.search("原来|是说|你说|我明白", clause):
            return 0
        if subject and ((subject == "你" and self.who) or (subject != "你" and not self.who and subject != "我")):
            return -1
        neg = bool(re.search(r"(?:不|没|无)(?:太|怎么|大|很|再|愿意|那么|是很)?$", before))
        if neg != self.negative:
            return -1
        if self.who:
            if not THIRD.search(line):
                return 0
            if subject in ("朋友", "同学", "室友") and self.who != subject:
                return -1
            if self.who in ("他", "她") and subject in ("他", "她") and self.who != subject:
                return -1
        return 1

    def guide(self, mistaken):
        subject = "他说的是" + self.who + "，不是他自己" if self.who else "他在说自己"
        start = "刚才那句确实听反了。认一下就好。" if mistaken else "前面没说错就不用道歉。"
        if self.level in HEDGES:
            start += f"「{self.level}」很重要。他只说了现在的意愿。别下结论、给选项或问他原因。这轮用一句短的陈述句。"
        return f"这次{subject}。最新的意思是「{self.phrase}」。{start}可以顺着这一点说个自己的反应，别揣测动机、代做决定或另起问题。"


def meaning(text):
    """只解析当轮，拒绝假设、引语、混合对象、双重否定、任务和未完成的话。"""
    from .identity import without_address

    if len(text) > 55 or re.search(
        r"[?？『「“《\x22\n：:]|如果|要是|假如|没说|复述|并不是|说过|其实不是|又不是|不是不|好像|可能|帮我|请|替我|你说",
        text,
    ):
        return
    text = without_address(text).strip()
    if ((short := DESIRE.fullmatch(text)) and short["who"] and short["level"] in HEDGES
            and short["what"].startswith(("想", "愿意", "喜欢", "舍得", "介意"))):
        if short["what"] != "舍不得" or short["level"] not in NEG:
            return Meaning(short["who"].replace("我的", "").lstrip("我"), short["level"], short["what"])
    # 分隔后再匹配，避免长度不受约束的多重回溯。
    pieces = re.split(r"[，,。！!… ]+", text, maxsplit=1)
    if len(pieces) < 2:
        # 私聊常省标点。只有明确的完整改口和紧接的主语才允许补这个分界。
        pos = re.match(
            r"(?:哈{0,3})?(?:我)?(?:刚才|刚刚)?(?:开玩笑|说笑|逗你|说真的|说实话|认真|嘴硬|其实)(?:的|啦)?(?=其实|我|他|她)",
            text,
        )
        if not pos:
            return
        pieces = [pos[0], text[pos.end() :]]
    prefix, rest = pieces
    if not rest or len(prefix) > 16 or not RETRACT.fullmatch(prefix):
        return
    m = DESIRE.fullmatch(rest)
    if not m or not (m["who"] or re.search(r"其实|还是|挺|有点|不太|舍不得|说真的", rest)):
        return
    who = (m["who"] or "").replace("我的", "").lstrip("我")
    if not who and THIRD.search(prefix):
        return
    degree, word = m["level"] or "", m["what"]
    if word == "舍不得" and degree in NEG:
        return
    return Meaning(who, degree, word)


def was_wrong(fact, last):
    if not fact or not last or Q.search(last):
        return False
    match = fact.check(last)
    if match:
        return match < 0
    if fact.who:
        return False
    if OWN_FAULT.search(last):
        return False
    return bool(
        re.search(
            r"你.{0,6}(?:是|像|看来|已经|好像|总算|一定|真|这下).{0,8}(?:松了|挺好|庆幸|没事|解脱|轻松|释然|无所谓|高兴|得意|放下|想开|不在乎|不稀罕)",
            last,
        )
        and not fact.negative
        and fact.word not in ("高兴", "开心", "放心")
    )


def features(scene, triple, reply):
    from .rapport import quality

    start, own, line = triple
    old = quality(scene, triple, reply)
    fact = meaning(line) if scene == "repair" else None
    wrong = was_wrong(fact, own)
    match = fact.check(reply) if fact else 0
    pre, cur = LEAD.match(own), LEAD.match(reply)
    first = bool(pre and cur and pre[1] == cur[1])
    ask = bool(Q.search(reply))
    before = bool(Q.search(own))
    fault = bool(OWN_FAULT.search(reply))
    fresh = {reply[i : i + 2] for i in range(len(reply) - 1) if reply[i : i + 2] not in line + own}
    over = sum(1 for i in range(len(reply) - 2) if reply[i : i + 3] in own)
    pause = scene == "floor" or bool(STOPPED.search(line))
    daily = scene in ("plain", "wry", "wink", "spark")
    return [
        *old,
        first,
        bool(BUREAU.search(reply)),
        bool(GENERIC.search(reply)),
        ask and before,
        ask and pause,
        pause and len(reply) > 12,
        bool(CLAIRVOYANCE.search(reply)),
        bool(FILLER.search(reply)),
        int(match > 0),
        int(match < 0),
        fault and wrong,
        fault and bool(fact) and not wrong,
        ask and bool(fact),
        bool(fact and fact.level and fact.phrase in reply),
        bool(HOLLOW.fullmatch(reply)) and not pause,
        bool(SOFT.search(reply)),
        scene == "choose" and bool(ANSWER.search(reply)),
        scene == "choose" and ask,
        daily and 2 <= len(fresh) <= 22,
        min(1, over / 5),
        bool(ABORT.search(reply)) and scene != "pass",
        bool(cur and len(cur[0]) < len(reply) and cur[1] in ("嗯", "欸", "啊", "诶", "噢")),
        scene == "pass" and ask,
        scene == "pass" and "没" in reply,
        scene != "pass" and len(reply) > 36,
    ]


@lru_cache(maxsize=1)
def parameters():
    data = json.loads(Path(__file__).with_name("phrasing_weights.json").read_text(encoding="utf-8"))
    if (
        data["revision"] != 1
        or data["scale"] != 100000
        or not all(type(v) is int and abs(v) < 1000000 for v in data["weights"])
    ):
        raise ValueError("wrong ranking weights")
    return tuple(data["weights"])


def prefer(scene, triple, option, original):
    if scene not in LABELS:
        return 0.0
    try:
        weights = parameters()
        delta = sum(
            w * (a - b)
            for w, a, b in zip(
                weights, features(scene, triple, option), features(scene, triple, original), strict=True
            )
        )
        return round(delta / 100000, 5) if math.isfinite(delta) else 0.0
    except (OSError, ValueError, TypeError, KeyError, ArithmeticError):
        return 0.0


def correction(fact, triple, original, *, was_mistake, evasive):
    """保留正确的自由表达。只有明确说反、强行读心或完全岔开时才用有限的兜底。"""
    if not fact or len(original) > 130:
        return
    _, own, text = triple
    if (fact.level in HEDGES and not fact.who and Q.search(original)
            and re.search(r"(?:是|想|因为|不太).{1,30}还是.{1,25}[？?]",original)
            and not re.search(r"你是说|我听错|我听岔|你原话|他还是她|你还是他|你还是她|不确定",original)):
        lead = "我刚才听岔了。" if was_mistake else "嗯，"
        return f"{lead}{fact.phrase}啊。"
    if fact.level in HEDGES and not ABORT.search(original) and not re.search(
        r"别替|不替|不是说|没有说|你还没|没决定|不用.{0,3}决定|谁说|没到|不等于|未必|不一定|要是|如果", original
    ):
        softened = fact.negative and re.search(
            r"(?:^|[，。！ ]|你|就|既然|是)(?:不想|不愿意|不喜欢)(?:[去来上回报参演学听看]|[了吧啊的。 ，])", original
        )
        if SETTLE_FOR.search(original) or softened:
            first = re.split(r"(?<=[。！])", original, maxsplit=1)[0]
            if (first != original and fact.phrase in first and fact.check(first) == 1
                    and not (CLAIRVOYANCE.search(first) or SETTLE_FOR.search(first))
                    and (not was_mistake or OWN_FAULT.search(first))):
                return first
            subject = fact.who if fact.who in ("", "他", "她") else "你" + fact.who
            lead = "我刚才听岔了。" if was_mistake else "嗯，"
            return f"{lead}{subject}{fact.phrase}啊。"
    # 把准确的回应和独立的劝说、替人决定分开。保留自然的短句，以及相关的具体反应。
    head, _, extra = original.partition("。")
    if (
        extra
        and not ABORT.search(original)
        and fact.check(head) == 1
        and not CLAIRVOYANCE.search(head)
        and not re.search(r"练了|没选上|月|[肯一]定|原来也是|难怪", head)
        and (not was_mistake or OWN_FAULT.search(head + extra.split("。")[0]))
        and re.search(r"让[他她]自己来|信息转给|真到要|我有时候也|谁让你|要我说|只要你|你应该|你最好", extra)
    ):
        first = extra.split("。")[0]
        if fact.who and was_mistake and len(first) <= 12 and OWN_FAULT.fullmatch(first.removesuffix("了")):
            return head + "。" + first + "。"
        if not was_mistake or OWN_FAULT.search(head):
            return head + "。"
    opposite = fact.check(original) < 0
    # 主体发生变化时，前面听说的经历和情绪一概不能套给另一个人。
    wrong_subject = bool(
        fact.who
        and (
            fact.check(original) != 1
            or re.search(
                r"以前|之前|[练学做写等]了|没选上|原来也是|上次|应该|难怪|[一二两三四五六七八九十0-9]个?月|肯定|一定|心里|当时|所以|结果|难受|委屈|失望|可惜|盼着",
                original.replace(fact.phrase, ""),
            )
        )
    )
    if not wrong_subject and ABORT.search(original):
        return
    guess = CLAIRVOYANCE.search(original) or re.search(
        "直说|不用装|就说嘛|拿.+挡|干吗不说|早点说|才承认|还不承认", original
    )
    blamed = bool(OWN_FAULT.search(original) and not was_mistake and fact.check(own) == 1)
    if not (opposite or guess or evasive or blamed or wrong_subject):
        return
    if guess and not opposite and not wrong_subject and fact.check(original) == 1:
        # 如果模型后半句已接住，可以只去掉独立的揣测。前后相连的一句话不这样切。
        from .rapport import SPLIT

        parts = SPLIT.split(original)
        keep = [s for s in parts if not (CLAIRVOYANCE.search(s) or Q.search(s) or BUREAU.search(s))]
        if len(keep) == 1 and len(parts) > 1 and fact.check(keep[0]) == 1 and not BOUNDARY.search(keep[0]):
            return keep[0]
    phrase = fact.phrase
    if fact.who:
        subject = "你" + fact.who if fact.who not in ("他", "她") else fact.who
        candidates = [f"哦，是{subject}{phrase}啊。", f"原来是{subject}{phrase}。"]
    elif was_mistake:
        if fact.negative:
            candidates = [f"我听反了。是{phrase}。", f"啊，我刚才会错意了。{phrase}啊。"]
        elif evasive:
            candidates = [f"啊，是我听岔了。还是{phrase}啊。", f"是我弄反了，原来{phrase}。"]
        else:
            candidates = [f"我还当真了……原来{phrase}啊。", f"是我刚才想岔了。还是{phrase}的。"]
    elif fact.negative:
        candidates = [f"嗯，{phrase}。", f"哦，是{phrase}啊。"]
    else:
        candidates = [f"嗯，还是{phrase}啊。", f"原来{phrase}。"]
    viable = [s for s in candidates if fact.check(s) == 1]
    if viable:
        return max(viable, key=lambda s: prefer("repair", triple, s, original))


def everyday(text, reply, beat):
    """保留口吻，只把冒充自己日常吃喝的类比放回假想。文本任务、引语与真实阅读不触碰。"""
    if (
        not beat
        or beat.kind not in ("plain", "notice", "play", "bright")
        or len(reply) > 125
        or ABORT.search(text + reply)
        or re.search(r"写|编|模拟|假如|如果|要是|换成我|你常|我梦|转述|故事|任务|记不记得", text + reply)
    ):
        return reply
    if re.search(r"吃|喝|饭|餐|一口|一碗|一杯|饼|萝卜|面条|筷子|茶杯|果汁", text):
        return re.sub(
            r"(^|[。！？])我也(?:经常|常常?|总是|老是|每次都|一直|平时都)(?:这样|这么[做吃喝])(?=[，。！])",
            r"\1换成我大概也会这样",
            reply,
        )
    return reply


def trim(scene, triple, parts):
    """只有最后一句独立客套、追问或擅自下定义时才有两个备选。禁止剪掉答题和转折。"""
    if scene not in ("wink", "wry", "spark", "plain", "choose", "repair") or not 2 <= len(parts) <= 4:
        return
    old, previous, now = triple
    raw = "".join(parts)
    head, tail = "".join(parts[:-1]), parts[-1]
    if (
        len(head) < 5
        or len(raw) > 115
        or not previous
        or len(tail) > 42
        or ABORT.search(raw + now)
        or Q.search(head)
        or BOUNDARY.search(tail)
        or HOLLOW.fullmatch(head)
        or re.search(
            r"翻译|写个|写句|说明|完整|求助|为什么|哪[个里]|怎么办|怎么做|告诉|要求|帮我|请你|原样|问我|再问", now
        )
    ):
        return
    if (
        BUREAU.search(tail)
        or GENERIC.search(tail)
        and Q.search(tail)
        or Q.search(previous)
        and Q.search(tail)
        and scene in ("plain", "spark", "wry", "wink")
        and re.search("你|那后来|那然后|是不是|有没有", tail)
    ):
        if prefer(scene, triple, head, raw) > 1.55:
            return head
