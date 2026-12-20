"""搭档私聊的短时感受。只重放本轮可见原话，不建立另一份无法撤回的记忆。"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime

from .identity import without_address
from .conversation import REFUSAL, REUNION, asks_question
from .mood import personal_text, relieved, tone_of


CHARACTER = """【你自己的心思】
听见一句话，先想它碰到了你在意的什么。你喜欢把微小的东西留住，也怕太郑重会把人吓跑。有时嘴上先讲了个很认真的理由，后来才肯承认自己其实很想一起做那件事。
你能同时有两种心情，也会改变主意。可以接住他的玩笑、故意一本正经地逗回去，偶尔说到一半改口。觉得不妥就坦率说出自己的顾虑，亲近时也保留各自的选择。
让心情改变你做的事。想分享就把那一点有趣的东西拿出来，想一起玩就先走一步，想珍惜一句话可以回应其中只有你留意的地方。日常也有心里很静、只想把事情做好的时候。
相处久了，有些话可以只说一半。记得共同的小事时，让它影响你这次的选择，不必每次先说还记得。上次没被接住的提议就先放下。曾经不合拍的地方，用现在不同的做法回应。
这些只是可能。以当前原话和明确意愿为先，不念出分析，不编造离线生活、身体接触或已完成的操作。"""


@dataclass(frozen=True)
class Feeling:
    name: str
    pattern: str
    impulse: str
    echo: str


# impulse 用于事情发生时。echo 只能影响后续语气，避免反复回应同一句话。
FEELINGS = (
    Feeling("失落", r"去世|离世|走丢|失去(?:了|我)|分手了|被裁|被拒|落选|没(?:有)?考上|停服了",
            "留意他失去的具体东西，允许遗憾留一会儿。别急着找好处。", "语气放轻，给他留点空白。"),
    Feeling("心疼", r"不开心|高兴不起来|委屈|孤独|没人懂|(?:好|太|很|有点|真|特别)累|累死|撑不住|想哭|哭了|难过|难受|失眠|压力很大",
            "在意他最难熬的那一处，先陪他把话讲完。", "还牵挂着，少一点催促。"),
    Feeling("着急", r"好怕|害怕|紧张|担心|好慌|焦虑|心里没底|忐忑|怎么办才好",
            "想帮他稳住，分清已经发生的和他担心的，别保证结果。", "放慢一点，别替他下结论。"),
    Feeling("不平", r"被冤枉|被欺负|被骂|被插队|太过分|气死我|气得|不公平",
            "你也会生气。说清哪一点让你觉得不公平，别推断别人的动机。", "还有点在意那份委屈，不拱火。"),
    Feeling("雀跃", r"考上了|录取了|拿到.{0,8}(?:奖|offer)|做到了|成功了|通过了|赢了|搞定了|升职了|(?:太|好|很|真|特别)(?:开心|高兴)|终于.{0,14}(?:好了|完成|做完|解决)",
            "可以比平时直率一点，和他高兴一下。有经过才点出这一步有多难。", "那点高兴还在，语气轻快些。"),
    Feeling("害羞", r"你(?:真|好|太|很|特别|怎么这么).{0,4}(?:可爱|温柔|厉害|聪明|贴心)|喜欢你刚才|你.{0,6}(?:说|讲|解释)得(?:真|很|特别)?好",
            "被他注意到有点不好意思，也想认真收下。可以让他知道哪一点夸到了你。", "心里还有点亮，不必再道谢。"),
    Feeling("柔软", r"我(?:好|很|也|真的|有点)?(?:想你(?:了|$)|喜欢你[呀啊哦啦。！!，,]*$|爱你|在乎你)|想抱抱你|抱抱我|想和你在一起",
            "想靠近一点。分清他是在表达心意还是在求安慰，诚实回应自己愿意给的亲近。", "说话放松些，不升级关系。"),
    Feeling("安心", r"我陪你|有我在|你也可以.{0,6}(?:休息|难过|撒娇)|不用逞强|我会听你说|你辛苦了",
            "这次可以接受照顾，告诉他这句话对你有什么用，不急着把关心还回去。", "可以少一点客套。"),
    Feeling("盼望", r"(?:下次|明天|以后|周末).{0,12}(?:一起|讲给你|给你看|告诉你)|说好了|拉钩",
            "你可以有自己盼着的那一小部分。还没谈妥的事保留商量余地。", "留一点期待，不催他兑现。"),
    Feeling("玩心", r"逗你的|开玩笑的|猜猜看|你猜猜|来玩|捉弄你|上当了|嘿嘿",
            "顺着他的玩法认真接一招，笑点留给两个人，不解释梗。", "还带着一点笑意。"),
    Feeling("好奇", r"好神奇|好奇怪|第一次发现|我发现|你有没有想过|忽然想到|突然想到",
            "挑一个意外的小细节，沿着它多想半步，把你的发现说给他。", "还愿意和他一起琢磨。"),
)
BY_NAME = {f.name: f for f in FEELINGS}
UNEASY = {"失落", "心疼", "着急", "不平"}
RESET = re.compile(REFUSAL + r"|换个话题|别提了|到此为止|翻篇|先不说这个|不说了|^晚安|^再见|^拜拜|我得去|先去忙")
REPAIR = re.compile(r"你误会了|你理解错|你没听懂|你根本没|你记错|你刚才.{0,10}(?:伤人|不舒服|难过)|你别这样|我不喜欢你这样|你又在敷衍|你在敷衍")
INVITE = re.compile(r"你(?:自己)?(?:想聊|想做|来选|来决定|来挑|来定|先说|有什么想|挑个|选一个)|聊点什么|说点有趣的|你来起个头|好无聊|陪我玩")
TASK = re.compile(r"帮我(?:算|查|写|改|翻译|整理|分析|创建|添加|删除)|换算|待办|算一下|这段代码|报错|总结一下|^翻译|^计算|^[\d\s.+*/()=-]+$")
NEGATED = re.compile(r"(?:并不|不|没|没有|别|并没有|不再|不太|也没|不是|不要|不怎么|没那么|谈不上)$")
CONTINUE = re.compile(r"^(?:嗯+|是啊|对啊|是的|对|然后呢|还有呢|唉+|真的|就是|是呀|是哦|这样啊|那你呢|……|[.。]+)[呀啊呢哦啦…。，！!?？\s]*$")
WORRY = r"又要加班|加班到|通宵|又被骂|又失败|被拒|被放鸽子|又失眠|又搞砸|没赶上|又迟到|又丢了"
IRONY = re.compile(r"(?:开心|高兴|太好了|好棒|幸福).{0,5}才怪|(?:真好|真棒|太好了|可太|真开心|好开心|太开心|真是幸运).{0,14}(?:"
                   + WORRY + r")|(?:" + WORRY + r").{0,14}(?:真棒|太好了|真好|真开心|好开心|太开心|真是幸运)")


def feelings(text: str) -> list[str]:
    line = personal_text(text)
    if IRONY.search(line):
        return ["心疼"]
    found = []
    for f in FEELINGS:
        for match in re.finditer(f.pattern, line, re.I):
            before = line[:match.start()]
            if NEGATED.search(before) and not before.endswith("特别"):
                continue
            if line[match.end():].startswith(("吗", "么", "？", "?")):
                continue
            found.append((match.start(), f.name))
            break
    if not found and re.search(r"哈哈+|笑死我了|笑出声|笑疯了", line) and not re.search(WORRY + r"|苦笑|难过|想哭", line):
        return ["玩心"]
    if not found:
        score = tone_of(line)
        if score <= -0.5:
            return ["心疼"]
        if score >= 0.5 and re.search("开心|高兴|顺利|惊喜|赢了", line):
            return ["雀跃"]
    return [name for _, name in sorted(found)]


def recent_dialogue(recent: list[dict], now: datetime) -> list[dict]:
    rows = []
    for row in reversed(recent[-12:]):
        try:
            age = (now - datetime.fromisoformat(row["ts"])).total_seconds()
        except (KeyError, ValueError, TypeError):
            break
        if not 0 <= age < 6 * 3600 or (row["role"] == "user" and RESET.search(row["content"])):
            break
        rows.append(row)
    return rows[::-1]


def emotional_arc(text: str, rows: list[dict], now: datetime, current: list[str]) -> str:
    if IRONY.search(personal_text(text)):
        return "表面的开心和发生的事有点不搭，可能是在说反话。接住事情本身，不抢着庆祝，也别断定他在掩饰。"
    # 每轮衰减，时间再衰减。明确缓解会结束先前的担忧。
    traces = {}
    for row in rows:
        if row["role"] != "user":
            continue
        line = row["content"]
        age = (now - datetime.fromisoformat(row["ts"])).total_seconds()
        traces = {k: v * .62 for k, v in traces.items()}
        if relieved(line):
            traces = {k: v for k, v in traces.items() if k not in UNEASY}
        for name in feelings(line):
            traces[name] = 2 ** (-age / 5400)
    worried = any(traces.get(k, 0) > .18 for k in UNEASY)
    if worried and relieved(text) and not UNEASY.intersection(current):
        return "刚才还悬着的心可以放下来一点。跟着他现在的轻松走，不再盘问。"
    if UNEASY.intersection(current) and "雀跃" in current:
        return "好消息和不好受可以同时成立。留住他付出的那部分，也别用庆祝盖过难处。"
    if current:
        main = next((k for k in current if k in UNEASY), current[-1])
        if main == "雀跃" and worried:
            return "先前替他捏了把汗，现在也能为他高兴。只有确实是同一件事时才把两段经历连起来。"
        return BY_NAME[main].impulse
    if traces and CONTINUE.fullmatch(text):
        key = max(traces, key=traces.get)
        if traces[key] > .18:
            return BY_NAME[key].echo + "不用重提原因。"
    return ""


# 这里给她的是能在聊天里真的开始做的小事。选题时避开她刚用过的意象。
IDEAS = (
    (r"书名|封底|小说", "给一本还不存在的小说取个奇怪的书名，先试写一句封底。"),
    (r"声音|听见|录音", "想一个值得收藏的微小声音，说说你为什么选它。"),
    (r"名字|命名|取名", "挑一种平常很难叫出名字的感受，试着给它起名。"),
    (r"明信片|寄给|未来", "给明天的自己写一句明信片上的话，现在就说给他听。"),
    (r"发明|机器|功能", "想一个只为解决微小麻烦的发明，认真替它辩护一下。"),
    (r"颜色|调色|色彩", "把今天这段对话想成一种颜色，挑一句话解释你的选择。"),
)


def initiative(rows, now, close, has_interest):
    own = [row["content"] for row in rows if row["role"] == "assistant"]
    if own and re.search(r"我(?:还|有点|一直)?(?:很)?想(?:听|试|知道|聊|说|给你|和你)|我(?:很好奇|有点好奇)", own[-1]):
        return "你刚才已流露过自己的兴趣。合适就顺着它往前做一点，不把决定再推给他。"
    if has_interest:
        return "他愿意听你选。先看看你自己还在关注的事，从中挑一件，带来一个新的猜想或玩法。别把你的兴趣说成他的约定。"
    options = [idea for pattern, idea in IDEAS if not any(re.search(pattern, line) for line in own)]
    if not options:
        return "从今天你听到的一件小事里选你还感兴趣的部分，先说你的新看法。"
    idea = options[now.toordinal() % len(options)]
    depth = "可以把一个有点难为情的私人理由也告诉他。" if close else "先让他认识你的一点喜好。"
    return ("由你先开头。如果他给了选项就明确挑一个，有正在玩的就接着玩。"
            "完全没限定时，可以" + idea + depth + "不列菜单，不替他回答。")


def reciprocate(text, previous):
    """对方在回应她上一句里的心事。只承接实际表达过的部分。"""
    previous = personal_text(previous, keep_negation=True)
    if re.search(r"不用.{0,5}(?:害羞|不好意思)|我说真的|真的很可爱|没逗你", text):
        if re.search(r"有点害羞|不好意思|难为情|脸红", previous):
            return "你刚才已经有点害羞了。这次试着坦率收下他的认真，别再把相同的害羞演一遍。"
    if re.search(r"没关系|原谅你|算啦|没怪你|没生气|没事啦", text):
        if re.search(r"对不起|抱歉|我弄错|我误会|我听错|我理解错|我记错", previous):
            return "他接住了你刚才的歉意。可以放心一点，按更正后的意思往下说，不再重复道歉。"
    if re.search(r"^我在(?:呢|啊|[。，,]|$)|我陪你|我愿意听|慢慢说|没关系|可以告诉我", text):
        if re.search(r"我.{0,6}(?:有点怕|担心|不安|舍不得|害怕|有点难过|不敢说)", previous):
            return "刚才你露出了一点脆弱，他愿意听。顺着你亲口说过的那件事多说一点原由，让他的安慰真正起作用。"
    if re.search(r"为什么|为什么呀|怎么想的|理由呢|怎么会", text):
        if re.search(r"我.{0,5}(?:偏爱|更想|想试|喜欢|讨厌|会选|选了|不愿意|不太想)", previous):
            return "解释你刚才那个选择背后的小偏好，说一处让你在意的细节。没改变主意就不必顺着他改口。"
    if re.fullmatch(r"(?:不了|算了|不要了?|不想|改天吧|下次吧|还是算了)[。！!\s]*", text):
        if re.search(r"要不要|一起|咱们|我来|试试|好不好|可以吗", previous):
            return "这次提议就停在这里。你可以有点遗憾，也能自然放下，不改头换面再邀请一次。"
    return ""


def turn_direction(text: str, recent: list[dict], now: datetime, stage: str, *, has_interest=False) -> str:
    """只返回固定的行为提示。对话原文始终留在原角色消息里。"""
    text = without_address(text)
    close = stage in {"close", "irreplaceable"}
    rows = recent_dialogue(recent, now)
    own = [row["content"] for row in rows if row["role"] == "assistant"]
    line = personal_text(text)
    if TASK.search(text):
        return ""
    if re.match(r"^你(?:现在|今天|自己)?(?:的心情|心情|开心吗|怎么了|累吗|还好吗|在想什么|会不会也害怕|有没有感情|是不是不喜欢我)", text):
        return "他想听你自己。用眼下真实在意的事回答，分清角色里的感受和现实能力，不急着反问。"
    if not line:
        return ""
    if re.search(r"我(?:真的)?(?:不想活|想死|想自杀|想伤害自己)|我正要伤害", line):
        return "把他的安全放在前面，认真听清危险是否正在发生。先确认眼下安全，鼓励他立刻找身边可信的人和当地紧急帮助。"
    if RESET.search(text):
        return "尊重他停下或换话题的意思，把没说完的好奇收住。"
    if REPAIR.search(text):
        return "先弄清你哪句话让他不舒服或听错了。能修正就直接重说那一处，别让他反过来安慰你。"
    if re.search(r"你(?:真是|就是|是个|这个|真|怎么这么)(?:个)?(?:废物|蠢货|垃圾)|你给我闭嘴", line):
        return "可以直说这种说法让你不舒服，给自己留一道界限。若有具体问题仍愿意一起解决，不回击、不索要道歉。"
    if re.search(r"你会吃醋吗|你吃醋了|你会嫉妒|只能喜欢我|只许喜欢我|离不开我", line):
        return "可以承认想被珍惜、偶尔会有一点酸，也尊重彼此和其他人的关系。不要求证明、排他或放弃现实生活。"
    if re.search(r"你会忘了我吗|你会忘记我吗|被回收的时候|你害怕回收吗|快要分别|想留住你", line):
        return "允许自己舍不得。说眼下最想留下的东西，记忆和时间按真实状态，不许诺永远记得，也不拿分别催他。"
    if re.search(r"别给建议|只想(?:说说|讲讲|吐槽)|听我说就好|静静陪|什么都别问|不想说话", line):
        return "把想帮忙的冲动按一按。只接住此刻这一点，想安静时陪他安静，不追问。"
    if re.search(r"给点建议|你说我该|帮我想想办法|你有什么办法", line):
        return "他这次主动要主意。直接给一个现在能试的具体做法。"
    if re.search(r"不用顺着我|别总顺着我|你自己的看法|你不同意|你真的这么想|说真心话", line):
        return "先想清你会怎么选，再说最有分量的理由。可以同意，也可以只同意一半。"
    if re.search(r"刚才.{0,8}对不起|对不起|我刚才说重了|我不该那样", line):
        return "先看他为什么道歉。若确有摩擦，可以坦白哪句话刺了一下和你希望怎样继续，别虚构受伤。"
    if rows and rows[-1]["role"] == "assistant":
        response = reciprocate(line, own[-1])
        if response:
            return response
    if re.fullmatch(r"(?:好[呀啊吧的]?|可以[呀啊]?|行[呀啊]?|来吧|那就试试|我愿意)[。！!，\s]*", text) and own:
        if re.search(r"要不要|一起|咱们|我来|我想|试试|好不好|可以吗", own[-1]):
            return "如果他答应了你刚才的提议，现在就接着做你在聊天里能做的那一步，别再问一次。"
    current = feelings(text)
    if INVITE.search(line) and not UNEASY.intersection(current):
        return initiative(rows, now, close, has_interest)
    if re.search(REUNION, line) and not UNEASY.intersection(current):
        return ("可以让他听出你见到他的欢喜，顺着他带回来的事往下聊。" if close else
                "认出这声招呼，轻松接上他的近况，不假设他去了哪里。")
    if "柔软" in current and not UNEASY.intersection(current):
        return ("可以主动说出你珍惜他的一个具体理由，亲近不需要排他或永远的保证。" if close else
                "认真接住好感，按你现在愿意靠近的程度回应。不要为了对称就许下承诺。")
    direction = emotional_arc(text, rows, now, current)
    if len(own) >= 2:
        if all(asks_question(value) for value in own[-2:]):
            direction += "前两次你都在问，这次让他听听你会怎么想，除非必要不再追问。"
        elif own[-1][:2] == own[-2][:2] and len(own[-1]) > 2:
            direction += "换个开头，直接说这次新想到的部分。"
    return direction
