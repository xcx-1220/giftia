"""只据当前问题和已经可见的文字核对人物与细节。命中话题不等于回答了问题。"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
import re

from .clock import timestamp_in_view


_ASK = re.compile(r"记得|记不记得|想得起|说过|提过|谁|哪|(?<![这那前后过近每好某])几(?:个|时|年|天|次|分|点|号)|多[少久远长高重]|怎么|什么|啥|[?？]|吗[。！]?$")
_FAMILY = tuple(re.compile(x) for x in (
    r"爸爸|父亲|老爸|我爸(?!妈)", r"妈妈|母亲|老妈|我妈", r"哥哥|我哥", r"弟弟|我弟",
    r"姐姐|我姐", r"妹妹|我妹", r"外婆|姥姥|外祖母", r"外公|姥爷|外祖父",
    r"奶奶|(?<!外)祖母", r"爷爷|(?<!外)祖父",
))
# 只在有称呼迹象的主语位置识别昵称，避开“小区”“小时”“老家”等普通名词。
_NICK = re.compile(
    r"(?:^|[，、,\s]|还记得|上次|那回|同学|同事|朋友|室友|跟|和|找|给|问|替)"
    r"((?:阿(?!姨)|小(?!时|区|猫|狗|孩|伙|朋|学|店|说|车|组|事|鸟|镇)|老(?!家|师|板|人|爸|妈|大|二|三|公|婆))"
    r"[\u4e00-\u9fff])(?=给|送|和|跟|说|哪|在|上次|最|喜欢|爱|今天|拿|把|买|开|的|养|想|去|家|当时|那|有|是|做|还|叫|多|好|回|学|来|借|住|准备|计划|要|新|又|陪|几|坐|上|刚|帮|带)"
)
_NUM = r"(?:\d+(?:\.\d+)?|[零〇一二三四五六七八九十百千万两俩半]+)"
_VALUE = _NUM + r"\s*(?:来|多|余|好几)?\s*"
# “2024 年”“二〇二四年”“第七天”都是时间点，不回答持续了多久。
_SPAN = re.compile(r"(?<![第\d零〇一二三四五六七八九十百千万两])(?!(?:\d{4}|[一二][零〇一二三四五六七八九]{3})\s*年)"
                   + _VALUE + r"(?:秒|分钟|刻钟|个?半?(?:小时|钟头)|天|晚|个半?月|周|个?(?:星期|礼拜)|年(?![代级月]))|"
                   r"通宵|整[晚夜天年]|一会儿?|片刻|好久|很久|半晌|半个?月|几(?:秒|分钟|小时|天|周|个月|年)")
_DURATION = re.compile(r"多久|多长时间|(?<![前这那每上近最隔第])(?:多少|几)(?:秒|分钟|个?小时|天|周|个月|年(?!买|开|去))|"
                       r"(?:用时|时长|耗时)(?:是|有)?多少|(?:期限|保修期|保质期|工期)(?:有|是)?多长")
_SLOTS = tuple((re.compile(q), re.compile(a)) for q, a in (
    (r"(?:哪年|哪一年|几几年|多少年)(?:买|卖|建|开|办|入|去|来|住|生|毕业|开始|做|认识|发生|见|写|拍|上)|哪一年[？?。]?$",
     r"(?:19|20)\d{2}|(?:\d{2}|[零〇一二三四五六七八九]{2,4}|今|去|前|明|后)年"),
    (r"(?:几|多少|第几)号(?:门|线|楼|房|车|桌|座|窗口|站台|口)", _VALUE + r"(?:号|线|楼|室|桌|座|站台|口)"),
    (r"几月(?:份)?|几号(?:去|开|见|放|到|来|办|走|开始|结束|出发|[？?。]|$)",
     _VALUE + r"(?:月(?!份?薪)|日|号)|元旦|国庆|春节|中秋|除夕"),
    (r"(?:多少|几)度(?!假)|度数(?:是|有)?多少", _VALUE + r"(?:度|°|℃)|平光"),
    (r"(?:几|多少)(?:岁|周岁)|年龄(?:是|有)?多少", _VALUE + r"周?岁"),
    (r"几点(?!意见|建议|要求|原因|想法|注意)", _VALUE + r"(?:点|时|[:：]\d{2})|凌晨|早晨|半夜|午夜|正午|中午|傍晚|天黑|天亮"),
    (r"(?:几|多少)(?:元|块钱?|钱)|(?:价格|报价|费用|花费|工资|薪水|预算|租金)(?:是|有)?多少",
     _VALUE + r"(?:元|块|人民币|美元|日元)|[¥￥$]\s*\d|免费|没花钱|(?:要|花了?|价格|报价|费用|付了?|收了?)"
     + _VALUE + r"(?:[，。元块！,.]|$)"),
))
_COUNT = re.compile(r"(?:几|多少)(本|罐|瓶|首|封|件|台|只|张|份|杯|套|斤|公斤|公里|米|分|人|次|趟|遍|箱|辆|颗|名|双|条)")
_BRAND = re.compile(r"(?:什么|哪个|哪家|啥)(?:牌子|品牌)|品牌(?:叫|是)什么")
_SOURCE = re.compile(r"(?:的|了|用|买|是|叫|选)(?:[A-Za-z][A-Za-z0-9-]+|[\u4e00-\u9fff]{2,6})(?:牌|品牌|出品)|品牌|牌子|牌的|[A-Z][A-Za-z0-9-]{2,}")
_ROLE = re.compile(r"谁|哪位|哪个人|哪一个人")
_UNSURE = re.compile(r"不(?:太|大|敢)?(?:清楚|确定|记得)|(?:没|想不|记不|想不起|没能)(?:太|能|有)?(?:想起|起来|记清|对上|清楚)|"
                     r"记不太清|没(?:有)?印象|有点模糊|想不起来|记不清|给.{0,5}(?:提示|线索)|你(?:指|说)的是哪|哪一[次位件]")
_HINT = re.compile(r"^(?:给(?:你)?(?:一)?(?:点|个|条)?(?:提示|线索)|再提示(?:一下)?|提示(?:一下)?|我(?:说|指|问)的是|就是|说的是)[，,：:\s]*")
_DECLINE = re.compile(r"算了|别再|别提|忘[掉了]|删掉|不要|不想|不对|别猜|不用|停下|不聊|换个|别问|没事了|记错|其实不是|开玩笑|"
                      r"翻译|帮我|假如|如果|[“”「」\x60]|https?://")
_RECALL = re.compile(r"还记得|记不记得|你记得|想得起|上次|那次|那天|那回|之前|来着|以前|我家|我们|我最|让我|我说过|告诉过你|我跟你|咱们")


@dataclass(frozen=True)
class Request:
    people: tuple
    evidence: re.Pattern | None

    def without_people(self, text):
        for person in self.people:
            text = person.sub(" ", text)
        return text

    def same_person(self, text, about=""):
        # 多人物问题允许各自的记录参与，单人不能靠同一主题的另一位顶替。
        return not self.people or any(p.search(text) or p.search(about) for p in self.people)

    def permits(self, text, about=""):
        return self.same_person(text, about) and (self.evidence is None or bool(self.evidence.search(text)))


def requested(query):
    if not _ASK.search(query):
        return Request((), None)
    people = tuple(p for p in _FAMILY if p.search(query))
    people += tuple(re.compile(re.escape(n)) for n in _NICK.findall(query))
    detail = None
    if not _ROLE.search(query):
        detail = next((a for q, a in _SLOTS if q.search(query)), None)
        if detail is None:
            if _DURATION.search(query):
                detail = _SPAN
            elif _BRAND.search(query):
                detail = _SOURCE
            elif unit := _COUNT.search(query):
                suffix = {"次": r"(?:次|遍|趟|个(?!月|小时))", "人": r"(?:个?人|位)", "辆": r"(?:辆|台)",
                          "分": r"分(?!钟|钱|贝)"}
                detail = re.compile(_VALUE + suffix.get(unit[1], unit[1]))
    return Request(people, detail)


def follow_up(recent, text, now):
    """只接受紧随一次明确没想起或请求澄清的提示。助手自己说的话从不构成证据。"""
    match = _HINT.match(text.strip())
    if not match or len(recent) < 2 or _DECLINE.search(text):
        return None
    user, reply = recent[-2:]
    if user.get("role") != "user" or reply.get("role") != "assistant" or not _UNSURE.search(reply["content"]):
        return None
    prior = user["content"].strip()
    if not 4 <= len(prior) <= 160 or not _ASK.search(prior) or _DECLINE.search(prior) or _HINT.match(prior):
        return None
    try:
        asked, answered = (timestamp_in_view(row["ts"], now) for row in (user, reply))
    except (KeyError, ValueError, TypeError):
        return None
    if not asked <= answered <= now or now - asked > timedelta(minutes=15):
        return None
    hint = text.strip()[match.end():].rstrip("。！？?!…，, ")
    return (prior, hint) if 2 <= len(hint) <= 80 else None


def recall_question(text):
    return bool(_RECALL.search(text) and _ASK.search(text) and not _DECLINE.search(text)
                and re.search(r"几|哪个|哪儿|哪一|哪里|哪位|什么|谁|多少|多久|多长|怎么|来着|记得吗", text))


_LEAVE_IT = re.compile(r"[,，。、；;！!？? ]*(?:如果|要是)?(?:想不起来|不记得|记不清|没印象|不知道)"
                       r"(?:的话|也)?(?:就|了)?(?:算了|不用猜|别猜|没事|不用找了)[吧啦哦啊。!！ ]*$")
_DETAIL = re.compile(r"(?:我|我们|咱们|我家).{0,12}(?:说|告诉|提|聊|做|约|写|交给|给你看|给你讲|取名|选|叫)"
                     r"|(?:我|咱们|我们)(?:那次|上次|那天|之前|以前|原来)")
_GENERIC = re.compile(r"你还记得|记不记得|还记得|记得|之前|以前|那天|那次|那回|上次|咱们|我们|告诉过你|"
                      r"提起过|说过|提过|我说的|我说|那个|这件|那件|什么|来着|是多少|请问|想得起")


def missing_detail(text, recalled, window, decision, *, known_name=""):
    """Guard a specific personal recollection. A polite opt-out doesn't license a made-up answer."""
    query = _LEAVE_IT.sub("", text.strip())
    if (not recall_question(query) or not _DETAIL.search(query) or len(query)>140
            or any(k in query for k in ("写个","想象","编个","猜猜","续写","玩个游戏","假设"))
            or decision.sources or decision.action not in ("", "uncertain", "clarify", "motive")
            or known_name and re.search("我叫|名字|姓名|称呼|昵称",query)):
        return False
    # Check exact searchable details as well as recent original statements. Earlier questions and
    # guesses by the assistant are never evidence that the event actually happened.
    words = _GENERIC.sub(" ",query)
    keys = {w[i:i+2] for w in re.findall(r"[\u3400-\u9fffA-Za-z0-9]{2,}",words) for i in range(len(w)-1)
            if w[i:i+2] not in ("的是","哪个","哪天","你的","我的","怎么","那时","知道","你说","多少")}
    if not keys:
        return False
    sources = [str(item.memory.get("summary", "")) for item in recalled]
    sources.extend(row["content"] for row in window if row["role"]=="user" and
                   not re.search(r"[?？]|是什么|还记得|记不记得",row["content"]))
    return not any(k in raw for raw in sources for k in keys)


def no_guess(text, answer):
    """Do not let a speculative concrete answer get stored as delivered dialogue."""
    if not answer or not answer.strip():
        return answer
    quiet = _LEAVE_IT.search(text.strip())
    if (_UNSURE.search(answer) and len(answer) <= 48 and
            not re.search(r"是不是|会不会|可能是|好像|应该是|猜|大概是|似乎|记得是|不过|但是|[「」“”『』0-9]", answer)
            and (not quiet or not re.search(r"[?？]|提示|线索", answer))
            and not re.search(r"(?:是|叫|在|有|拿了|去了).{1,16}(?:吗|吧|呢|呀|对不对)", answer)):
        return answer
    return "这件事……我想不起来了。" if quiet else "我有点记不清了。能再给我一点线索吗？"


_MISSING_CONTEXT = {
    "comparison": "那句比方我想不起来了。",
    "book": "我还没对上这本的共读进度。",
    "page": "我还拿不准咱俩是不是都读到这一页了。",
    "thread": "我还真想不起来当时纠结的是哪一点了。",
    "practice": "我一时想不出贴切的例子，先不乱说了。",
    "change": "我还拿不准，想不出哪一次能说明这件事。",
    "period": "那段时间的事我记不准了。",
    "work": "这件我有点记不清，想不起确切的进度了。",
    "ambiguous": "这几份碰巧同名了。你说的是哪一次做的那份？",
}
_HEDGE = re.compile(r"没(?:什么|有)?(?:把握|印象|想起|想好|记住)|不(?:太|大|敢|能|好|很)?(?:确定|清楚|记得|肯定|知道|敢说|确认)|"
                    r"想不(?:起|出|到)|记不(?:起|准|清)|没法确认|拿不准|说不准|对不上")
_DETAIL_CLAIM = re.compile(r"不过|但是|应该|好像是|似乎|大概|可能|之前|上次|当时|前几|以前|有一[次回]|那[一回次首篇天晚年]|"
                           r"我总|你曾|我曾|习惯|你说过|换了|做了|改了|写了|试了|后来|一直|经常|从没|从来|绝对|"
                           r"完成|已经|还在|现在|差点|永远|给我|让我|替我|[「」『』“”《》0-9?\x60？]")


def no_invention(gap, answer):
    """Without supporting events, keep a plain admission of uncertainty, never its invented sequel."""
    if gap not in _MISSING_CONTEXT or not isinstance(answer, str) or not answer.strip():
        return answer
    if gap == "comparison":
        return _MISSING_CONTEXT[gap]
    line = answer.strip()
    if (gap != "ambiguous" and len(line) <= 38 and _HEDGE.search(line) and not _DETAIL_CLAIM.search(line)
            and not re.search(r"[。！!，,；;]\s*.{1,6}(?:是|有|过|了|在|觉得|次)", line)):
        return line
    return _MISSING_CONTEXT[gap]
