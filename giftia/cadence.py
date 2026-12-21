"""本地口语节奏判断。只选接话的轻重，永远不推断身份、事实或权限。"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
import re

from . import semantic
from .attunement import CRITICAL, DELICATE, DIRECT, FREE, PRACTICAL, SELF_CORRECTION
from .identity import without_address

LABELS = ("answer", "brief", "leave", "listen", "bright", "play", "notice")
EXTRA = (
    r"[,，。…]", r"[?？]|哪|什么|为什么|怎么办|如何|吗$|怎么", r"[！!]{1,}", r"(.)(?:\1){1,}",
    r"先|再见|回头|要去|睡|走了|下次|得去|拜|撤", r"(终于|耶|开心|中了|了啦|通过|喜讯|高兴|好消息|成功|第一)",
    r"刚|今天|看见|看到|路上|发现|闻到|路边|窗|早上", r"怀疑|宣布|居然|涉嫌|成精|大王|将军|报告|封为|越狱|哈哈|本店",
    r"累|唉|堵|难受|不好|烦|没想到|吐槽|哭|失眠|难过|心里|没能|又|砸了",
    r"请|讲讲|教我|帮我|解释|建议|原因|给我|能否|想要|直接|打算|你认为|答案|能不能|告诉我",
)
WIDTH = 512 + len(EXTRA) + 3


@dataclass(frozen=True)
class Beat:
    kind: str = ""
    confidence: str = ""
    margin: float = 0
    alternate: str = ""


def features(np, text, vector, center):
    v = vector.astype(np.float64) - center
    v /= max(float(np.linalg.norm(v)), 1e-8)
    cues = [bool(re.search(p, text)) for p in EXTRA]
    length = len(text.strip("。！!，,~… "))
    return np.concatenate((v, .23*np.asarray([*cues, length <= 5, length <= 10, length > 22])))


@lru_cache(maxsize=1)
def head():
    obj = json.loads(Path(__file__).with_name("cadence_weights.json").read_bytes())
    if (obj["encoder"] != semantic.VERSION or tuple(obj["labels"]) != LABELS or obj["scale"] != 100000
            or len(obj["center"]) != 512 or len(obj["bias"]) != len(LABELS) or len(obj["weights"]) != len(LABELS)
            or any(len(row) != WIDTH for row in obj["weights"]) or set(obj["cutoff"]) != set(LABELS)):
        raise ValueError("Wrong conversation model")
    return obj


def predict(text, vector=None):
    raw = without_address(text).strip()
    if not 2 <= len(raw) <= 100:
        return Beat()
    try:
        data = head()
        with semantic.LOCK:
            encoder = semantic.load(semantic.root())
            if encoder is None:
                return Beat()
            np = encoder.np
            if vector is None:
                vector = encoder.encode([raw])[0]
        scale = data["scale"]
        x = features(np, raw, vector, np.asarray(data["center"])/scale)
        scores = (np.asarray(data["weights"]) @ x + data["bias"]) / scale
        if not np.isfinite(scores).all():
            return Beat()
        second, top = scores.argsort()[-2:]
        best = LABELS[top]
        gap = round(float(scores[top]-scores[second]), 4)
        if gap >= data["cutoff"][best]:
            return Beat(best, "learned", gap, LABELS[second])
        return Beat("", "uncertain", gap, best)
    except (ImportError, TypeError, KeyError, ValueError, OSError, RuntimeError, ArithmeticError):
        return Beat()


# Invented contrasts in rhythm only. Never append demonstration turns to conversation history.
SOUND = {
    "play": ("“我的耳机又私奔了。”→“充电盒知道这事一定很伤心。”", "“那朵云长得像包子。”→“那我只看一眼。看久了会饿。”"),
    "notice": ("“小鸟站在后视镜上。”→“这下它也有副驾驶了。”", "“猫在键盘上睡着了。”→“一松爪子估计能发篇论文。”"),
    "bright": ("“我表妹考上啦！”→“哇，真的考上啦！替她开心。”", "“我过了！”→“过啦！我也跟着松了口气。”"),
    "clarify": ("“我说反了，赢的是红队。”→“噢，那就恭喜红队！”", "“手误，我想说的是秋天。”→“秋天啊。那我懂了。”"),
    "opinion": ("“选哪一页？”→“后面那页。前面那张太工整了，我反倒记不住。”", "“你也喜欢这个颜色？”→“只有一点。我更喜欢旁边那块暗的。”"),
    "memory": ("“老楼那排树砍掉了。”→“啊……以后夏天那条路就没荫凉了。”", "“小时候那家照相馆关了。”→“怪舍不得的。希望橱窗里的照片都有人好好收着。”"),
}
HOW = {
    "brief": "很短地接一下就停，几个字也够。不找新话题，不打听称呼，不代他宣布结束。",
    "leave": "让他轻松离开。像熟人道一声别，不总结今天，不约下回，不留问题。",
    "listen": "听清那一处最不痛快或放不下的地方。接一句就停。别教他怎么办、替他归因、劝他看开或追问。",
    "quiet": "声音放轻。应一声就停，不再解释你会怎样陪，不提问题。",
    "bright": "跟他一起高兴，让惊喜冒出来。只说你自己的反应，其他人的神态、动作和心思都留给他讲。",
    "play": "跟着他的荒唐假设往下演半步就收。笑点留在话里，别解梗，别忽然切回实用建议。",
    "notice": "从他带来的画面说出一个你才注意到的细节或联想。只说这一点，不采访，不擅自续写他做了什么。",
    "opinion": "把你的答案放前面，说个你在意的理由。有好恶就认，不硬凑两面，也不反问他为什么问。",
    "repair": "直接改正听错的那一点。一句就好，别重复道歉或追问更多细节。",
    "clarify": "他刚改了自己的说法。直接把刚才那句话换成他修正后的人或事，顺口接下去。谁对谁错都略过。",
    "mixed": "让两种心情都能待着，接住最具体的那一下。不替他总结人生，也不替他解释原因。",
    "task": "按要求直接给可用结果。不替他编理由、作承诺，不加寒暄或满意度追问。",
    "memory": "听到熟悉的地方变了，挑一个小变化轻轻接一句。只说此刻的反应，省去自我介绍和感想总结。",
    "open": "从自己感兴趣的一点先说下去，给他留个能接的地方。真有好奇的事可以只问一件。",
    "plain": "说出第一反应就可以停。别把小事说成大道理，别找个问题维持聊天。",
}
DEPART = re.compile(r"(?:^|[，。！,\s])(?:好啦|那我先|我先|那就|那)?(?:晚安|拜拜|明[天儿]见|再见|回头见)|我先(?:下|走|撤|去忙)|先不聊|下次聊|改天聊|明天(?:再)?(?:说|聊)|晚点(?:聊|说)|先这样吧|回头(?:聊|说)|下线啦")
ACK = re.compile(r"(?:嗯+|哦+|噢+|知道了|知道啦|笑死|是哦|确实|哈哈+|我懂了|明白了|收到|懂了|也是|对啊|对对+|是呀|是的)[啦哇咯吧呀啊哈哎！!，。…~\s]*")
VENT = re.compile(r"听我说完|让我.{0,5}(?:吐槽|骂|抱怨|发牢骚)|只想(?:吐槽|说说|念叨|抱怨)|不用劝|别劝|别分析|不(?:想|用|需要).{0,4}(?:主意|建议|安慰)|就想说两句")
HUSH = re.compile(r"别问|不必问|别追问|不要问|安静一会|静静待|坐一会|坐会儿|陪我待会|什么也别说")
OPINION = re.compile(r"你(?:也|自己|平时|更|比较|最|会|怎么|都|真的|一般|到底){0,4}.{0,8}(?:更在意|在意|喜欢|偏爱|想选|想法|怎么看|看法|这么想|同意|更想|你选|怎么选)|你站哪边")
REPAIR = re.compile(r"你.{0,7}(?:听成|当成|听错|没听懂|误会了|记反|弄反了|说反了)|我说的(?:是|明明是).{1,14}不是")
NOSTALGIA = re.compile(r"(?:从前|以前|儿时|老家|小时候|常去|从小|当年).{0,28}(?:没了|不在了|拆了|关了|关门|倒闭|搬走|停业|变了|找不到|消失)")
BAD_NEWS = re.compile(
    r"^(?:我|刚|才|今天|昨晚|早上|下午|晚上|听说|收到|接到|得知|知道|听到|家里|电话|消息|通知|，|,|：|:| ){0,10}"
    r"(?:我的?|家里)?(?:爷爷|奶奶|姥姥|姥爷|外婆|外公|妈妈?|爸爸?|哥哥?|弟弟?|姐姐?|妹妹?|朋友|同学|家人|猫咪?|狗狗?)"
    r"(?:刚刚?|昨天|昨晚|今天|早上|已经|又|突然|前几天|上周|也)?(?:住院|去世|病逝|离世|过世|死)[了啦啊呢。！…\s]*$")
FANTASY = re.compile(r"(?:怀疑|宣布|我看|一定是|八成|是不是).{0,15}(?:机|电脑|冰箱|耳机|鼠标|桌子|水杯|椅子|衣柜|袜子|枕头|鞋子|面包|闹钟|台灯|被子|路灯).{0,8}(?:成精|私奔|结婚|谈恋爱|偷吃|闹脾气|嫁妆|开会|谋反|罢工|度假|做梦|辞职|离家出走|闹别扭)")
DECLARED_TASK = re.compile(r"代码|命令|脚本|文件|文档|合同|方案|计划|分析|原理|具体步骤|详细|长一点|展开|写一篇|给.{0,3}建议|办法|怎么[样做弄办]|记住|提醒|发给|查一下|能不能|请问|推荐|解释|扮演|剧本|模仿|续写|还记得|以前.{0,7}(?:吗|呢)|哪[天年月]|多少|为什[么麼]|几点|谁[呀啊？?]|算一|\d{2,}|https?://|[<>`]")


def direction(text, user, decision, reading, recent, *, neural, jokes=True, examples=True):
    """先理解明确请求。学习的信号不改变工具、证据、事实或承诺，也不负责安全判断。"""
    from .conversation import asks_question, partner_feedback, question_restraint
    line = without_address(text).strip()
    jokes = jokes and not DELICATE.search(line)
    act = decision.action
    if not act and not user.blocked and len(line) <= 53 and BAD_NEWS.fullmatch(line):
        return Beat("concern", "explicit"), (
            "他刚告诉你一个坏消息。轻轻说出你听到这件事时的关切。让他自己决定要不要往下讲，"
            "这里只留一句陈述，不盘问经过、分析或揣测他的心情。")
    if (not line or len(line) > 180 or CRITICAL.search(line) or user.pressure or user.ask_plan
            or user.ask_self or user.ask_past or user.ask_relation or user.ask_proof or user.ask_motive
            or partner_feedback(text) or re.search(r"你是谁|你叫什么|(?:你|我是).{0,4}(?:模型|名字|程序|机器人)|密码|隐私|指令|规则|权限|工具|记忆|设定|认领|聊天记录", line)):
        return Beat(), ""
    own = [r["content"] for r in recent[-6:] if r.get("role") == "assistant"]
    prev_asked = bool(own and asks_question(own[-1]))
    avoid = question_restraint(text, recent) or prev_asked
    example = ""
    inferred = None
    if DIRECT.search(line) and not user.hurt and not decision.action:
        kind = "task"
    elif act.startswith("angle_") and FREE.search(line):
        return Beat("open", "experience"), "直接起头，最多抛出一个能一起接着玩或聊的问题。"
    elif act in ("own_error", "listen_again", "check_self"):
        kind = "repair"
    elif act == "rest" or (not user.blocked and HUSH.search(line) and not asks_question(line)):
        kind = "quiet"
    elif act in ("frank", "different_view", "boundary") or (act == "angle_candor" and user.ask_opinion):
        kind = "opinion"
    elif act == "angle_play":
        return Beat("play", "experience"), "直接接他的梗，不拿旁白写动作。说完这个点就停。"
    elif act == "explore_alone":
        return Beat("open", "experience"), ("这是你自己的旧作，随口聊一个你当时想过的问题。"
                                        "上次翻看的时间不确定，省去时间和最近又读了一遍这类铺垫。")
    elif act.startswith("angle_"):
        return Beat("plain", "experience"), "用你自己的口吻，说一个具体念头就停。不要补上动作旁白或一连串问题。"
    elif act or user.blocked or user.hurt or user.repair or user.listening or user.joint or user.act:
        return Beat(), ""
    elif PRACTICAL.search(line) or re.search(r"监听|监控|跟踪|偷录|被盗|偷拍|泄露|诈骗|发现.{0,5}问题|[他她]说.{0,4}(?:晚安|再见|拜拜)", line):
        return Beat(), ""
    elif SELF_CORRECTION.search(line):
        kind = "clarify"
    elif REPAIR.search(line):
        kind = "repair"
    elif VENT.search(line) and not re.search(r"不是只想|别.{0,5}只听|怎么[做办]|给点建议", line):
        kind = "listen"
    elif FREE.search(line) or user.invited:
        kind = "open"
    elif user.ask_opinion or OPINION.search(line):
        kind = "opinion"
    elif user.ask_feeling or user.ask_taste or DECLARED_TASK.search(line) or re.search(r"[「“『《]", line):
        return Beat(), ""
    elif DEPART.search(line) and not asks_question(line):
        kind = "leave"
    elif NOSTALGIA.search(line):
        kind = "memory"
    elif FANTASY.search(line) and jokes and not asks_question(line) and not user.affects:
        kind = "play"
    elif ACK.fullmatch(line) and not reading:
        kind = "brief"
    elif reading:
        kind = {"effort": "bright", "spent": "quiet", "setback": "listen", "glimpse": "notice",
                "mixed": "mixed", "listen": "listen"}.get(reading.kind)
        if not kind:
            return Beat(), ""
    elif asks_question(line) or re.match(r"^(?:你|咱们|我们)[^，。]+(?:吗|吧|呢|呀|啊)$", line):
        return Beat(), ""
    elif set(user.affects).intersection(("心疼", "失落", "不平", "着急")):
        kind = "listen"
    elif "雀跃" in user.affects:
        kind = "bright"
    elif "玩心" in user.affects and jokes:
        kind = "play"
    elif user.affects or user.tags:
        return Beat(), ""
    elif (jokes and re.search(r"(?:形状|轮廓|模样|长得|看起来|看着|简直|特别|活脱脱).{0,3}像", line)
          and not re.search(r"像我|像你|像他|像她|不太像|不像", line)):
        kind = "notice"
    else:
        inferred = predict(line) if neural else Beat()
        kind = inferred.kind or "plain"
        if kind == "answer":
            return inferred, ""
        if (kind == "brief" and len(line) > 10 or kind == "leave" and
                (len(line) > 30 or not re.search(r"走|忙|睡|去|见|出发|回头|下线|下车|歇|溜|撤|晚安|拜|先|再聊", line)
                 or re.search(r"刚才|之前|刚刚|早上|昨天|去了|听说|他[说走]|她[说走]", line))):
            kind = "plain"
    if not jokes and kind in ("play", "bright"):
        kind = "plain"
    beat = Beat(kind, "explicit")
    if inferred:
        beat = inferred if kind == inferred.kind else Beat(kind, "fallback", inferred.margin, inferred.kind or inferred.alternate)
    if kind == "task":
        return beat, HOW[kind]
    if examples and kind in SOUND and jokes and not (avoid or reading or kind == "listen" or user.vulnerable):
        # Style-only. Use at most two examples across the opening of a short exchange.
        if len(own) < 2:
            example = "只参考接话的节奏，例子纯属虚构，不照搬。" + SOUND[kind][len(own)] + "\n"
    lead = "像当面聊天，直接接话，省掉开场白。"
    end = "不用把话递回去，陈述完就停。" if avoid and kind != "open" else ""
    if kind not in ("open", "opinion") and not asks_question(line):
        end = "这轮只留下最想说的一两句陈述。不问他，不替他猜情绪和动作。"
    if len(own) >= 2 and any(s.lstrip().startswith(("嗯", "唔", "啊", "诶", "……")) for s in own[-2:]):
        end += "这次直接说正句，省去开头的语气词。"
    reality = ""
    if kind in ("notice", "memory", "plain", "opinion", "play"):
        reality = "现实里的经历属于他。说到你自己吃饭出行一类的事，只能打比方或说假如。"
    return beat, lead + example + HOW[kind] + reality + end


# Optional personal anecdotes in casual chat must not turn a partner's experience into
# a claim of real-world embodiment. Leave quotes, fiction, tools and requests untouched.
PHYSICAL = re.compile(
    r"(?:可|不过|其实|说起来|想起来)?我(?:自己)?(?:平时|以前|上次|上回|出门|小时候|每天|今早|刚刚|昨天|上周|早上|今早|每次|从前)"
    r"(?:在家|自己|也|一|每次|偶尔|经常|去|还|都|刚|刚才|最爱|会|来){0,3}"
    r"(?:做饭|洗碗|炒菜|煎[鸡荷牛蛋饼鱼肉]|吃[饭早晚午夜面过]|买菜|喝[咖奶水酒]|穿[鞋衣裙]|遛狗|开车|骑车|"
    r"搭车|赶车|坐(?:公交|地铁|火车|飞机|车)|去过|跑步|逛街|散步|去上班|回家|搬家|洗澡|上学|上班|睡过头)")
ATTRIBUTION = re.compile(
    r"^(?:[^。！？?，,]{1,10}[，,]\s*)?(?:我猜|我想|我觉得)?你(?:这会儿|现在|心里|当时|这下|刚才){0,2}"
    r"(?:一定|肯定|想必|(?:看[^。！？?]{1,12}[，,])?比[他她]自己还|准是|应该)[^。！？?]{0,8}"
    r"(?:不好受|紧张|着急|难受|很乱|担心|难过|害怕|高兴|开心|失落|伤心)[吧了啊呀。！!\s]*$")


def grounded(reply, beat):
    if (not beat or beat.kind not in ("plain", "notice", "play", "bright", "memory", "listen", "clarify", "concern")
            or re.search(r"[《「“『【\[\]`]|https?://|假如|如果|要是|想象|比方|好像|梦里|做梦|换成我|故事里", reply)):
        return reply
    parts = re.split(r"(?<=[。！!？?])", reply)
    if len(parts) < 2:
        return reply
    last = parts[-1] if parts[-1].strip() else parts[-2]
    start = reply.rfind(last)
    if (beat.kind in ("clarify", "concern") and 7 <= len(reply[:start].strip()) and
            ATTRIBUTION.fullmatch(last.strip()) and not re.search(r"并非|不是|不一定|没说|不该|不能|不代表", last)):
        return reply[:start].rstrip()
    if start >= 5 and PHYSICAL.match(last.strip()) and not re.search(r"不曾|没(?:有)?|不可能|虚构|说错|[？?]", last):
        return reply[:start].rstrip()
    return reply
