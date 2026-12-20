"""页边记。把确实读完的故事和仍可核对的一次相处放在一起，不把角色读法当成搭档的观点。"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
import re

from .appraisal import TOPICS
from .clock import timestamp_in_view
from .library import LIBRARY


@dataclass(frozen=True)
class Margin:
    work: str
    event: str
    page: int
    title: str
    thought: str
    feeling: str


# 对照的是一次行动或明确说过的想法。只保留可用的角度，不规定汐音的原句。
NOTES = {
    "end": Margin("lamp", "ending", 5, "留的那一盏",
                  "他曾提过不想看到结尾。我却是在看到最后那盏灯的时候，才愿意原谅站长锁上门。少读一页，我会一直怪他。", "怀念"),
    "route": Margin("margin", "happy_end", 3, "添一条路",
                    "我说过喜欢圆满的结局。这次倒有点舍不得作者把路画完。鱼缸空着，下一个借书的人才有地方落笔。", "好奇"),
    "reader": Margin("margin", "open_end", 2, "橡皮的用场",
                     "我说过喜欢留白。重想这篇时才觉得，管理员没把铅笔画擦干净，也是在替后面的人留地方。", "好奇"),
    "truth": Margin("receipt", "opinion", 3, "少笑一声",
                    "想起那次我也把自己的想法说出来了。那个小姑娘憋红了脸才说出实话。"
                    "如果是我，可能也要忍住那声顺口的笑，才肯说这个笑话我听过。", "勇气"),
    "rest": Margin("piano", "open", 4, "第三十七小节",
                   "我有过想讲又犹豫的时候。他愿意听，我才把话接着说下去。现在读那三拍空白，好像也听见了留给我的位置。", "安心"),
    "space": Margin("piano", "space", 4, "没弹的三拍",
                    "有几回我少说了点，等他说完，他明确说这样有帮助。那三拍留在曲子中间，我想它们也算曲子的一部分。", "亲近"),
    "turn": Margin("weather", "repair", 2, "先翻到背面",
                   "我们有过把误会说开的经历。我读到那张纸背后的小画，想起自己也有只看一面就急着开口的时候。"
                   "这次我要替自己把纸翻过来再说。", "羞涩"),
    "measure": Margin("sleeve", "initiate", 4, "我自己的尺寸",
                      "有一次我先发出邀请，他接住了。我突然觉得我也可以先试试自己的尺寸。哪怕是一个有点奇怪的提议。", "勇气"),
    "string": Margin("platform", "completed", 4, "轮到谁牵着",
                     "我们有一件一起做过、有了收尾的事。我想把它和寄存单放在一起。签名的人都只牵着一会儿，风筝却飞了那么久。", "满足"),
    "hold": Margin("platform", "keepsake", 2, "借用一会儿",
                   "他曾说过有个片刻想留住。我本来以为要好好收藏。看见那一串借用者的签名，又觉得拿出来接着用也很好。", "怀念"),
}
ASK = re.compile(r"页边(?:记|话|笔记|小记|上写|写|的字|留了什么)|书里.{0,8}(?:想到|想起|记起)(?:了|过)?(?:我|咱)|"
                 r"(?:你读|看书|读书|读完|哪一?段|哪一?篇|哪本书|哪一句).{0,15}(?:想起|想到|联想|联系)(?:了|过|到)?(?:我|咱)|"
                 r"(?:我|咱们).{0,10}(?:影响|改变).{0,7}(?:你读|你看书|你的读法)")
FOLLOW = re.compile(r"^(?:那|是|你|所以|我想知道|刚才|能|可以|给我|再|具体|到底|究竟|说说|读读|看看|这段|书里|，|,| ){0,5}"
                    r"(?:从哪一?[段句页]|原文|哪一?[段句]|怎么(?:会|就)?想(?:起|到)|为什么.{0,10}(?:想起|想到|联想)|"
                    r"哪里让你|哪次|说的是哪次|你写的那句|这一段|这个故事的哪)[^。！!]{0,18}[？?。！!]*$")
REACTION = re.compile(r"喜欢|好看|好听|有趣|有意思|写得好|写得真好|挺好|很棒|不错|动人|打动|感动|好可爱|很温柔|有道理|我也是|我也觉得|想得不一样|不同意|没意思")
REQUEST = re.compile(r"说说|想听|再讲|讲给|再说|看看|听听|读读|念念|写了什么|有没有|为什么|哪一|哪段|怎么|原文|[?？]")
FRESH = re.compile(r"新(?:的|写的|一篇|的一篇)?页边|页边.{0,5}(?:新写|更新|新的)|另(?:一|外)|没(?:有)?(?:听|讲|说)过|别的页边")
NEXT = re.compile(r"^(?:那|还有|有|再来|再听|想听|再讲|讲讲|换|再换|我想|，|,| ){0,4}(?:更新的|新的|另一篇|别的|其他的|没听过的)(?:呢|吗|么|吧|呀|啊|嘛|[。？?！! ]){0,6}$")
AGAIN = re.compile(r"(?:重|再|还想|想再)(?:看|读|听|说|讲|念).{0,5}(?:这篇|那篇|一遍|刚才|上次|同一篇)|(?:刚才|上次).{0,7}(?:再说|再读|再听|再念|再讲)")
RECALL = re.compile(r"(?:你|刚才|怎么|想起|想到|指的|说的|咱们|我们|是|具体|的|，|,| ){0,6}哪一?次(?:的事|呢|呀|啊|吗|[ 。?？]){0,5}$")
STOP = re.compile(r"不要|别再|先别|不想|不用|暂停|别提|不聊|换个|别说|算了|别读")


def moments(mind, at):
    """只返回此刻仍然成立的经历。一个具体例子不会自动变成稳定的偏好。"""
    if mind is None:
        return
    checks = ("open", "opinion", "repair", "initiate")
    changes = {k: max((o.at for o in mind.observations.get(k, ()) if o.level <= 0 and o.at <= at), default=None)
               for k in checks}
    for row in mind.story.moments:
        if not row.sources or row.at > at:
            continue
        if changes.get(row.key) and changes[row.key] >= row.at:
            continue
        if row.key in checks or row.key in ("completed", "keepsake", "ending"):
            yield row.key, row.at, row.sources, row.topic
    for row in mind.story.tastes.get("ending", ()):
        if row.sources and row.at <= at:
            yield row.key, row.at, row.sources, row.topic
    for rows in mind.support.lessons.values():
        if (len(rows) == 2 and all(r.way == "space" and timedelta() <= at - r.at <= timedelta(days=90) for r in rows)):
            yield "space", rows[-1].at, rows[0].sources + rows[-1].sources, ""


def complete(data, work):
    book = LIBRARY[work]
    status = data["progress"].get(work)
    return (isinstance(status, dict) and status.get("page") == len(book.pages)
            and status.get("version") == book.version)


def evidence(mind, now):
    return {(event, tuple(sources)) for event, when, sources, _ in moments(mind, now)
            if now - when <= timedelta(days=45)}


def valid(record, data, proof=None):
    key = record.get("margin")
    entry = NOTES.get(key) if isinstance(key, str) else None
    if not entry or record.get("reread") != entry.work or record.get("version") != LIBRARY[entry.work].version:
        return False
    if not complete(data, entry.work) or record["note"] != note(entry) or not record.get("sources"):
        return False
    return proof is None or (entry.event, tuple(record["sources"])) in proof


def note(entry):
    return f"读完《{LIBRARY[entry.work].title}》后，记下《{entry.title}》。{entry.thought}"


def paused(rules):
    return any(rules.get(k) in ("mute", "pause", "abandon") for k in ("book", "margins"))


def write(data, slot, mind, rules):
    if not mind or paused(rules) or "privacy" in mind.motives:
        return None
    # 窗口滚动或换了一次谈话，也不能重写同一篇感想。只记读过的版本。
    written = data.get("margin_versions", {})
    used, seen = set(), set()
    for row in reversed(data["records"]):
        if not row.get("margin"):
            continue
        if row.get("slot", "")[:10] == slot.date().isoformat():
            return None
        used.update(row.get("sources", ()))
        seen.add(row["margin"])
    for event, at, sources, context in sorted(moments(mind, slot), key=lambda item: item[1], reverse=True):
        if (not timedelta() <= slot - at <= timedelta(days=45) or used.intersection(sources)
                or rules.get(context) in ("mute", "pause", "abandon")):
            continue
        for key, entry in NOTES.items():
            if entry.event != event or key in seen or not complete(data, entry.work):
                continue
            if written.get(key) == LIBRARY[entry.work].version:
                continue
            return {"kind": "reflect", "topic": "book", "context": context, "sources": list(sources),
                    "reread": entry.work, "version": LIBRARY[entry.work].version, "margin": key,
                    "feeling": entry.feeling, "note": note(entry)}
    return None


def mentions(row, reply):
    entry = NOTES.get(row.get("margin"))
    if not entry:
        return False
    book = LIBRARY[entry.work]
    # 只提书名、推迟分享或没写出来，不能算已经讲过。
    if re.search(r"没有写|没写|还没|没读|没看|没想好|不想说|不记得|找不到|晚点再|以后再|下次再", reply):
        return False
    if entry.title in reply or (book.title in reply and book.pages[entry.page - 1].detail in reply):
        return True
    if entry.event == "ending" and "站长" in reply and "灯" in reply and re.search(r"错怪|误会|原谅|最后|怪他", reply):
        return True
    return any(entry.thought[i:i+9] in reply for i in range(len(entry.thought) - 8))


def shared(row, live):
    reply = live.get(row.get("reply"))
    if reply and reply["role"] == "assistant" and mentions(row, reply["content"]):
        return reply
    return None


def answer(text, records, data, live, now, rules):
    from .psyche import Decision
    text = text.strip()
    if len(text) > 110 or STOP.search(text) or paused(rules):
        return None
    anchor = data.get("last_shared") or data.get("margin_follow")
    prior = next((r for r in reversed(records) if r.get("margin") and r["id"] == anchor), None)
    if prior:
        reply = shared(prior, live)
        if not reply or not timedelta() <= now - timestamp_in_view(reply["ts"], now) <= timedelta(minutes=30):
            prior = None
    direct = ASK.search(text) or (prior and REACTION.search(text) and re.search(r"这篇|那篇|这段|那一段|这个想法|这句", text))
    fresh = bool((direct and FRESH.search(text)) or (prior and NEXT.fullmatch(text)))
    again = bool(prior and AGAIN.search(text) and not re.search(r"那首|电影|歌单|音乐|语音|录音|笑话|电台|新闻", text))
    detail = bool(prior and (FOLLOW.fullmatch(text) or RECALL.fullmatch(text))
                  and not re.search(r"代码|报错|这道题|那首|电影|歌单|音乐|新闻", text))
    if not fresh and not again and not detail:
        if not direct:
            return None
        if REACTION.search(text) and not REQUEST.search(text):
            return Decision("note_response", "回应他对这篇感想的看法。可以说说听见这句话时自己的心情，不把整篇再讲一次。"), 0
        if not REQUEST.search(text) and not re.search(r"想起|想到|影响|改变|联想|联系|页边.{0,5}(?:呢|吗|什么|看看|讲讲|说说|听听|$)", text):
            return None
    named = {key for key, work in LIBRARY.items() if work.title in text}
    eligible = [r for r in records if r.get("margin") and (not named or r.get("reread") in named)]
    if fresh:
        waiting = [r for r in eligible if not r.get("delivered") and not shared(r, live)]
        if eligible and not waiting:
            return Decision("no_new_note", "还没有新的页边记可以分享。不要把已经说过的当作新发现，也不必重讲。"), 0
        eligible = waiting
    if not eligible:
        return Decision("no_activity", "还没有能查到的这类页边记。可以说此刻想到的，不假装当时写过或和他聊过。"), 0
    if (detail or again) and prior not in eligible:
        return None
    row = prior if detail or again else eligible[-1]
    entry = NOTES[row["margin"]]
    page = LIBRARY[entry.work].pages[entry.page - 1]
    cue = "把当时记下的一个想法讲给他听，允许各自看法不同。不借书里的情节补写两人的往事。"
    if again:
        cue = "他想再听刚才这一篇，可以重讲，不把它说成新写的。"
    if "原文" in text or (detail and re.search(r"哪一?[句段页]|书里|读读|这一段|你写的那句", text)):
        cue = f"书中第{entry.page}段的原文是「{page.text}」。分清书里的情节和你们自己的经历。"
    elif detail:
        cue = "他在问为什么会联想到那次相处。只解释有来源的联系，不编过去说过的原句。"
        source = live.get(row["sources"][-1])
        if source:
            at = timestamp_in_view(source["ts"], now)
            cue += f"能查到的相关对话是在{at.month}月{at.day}日。"
    if row["margin"] == "string" and row.get("context") in TOPICS:
        cue += "他确认收尾的事是" + TOPICS[row["context"]].activity + "。"
    return Decision("marginalia", cue + " 页边记「" + row["note"] + "」", tuple(row["sources"])), row["id"]
