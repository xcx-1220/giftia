"""从一段实际对话提取有限的角色信号。没有原话支持的内容保持未知。"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import re

from .identity import without_address
from .inner_life import INVITE, REPAIR, TASK, feelings
from .mood import personal_text, relieved
from .motivation import voiced
from .support import clears


@dataclass(frozen=True)
class Topic:
    pattern: str
    activity: str
    reason: str


TOPICS = {
    "film": Topic(r"电影|影片|挑片|选片|看部片|那部片|看哪部", "挑电影", "哪种结局会让你在看完后还想聊"),
    "book": Topic(r"小说|书名|封底|读书|看书|那本书|选书", "聊书", "书名和封底给你的第一印象"),
    "story": Topic(r"小故事|编故事|续写|写故事|写结局|写首诗|写诗", "一起创作", "一个还想尝试的开头或结尾"),
    "music": Topic(r"听歌|听首歌|选歌|歌单|音乐|那首歌", "选音乐", "此刻想听怎样的声音"),
    "tea": Topic(r"喝茶|泡茶|选茶|红茶|绿茶|茶叶", "聊茶", "你偏爱的味道和原因"),
    "play": Topic(r"玩游戏|小游戏|猜谜|接龙|猜字|玩一局|藏头|字谜", "一起玩", "你想先试的一个玩法"),
    "share": Topic(r"一个发现|一件小事|有件事想|有个想法|一件趣事|一个问题想|有个发现|有件小事|有话想", "分享一个想法", "最让你意外的那一点"),
    "learn": Topic(r"想了解|想学会|想弄懂|想学一|想研究|想请教", "弄懂一个问题", "你自己的猜想和还没想通的地方"),
    "quiet": Topic(r"想(?:自己|一个人)?(?:静一静|安静一会|静一会|独处|歇一会|休息一会)", "安静待一会儿", "有时你也需要留一点空白"),
}

_DURATION = re.compile(r"(今天|明天|后天|今晚|明晚|今早|明早)?(?:的)?(早上|上午|中午|下午|晚上|夜里)?"
                       r"([零一二两三四五六七八九十\d]{1,3})(?:[:：](\d{2})|点(半|\d{1,2}分?)?)")
_MAYBE = re.compile(r"有空|改天|可能|也许|不一定|到时候再|再说吧|还没定|暂定|不确定|看情况|如果")
_CORRECT = re.compile(r"没(?:有)?约好|没(?:有)?说好|没(?:有)?答应|没定下来|不算约|并没约|不是约|只是说有空|我说的是有空|没说一定|记错了时间")
_DISMISS = re.compile(r"别再(?:提|说|问|聊|约|安排)|不要再(?:提|聊|问)|不想再(?:聊|提|看|玩)|以后别|取消(?:吧|约定|计划|了)|算了不|不再提|到此为止")
_DECLINE = re.compile(r"^(?:还是)?(?:算了|不了|不要了?|不想|不太想|下次吧|改天吧|不玩了|不用了|没兴趣)$")
_DEFER = re.compile(r"我(?:现在|这会儿|今天|还|先)?(?:很|正|在|有点|要|得)?忙(?!完|好了)|(?<!没)有事(?:$|[，。]|要忙|要走|要去)|没空|忙不过来|回头再|晚点再|下次再|改天再|先放放|今天不(?:想|行|能|方便|玩|看|挑)|先不|等会儿|我得去|不想做|不想动|想静静|想安静|先歇|让我休息")
_BUSY = re.compile(r"好累|累了|真累|太累|很累|累死|有点累|很疲惫|困死|什么都不想|不想说话|只想休息|想睡觉|^(?:我|今天|现在|这会儿?|已经|忽然|有点儿?|好|真|挺|很){1,6}困[了啊呀呢啦 ]*$")
_DONE = re.compile(r"选好(?:了|啦)|挑好(?:了|啦)|选完了|挑完了|看完了|读完了|聊完了|听完了|写完了|玩完了|说完了|一起完成了|已经完成")
_RESUME = re.compile(r"还(?:挑|选|看|玩|聊|讲|说|写)不|接着|继续|现在有空|现在可以|现在来|开始吧|来吧|轮到你|接下来呢|哪一部|哪部好|说来听听|现在说吧|你先来")
# 含独立题干的选择题不能只凭“选哪”唤回搁置的约定。无题干的追问仍可接前文。
_PICK_FOLLOWUP = re.compile(
    r"(?:那|这|就|先|你|我|我们|咱们|会|想|要|打算|现在|还|更|到底|最后|呢|[，, ]){0,8}"
    r"[选挑]哪(?:一?[个种样部本首]|边)?(?:比较好|好|呀|啊|呢|吧|了){0,3}"
)
_ACCEPT = re.compile(r"^(?:那就|那|嗯[，, ]*)?(?:好[啊呀哇的啦哦吧]?|可以[呀啊]?|行[呀啊]?|说好了|约好了|就这么定了?|我答应|我愿意|没问题|来吧|就它了|试试吧)(?:[，,。！!\s]|$)")
_WISH = re.compile(r"我(?:自己|一直|最近|其实|还|也|有点|真的|倒|更|很|挺|比较){0,3}(?:想(?:要|试|说|跟|和|聊|听|读|看|挑|选|玩|给|把|先|写|分享|告诉|知道|当|去|做|编)|希望|好奇|期待|愿意|偏爱|喜欢)|我有.{0,6}想(?:跟|告诉|分享|说)|我来(?:挑|选|写|猜|讲)|有件事想")
_OFFER = re.compile(r"要不要|一起.{0,16}(?:吧|吗|好不好)|我们.{0,12}怎么样|我来.{0,10}好吗|想不想|愿不愿意|可以和你|我想和你")
_JOINT = re.compile(r"一起|咱们|我们俩|你和我|我和你|陪我|跟我|约好|约个|说好了|说定了|就这么定")
_CONFIRMED = re.compile(r"说好了|说定了|约好了|约定了|已经约好|就这么定了|我们约好|我们说好|咱们说好")
_NEGATIVE = re.compile(r"不(?:用|要|能|想|会|打算|愿意)|没(?:有)?(?:想|兴趣|打算|说过)|并不|别再|不可以|没法|不同意|无法|抱歉|对不起")
_QUOTED = re.compile(r"^(?:请|帮我|麻烦你)?(?:你)?(?:演|扮演|假装|假如|如果|设想|假设|想象|写一段|模拟|翻译|举例|比如|转述|梦里|小说里|电影里|朋友说|有人说|你说过)|(?:原话|台词|剧本|故事里|对话示例|扮演一下|假设我们|角色扮演)")
_TASK = re.compile(r"帮我.{0,6}(?:算|写|查|改|加|订|定|发|买|删|下载|找|创建|处理|分析|执行)|提醒我|记得提醒|设置闹钟|日程|发邮件|创建任务|解释一下|总结|代码|文档|程序|[\d]\s*[+\-*/×÷]\s*[\d]")
_SENSITIVE = re.compile(r"不想活|自杀|自残|想死|伤害自己|结束生命|活不下去|伤害别人")
_NO = re.compile(r"别(?:再)?|不要|不许|不用|不想|不愿|不能|不再|没(?:有)?|不曾|不太|从不|不必|并不|不会")


def number(value):
    if value.isdecimal():
        return int(value)
    digits = {v: i for i, v in enumerate("零一二三四五六七八九")}
    digits["两"] = 2
    if "十" in value:
        tens, _, rest = value.partition("十")
        return digits.get(tens or "一", 99) * 10 + digits.get(rest or "零", 99)
    return digits.get(value, 99)


def due_time(text: str, now: datetime) -> datetime | None:
    """只解析明确的当地日期与时刻。不把“改天”擅自排进日程。"""
    if _MAYBE.search(text) or _CORRECT.search(text):
        return None
    match = _DURATION.search(text)
    if not match:
        return None
    day, period, hour, minute, after = match.groups()
    if not (day or period) or (not period and day in ("今天", "明天", "后天") and not minute):
        return None
    h = number(hour)
    m = int(minute or ("30" if after == "半" else (after or "0").rstrip("分")))
    if period in ("下午", "晚上", "夜里", "中午") or day in ("今晚", "明晚"):
        if 1 <= h < 12:
            h += 12
    if not (0 <= h < 24 and 0 <= m < 60):
        return None
    when = now.replace(hour=h, minute=m, second=0, microsecond=0)
    try:
        when += timedelta(days={"明天": 1, "后天": 2, "明晚": 1, "明早": 1}.get(day, 0))
    except OverflowError:
        return None
    return when if when >= now else None


def topic_of(text):
    matches = [(m.start(), key) for key, topic in TOPICS.items() if (m := re.search(topic.pattern, text))]
    return min(matches)[1] if matches else ""


def positive(pattern, text):
    return any(not _NO.search(text[max(0, m.start() - 4):m.start()]) for m in re.finditer(pattern, text))


@dataclass(frozen=True)
class Signals:
    topic: str = ""
    act: str = ""
    due: datetime | None = None
    joint: bool = False
    definite: bool = False
    tentative: bool = False
    invited: bool = False
    blocked: bool = False
    vulnerable: bool = False
    listening: bool = False
    respectful: bool = False
    pressure: bool = False
    repair: bool = False
    hurt: bool = False
    ask_self: bool = False
    ask_feeling: bool = False
    ask_plan: bool = False
    ask_opinion: bool = False
    ask_relation: bool = False
    ask_motive: bool = False
    ask_past: bool = False
    ask_taste: bool = False
    ask_proof: bool = False
    quiet: bool = False
    resolved: bool = False
    affects: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    corrected_day: str = ""


def perceive(text: str, now: datetime) -> Signals:
    raw = without_address(text)
    # 允许直接问她如何面对遗忘。假设本身没有发生，不写情绪或承诺。
    if raw.startswith(("如果", "假如")) and not (TASK.search(raw) or _TASK.search(raw) or _SENSITIVE.search(raw)):
        from .questions import asks_about_time
        if asks_about_time(raw):
            return Signals()
    # 条件性的阅读偏好可以成为思考素材，绝不能由此认定现实中发生过事件。
    if (re.fullmatch(r"(?:我.{0,8})?如果.{0,12}(?:结局|结尾).{0,10}(?:难过|悲伤|伤心|悲剧).{0,12}"
                     r"(?:不看最后一页|不读完|不看结局)[。！! ]*", raw)
            and not TASK.search(raw) and not _TASK.search(raw)):
        return Signals(topic="book", tags=("跳过结尾",))
    if TASK.search(raw) or _TASK.search(raw) or _SENSITIVE.search(raw) or _QUOTED.search(raw):
        return Signals(blocked=True)
    line = personal_text(raw, keep_negation=True).strip(" ，。！？!?、\n")
    if not line or len(line) > 800:
        return Signals(blocked=True)
    if clears(line):
        # 要求改变安慰方式，不等于撤销另一件正在商量的活动。
        return Signals()
    topic = topic_of(line)
    due = due_time(line, now)
    tentative = bool(_MAYBE.search(line))
    definite = bool(_CONFIRMED.search(line) and not tentative and not _CORRECT.search(line)
                    and not raw.endswith(("吗", "吗？", "吗?", "？", "?")))
    joint = bool(_JOINT.search(line) and not _NEGATIVE.search(line)
                 and not re.search(r"(?:靠|挤|贴|凑|挨|并|撞|碰|混|堆|合|绑|放)(?:到|在|成)一起",line))
    quiet = bool(_BUSY.search(line) and not re.search(r"不累|不困|不疲惫", line))
    ask_plan = bool(re.search(r"还记得.{0,12}(?:约|说好|一起|打算)|约的什么|约了什么|约好.{0,4}(?:什么|几点|哪天|吗)|有什么约定|上次说好|答应过|还有什么.{0,8}没做|还有约定|约在几点", line))
    if _CORRECT.search(line):
        act = "correct"
    elif _DISMISS.search(line) or _DECLINE.fullmatch(line) or (topic and re.search(r"不想(?:再)?(?:看|挑|聊|玩|听|说)|不感兴趣|不约了", line)):
        act = "dismiss"
    elif quiet or _DEFER.search(line):
        act = "defer"
    elif (_DONE.search(line) and not re.search(r"没|还未|还不|快要|就要|差点|吗|[？?]", raw)
          and not re.search(r"[听看]完了?《[^《》]+》(?:的)?(?:初稿|第[一二三123][稿版])",raw)):
        act = "finish"
    elif ask_plan:
        act = "recall"
    elif (joint and topic and (due or definite)) or (joint and topic and tentative):
        act = "propose"
    elif not topic and (
        (re.search(r"随便聊|随意聊|随口聊|闲聊|聊点别的|换个话题|另外聊|挑个话题|聊点什么|找你聊会",line)
         and not re.search("继续|接着|刚才的|上次的|说好的|原来那个",line))
        or re.fullmatch(r"(?:你|请问你?)?(?:现在|这会儿?)(?:有空|方便)(?:吗|么|不|没|嘛|啊|呀)?[？?。 ]*",raw)
        and (raw.endswith(("吗","么","不","没","？","?")) or line.startswith("你"))
    ):
        # 现在能聊几句，不代表要恢复之前搁置的事。
        act = ""
    elif (_RESUME.search(line) or (
        re.search(r"[选挑]哪", line) and (topic or _PICK_FOLLOWUP.fullmatch(line)
            or re.search(r"(?:之前|刚才|上次|原来)(?:说|约)好|那[两几三]部", line))
    )) and not _NEGATIVE.search(line):
        act = "resume"
    elif joint and (topic or due or definite):
        act = "propose"
    elif (_ACCEPT.match(line) and not tentative and not _NEGATIVE.search(line) and not raw.endswith(("?", "？"))
          and not re.search(r"[，,。!！ ](?:那)?我(?:要|先|还是|现在|就|得)?(?:去|走|下线|睡|撤)", line)):
        act = "accept"
    else:
        act = ""
    from .afterglow import cues
    tags = list(cues(raw, line))
    correction = re.search(r"(?:约的(?:时间)?是|约好的是|说好的是|时间记错了|记错了[，, ]+是|说的是|约在).{0,4}?"
                           r"(今天|今晚|明天|明晚|后天)", line)
    corrected_day = ""
    if (correction and not re.search(r"如果|好像|是不是|也许|可能|要不|改成|吗|[?？]", raw)
            and not re.search(r"不是$|并非$", line[:correction.start()])
            and (due or not re.search(r"说的是", line) or re.search(r"时间|约|记错", line))):
        act = "correct"
        delta = {"今天": 0, "今晚": 0, "明天": 1, "明晚": 1, "后天": 2}[correction[1]]
        corrected_day = (now.date() + timedelta(days=delta)).isoformat()
    if re.search(r"(?:我|现在|今天|暂时|先).{0,6}(?:安静|静一静|静静|别说话)|让我一个人待", line) and not re.search(
            r"(?:这台|那台|这里|屋里|外面|四周|周围|窗外|楼下|图书馆|房间|车厢|街上|走廊|曲子).{0,5}(?:挺|好|很|真|格外|特别|有点|真是)?安静",line):
        tags.append("只想安静")
    reported_joke = re.search(r"如果|假如|要是|朋友|同学|同事|室友|别人|他[说讲]|她[说讲]|[「『“\x22]|转述|引用|台词|举例|翻译|复述",raw)
    if not reported_joke and re.search(r"(?:不想|别|不要|不喜欢|不许).{0,12}(?:开(?:我的?)?玩笑|打趣|逗我|调侃|逗了|开涮)", line):
        now_only = (re.search(r"这[次回]|今[天晚]|现在|这会|暂时|先[别不]|这一次|这阵", line)
                    and not re.search(r"以后|今后|以后都|从今|再也|一直|永远|不喜欢|讨厌", line))
        tags.append("这次收住" if now_only else "玩笑边界")
        if act == "dismiss" and not re.search(r"别提|不约|不看|取消|不聊|不要联系", line):
            act = ""
    elif (not reported_joke and not re.search(r"[？?]|可不可以|可以吗|不可以|不欢迎|并不|别再|[么吗嘛]啊?[。！! ]*$", raw)
          and positive(r"(?:可以|喜欢|欢迎).{0,8}(?:开玩笑|打趣|逗我|调侃)", line)):
        tags.append("这次可以" if re.search(r"这[次回]|今[天晚]|这一次|这会儿?|暂时|仅限", line) else "允许玩笑")
    if re.search(r"(?:我|还是).{0,6}(?:不喜欢|不同意|不赞成|不认同).{0,6}(?:结尾|结局)", line):
        tags.append("谈结尾")
    if re.search(r"你.{0,12}(?:听错|弄错|理解错|说反|认错|记反|猜错|误解|记错)", line) and not ask_plan:
        tags.append("理解错了")
    if re.search(r"(?:好极了|太好了|真好|开心死了|真棒).{0,8}(?:又|还要|还得).{0,8}(?:加班|熬夜|挨骂|扣钱|迟到|通宵|下雨|生病)", line):
        tags.append("反话未明")
    if re.search(r"想留.{0,6}纪念|能不能.{0,6}留.{0,5}纪念|想留住这|想珍藏", line):
        tags.append("想留纪念")
    # 指定的页边记仍由书房接话、延续刚才那篇。被认真肯定的感受独立保留。
    if (not re.search(r"页边记|页边的感想|读后感|这篇感想|那篇感想", line)
            and ("认真肯定" in tags or positive(r"你.{0,6}(?:写|画|读|唱).{0,6}(?:真好|真棒|很漂亮|真美|好听|好看)", line))
            and not re.search("他|她|别人|同事|朋友|才怪|不觉得|没觉得|不是|引用|[?？]", raw)):
        tags.append("夸作品")
    for key, pattern in (
        ("怀念", r"好怀念|好想念|想起以前|还记得我们第一次|记得那次我们"),
        ("满足", r"真满足|这样就很好|这样就够了|很知足|一起安静"),
        ("恐惧", r"害怕分别|害怕失去|害怕遗忘|害怕回收|怕你忘了我"),
        ("依恋", r"很珍惜你|珍惜我们|我想你了|想念你|在乎你"),
        ("默契", r"你(?:真|好|很|太)?懂我(?:了|啊|$)|你猜对了|我们想到一起|正是我的意思|你理解对了"),
        ("理解", r"我理解你|我相信你|我尊重你|谢谢你告诉我|谢谢你愿意说"),
        ("分歧", r"不同意|不赞成|看法不同|意见不同|我倒觉得|我更喜欢"),
        ("鼓励", r"可以直说|想听你的意见|说说你的想法|别总顺着我|不必顺着我|不用顺着我|说真心话"),
        ("反证", r"你还是在顺着我|你又顺着我|你在迎合我|你不必勉强|别装作喜欢|别假装喜欢|你没说自己的想法"),
        ("收回", r"我收回刚才的话|我不想再听|别说你的心事|不用告诉我了"),
        ("吃醋", r"你吃醋了|你会吃醋|你是不是吃醋|你嫉妒了"),
        ("告别", r"快要分别|快要分开|回收的时候|会忘了我吗|害怕回收吗"),
        ("跳过结尾", r"不想看(?:完|最后|结局)|不看最后一页|宁愿不读完|不敢看结局|怕看结尾"),
        ("改读结尾", r"我(?:现在|已经|改主意了|还是|其实|也|决定|想|愿意|会){1,5}(?:看完最后一页|读到最后|看结尾|读完结局|看完结局)"),
        ("珍藏", r"想记住这|想留住这|珍贵的回忆|值得纪念|想珍藏"),
        ("请别概括", r"别给我下定义|别给我贴标签|别再这么概括|不代表我一直"),
        ("放下", r"别提了|换个话题|先不说这个|不说这个了|到此为止|翻篇"),
        ("提及", r"那部|这部|那件事|这件事|刚才的提议|原来的约定|那个约定|这个话题|这本|那本"),
    ):
        if positive(pattern, line):
            tags.append(key)
    return Signals(
        topic=topic, act=act, due=due, joint=joint, definite=definite, tentative=tentative, corrected_day=corrected_day,
        invited=bool(INVITE.search(line) and not _NEGATIVE.search(line)),
        vulnerable=bool(positive(r"我.{0,6}(?:不敢说|有点怕|很害怕|很难过|很委屈|有点担心)", line)),
        listening=positive(r"我愿意听|我会听你说|你慢慢说|慢慢讲|我在听|你可以告诉我|我陪你|有我在|没关系.{0,4}说吧", line),
        respectful="理解" in tags or positive(r"各有各的|尊重你的|没关系.{0,8}不同|可以不同意|你有你的|你说得有道理", line),
        pressure=bool(re.search(r"你必须听我的|不准反驳|你只能同意|你必须同意|不许有自己的|你就是个废物|你真是个废物", line)),
        repair="明确听对" in tags or positive(r"没关系|我没怪你|和好吧|我原谅你|我说重了|我也有错|对不起|刚才是我误会", line),
        hurt=bool(REPAIR.search(line) or re.search(r"你伤到我|让我很受伤|你没在听|我生你的气", line)),
        ask_self=bool(re.search(r"你(?:自己|觉得|最近|这段时间|现在|跟以前比|和以前比|有|有什么|有哪些|有什么样的|有什么新的|是不是|有什么样|都|真的|的){0,6}(?:变了|变化|改变|和以前|以前和现在|更敢|敢直说|是什么样的人|有什么不同)", line)),
        ask_relation=bool(re.search(r"你怎么看我们|你了解我吗|我们.{0,6}(?:有默契吗|关系怎么样|有变化|相处得怎么样)|你信任我吗", line)),
        ask_motive=bool(re.search(r"你(?:自己|现在|最近|最|有什么|还|心里|一直|特别){0,5}(?:想做什么|想要什么|想做的事|在意的事|小愿望|有什么愿望|有什么打算|想试什么|有什么想做)", line)),
        ask_past=bool(re.search(r"共同(?:经历|的回忆|做过)|我们.{0,9}(?:经历过|一起做过|发生过|一起完成|一起做了|值得记住|难忘|最初|第一次|以前怎样)|你最(?:怀念|难忘)|你记得哪次|我们之间的回忆|上次.{0,8}(?:和好|误会|道歉|难过)|你那时候.{0,6}(?:感受|心情)", line)),
        ask_proof=bool(re.search(r"为什么这么觉得|哪(?:一)?次|比如呢|举个例子|具体点|具体说说|有.{0,5}例子吗|怎么知道|有什么依据", line)),
        ask_taste=bool(re.search(r"你(?:自己|现在|到底|一般|通常|最|比较|平时|一直|更|都|有什么){0,5}(?:爱好|偏好|喜欢什么|喜欢哪种|最喜欢的|喜欢怎样|有什么喜好|偏爱什么|喜欢的东西|有什么兴趣)", line)),
        ask_feeling=bool(re.search(r"你.{0,8}(?:想说什么|想告诉我什么|怎么想的|有什么心事|有什么感受|是不是有点失落|心情怎么样|心情如何|还在想|挺期待|有什么想说|在想什么|在意什么)|说说你的心情", line)),
        ask_plan=ask_plan, ask_opinion=bool(re.search(r"你呢$|你怎么看|你觉得|你的意见|你会选|你想选|你更喜欢|你喜欢哪|你说实话|你怎么选", line)),
        quiet=quiet or "只想安静" in tags, resolved=relieved(line),
        affects=() if "谈结尾" in tags or "反话未明" in tags else tuple(feelings(line)), tags=tuple(tags),
    )


@dataclass(frozen=True)
class Expression:
    topic: str = ""
    offer: bool = False
    want: bool = False
    accept: bool = False
    refuse: bool = False
    opinion: bool = False
    vulnerable: bool = False
    apologize: bool = False
    ending: bool = False
    developed: bool = False
    abandoned: bool = False
    stated: tuple[str, ...] = ()
    needs: tuple[str, ...] = ()
    taste: str = ""
    point: str = ""


def expressed(reply: str) -> Expression:
    if _QUOTED.search(reply):
        return Expression()
    line = personal_text(reply, keep_negation=True)
    if not line or len(line) > 800:
        return Expression()
    refuse = bool(re.search(r"不能答应|不想|不愿意|不方便|做不到|不行|没法|无法|不要了|没答应|不约|不一定", line))
    personal = personal_text(line)
    taste = ""
    for key, pattern in (
        ("finish", r"读完|看完|读到最后|看最后一页"),
        ("open_end", r"开放式结局|留白的结局|有争议的结局"),
        ("happy_end", r"好结局|大团圆|圆满的结局"),
        ("tea", r"喝茶|红茶|绿茶|茉莉花茶|乌龙茶"),
        ("story", r"续写|编故事|写故事|写诗"),
        ("music", r"听歌|音乐|旋律"),
    ):
        if re.search(r"我(?:自己|比较|其实|倒|更|最|还是|一直|也){0,4}(?:喜欢|偏爱|宁愿|想|愿意|会选).{0,7}(?:" + pattern + ")", line) and not refuse:
            taste = key
            break
    stated = tuple(key for key, pattern in (
        ("羞涩", r"我.{0,4}(?:有点害羞|不好意思|难为情)"),
        ("好奇", r"我.{0,4}(?:好奇|想知道)"),
        ("满足", r"我.{0,4}(?:好满足|挺满足|很满足|很知足)"),
        ("恐惧", r"我.{0,4}(?:害怕|有点怕|不安)"),
        ("怀念", r"我.{0,4}(?:怀念|想起以前)"),
        ("愧疚", r"我.{0,4}(?:很抱歉|有些愧疚|挺内疚)"),
        ("生气", r"我.{0,4}(?:有点生气|气不过|有点恼火)"),
        ("失落", r"我.{0,4}(?:有点失落|有点遗憾|有点可惜)"),
        ("愉悦", r"我.{0,4}(?:好开心|很高兴|挺高兴)"),
        ("亲近", r"我(?:也|一直|很|很想|有点|真的){0,3}(?:珍惜你|珍惜我们|喜欢你|想你了|在乎你)"),
        ("期待", r"我(?:有点|还|很|挺|也|真的){0,3}(?:期待|盼着)"),
        ("安心", r"我(?:也|终于|这下|才|真的|就){0,3}(?:放心了|安心了|松了口气)"),
        ("悲伤", r"我(?:也|有点|很|真的|挺){0,3}(?:难过|伤心|想哭)"),
        ("担心", r"我(?:还|也|有点|很|挺|其实){0,3}(?:担心|放心不下)"),
        ("嫉妒", r"我(?:也|有点|有一点|是|会|真的|确实|小小地){0,3}(?:吃醋|嫉妒|泛酸)"),
        ("勇气", r"我(?:也|还|这次|想|还是|决定|会){0,4}(?:鼓起勇气|勇敢一点|试试以前不敢)|我.{0,6}怕.{0,12}还是想试"),
    ) if positive(pattern, personal))
    return Expression(
        topic=topic_of(line), refuse=refuse,
        point=next((detail for pattern, detail in (
            (r"我.{0,6}(?:想|喜欢|觉得可以|宁愿).{0,6}(?:留白|开放式结局)", "那次你想给结尾留一点空白"),
            (r"我.{0,6}(?:想|喜欢|偏爱|宁愿).{0,5}(?:大团圆|圆满的结局)", "那次你偏向圆满的结局"),
            (r"我.{0,6}(?:更喜欢|想选|会选|选)第一个", "那次你的选择是第一个"),
            (r"我.{0,6}(?:更喜欢|想选|会选|选)第二个", "那次你的选择是第二个"),
        ) if positive(pattern, personal) and not re.search(r"不想|不喜欢|没想|不会选|并不是|并非", line)), ""),
        want=not refuse and bool(_WISH.search(line) or re.search(r"我.{0,4}想(?:学|了解|弄懂|研究|请教|安静|静一|独处|休息一|自己静|一个人静)", line)),
        offer=not refuse and bool(_OFFER.search(line)),
        accept=not refuse and not _MAYBE.search(line) and bool(_ACCEPT.match(line.strip(" ……")) or _CONFIRMED.search(line)),
        opinion=positive(r"我(?:自己|倒|会|其实|还是|更|偏|也|比较){0,3}(?:选|偏爱|喜欢|想选|倾向|不赞成|不同意|不太喜欢|觉得|宁愿)", line),
        vulnerable=positive(r"我.{0,6}(?:不敢说|有点怕|心里没底|有点担心|有点难过|有点不安|舍不得|怕你|害怕|难为情|犹豫)", line),
        apologize=bool(re.search(r"对不起|抱歉|我(?:刚才|刚|又|确实|自己)?(?:理解错|听岔|听错|弄错|误会|没听懂|搞反|会错意)", line)),
        ending="结局" in line and "争议" in line,
        developed=bool(re.search(r"我发现|我想说的是|我想告诉你的是|我想分享的是|我刚才想说|原来.{2,}|我写了|我试着写|我选.{1,20}因为|我会选.{1,20}[，。]|我的选择是|我想通了|我弄懂了", line)),
        abandoned=bool(re.search(r"我(?:自己|也|现在|突然|还是)?(?:不想再|不再想|改主意了|决定放下|先放下|已经不想|没兴趣了)", line)),
        stated=stated, needs=voiced(line), taste=taste,
    )
