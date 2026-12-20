"""当下怎样接话。只给本轮措辞和神态一个候选，不推断事实、不更新关系。"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache
import json
from pathlib import Path
import re

from .appraisal import perceive
from .clock import timestamp_in_view
from .identity import without_address
from .inner_life import RESET
from .conversation import asks_question
from .mood import ironic, personal_text
from . import semantic


@dataclass(frozen=True)
class Reading:
    kind: str
    expression: str
    focus: str


OPTIONS = {
    "effort": Reading("effort", "bright", "留意他亲手跨过去的那一步。说说你替他高兴的具体地方，别替他安排下一个目标。"),
    "spent": Reading("spent", "quiet", "这会儿可以少说一些。顺着他停下来的那个细节，短短陪一句就好，不加问题或待办。"),
    "setback": Reading("setback", "tender", "先看事情的结果和他付出的心思。哪怕字面在笑，也先别庆祝，不替他判定心情或动机。"),
    "mixed": Reading("mixed", "thoughtful", "让值得高兴的部分和放不下的那一点都留在话里。沿着他自己说的细节接，不急着把两边讲成一个道理。"),
    "listen": Reading("listen", "tender", "他把话说给你听，可以只接一句，给他继续讲的余地。先不分析、不支招、不追问。"),
    "glimpse": Reading("glimpse", "curious", "他递来一个小画面。挑其中一处说出你觉得有意思的地方，或者接个小玩笑，点到就停。"),
}
FOLLOW = re.compile(r"^(?:嗯+|对啊|是啊|就是啊?|可不是嘛?|是的|对呀|是呀|唉+|嗯哼|这样啊)[呀啊哦啦…。，.!！\s]*$")
HANDS_OFF = re.compile(
    r"(?:(?:翻译|改写|写一[封个段首]|整理|给个方案|怎么办|怎么处理|教我|给我建议|给点建议|怎么做才|"
    r"帮我想|有什么办法|还记得|上次说过|什么时候|为什么|你怎么|记住|提醒|推送|别联系|别再|别提|"
    r"你想说|你想聊|你跟我说|你慢慢说|我来听|(?:让我|我想|我来|换我|我可以)听(?:听)?你|听你(?:说|讲|聊|吐槽|倾诉)|我陪你|谢谢你|开玩笑|不是要你|不要安慰我|不需要你听|没有求安慰|不想被安慰|不想(?:说|聊|吐槽|诉苦)|"
    r"报道|句子|这段话|剧本|转述|他人|以下|https?://|[“”「」『』\"《》]|[<>\x60]))")
THIRD = re.compile(r"^(?:其实|今天|昨天|刚才|刚刚)?(?:他|她|你们|他们|她们|我(?:的)?(?:同学|同事|朋友|室友|弟弟|妹妹|姐姐|哥哥|爸|妈)|"
                   r"(?:小|老|阿)[\u3400-\u9fff]{1,2}(?:说|刚|今天|昨天|终于|发来))")
DENIAL = re.compile(r"没(?:有)?(?:不开心|不高兴|觉得|想哭)|并不觉得|谈不上|不(?:再|怎么|太)?(?:累|委屈|难过|紧张|担心|害怕|想哭)")
LISTEN = re.compile(r"借我.{0,2}耳朵|先?听我(?:说完|讲完|说就|讲就|吐槽|抱怨)|让我(?:说完|讲完|抱怨)|"
                    r"(?:只|就)想.{0,8}(?:念叨|说两句|说说|说给你听|吐槽|倒倒苦水|听完的人|有人听)|"
                    r"(?:先别|别急着|不用|不需要|不要|不想听|不缺).{0,6}(?:讲道理|分析|劝我|支招|解决|给建议|想办法)")
GOOD = re.compile(r"开心|高兴|松了.{0,2}气|期待|如愿|喜欢|向往|激动|通过|实现|得奖|录取|顺利|赢下|毕业|终于|总算")
COST = re.compile(r"舍不得|不舍|分开|散伙|离开|见不着|告别|发愁|空落|心里.{0,3}空|茫然|惆怅|难受|想哭|鼻子.{0,3}酸|"
                  r"红了眼|失落|留恋|遗憾|害怕|担心|很怕|有点怕|放不下|好想念")
TURN = re.compile(r"可[是惜]?|但是?|却|又|一边|同时|也有|另一半|只是|一想到")


@lru_cache(maxsize=1)
def _head():
    data = json.loads(Path(__file__).with_name("attunement_weights.json").read_bytes())
    if (data["encoder"] != semantic.VERSION or set(data["labels"]) != {"ordinary", *OPTIONS}
            or len(data["center"]) != 512 or len(data["weights"]) != len(data["labels"])
            or any(len(row) != 512 for row in data["weights"])):
        raise ValueError("Incompatible response model")
    return data


def learned(text):
    """训练时由五折轮换确定保留分差。分类不够明确就不介入。"""
    try:
        data = _head()
        with semantic.LOCK:
            encoder = semantic.load(semantic.root())
            if encoder is None:
                return None
            np = encoder.np
            vector = encoder.encode([text])[0].astype(np.float64)
        scale = data["scale"]
        vector -= np.asarray(data["center"]) / scale
        vector /= max(1e-8, float(np.linalg.norm(vector)))
        scores = (np.asarray(data["weights"]) @ vector + data["bias"]) / scale
        second, top = scores.argsort()[-2:]
        label = data["labels"][top]
        if label not in OPTIONS or not np.isfinite(scores).all() or scores[top] - scores[second] < data["threshold"][label]:
            return None
        return OPTIONS[label]
    except Exception:
        # 无本地权重、运行库或版本不一致时仍可使用显式规则，不改走联网分类。
        return None


def prepare(text, signals):
    """让位给当前任务、保护性回应、明确选择、已约好的事和关于汐音自己的问题。"""
    if (signals.blocked or signals.pressure or signals.hurt or signals.repair or signals.listening
            or signals.invited or signals.ask_plan or signals.ask_self or signals.ask_relation
            or signals.ask_feeling or signals.ask_past or signals.ask_taste or signals.ask_motive
            or signals.ask_opinion or signals.ask_proof or signals.resolved or signals.joint
            or signals.act in ("accept", "propose", "resume", "dismiss", "finish", "correct", "recall")
            or "放下" in signals.tags):
        return None
    raw = without_address(text).strip()
    if not 5 <= len(raw) <= 100 or RESET.search(raw) or HANDS_OFF.search(raw) or THIRD.search(raw):
        return None
    line = personal_text(raw, keep_negation=True)
    if not line or DENIAL.search(line):
        return None
    if LISTEN.search(line) and not re.search(r"(?:并不|不是|没有|没|不)(?:只|就)?想.{0,5}(?:听我|说说|诉苦|吐槽|抱怨)", line):
        return OPTIONS["listen"]
    if signals.act or signals.quiet or raw.endswith(("?", "？", "吗", "么")):
        return None
    if ironic(line):
        return OPTIONS["setback"]
    if (GOOD.search(line) and COST.search(line) and TURN.search(line)
            and not re.search(r"(?:并不|不太|不是|没(?:有)?|不)(?:很|特别|非常)?(?:开心|高兴|喜欢|期待|通过|得奖)", line)):
        return OPTIONS["mixed"]
    if (len(line) < 9 or signals.affects or signals.tags
            or re.search(r"^[他她你]|要不要|是不是|有没有|能不能|可不可以|帮我|我准备|我打算|我计划", line)):
        return None
    return line


def choose(text, signals, neural):
    plan = prepare(text, signals)
    if isinstance(plan, str):
        return learned(plan) if neural else None
    return plan


def hear(text, signals, recent, now, *, neural):
    raw = without_address(text).strip()
    if not FOLLOW.fullmatch(raw):
        return choose(raw, signals, neural)
    # 只承接紧邻、可见的完整一问一答。重启可恢复，撤回或中途换题不会捡回更早的猜测。
    if len(recent) < 2 or [x["role"] for x in recent[-2:]] != ["user", "assistant"]:
        return None
    user, reply = recent[-2:]
    try:
        asked, answered = (timestamp_in_view(x["ts"], now) for x in (user, reply))
    except (KeyError, ValueError, TypeError):
        return None
    if not asked <= answered <= now or now - asked > timedelta(minutes=20) or asks_question(reply["content"]):
        return None
    previous = user["content"]
    prior = choose(previous, perceive(previous, asked), neural)
    if prior and prior.kind in ("spent", "listen", "mixed", "setback"):
        return Reading("echo", prior.expression, "接住这一声就够了。让上一句的语气留一下，不重讲缘由、不追问，也别把猜测说成事实。")
    return None
