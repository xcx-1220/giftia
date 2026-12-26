"""比较在此停住和再接一句。只允许略去独立且多余的口语尾句，不生成新内容。"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import json
import math
import re

from .attunement import CRITICAL, DIRECT, PRACTICAL
from .cadence import DECLARED_TASK
from .conversation import asks_question

SHORT = frozenset(("quiet", "hold", "here", "call", "settle", "away"))
PRIVATE = frozenset(("listen", "setback", "wry", "sincere", "clarify", "detail"))
CHOOSE = frozenset(("view", "select"))
SCENES = SHORT | PRIVATE | CHOOSE | frozenset(("turn", "company", "plain", "relief", "play", "outside"))
# 这不是通用的回复裁剪器。保留有疑义的提问、求证、双关和并列内容。
PROTECTED = re.compile(
    r"[{}《》「」“”‘’【】\[\]（）()`<>※]|https?://|(?m:^\s*(?:[>#*]|\d+[.)、]))|[：:]|歌词|原文|按照|摘要|如果|假设|虚构|选项|对不起|改正|刚才说错"
)
CHECK = re.compile(
    r"我(?:没|不|还没|还不|有点没|也不)(?:确定|懂|听懂|明白|清楚|看清|敢确定|记得|知道|太|想起)|"
    r"我(?:猜|想)错|我弄混|我听错|没听[清懂]|我怕(?:理解|记|听)错|我可能|你说的(?:那个|是哪|是指)|我得确认|要确认|指的是|还是说的|找不到|需要确认|不太对|是我理解错|没把握|哪(?:一|个)是"
)
EXTRA = re.compile(
    r"你|[那还又想]是.{1,18}还是|为什[么麼]|哪[里儿种]|具体|接下来|说说|多少|谁|什么|怎么样|打算|还有|然后|事情|难道|呢"
)
ADVICE = re.compile(
    r"^(?:那你|你|记得|别忘了|等你|回来|到家|出门|最好|[不先]如|可以).{0,14}(?:给我|报个|试试|告诉我|跟我说|和我说|记得|多穿|带[上好]|回来找我|回来再说|说一声)"
)
GUESS = re.compile(
    r"^(?:那|我想|我猜|我觉得|这么说来|听起来|所以|其实)?你(?:现在|刚才|这会儿|心里|当时|应该|一定|真的|肯定|其实|是不是|大概|想必|准是|这下|就是|分明){1,5}.{0,14}"
    r"(?:开花|紧张|堵|堵得慌|兴奋|担心|高兴|失望|有气|烦|难受|难过|心情|委屈|害怕|舍不得|着急|伤心|台阶|失落|开心)"
)
INCOMPLETE = re.compile(
    r"(?:不过|但是|比如|你看|会不会|其实|因为|如果|就是|看哪|有一个|问题|有个办法|第一|还有|比如说|所以)[.…。！!？?\s]*$"
)
CLOSE = re.compile(
    r"^(?:晚安|好梦|再见|好呀|嗯+|我在|等你|你先说|你接着说|我听[着呢]|明天见|回头见|慢慢来|不用急|不着急|不用多说|接着讲|没关系|不说也行)"
)


def features(kind, prefix, last):
    question = asks_question(last)
    return tuple(
        map(
            int,
            (
                kind in SHORT,
                kind in PRIVATE,
                kind in CHOOSE,
                kind == "play",
                question,
                bool(question and EXTRA.search(last)),
                "你" in last,
                "我" in last,
                last.startswith(("我", "嗯")),
                bool(GUESS.search(last)),
                bool(ADVICE.search(last)),
                bool(CLOSE.search(last)),
                bool(re.search(r"你呢|还是|打算|你觉得|你想|是不是|你会|准备|接下来|嗯[，。、]", last)),
                bool(re.search(r"应该|肯定|想必|一定|心里|其实|听起来|心事|大概|是因为", last)),
                bool(CHECK.search(prefix + last)),
                len(last) <= 6,
                len(last) > 13,
                len(prefix) >= 10,
                bool(re.search("[！!]", last)),
                bool(question and kind in SHORT | PRIVATE | CHOOSE),
                bool(question and kind in {"play", "turn"}),
                bool(len(last) > len(prefix) + 6),
            ),
        )
    )


@lru_cache(maxsize=1)
def weights():
    obj = json.loads(Path(__file__).with_name("ending_weights.json").read_bytes())
    w = obj["weights"]
    if (
        obj["version"] != 1
        or len(w) != 1 + len(features("", "", ""))
        or not all(isinstance(x, (int, float)) and math.isfinite(x) for x in w)
    ):
        raise ValueError("Unknown ending model")
    return w


def value(kind, prefix, last):
    w = weights()
    return w[0] + sum(a * b for a, b in zip(w[1:], features(kind, prefix, last)))


def finish(text, reply, beat, shift):
    # 绝不剪答案、记忆、工具状态、转述、明示的创作和高风险话题。
    if not beat or not isinstance(reply, str) or not 3 <= len(reply) <= 190 or len(text) > 110:
        return reply
    if CRITICAL.search(text + reply) or DIRECT.search(text) or PRACTICAL.search(text):
        return reply
    kind = shift.kind if shift else beat.kind
    if (
        kind == "hold"
        and shift
        and shift.via == "context"
        and (
            len(reply) > 11
            or asks_question(reply)
            or re.search(r"所以|看来|大概|我猜|原来|应该|难怪|肯定|好像|其实|你是", reply)
        )
    ):
        # 只有上一句明确要求先等、这句仍未讲完时才兜底。拒绝把猜测放回历史。
        short = re.match(r"^(嗯+|噢|哦|好|啊|唔|我在听|听着呢|好呀|听着)[，。…！! ]", reply.strip())
        return short[1] + "。" if short else "嗯，我听着。"
    if (
        kind == "call"
        and len(reply) > 13
        and re.search(r"你叫|称呼|名字|介绍|有什么|怎么了|想说|藏着|是不是|心事|怎么称|我叫|[汐潮]是", reply)
    ):
        ack = re.match(r"^(嗯[？?。]|欸[！!？?。]|在[呢呀啊]?[。！]|我在[呀呢]?[。！])", reply.strip())
        return ack[1] if ack else "欸，我在。"
    if kind not in SCENES or PROTECTED.search(reply) or CHECK.search(reply):
        return reply
    if (
        DECLARED_TASK.search(text)
        or re.search(
            r"[`「“《]|继续问|问我|说给我|来猜|轮到你|来一[个段]|想听|讲个|翻译|给个|可以问|[一两三\d]句", text
        )
        or asks_question(text)
        and kind not in (SHORT | CHOOSE)
    ):
        return reply
    segments = list(re.finditer(r"(?<=[。！？!?])\s*(?=[^。！？!?\s])", reply))
    if not 1 <= len(segments) <= 3:
        return reply
    cut = segments[-1].start()
    before, last = reply[:cut].rstrip(), reply[cut:].strip()
    # “你”既能出现在催问里，也能出现在贴着刚才动作的具体问题里。
    if kind in ("plain", "listen", "play", "turn") and asks_question(last) and re.search(
        r"哪一?(?:只|条|双|块|张|根|把|扇|排|盏|棵|顶|颗|边|侧)", last
    ):
        return reply
    if (
        not before
        or not last
        or len(last) > 48
        or INCOMPLETE.search(before)
        or re.match(r"^(?:但|不过|而|只是|因为|即使|否则|或者|假如|如果|才是|要是|也许|除非)", last)
        or asks_question(before)
        and kind not in ("call", "hold")
        or not re.search(r"[\u3400-\u9fff]", before)
        or len(before) < 5
        and kind not in SHORT
        and not re.search("我选|第二|第[一三四五]|左边|右边|第一个", before)
    ):
        return reply
    # 当场的玩笑问句可以是笑点，疑问本身不代表多余。
    if not (
        (kind not in ("play", "turn") and asks_question(last) and EXTRA.search(last))
        or GUESS.search(last)
        or kind in ("away", "quiet", "listen", "setback")
        and ADVICE.search(last)
    ):
        return reply
    try:
        return before if value(kind, before, last) >= 1.8 else reply
    except (TypeError, ValueError, OSError, KeyError, ArithmeticError):
        return reply
