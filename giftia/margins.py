"""页边记。把确实读完的故事和仍可核对的一次相处放在一起，不把角色读法当成搭档的观点。"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
import re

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
    # 仅提到书名或说「还没写」不表示这篇感想已经分享。
    if re.search(r"没有写|没写|还没|没读|没看|没想好|不想说|不记得|找不到", reply):
        return False
    if entry.title in reply or book.pages[entry.page - 1].detail in reply:
        return True
    return any(entry.thought[i:i+9] in reply for i in range(len(entry.thought) - 8))


def answer(text, records, data, live, now, rules):
    from .psyche import Decision
    if len(text) > 110 or STOP.search(text) or paused(rules):
        return None
    prior = next((row for row in reversed(records) if row.get("margin") and row["id"] == data.get("last_shared")), None)
    follow = False
    if prior and FOLLOW.fullmatch(text.strip()):
        reply = live.get(prior.get("reply"))
        follow = (reply and reply["role"] == "assistant" and mentions(prior, reply["content"])
                  and timedelta() <= now - timestamp_in_view(reply["ts"], now) <= timedelta(minutes=30))
    if not follow and not ASK.search(text):
        return None
    named = {key for key, work in LIBRARY.items() if work.title in text}
    eligible = [r for r in records if r.get("margin") and (not named or r.get("reread") in named)]
    if not eligible:
        return Decision("no_activity", "还没有能查到的这类页边记。可以说此刻想到的，不假装当时写过或和他聊过。"), 0
    if follow and prior not in eligible:
        return None
    row = prior if follow else eligible[-1]
    entry = NOTES[row["margin"]]
    page = LIBRARY[entry.work].pages[entry.page - 1]
    cue = "把当时记下的一个想法讲给他听，允许各自看法不同。不借书里的情节补写两人的往事。"
    if follow or "原文" in text:
        cue = f"书中第{entry.page}段的原文是「{page.text}」。分清书里的情节和你们自己的经历。"
    return Decision("marginalia", cue + " 页边记「" + row["note"] + "」", tuple(row["sources"])), row["id"]
