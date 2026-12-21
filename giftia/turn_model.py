"""搭档说、汐音接、搭档又说。只比较这一小段的接话方式，不写记忆。"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
import re

from . import semantic

LABELS = ("hold", "setback", "relief", "play", "settle", "revise", "pass")
# 分开处理上下句。相同的「真好」可能紧跟坏消息，也可能在分享好消息。
CONTEXT = tuple(
    map(
        re.compile,
        (
            r"听我|分开|分成|还没|前半|后半|先别|打字|打完|讲完|说完|发完|慢点|慢慢|先听|别急|再说|不着急|不打岔",
            r"有人|消息|等了|一直|准备|试过|结果|机会|盼|申请|练|怎么样|顺利|成功|到[了没]|赶得上|收到|联系",
            r"一直|不见|失[去踪]|找不|不行|担心|害怕|没|坏|错过|生气|迟到|紧张|出错|完了|烦|丢|黄了|被|落选|受够",
            r"名字|喜欢|选[择哪中]|一票|左|右|第一|第二|那[张件个本只]|决定|我选|我想要|我会|想好",
            r"要走|忙|休息|回头|拜|就好|不提|结束|到家|睡|再见|下次",
            r"偷|老板|家伙|嫌疑|偷|封|它|陛下|狗|杯子|猫|小鸟|罢工|开会|任命|我宣布",
            r"给我|帮我|替我|翻成|译成|解释|取[个名]|起[个名]|做个|建议|推荐|几个|排序|例子|写|格式|列[一下个]|算|乘|加|减|多少",
            r"[?？]|吗|哪[里边只件本个]|么样|呢$",
        ),
    )
)
NOW = tuple(
    map(
        re.compile,
        (
            r"等我|等一|先[别让听]|听我|后面|还没|打完|讲完|说完|怎么说|^(就是|当时|然后|首先|有一天|让我|从前|那个)",
            r"[，,…、：:~吧啊的嘛呢是候]$",
            r"终于|总算|耶|好[耶啦险]|解决|放心|松[一了口]|幸|通过|回来了|好了|成了|赢|搞定|找到|原来|能[改去]|过了|成功|选上|中了|赶上",
            r"没|不|晚了|少了|拒|错过|来不及|根本|差|失败|失望|凉了|光了|完了|放弃|砸|坏|取消|退|又|重[来做]|白[跑等忙]",
            r"可真|真[好棒值爽是]|多好|好极了|居然|哈哈|呵呵|真够|倒好|漂亮|妙|运气|省|幸运|划算",
            r"他|她|它|它们|[一二三四两]只|给[那个这]|要[请罚收]|主人|服务|工资|公司|假|钱|会[说叫]|汪|喵|费|退休|批准|奖|负责|专门|老板",
            r"那就|就这|到这|就它|定了|定下|听你的|采纳|没错|对[对了的，]|知道|懂了|是[呀的它他她]|[算行好]吧|嗯|先这样|睡|不[用说聊提想]|再见|拜|回头|下[了次]|走[了啦]",
            r"^(?:帮|再|别|只|更|改|另|来|去掉|少|多|加|换|翻|用|还|不要|减|那|按|变|做|给|把|能|缩|短|长|第二)|一点|一些|呢[?？]?$",
            r"帮|为什么|怎么[样办做]|什么|为什么|多少|谁|日期|哪[种个件]|请|哪儿|怎么[样想]|你喜欢|你觉|我想知道|你说|对了|记得|上次",
            r"[?？]",
            r"[!！]",
            r"[，,。]",
        ),
    )
)


@dataclass(frozen=True)
class Prediction:
    kind: str = ""
    gap: float = 0.0
    top: str = ""


def cues(left, reply, right):
    # 不向模型透露日期、身份、组别或上次决策，只看一对可见消息。
    a = [bool(r.search(left + " " + reply)) for r in CONTEXT]
    b = [bool(r.search(right)) for r in NOW]
    short = len(right.rstrip("。…？！!?~， ")) <= 5
    return [
        *a,
        *b,
        short,
        len(right) > 14,
        bool(re.search("[?？]", reply)),
        a[0] and not b[8],
        a[2] and b[4],
        a[2] and b[2],
        a[1] and b[3],
        a[3] and short,
        a[6] and b[7],
        a[5] and b[5],
        a[4] and short,
        b[3] and not b[2],
    ]


def inputs(left, reply, right):
    # 每次编码同样的两行，避免量化器随一组不相干的对话改变刻度。
    return [left.strip()[-72:] + " / " + reply.strip()[-42:], right.strip()[:96]]


def features(np, lines, vectors, center):
    z = vectors.astype(np.float64) - center
    z /= np.maximum(np.linalg.norm(z, axis=1, keepdims=True), 1e-8)
    return np.concatenate((0.86 * z[0], z[1], 0.31 * np.asarray(cues(*lines), dtype=np.float64)))


@lru_cache(maxsize=1)
def head():
    data = json.loads(Path(__file__).with_name("turn_weights.json").read_bytes())
    width = 1024 + len(cues("", "", ""))
    if (
        data["encoder"] != semantic.VERSION
        or tuple(data["labels"]) != LABELS
        or data["scale"] != 100000
        or len(data["center"]) != 2
        or any(len(x) != 512 for x in data["center"])
        or len(data["bias"]) != len(LABELS)
        or len(data["weights"]) != len(LABELS)
        or any(len(x) != width for x in data["weights"])
        or set(data["cutoff"]) != set(LABELS)
    ):
        raise ValueError("Incompatible paired conversation model")
    return data


def predict(left, reply, right):
    if not all(isinstance(x, str) and x.strip() for x in (left, reply, right)) or len(right) > 96:
        return Prediction()
    try:
        model = head()
        with semantic.LOCK:
            engine = semantic.load(semantic.root())
            if engine is None:
                return Prediction()
            np = engine.np
            vectors = engine.encode(inputs(left, reply, right))
        scale = model["scale"]
        x = features(np, (left, reply, right), vectors, np.asarray(model["center"]) / scale)
        y = (np.asarray(model["weights"]) @ x + model["bias"]) / scale
        if not np.isfinite(y).all():
            return Prediction()
        second, first = y.argsort()[-2:]
        best, gap = LABELS[first], round(float(y[first] - y[second]), 4)
        return Prediction(best if gap >= model["cutoff"][best] else "", gap, best)
    except (ImportError, AttributeError, TypeError, ValueError, KeyError, OSError, RuntimeError, ArithmeticError):
        return Prediction()
