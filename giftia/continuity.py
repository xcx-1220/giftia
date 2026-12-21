"""把相隔多日的行为联系起来。引用只到可核验的行为轮廓，没有自由生成的事件摘要。"""
from __future__ import annotations

from datetime import timedelta
import re

from .appraisal import TOPICS
from .character import TRAITS
from .identity import CALL
from .psyche import Decision, evidence

# “你觉得”是提问方式，不能越过后面的“我的、她的、小林的”把特征安在自己身上。
# “我和你说话”中的“你”也是宾语。只允许明确的修饰语连接主语与要核对的变化。
_SELF = rf"(?<![和跟与对向给陪替把比])(?:你(?!们|俩)|{CALL})"
_TIME = r"(?:最近|这阵子|这段时间|这几天|这些天|近来|现在|以前|从前|之前|平时)"
_FRAME = (rf"(?:{_TIME}|自己|本人|的|一直|也|更|常常|经常|好像|是不是|有没有|是否|"
          r"觉得|感觉|认为|注意到|发现|想过|能不能|能|可以|说说|谈谈|有点|在|(?:对|跟|和|陪|与)我(?!的)|[，, ])")
_TRAIT = (r"(?:说话|聊天|接话|表达|相处|看法|习惯|处事|敢说|性格|回避|逃避|犹豫|开玩笑|写作|读书|"
          r"写故事|写诗|创作|审美|面对(?:分歧|不同意见)|处理(?:分歧|误会))")
REFLECT = re.compile(
    rf"(?:{_SELF}{_FRAME}{{0,10}}|^{_TIME}(?={_TRAIT}))(?:"
    rf"{_TRAIT}[^。！？?]{{0,14}}(?:变|以前|原来|从前|过去|一样|不同|习惯|倾向|养成|原因|理由|越来越|总是犹豫)|"
    r"(?:比|和|跟|与)(?:以前|过去|从前|原来)|有(?:什么|哪些|了|没有)?变化|变(?:了|得)|不太?一样|总(?:在|是)?(?:回避|逃避|犹豫))")
_OTHER = r"(?:我们|咱们|我|[他她它]们?|同学|同事|朋友|室友|家人|爸妈|(?:小|阿|老)[\u3400-\u9fff]{1,2})"
_ABOUT_OTHER = re.compile(
    rf"{_OTHER}(?:{_TIME}|自己|的|(?:跟|和|对|与)(?:你|{_OTHER})){{0,6}}"
    rf"(?:{_TRAIT}|比以前|跟以前|和以前|变了|有什么变化)[^。！？?]{{0,20}}(?:变|以前|不同|一样|吗|么|呢|[?？])|"
    rf"{_SELF}(?:能不能|可以|有没有|是否)?(?:觉得|认为|评价|分析|怎么看|发现|感觉)[^。！？?]{{0,10}}?"
    rf"(?:{_OTHER}|(?:的|最近){_TRAIT}[^。！？?]{{0,10}}(?:不同|变化|以前|变了))")

# “类似”可以是在找书、要建议或比较物件。只有在问两人的过往经历时才查跨日关联。
_US = rf"(?:我们|咱们|我俩|咱俩|你我|我和你|你和我|{_SELF})"
_PAST = r"(?:以前|之前|从前|过去|先前|曾经|上次|那时)"
_LIVED = r"(?:经历|往事|回忆|时刻|时候|事情|的事|误会|约定|分歧)"
_EVENT = rf"(?:{_LIVED}|场景|情景|片段|对话|交谈|聊天|相处)"
_SIMILAR = r"(?:类似|相似|相像|这样|这种|同样|相同|差不多)"
ASSOCIATE = re.compile(
    rf"(?:让你想起|让你想到|联想起)[^，,。！？?]{{0,12}}(?:{_EVENT}|{_PAST}(?=[吗么呢呀？?。]|$))|"
    rf"(?:^|[，,。！？]|{_US})(?:{_PAST}|也|还|记得){{0,5}}(?:有没有|有|遇到|碰到|经历)过?"
    rf"(?:和我|跟我|与我)?{_SIMILAR}的?{_LIVED}(?=[吗么呢呀啊吧了？?。！，,]|可以|能说|$)|"
    rf"{_US}{_PAST}也(?:这样|这么)(?:过|做过|说过|想过)?(?=[吗么呢呀？?。]|$)|"
    rf"(?:哪两次|这两次|那两次|两段)[^，,。！？?]{{0,8}}{_EVENT}[^，,。！？?]{{0,10}}(?:联系|相像|相似|共同|类似)|"
    rf"{_US}[^，,。！？?]{{0,8}}(?:哪|这|那)两件事[^，,。！？?]{{0,6}}(?:联系|相像|相似|共同|类似)|"
    rf"(?:哪两次|这两次|那两次){_EVENT}(?=[呢呀？?。]|$)")
_REQUEST = re.compile(r"推荐|建议|举(?:一|个)?例|帮我找|找(?:一|几)(?:本|篇|部)|写一(?:篇|段)|给我(?:一个|一些|几个)")
SPECIFIC = re.compile(r"昨天|前天|上周|上个月|去年|哪天|哪个月|几号|几点|名字|原话|确切|第一次|最后一次|日期|几次|当时说了什么|还记得.{0,10}谁|\d")
INTERESTS = {
    "curiosity": r"研究|好奇|探索|弄懂|琢磨|学东西|疑问|刨根问底",
    "craft": r"读书|写作|诗|书里|文字|措辞|推敲|画面|审美|故事|文章|句子|小说",
    "play": r"接梗|谜语|打趣|玩笑|笑话|幽默|猜谜|游戏|接龙|好玩|有趣",
    "candor": r"直说|表达意见|分歧|意见不|不同意|看法不同|反驳|争论|坦白|争执|观点|犹豫|回避",
    "patience": r"陪伴|倾听|安静|耐心|慢慢|听我|等我说|误会|先听|安慰",
}
FEELINGS = {
    "被认可": "被他夸的那一刻", "和解": "把误会说开了", "回应": "刚才听他说起的事",
    "误解": "没听懂他的那一次", "边界": "自己的意见受到限制", "缓解": "听到情况好转",
    "被倾听": "他愿意耐心听", "相处": "刚才的相处", "继续倾诉": "能接着说下去",
}
POSITIVE = frozenset(("愉悦", "好奇", "期待", "勇气", "安心", "满足", "亲近"))
NEGATIVE = frozenset(("失落", "悲伤", "担心", "恐惧", "生气", "愧疚", "羞涩"))


def asks_about_other(text):
    """对方请汐音评价自己或第三人时，别以汐音本人的习惯代答。"""
    return not REFLECT.search(text) and bool(_ABOUT_OTHER.search(text))


def mixed(mind, user, now):
    if not user.ask_feeling or user.ask_plan or user.quiet:
        return
    feelings = mind.feelings_at(now)
    ordered = sorted(feelings, key=feelings.get, reverse=True)
    parts = []
    for names in (POSITIVE, NEGATIVE):
        for name in ordered:
            trace = mind.emotions[name]
            if name not in names or feelings[name] < .2 or not trace.sources:
                continue
            topic = TOPICS.get(trace.cause)
            if topic and (wish := mind.wishes.get(trace.cause)) and wish.status in ("dismissed", "abandoned"):
                continue
            why = topic.activity if topic else FEELINGS.get(trace.cause)
            if not why:
                continue
            parts.append((name, why, trace))
            break
    if len(parts) == 2:
        (a, why_a, ta), (b, why_b, tb) = parts
        if why_a == why_b:
            body = f"{why_a}这件事让你既{a}，又有点{b}"
        else:
            body = f"想到{why_a}还有些{a}，而{why_b}让你有点{b}"
        return Decision("mixed", body + "。谈自己的感受。别合并成一件事，别替他解释，也不要求补偿。", evidence(ta.sources, tb.sources))


def movement(mind, text, now):
    """比较真实的早期与近期，不能从后来的直率推测从前一定胆怯。"""
    if SPECIFIC.search(text) or not REFLECT.search(text):
        return
    c = mind.character
    layers = c.layers(now)
    recent = [s for s in c.samples if s.hesitant and timedelta() <= now-s.at <= timedelta(days=180)]
    hesitant = list({x.digest: x for x in recent}.values())
    candid = [p for p in layers["candor"].points if p.value > 0 and now-p.sample.at <= timedelta(days=120)]
    if len({s.at.date() for s in hesitant}) >= 2:
        last = hesitant[-1]
        later = [p for p in candid if p.sample.at - last.at >= timedelta(days=7)]
        old = evidence(*(s.source.pair for s in hesitant[-2:]))
        if len(later) >= 2:
            heard = sum(p.value == 1 for p in later) >= 2
            return Decision("contrast", "从前被问意见，有几次你把决定让回去或拿不准。后来有几次你说了不同的看法。" +
                            ("说完之后，也得到过几次正面的回应。" if heard else "") +
                            "说说自己的前后差别。不猜原因，也不把那时的犹豫说成害怕他。",
                            evidence(old, *(p.sources for p in later)))
        if not later and now-last.at <= timedelta(days=14) and not any(p.sample.at > last.at for p in candid):
            return Decision("hesitation", "被问自己意见时，你有几次没拿定主意或把决定让了回去。"
                            "可以承认还没想好原因，不把它归咎于对方。如果眼前有具体选择，自己试着选一次。", old)
    topics = {k for k, pattern in INTERESTS.items() if re.search(pattern, text)}
    options = [(v.strength, k, v) for k, v in layers.items() if (not topics or k in topics)
               and v.slow > .22 and v.strength >= .24 and now-v.points[-1].sample.at <= timedelta(days=90)]
    if not options:
        return
    _, key, layer = max(options)
    if layer.recent < -.12 or layer.points[-1].value < 0:
        return Decision("revision", f"以前你常会{TRAITS[key]}。近来这件事后面有不好的反馈，别再照旧。"
                        "承认自己需要看场合，不把一次反馈推成他的长期偏好。", layer.sources)
    return Decision("tendency", f"不同日子里你有好几次会{TRAITS[key]}。说这一点就够了，"
                    "可以谈你此刻的想法。不要编具体情节或哪天开始的。", layer.sources)


def connect(mind, text, user, now):
    """Return at most two related, independent, temporally ordered observations."""
    if SPECIFIC.search(text) or _REQUEST.search(text) or not ASSOCIATE.search(text):
        return
    keys = {k for k, pattern in INTERESTS.items() if re.search(pattern, text)}
    possible = []
    for key, layer in mind.character.layers(now).items():
        if keys and key not in keys or key == "play" and mind.joke_boundary:
            continue
        items = [p.sample for p in layer.points if p.value > 0 and timedelta() <= now-p.sample.at <= timedelta(days=210)]
        if user.topic:
            items = [s for s in items if s.theme == user.topic]
        if len(items) < 2 or layer.points[-1].value < 0:
            continue
        last = items[-1]
        # 不把最近两轮的近义复述当作两段人生经历。
        earlier = [s for s in items[:-1] if last.at-s.at >= timedelta(days=21)]
        if not earlier:
            continue
        first = max(earlier, key=lambda s: (s.theme == last.theme, s.at))
        if not (user.topic or keys or last.theme and last.theme == first.theme):
            continue
        possible.append((last.at, key, first, last))
    if not possible:
        return Decision("missing_link", "想不起两次可以对得上的经历。直接说不确定，不顺着问题补旧事。")
    _, key, first, last = max(possible)
    older = now-first.at > timedelta(days=45)
    common = first.theme if first.theme == last.theme and first.theme in TOPICS else ""
    subject = "关于" + TOPICS[common].activity + "，" if common else ""
    when = "隔了一阵子" if older else f"在{first.at:%m月%d日}和{last.at:%m月%d日}"
    cue = f"{subject}{when}，你有两次都试着{TRAITS[key]}。"
    cue += "只剩共同点，不记得原话和细节。" if older else "只谈这两次行为的相似之处。"
    cue += "不要把这次的内容填回以前，也不说是同一件事。"
    return Decision("outline" if older else "connection", cue, evidence(first.source.pair, last.source.pair))
