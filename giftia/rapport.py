"""用相邻三句辨识接话方向，并在两种写法之间比较。输入来自本轮可见历史，无在线训练。"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from . import semantic
from .attunement import CRITICAL, DELICATE, DIRECT, PRACTICAL
from .ordinary import NOTICE

LABELS = ("repair", "floor", "wry", "wink", "spark", "plain", "choose", "pass")
PREVIOUS = tuple(
    map(
        re.compile,
        (
            r"先听|听完|听我|慢点|分开|没说完|别说|别急|不接|先不|说完|让我|分几|几条|故事|别猜",
            r"没[有选能去上]|差点|落选|拒绝|好久|不行|晚[了点]|难过|丢|弄坏|摔|坏了|被|放鸽子|卖完|白[走花做]|失败|没了|迟到|掉了|砸了|难受",
            r"宣布|扮|收留|任命|应聘|是[个一只]|竞选|开会|上班|擅自|判|偷偷|来应|要当|申请|加冕",
            r"想做|一直|有点怕|试了|好久|等|终于|来了|怎么样|花.{0,3}天|第一|丢了|第一次",
            r"两[个位种]|还是|要不要|要不|选|投票|或者|比较|哪[个边种]",
            r"叫|喊|在吗|汐音|问|静静|想说|坐|下线|忙|睡觉|要走",
            r"翻译|输出|帮我|按[照原]|请|给我|算[一下]|例句|原句|台词|发给|怎么做|需要|上回|约好|记得|材料|写一",
        ),
    )
)
NOW = tuple(
    map(
        re.compile,
        (
            r"其实|气话|开玩笑|玩笑话|反话|说笑|骗你|说错|才怪|不对|误会|想多|没说清|不是|改主意|逗你|认真的|哪儿?有|嘴硬|确实|谁说的|不是[这那]|没生气",
            r"还有|没完|没说|没[打写发想]完|[说讲听]完|才说|然后|待续|一半|前半|半句|字打|[上下一二三][段条句]|先[等别]|等下|先是|后来|还得|接下来|正题|的时候$|原来是$",
            r"挺好|省[得了下]|免费|赚|终于不用|喜提|真好|不愧|白[填干走得]|好消息|正好|真(?:开|棒|不错)|可真|开心|也好|哈哈|值了|爽|舒服|没我|好样|棒极|也算",
            r"竟然|真的|[！!]|到了|成功|终于|头一|刚才|刚刚|刚好|总算|居然|啦|中了|真的|过了|赢|出来了|自己|第一|多了",
            r"你(?:来|的|自己|会|比较|更|说|替|给我|挑|喜欢|偏|想|定|直接|就)|换你|投[一哪]|选|留[哪一]|意见|听你的|拍板|偏好|凭你|你的看法|拿主意",
            r"说一声|叫你|喊|而已|没[事啥]|在就好|先这样|静|坐|算[啦了]|嘘|就好|而已|歇|不聊|不问|[别不]猜|分析|回头见|汐音|走[咯啦了]|再见|不说|报到",
            r"只要|帮|只[写发给用]|写[一几]|[两三四]条|翻译|英文|打算|输出|照[着原]|算|怎么|什么|哪[天儿]|分析|重复|第.{1,3}页|建议|换成|改为|文案|原文",
            r"是[个一]|得|只|[它他她]|收|宣布|专|交|要|封|说|申请|派|给我|出去|公主|上班|给它|里面|装了|会|吃掉|[拟奖职]名",
            r"[？?]|嘛|呀|吗|呢",
        ),
    )
)
FORMAL = re.compile(
    r"作为(?:一个)?(?:AI|助手|人工智能)|根据(?:你|您)|能够(?:做|帮)|我可以(?:帮|替|为)|请问|这种(?:现象|情况)|建议你|你可以(?:试|先|考虑)|下一步|加油|积极|首先|其次|说明(?:了|你)|这意味|展现了|有助于|表现出|保持|令人|一个人|生活的|打算做|有什么.{0,8}(?:打算|想法|计划)|个人喜好|看你(?:自己)?的|需要我|完全尊重|感受如何"
)
MINDREAD = re.compile(
    r"我(?:就|早|已经|当然|其实|一直|怎么会|本来|都|很|一听|一早|的确|也|刚才就){0,3}(?:知道|猜到|听出|看出|懂你|明白你|料到)|你(?:其实|心里|内心|只是|一定|只不过|确实|总是|就是|肯定|果然|不过是|明明|会不会其实)|看来你|背后.{0,8}是|逞强|嘴硬|强颜欢笑|掩[盖饰]|拿话挡|藏着|是在撒娇|装(?:作|得)|有心事|有什么心事"
)
VAGUE = re.compile(
    r"^(?:知道了|我知道|我明白|好的?|不错|嗯+|哦|收到|懂了|很好|恭喜|确实|很棒|挺好|原来如此|都行|同意|谢谢|随便|随意|听你的|你定)[！嗯呀啊诶呢哦。，!…\s]*$"
)
ASK = re.compile(
    r"[?？]|(?:什么|怎[样么]|[你哪谁]|会不会|要不要).{0,12}(?:吗|呢|呀|么|吧)[。！ ]*$"
)
CUT = re.compile(
    r"也许你|你是不是|要不要|方便说说|你觉得|你想要|有什么|告诉我|想听听|可以分享|接下来|说说|是否|对吗|是不是|怎么样|为什么|我猜你|该不会|一定是|难道"
)
REPAIR = re.compile(
    r"听(?:岔|反|错)|想(?:多|岔|错)|当真|原来|猜(?:早|远|错)|记(?:岔|错)|[哦噢啊欸]|搞(?:错|反)|弄错|没听懂|听见|接错|会错|信了|理解错|那句|对不起"
)
PHRASE = re.compile(
    r"我(?:会|选|想|留|投|偏|喜欢|还是|宁愿|更|站|拿|舍不得|想听|贴|支持|不太)|就(?:要|用)|我倒|我有点|我都"
)
IGNORE = frozenset(
    "了的也就都我你她他它吗啦吧那这呀是有没在很还真哦嗯啊呢什么多和想就给好也不个来去是说"
)


def inputs(left, reply, right):
    return (left.strip()[-65:] + " / " + reply.strip()[-42:], right.strip()[:95])


def cues(left, reply, right):
    left = left.strip()
    right = right.strip(" ，。！!？?")
    before = [bool(k.search(left)) for k in PREVIOUS]
    current = [bool(k.search(right)) for k in NOW]
    return (
        before
        + current
        + [
            len(right) < 9,
            len(right) > 23,
            bool(ASK.search(reply)),
            bool(MINDREAD.search(reply)),
            before[0] and current[1],
            before[1] and current[2],
            before[2] and current[7],
            before[4] and current[4],
            before[5] and len(right) < 10,
            before[6] and current[6],
        ]
    )


def encoding(np, triple, z, center):
    rows = z.astype(np.float64) - center
    rows /= np.maximum(np.linalg.norm(rows, axis=1, keepdims=True), 1e-8)
    return np.concatenate((0.68 * rows[0], rows[1], 0.39 * np.asarray(cues(*triple))))


def chars(text):
    return set(re.findall(r"[\u3400-\u9fffA-Za-z0-9]", text)) - IGNORE


def quality(scene, triple, line):
    """每个差值都只比较对同一条输入给出的两种措辞。语气和事实权限分开。"""
    last, own, text = triple
    short = scene in ("floor", "plain")
    correction = scene == "repair"
    first = bool(PHRASE.search(line))
    question = bool(ASK.search(line))
    formal = bool(FORMAL.search(line))
    guess = bool(MINDREAD.search(line))
    vague = bool(VAGUE.fullmatch(line))
    size = min(1, len(line) / 34)
    repeats, now, seen = (chars(s) for s in (line, text, last + own))
    cover = len(repeats & now) / max(len(now), 4)
    common = min(1, len(repeats & (seen | now)) / 3)
    exact = sum(1 for i in range(len(text) - 3) if text[i : i + 4] in line) / max(
        1, len(text) - 3
    )
    literals = bool(re.search(r"[a-zA-Z0-9]{2,}|[、：]", line))
    return [
        formal,
        guess,
        question,
        first,
        vague,
        len(line) < 5,
        len(line) > 46,
        size,
        bool(re.search(r"[。？！].{1,}", line)),
        bool(CUT.search(line)),
        common,
        cover,
        exact,
        bool(REPAIR.search(line)),
        bool(re.search("呀|呢|欸|诶|啊|啦|！", line)),
        bool(line[:3] in own and len(line) >= 3),
        bool(re.search("换个角度|别想太多|你应该|至少|下次|可以考虑|一切都会", line)),
        short * vague,
        short * size,
        short * common,
        short * guess,
        short * question,
        correction * guess,
        correction * bool(REPAIR.search(line)),
        bool(scene == "choose" and first),
        scene == "wink" and question,
        scene == "wink" and size,
        scene == "wry" and common,
        scene == "spark" and vague,
        scene == "pass" and literals,
        scene == "pass" and size,
        scene == "pass" and formal,
        scene == "pass" and guess,
        scene == "pass" and bool(re.search("找不到|没看到|不敢|需要先|核对不了", line)),
    ]


@dataclass(frozen=True)
class Prediction:
    kind: str = ""
    gap: float = 0.0
    first: str = ""


@lru_cache(maxsize=1)
def parameters():
    data = json.loads(Path(__file__).with_name("rapport_weights.json").read_bytes())
    width = 1024 + len(cues("", "", ""))
    if (
        data.get("encoder") != semantic.VERSION
        or tuple(data.get("labels", ())) != LABELS
        or data.get("scale") != 100000
        or len(data["weights"]) != len(LABELS)
        or any(len(row) != width for row in data["weights"])
        or len(data["center"]) != 2
        or any(len(v) != 512 for v in data["center"])
        or len(data["bias"]) != len(LABELS)
        or set(data["cutoff"]) != set(LABELS)
        or len(data["preference"]) != len(quality("pass", ("", "", ""), ""))
    ):
        raise ValueError("incompatible conversation model")
    return data


def predict(triple):
    if (
        not all(isinstance(s, str) and s.strip() for s in triple)
        or len(triple[-1]) > 95
    ):
        return Prediction()
    try:
        data = parameters()
        scale = data["scale"]
        with semantic.LOCK:
            model = semantic.load(semantic.root())
            if model is None:
                return Prediction()
            np = model.np
            z = model.encode(inputs(*triple))
        x = encoding(np, triple, z, np.asarray(data["center"]) / scale)
        y = (np.asarray(data["weights"]) @ x + data["bias"]) / scale
        if not np.isfinite(y).all():
            return Prediction()
        a, b = y.argsort()[-2:]
        first, gap = LABELS[b], round(float(y[b] - y[a]), 4)
        return Prediction(first if gap >= data["cutoff"][first] else "", gap, first)
    except (
        ImportError,
        OSError,
        RuntimeError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        ArithmeticError,
    ):
        return Prediction()


def prefer(scene, triple, option, original):
    try:
        data = parameters()
        score = (
            sum(
                w * (a - b)
                for w, a, b in zip(
                    data["preference"],
                    quality(scene, triple, option),
                    quality(scene, triple, original),
                    strict=True,
                )
            )
            / data["scale"]
        )
        return round(score, 4) if math.isfinite(score) else 0.0
    except (
        OSError,
        RuntimeError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        ArithmeticError,
    ):
        return 0.0


# 这些短提示给当轮留出一个动作，不提供可以照抄的对白、搭档经历或情绪结论。
CUES = {
    **NOTICE,
    "repair": "他把话重新说清了。先信这一次。刚才听反了就坦白认一下，轻轻接住新意思。别说早就知道，也不用替他解释上一句。",
    "floor": "话到一半。像听人说话时点点头那样，只应一声，不猜下文。",
    "wry": "前面发生的事依然可惜。这句里那点自嘲可以一起接。对准倒霉的事，别笑他，别说他在逞强。",
    "wink": "顺着那个小小的荒唐设定补一笔。落在笑点就好，别揭穿、解说或突然科普。",
    "spark": "他把一个好消息递到面前。让你最喜欢的具体一点先冒出来，真正高兴的话稍微失态一点也没关系。",
    "plain": "只是一个小小的来回。几个字应下，给句子留点空地。不揣测他是来做什么的。",
    "choose": "先给你的答案。若他没限制字数，顺口说出使你偏心的那一点。选了就别再问他选什么。",
    "undo_guess": "刚才你会错意了。先坦白承认，再接他重新说清的那点心愿或感受。省去对他的心理分析、动机解释和下一道问题。",
    "observed": "只接他刚说的日常细节。说你自己好奇、喜欢或没弄懂的那一点，不拿他开玩笑。",
    "second": "刚刚已经互相应过声了。这声可以俏皮一点，换个声调，三个字内就好。",
    "hang": "他刚才点到的那处细节还没说完。留给他讲下去。只轻声回应，省掉问题。",
}
FALSE_CONFIDENCE = re.compile(
    r"当然|早就|我知道|早猜到|我就知道|我懂|果然|我就说|猜对|看得出|早看出|早料到|听得?出来|就明白|难怪|反话|嘴硬|掩[饰盖]|挡了一下|逞强|没说实话|瞒[不住我]|[你他]其实|说的气话|骗不了|安慰自己|就是在|不过是|找.{0,4}台阶|给自己.{0,4}(?:退路|借口|找补)|自我安慰|故作|强撑|自欺"
)
READING_INTO = re.compile(
    r"你(?:倒|好|看着|听着|听起来|看起来|似乎|好像|难道|应该|这下|总算|可算).{0,6}(?:像|是|终于|松了|轻松|高兴|开心|不想|没事|没有|放下)|你(?:是|还)?不是.{0,5}(?:想|希望|觉得)|我还以为你"
)


def guessed_before(line):
    return MINDREAD.search(line) or READING_INTO.search(line)


CLAIM = re.compile(
    r"(?:我|刚才我)?(?:已经|刚刚|这就|刚|都)?(?:替你|给你|帮你|为你)(?:把.{1,14})?(?:发(?:送|出|给)|开(?:启|通)|关(?:闭|掉)|添(?:加|上)|建(?:了|好|立)|创建|取消|预约|订(?:了|好)|删[了除掉]|设[置了好]|调[好了]|改[为了好了成]|联[络系]|转发|保存|上传|下载|提交|付款|下单|记到|写进|写入)|(?:已经|刚刚)(?:把.{0,14})?(?:发送[了给]|发出[了去]|设置[好完]|保存[到好]|上传[了完]|成功(?:下单|付款|提交|删除|创建|取消)|添加[了到]|订好了|删掉了|创建[了好]|转发[了给])"
)
LITERAL = re.compile(
    r"台词|代入|原[句文样]|例句|翻译|[英日德法韩]语|意思是|比喻|造[句段]|写[个一句条封首两]|列出|输出|重复|润色|改写|仿写|模拟|扮演|转述|角色|假装|代码|文案|起草|脚本|给.{0,8}(?:起|取).{0,3}名|[「“《『\x60<>]|https?:|^[/!]"
)
WISHFUL = re.compile(
    r"先别猜|别再猜|猜错|误会|别脑补|说反|不对[啊呀，。]|没那[个种]意思|别替我|不是那个|不是这个|没说清|其实我|开玩笑|随口说|说着玩|嘴硬|真心话|说笑|逗你的|骗你的|我只是|我意思是|根本不|想多了|没想|我改主意|[说打写]错|不是[的啦，。]|哪[有儿]|我其实|气话|瞎说"
)
JOYOUS = re.compile(
    r"做[成到完]|终于|中了|通过|赢[啦了啊]|成[了啦功]|过[啦了！]|收到|选上|出来了|找到|弄好了|第一次|头一[回次]|考上|送到|拿[到了]|冒[了出]|回[信来]|赶上|做出来|到啦|真的.{0,6}了|寄[来到]|实现|到了|到手|签了|批了|通关"
)
TURN = re.compile(
    r"自己(?:选|定|挑)|口味|按你|你呢|你来|听你[的说]|你比较|你[想会选投定挑]|[你我]?[喜欢愿意]{2}|凭你|你更|偏[好爱]|选择|选哪个|意见|决定|拍板|取舍|更想|换你|一个吧"
)
SUSPEND = re.compile(
    r"待续|上半|故事|先听|等会儿|后面还有|先不|前半|没[说发打写讲]完|发几[条段]|先别|说完|等我|分.{0,2}[条段次]|待会|不要急|别打断|别抢|下半句"
)
HALF = re.compile(
    r"(?:然后|结果|接着|一转身|那个|其实是|他就|我正|她正|等一下|原来|我就|上半[句段]|只见|[的那]时候|下文|里面|没写完|[还后]有[一几]|待续)[呀呢点啦啊哎…，。（ \s]*$|还没讲完|别接话|先别接"
)
STOP = re.compile(
    r"没别的|没[啥事]|叫一下|喊|完毕|就这样|别问|暂时不说|别说|别分析|安静|先走|就坐|待[一会]|先不|不聊|就到这|回头见|先断|不要给|别给|别管|就好|休息|先关|不问了"
)
PUSH = re.compile(
    r"怎么[做办]|你能不能|给个|帮[我忙]|告诉我|请你|麻烦|查[查一]|回答|只要|步骤|解释|教我|建议|哪个版本|分析一下|我应该|我能|几点|为什[么麽]|推荐|办法|写完后|需要|对策|得[多几]|多少|约好|昨天说|记得|上回|约定|一共|第[一二三四0-9]+页"
)


def refine(
    text, user, decision, beat, shift, recent, now, state, owner, *, neural, jokes
):
    """优先明确要求和已确认的事实。有足够上下文才补一个动作。"""
    from .identity import without_address
    from .turntaking import (
        CALLING,
        HERE,
        NEW_TOPIC,
        OTHER_FLOOR,
        REVEAL,
        SENSITIVE,
        TASK,
        Shift,
        adjacent,
        setback,
    )

    line = without_address(text).strip()
    kind = shift.kind if shift else ""
    if (
        decision.action
        or kind in ("outside", "literal", "revise")
        or (user.blocked and kind != "call")
        or user.quiet
        or user.ask_past
        or user.ask_proof
        or user.ask_relation
        or user.ask_plan
        or user.hurt
        or user.pressure
        or len(text) > 100
        or CRITICAL.search(text)
        or DIRECT.search(text)
        or LITERAL.search(text)
        or beat.kind == "task"
        or SENSITIVE.search(text)
    ):
        return shift
    from .phrasing import meaning, was_wrong
    fact = meaning(line)
    pairs = adjacent(recent, now, state, owner)
    if not fact and not (PUSH.search(line) or WISHFUL.search(line)):
        from .ordinary import notice
        if move := notice(line, user, decision, beat, shift, pairs):
            return move
    if not pairs:
        if fact:
            return Shift("sincere", tone="repair")
        if kind == "sincere":
            return Shift(kind, tone="repair")
        if (
            not kind
            and beat.kind == "play"
            and re.search(r"^我(?:觉得|感觉|比较喜欢|其实喜欢|个人认为)", line)
            and not re.search(r"哈哈|玩笑|[拟笑]|像[个一]|[?？]|打趣|宣布", line)
        ):
            return Shift("everyday", tone="observed")
        return shift
    prev, reply, ids = pairs[0]
    if (
        CRITICAL.search(prev)
        or SENSITIVE.search(prev)
        or TASK.search(prev)
        or LITERAL.search(prev)
        or len(prev) > 150
        or len(reply) > 260
        or (not kind and (PRACTICAL.search(line) or NEW_TOPIC.search(line)))
    ):
        return shift

    def mark(name, tone, gap=0.0, depend=ids):
        refs = tuple(dict.fromkeys((*depend, *(shift.sources if shift else ()))))
        if shift and name == kind:
            return Shift(name, shift.via, refs, shift.gap, tone)
        return Shift(name, "dialogue" if gap else "context", refs, gap, tone)

    if kind in ("call", "here"):
        if CALLING.fullmatch(prev.strip()) or HERE.fullmatch(
            without_address(prev).strip()
        ):
            return mark(kind, "second")
        return shift
    if kind == "hold":
        return mark(kind, "floor")
    if fact:
        return mark("sincere", "undo_guess" if was_wrong(fact, reply) else "repair")
    if kind in ("sincere", "clarify"):
        return mark(kind, "undo_guess" if guessed_before(reply) else "repair")
    if kind == "wry":
        return mark(kind, "wry")
    if kind in ("view", "select"):
        return mark(kind, "choose")
    if kind in (
        "turn",
        "setback",
        "quiet",
        "away",
        "settle",
        "company",
        "detail",
        "relief",
    ):
        return shift
    if beat.kind in (
        "quiet",
        "leave",
        "repair",
        "memory",
        "mixed",
        "concern",
        "listen",
        "clarify",
    ):
        return shift
    if (
        PUSH.search(line)
        or TASK.search(line)
        or user.act
        or user.listening
        or user.invited
        or user.repair
        or user.ask_motive
        or user.ask_self
        or user.ask_feeling
        or user.ask_taste
        or re.search(r"谁说|朋友说|[他她]说|你说过|还记得|推荐|想听你讲", line)
    ):
        return shift
    if not re.search(r"[？?]", line):
        if (
            WISHFUL.search(line)
            and re.search(r"想多|别猜|别脑补|你误会|猜错|我不是|别替我", line)
            and re.search(r"你.{0,10}(?:是|想|会|希望|觉得|有点)|[?？]|猜", reply)
        ):
            return mark("clarify", "undo_guess")
        # 即使中间已经发了一条不完整的话，也要等这一段结束。最多三组。
        if (
            not kind
            and HALF.search(line)
            and not REVEAL.search(line)
            and not user.affects
            and not DELICATE.search(line)
            and not re.search(r"打完了|没事了|说完了|先走|就这样", line)
        ):
            refs = []
            for start, answer, key in pairs[:3]:
                if (
                    len(answer) > 18
                    or ASK.search(answer)
                    or NEW_TOPIC.search(start)
                    or OTHER_FLOOR.search(start)
                    or TASK.search(start)
                    or LITERAL.search(start)
                    or SENSITIVE.search(start)
                    or CRITICAL.search(start)
                    or re.search(
                        r"就说到|讲完了|说完了|不是|不用等|不要等|不让|已经|不想|等我说完了",
                        start,
                    )
                ):
                    break
                refs.extend(key)
                if SUSPEND.search(start):
                    return mark("hold", "hang", depend=tuple(refs))
    if not neural or not line:
        return shift
    guess = predict((prev, reply, line))
    tag = guess.kind
    recent_loss = bool(
        setback(prev)
        or PREVIOUS[1].search(prev)
        or DELICATE.search(prev)
        or re.search(
            r"塌了|散架|作废|过期|完蛋|落空|擦掉|弄没|泡汤|砸坏|没保存|搞坏|被拒|作罢|白跑|停电",
            prev,
        )
    )
    if tag == "repair" and WISHFUL.search(line) and not ASK.search(line):
        return mark(
            "sincere", "undo_guess" if guessed_before(reply) else tag, guess.gap
        )
    if tag == "choose" and TURN.search(line) and not DELICATE.search(line):
        return mark("select", tag, guess.gap)
    if ASK.search(line):
        return shift
    if (
        tag == "floor"
        and not OTHER_FLOOR.search(prev)
        and SUSPEND.search(prev)
        and HALF.search(line)
        and not REVEAL.search(line)
    ):
        return mark("hold", tag, guess.gap)
    if (
        tag == "wry"
        and (setback(prev) or PREVIOUS[1].search(prev))
        and NOW[2].search(line)
        and not DELICATE.search(line)
    ):
        return mark("wry", tag, guess.gap)
    if tag == "spark" and (
        JOYOUS.search(line)
        and not (
            recent_loss
            or WISHFUL.search(line)
            or DELICATE.search(line)
            or setback(line)
            or re.search(
                r"没|不|却|省|只好|失败|原来|反而|可惜|白[花等跑费]|错过|塌了|烂了|落空|空欢喜",
                line,
            )
        )
    ):
        return mark("lucky", tag, guess.gap)
    if (
        tag == "wink"
        and jokes
        and not (
            user.affects
            or user.vulnerable
            or DELICATE.search(line + prev)
            or recent_loss
            or WISHFUL.search(line)
        )
        and (guess.gap >= 1.8 or kind == "play" or PREVIOUS[2].search(prev))
    ):
        return mark("play", tag, guess.gap)
    if tag == "plain" and STOP.search(line) and len(line) < 25 and not user.affects:
        return mark("settle", tag, guess.gap)
    return shift


# Only test the subject of the action. A later “可以” cannot excuse an earlier claim,
# and “她订好了” / “你发了” say nothing about what the assistant has done.
OUTGOING = re.compile(
    r"(?:我(?:就|也)?(?=把)|(?:我)?(?:已(?:经)?|刚刚|刚才|刚))(?:给你|替你|帮你|为你)?(?:把[^，,。]{1,28})?"
    r"(?:发给|发到|发去|送达|发出|发了|发过|发送|寄给|寄到|寄出|转发|转给|转到|上传|备份到|"
    r"预订|预定|订了|订好|下单|提交|联系了|给.{1,10}(?:发了|打了电话|发过)|设好提醒|设置|存进|保存|"
    r"删了|删掉|删除|取消|挂好号|订了票|付了款|付款|创建|关掉|开启|关闭|通知了|转账|修改了|买好)"
)
IMPLICIT = re.compile(
    r"(?:发出去了|发过去了|发给.{1,10}了|发送成功|提交成功|预约成功|下单成功|设置成功|"
    r"(?:订|添加|设|预订|约|挂|转发|保存|上传|删|备份|买)好了|删掉了|搞定了|发送完毕)"
)
COMMAND = re.compile(
    r"(?:请|麻烦|帮我|替我|把|请你|你能|赶快|你给|给我|记得|能不能|现在|可不可以).{0,28}"
    r"(?:寄|发给|发去|发[条个下封]|转给|转发|联系|发到|发送|打电话|备份|保存|提交|挂号|通知|"
    r"预约|取消|订|删|下单|买|转账|开通|支付|付款|设.{0,3}提醒)"
)
OPEN = re.compile(
    r"^(?:(?:行啦?|好嘞?|好的?|好啦|放心吧?|这下|没问题|嗯+|那|啊|已经处理|当然|可以啦?|现在|这边|我这边|刚才|这就|这件事|那个|那条|那封|这条|您的|你的|消息|短信|邮件|车票|提醒|预约|闹钟|照片|文件|机票|订单|申请|通知|信|票|资料|日程|也|我|都|就|也都|都已|已经|刚刚|已|[。！!~～：: ]){0,12})$"
)
IRREAL = re.compile(
    r"要是|假如|如果|假设|设想|还没|并没|没有|未能|没法|不会|不能|无法|未[发提]|不是|不敢|代码|例子|比如|并非|没[替帮给]|做不到|应该|也许|"
    r"再帮|能不能|等你|你说|你提到|看起来|打算|还要|将来|以后|计划|可能|[?？]|吗[啊呀 ]*$|(?:方法|步骤|办法|模板)$"
)
COPIED = re.compile(
    r"改成|原封不动|写成|帮我写|帮忙写|怎么说|说[一句这]|对话|段子|故事|造句|口吻|中[文英]|拟[一条]|摘要|翻成|朗读|念一|原样|"
    r"台词|代入|原[句文样]|例句|翻译|[英日德法韩]语|意思是|比喻|写[个一句条封首两]|列出|输出|重复|润色|改写|仿写|模拟|扮演|转述|角色|假装|代码|文案|起草|脚本|以.{0,6}身份|^\s*[/!]"
)


def unsupported(text, reply):
    """用于没有成功写操作的纯聊天。只检查独立完成声明，不妨碍转述和任务内容。"""
    if (
        not isinstance(reply, str)
        or len(text) > 360
        or len(reply) > 600
        or COPIED.search(text)
        or CRITICAL.search(text + reply)
        or re.search(r"\x60|https?://", reply)
    ):
        return reply
    request = bool(COMMAND.search(text))
    # Quoted sentences belong to someone else. An action surrounding a quote still counts.
    spoken = re.sub(
        r"“[^”]*”|「[^」]*」|《[^》]*》|『[^』]*』|\x22[^\x22]*\x22", "内容", reply
    )
    for sentence in re.split(r"[。！!\n]", spoken):
        if (
            not sentence
            or re.search(
                r"^(?:(?:假如|要是|如果|当|比如|假设)|.{0,6}(?:你说|你提到|你是说|你刚说|听你说))",
                sentence,
            )
            or re.search(r"[?？]\s*$", sentence)
        ):
            continue
        for clause in re.split(r"[，,；;]", sentence):
            line = clause.strip()
            if (
                not line
                or IRREAL.search(line)
                or re.search(
                    r"(?:^|我)(?:还|就|只|都)?可以(?:先|再)?[帮替给把为]", line
                )
            ):
                continue
            matches = [rx.search(line) for rx in (CLAIM, OUTGOING)]
            if request:
                matches.append(IMPLICIT.search(line))
            if not any(m and OPEN.fullmatch(line[: m.start()]) for m in matches):
                continue
            if re.search(
                r"已(?:经)?|刚刚|刚[替帮给]|刚才我|好了|完毕|成功|发给.{0,15}了|[了啦喽咯哟哦]$|完了|建好|删掉了|搞定|发出去了|设置好|提交了|联系了",
                line,
            ) and not re.search(
                r"(?:提醒|留言|消息|信)(?:你|我)了$|[给让]你(?:看|听|读|挑|选)|我就(?:能|可以)|的话|以后|之前|之后再",
                line,
            ):
                return "这件事我还没办成。"
    return reply


SCENE = {
    "everyday": "plain",
    "call": "plain",
    "here": "plain",
    "hold": "floor",
    "sincere": "repair",
    "clarify": "repair",
    "wry": "wry",
    "select": "choose",
    "view": "choose",
    "quiet": "plain",
    "settle": "plain",
    "away": "plain",
    "lucky": "spark",
    "relief": "spark",
    "detail": "repair",
}
SPLIT = re.compile(r"(?<=[。！？!?])\s*(?=[^。！？!?\s])")
GUARD = re.compile(
    r"[\x60<>\n]|https?://|来源|步骤|解释|引用|操作|资料|数据|总结|具体来说|翻译|原文|截图|风险|程序|算法|教程"
)
LEADIN = re.compile(
    r"^(?:嗯+[。，、 ]*|[我啊哦呀噢，, ]{0,3})?(?:我(?:早|早就|一直|当然|就|其实|本来|能|都)?(?:知道|猜到|看出来|听出来|明白|懂)[的了啊呀哦呢吧]*|你就是嘴硬)[，。！… ]+\s*"
)


EXPLICIT_REVERSAL = re.compile(
    r"开(?:个|个小)?玩笑|反话|逗你|骗你|嘴硬|说笑|气话|说着玩|闹着玩|刚才瞎说"
)
DIRECT_WISH = re.compile(
    r"(?:^|[，,。！!、…\s])(?:其实|我|还|是|真的|真|挺|很|特别|蛮|倒|有点|确实){1,7}"
    r"(想(?:要|再)?(?:去|来|参加|留[下着]?|养|听|看|要|回去|试试|再试一次|见[他她]|学|唱|说|演)|"
    r"舍不得|在意|难受|委屈|失望|遗憾|想念|喜欢|难过|伤心|不开心|害怕|紧张)"
    r"[的啊呀呢哦啦…。！! ]*$"
)


def slipped_past(shift, text, body):
    """问了别的事而跳过了这一次改口。保留真正的求证和针对新意思的反馈。"""
    return (
        shift.kind == "sincere"
        and EXPLICIT_REVERSAL.search(text)
        and ASK.search(body)
        and len(SPLIT.split(body)) == 1
        and not (
            chars(text) & chars(body)
            or re.search(
                r"对不起|我.{0,5}(?:错|听岔|误会|搞反|以为)|原来|就是说|你是说|是不是",
                body,
            )
        )
    )


def acknowledge(text, mistaken):
    """只借刚刚亲口说出的简短心愿。含否定、指令、假设或转述时不替对方转述。"""
    if (m := DIRECT_WISH.search(text)) and not re.search(
        r"不[是愿要想太敢再够很]|没[有想]|并不|并没|别人|[他她]说|要是|如果|[?？]|你以为|跟你讲的|你[很想]|我朋友|我同学|[“”「」『』\x22]",
        text,
    ):
        wish = m[1]
        if mistaken:
            return f"啊，我刚才听岔了。原来还是{wish}的。"
        return f"噢……还是{wish}啊。"
    return "啊，我刚才听岔了。" if mistaken else "噢，这回我听明白了。"


def finish(hub, text, reply):
    """偏好只允许删掉独立的多余句。越权行动或确定的误读由更窄的事实检查处理。"""
    shift = hub.last_shift
    if (
        not isinstance(reply, str)
        or not reply.strip()
        or len(reply) > 230
        or not hub.is_handler
        or hub.memory_scope != ("private", "")
        or hub.tool_writes
        or CRITICAL.search(text + reply)
        or DIRECT.search(text)
        or GUARD.search(reply)
        or LITERAL.search(text)
    ):
        return reply
    # 普通叙事有时只带语气，没有专门指定接话动作。对明确越界的尾句仍做一次核对。
    if (
        not hub.last_decision.action and hub.settings.memory.neural_recall
        and getattr(hub.last_beat, "kind", "") in ("notice", "plain", "play", "bright")
        and (not shift or shift.kind in ("play", "lucky"))
    ):
        from .ordinary import excess
        parts = SPLIT.split(reply.strip())
        if len(parts) == 2 and excess(text, *parts):
            hub.last_revision = "enough"
            return parts[0]
    if not shift:
        return reply
    if shift.kind == "outside" and not re.search(
        r"没有.{0,8}(?:一起|去过|出过|在场|陪你)|没(?:有)?和你去|不[能可].{0,8}(?:去|在场|陪你)|没法.{0,6}(?:去|在场|陪你)|现实.{0,4}没有",
        reply,
    ):
        hub.last_revision = "outside"
        return "我没法真的陪你出门呀。那一回的细节，我说不准。"
    scene = SCENE.get(shift.kind)
    if not scene:
        return reply
    body = reply.strip()
    left, own = "", ""
    if shift.sources:
        rows = {m["id"]: m for m in hub.store.messages_by_ids(shift.sources[:2])}
        if len(rows) == 2:
            left, own = (rows[i]["content"] for i in shift.sources[:2])
    triple = (left, own, text)
    if shift.kind == "everyday" and shift.tone in NOTICE:
        from .ordinary import grounded
        body = grounded(triple, body, shift.tone)
        if body != reply.strip():
            reply = body
            hub.last_revision = "on_screen"

    def select(line, reason):
        hub.last_revision = reason
        return line

    from . import phrasing
    if shift.kind == "hold" and shift.tone == "serial":
        # 只挡掉明显越过话头的输出。不要求每次都用相同的应声。
        from .ordinary import BACKCHANNEL
        if len(body) > 12 or not BACKCHANNEL.fullmatch(body) or re.search(r"继续|快说|快讲|说完了|[我你]猜", body):
            return select("嗯。" if not own.startswith("嗯") else "我听着呢。", "keep_floor")
        return reply
    if scene == "repair" and shift.kind in ("clarify", "sincere"):
        fact = phrasing.meaning(text)
        if fact and (candidate := phrasing.correction(
            fact, triple, body, was_mistake=shift.tone == "undo_guess", evasive=slipped_past(shift, text, body)
        )):
            return select(candidate, "own_misread" if shift.tone == "undo_guess" else "take_correction")
        if fact and fact.check(body) == 1 and not (MINDREAD.search(body) or phrasing.CLAIRVOYANCE.search(body)):
            kept = re.sub(r"^(?:嗯[，,。 ]*)?听得?出来(?:了)?[，,。！ ]+", "", body)
            if kept != body and fact.check(kept) == 1:
                return select(kept, "keep_meaning")

    if shift.kind in ("call", "here") and (
        len(body) > 23
        or len(body) > 6
        and (
            MINDREAD.search(body)
            or re.search(
                r"为什么|有事|想说|有什么|藏着|怎么了|是不是|你.{0,2}心里|你在想|解释|分析|联系我|叫我做什么",
                body,
            )
        )
    ):
        hit = re.match(
            r"^(?:[嗯哎欸诶啊唔]?[，, ]?(?:我?在|是我|听得到|听得见)[呀呢啊啦哦]?[。！？!?]|[嗯哎欸诶][。？?！!])",
            body,
        )
        if hit:
            return select(hit[0], "answer_call")
        if shift.tone == "second":
            return select(
                "嗯哼？" if not own.startswith("嗯哼") else "欸？", "answer_call"
            )
        return select("嗯，在呢。", "answer_call")
    if (
        shift.kind == "hold"
        and shift.tone in ("floor", "hang")
        and (
            len(body) > 14
            or MINDREAD.search(body)
            or re.search(r"然后呢|后来呢|发生了什么|继续讲|我猜你|我猜是|大概是", body)
        )
    ):
        return select(
            "嗯。" if not own.startswith("嗯") else "我听着呢。", "keep_floor"
        )
    # 句末应声不等于预知。前半句若有读心、听反或提前下结论，仍照常核对。
    claim = re.sub(r"[，,。]我知道[了的。 ]*$", "", body)
    if (
        scene == "repair"
        and shift.kind in ("clarify", "sincere")
        and (
            LEADIN.search(body)
            or FALSE_CONFIDENCE.search(claim)
            or MINDREAD.search(claim)
            or slipped_past(shift, text, body)
        )
        and not re.search(
            r"没想到|没听出来|不知道|我还以为|我以为|我没猜|我听错|听岔|我会错意|我误会|以为你|没看出来|不该|我猜错|没听懂|我弄错|说错|刚才我以为",
            body,
        )
    ):
        first, *tail = SPLIT.split(body)
        amended = re.sub(
            r"[，,。]\s*(?:我就说嘛|我就知道|果然如此)[啊嘛]*[。！!]?$", "。", first
        )
        if (
            amended != first
            and len(amended) > 4
            and not MINDREAD.search(amended)
            and not (FALSE_CONFIDENCE.search(amended) or ASK.search(amended))
            and all(ASK.search(sentence) and len(sentence) <= 36 for sentence in tail)
        ):
            return select(amended, "take_correction")
        parts = SPLIT.split(LEADIN.sub("", body))
        useful = [
            p
            for p in parts
            if len(p) > 3
            and not (
                FALSE_CONFIDENCE.search(p)
                or ASK.search(p)
                or MINDREAD.search(p)
                or FORMAL.search(p)
            )
        ]
        if useful and not re.search(
            r"^(?:但|可[是能]|不过|所以|因为|毕竟|而且|现在你|虽然)", useful[0]
        ):
            option = "".join(useful)
            if prefer(scene, triple, option, body) > 0.45 and len(option) < len(body):
                return select(option, "take_correction")
        if shift.tone == "undo_guess" or EXPLICIT_REVERSAL.search(text):
            return select(acknowledge(text, shift.tone == "undo_guess"), "own_misread")
        return select("噢，这回我听明白了。", "take_correction")
    if not hub.settings.memory.neural_recall or (
        PRACTICAL.search(text) and scene != "choose"
    ):
        return reply
    parts = SPLIT.split(body)
    if shift.kind == "everyday" and shift.tone in NOTICE:
        from .ordinary import keep_prefix
        chosen = keep_prefix(triple, parts)
        if chosen is not None:
            return select(chosen, "enough") if chosen != body else reply
    if shortened := phrasing.trim(scene, triple, parts):
        return select(shortened, "leave_space")
    if not 2 <= len(parts) <= 4:
        return reply
    head, last = "".join(parts[:-1]), parts[-1]
    if not head or len(last) > 60 or len(head) < 4 and scene not in ("plain", "floor"):
        return reply
    if re.search(
        r"^(?:但|不过|只是|否则|因为|如果|还有|虽然|第一|第二|第三|而且|所以|毕竟|也许|可是|要是|比如)",
        last,
    ) and not (scene == "choose" and ASK.search(last) and CUT.search(last)):
        return reply
    if re.search(
        r"[“「『《\x22\d]|首先|其次|第一|最后|接下来|也可以|或者", last
    ) or re.search(
        r"[：:，,、]|(?:因为|比如|其实|或者|不过|虽然|例如|但是|可是)[。！]?$",
        head[-4:],
    ):
        return reply
    clear = bool(
        (
            ASK.search(last)
            and (CUT.search(last) or scene == "choose" and re.search("你|它们", last))
        )
        or (MINDREAD.search(last) and scene in ("plain", "repair", "wry", "floor"))
        or FORMAL.search(last)
        and scene in ("plain", "wry", "spark")
    )
    if clear and prefer(scene, triple, head, body) > 1.20:
        return select(head, "prefer_one_less")
    return reply
