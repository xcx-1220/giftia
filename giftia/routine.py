"""从当地日历、精力、相处经历和进行中的作品选一个有限的虚拟活动。"""
from dataclasses import dataclass
from datetime import timedelta
import re

from . import margins
from .identity import CALL, without_address
from .library import LIBRARY, read_page, verse
from .appraisal import TOPICS as SUBJECTS, perceive
from .mood import personal_text
from .workshop import finished, project_step

SLOTS = ((8, 40), (12, 20), (16, 10), (19, 40), (22, 10))
TOPICS = ("book", "tea", "story", "learn", "play")
STOP = re.compile(r"别(?:再)?主动|(?:别|不要|不用|不想让你)(?:再|继续)?(?:主动(?:联系|发|找|打扰|给)|给我发消息|打扰我|联系我|找我聊天|发推送)|"
                  r"关(?:掉|闭)主动|停止推送|(?<!解除)勿扰模式")
ALLOW = re.compile(r"可以(?:再|恢复|继续)?主动(?:联系|发|找)|恢复(?:主动|推送)|允许(?:你)?主动(?:联系|发|找)|解除勿扰")
ASK = re.compile(r"你.{0,7}(?:最近|这些天|今天|刚才|这几天|平时|这段时间|现在|这两天|昨天).{0,4}"
                 r"(?:做了什么|在做什么|干什么|干了什么|在干嘛|忙什么|在忙啥|在看什么|读了什么|有什么新鲜事|有什么发现|做什么呢|过得怎么样|过得如何|在读什么|写了什么|有什么爱好|在研究什么)"
                 r"|你.{0,8}(?:读到哪|看到哪|在读哪|写到哪|想分享的|有什么发现|有什么新爱好|有什么作品|还在读|读完了吗|准备了什么)"
                 r"|(?:那本书|那部小说|你的小说|那篇|你的小诗|那首诗|茶桌|练习|小卡片).{0,7}(?:读完|看完|看了|读到|进展|写好|读了|怎么样|怎样了|给我看看)"
                 r"|我不在(?:的)?时候你|说说你(?:今天|最近|的生活|的日常)|给我看看你写的|你有什么想分享")
WELCOME = re.compile(rf"^(?:{CALL}[，, ]*)?(?:我回来了|忙完啦|好久不见|我回来啦|我又来啦|回来啦|回来了)[啊呀呢啦哦，。,！!… ]*$")


@dataclass(frozen=True)
class Rhythm:
    phase: str
    energy: float
    resting: bool


def rhythm(now, recent=(), feelings=None):
    """精力仅描述角色的虚拟作息，不推断搭档是否睡着。"""
    hour = now.hour + now.minute / 60
    if hour >= 23 or hour < 7:
        phase, base = "夜间休息", .22
    elif hour < 9:
        phase, base = "刚开始一天", .65
    elif hour < 12:
        phase, base = "上午", .94
    elif hour < 14:
        phase, base = "午间小憩", .59
    elif hour < 18:
        phase, base = "午后", .82
    elif hour < 21:
        phase, base = "傍晚", .72
    else:
        phase, base = "睡前", .43
    cost = min(.32, .026 * len(recent))
    if feelings:
        cost += .11 * max((feelings.get(k, 0) for k in ("担心", "悲伤", "失落", "恐惧")), default=0)
        cost -= .07 * feelings.get("愉悦", 0)
    level = round(min(1., max(.1, base - cost)), 2)
    return Rhythm(phase, level, level < .33)


def due_slots(last, now):
    """跨多日停机后只评估恢复的当下，不回填已经错过的日程。"""
    if now - last > timedelta(days=2):
        return [now]
    times = []
    for date in (now - timedelta(days=1), now):
        for hour, minute in SLOTS:
            at = date.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if last < at <= now:
                times.append(at)
    return times[-4:]


def controls(text, now):
    text = without_address(text)
    signal = perceive(text, now)
    if signal.blocked:
        return []
    line = personal_text(text, keep_negation=True)
    if not line or re.search(r"^(?:你会|你是否|你能不能说|你记得|他说|她说|假设|举例|比如)", line):
        return []
    out = []
    if STOP.search(line) or re.search(r"不(?:许|准|可以|能)主动(?:联系|发|找)", line):
        out.append(("contact", "stop"))
    elif ALLOW.search(line):
        out.append(("contact", "allow"))
    if re.search(r"暂停(?:你的)?日常|先别做自己的事|停止日常活动", line):
        out.append(("all", "pause"))
    elif re.search(r"恢复(?:你的)?日常|继续做自己的事|继续日常活动", line):
        out.append(("all", "resume"))
    if re.fullmatch(r"(?:请|麻烦你)?(?:先)?(?:暂停|停止|搁置)(?:一下)?(?:你的)?个人项目[吧啊啦了。！! ]*", line):
        out.append(("projects", "pause"))
    elif re.fullmatch(r"(?:请|麻烦你)?(?:恢复|继续)(?:做)?(?:你的)?个人项目[吧啊啦了。！! ]*", line):
        out.append(("projects", "resume"))
    together = re.fullmatch(r"(?:请|麻烦你)?(?:先)?(暂停|停止|搁置|别再|别|不要再?|恢复|继续)"
                            r"(?:一下|做|提)?(?:我们的)?(共读|共同阅读|合稿|共同创作|一起改稿)[吧啊啦了。！! ]*", line)
    if together:
        target = "reading" if together[2] in ("共读", "共同阅读") else "duet"
        out.append((target, "resume" if together[1] in ("恢复", "继续") else "pause"))
        return out
    hobby = re.fullmatch(r"(?:请|麻烦你)?(?:先)?(暂停|停止|搁置|别再|别|不要再?|恢复|继续)(?:一下|做|练|提)?(?:你的)?"
                         r"(兴趣练习|兴趣探索|独处练习|作曲|小曲|曲子|写小曲|写曲子|编曲|编织|织纹|数织)(?:练习)?[吧啊啦了。！! ]*", line)
    if hobby:
        subject = {"作曲": "melody", "小曲": "melody", "曲子": "melody", "写小曲": "melody",
                   "写曲子": "melody", "编曲": "melody", "编织": "weave",
                   "织纹": "weave", "数织": "nonogram"}.get(hobby[2], "hobbies")
        out.append((subject, "resume" if hobby[1] in ("恢复", "继续") else "pause"))
        return out
    topic = signal.topic
    if re.search(r"读书|阅读|读小说|再读|继续读|先别读|放弃读|那本书|那本小说|剧透", line):
        topic = "book"
    if re.search(r"别再写|继续写|先别写|别写了|写作", line):
        topic = "story"
    if re.search(r"藏头|猜字|字谜|猜谜|小游戏|别再玩|继续玩|先别玩", line):
        topic = "play"
    if re.search(r"换个爱好|试试别的爱好|换一个兴趣", line):
        out.append(("interest", "change"))
    if "页边记" in line:
        # 可以只搁下感想，继续读书。
        if re.search(r"先别|暂停|先停", line):
            out.append(("margins", "pause"))
        elif signal.act == "dismiss" or re.search(r"别再|不要|不想|别提|不用|不聊|不许|别继续", line):
            out.append(("margins", "mute"))
        elif re.search(r"恢复|继续|可以(?:再|继续)?(?:聊|讲|提|写)", line):
            out.append(("margins", "resume"))
        return out
    if topic in TOPICS or topic == "film":
        if re.search(r"别再(?:读|写|练|看|玩)|不用再(?:读|写|练|玩)|放弃(?:读|写|这本)|别(?:读|写|玩)了", line):
            out.append((topic, "abandon"))
        elif signal.act == "dismiss" or re.search(r"别剧透|不要剧透|不要再讲", line):
            out.append((topic, "mute"))
        elif re.search(r"先别(?:读|写|练|看|玩)|暂停|先停一下", line):
            out.append((topic, "pause"))
        elif re.search(r"继续(?:读|写|练|看|玩)|接着(?:读|写|练|看|玩)|可以(?:再|继续)?(?:聊|读|写|讲|提|玩)|恢复|重新开始", line):
            out.append((topic, "resume"))
    return out


def next_page(data, topic):
    for key, work in LIBRARY.items():
        if work.topic != topic:
            continue
        progress = data["progress"].get(key, {})
        index = progress.get("page", 0) if isinstance(progress, dict) and progress.get("version") == work.version else 0
        if type(index) is int and 0 <= index < len(work.pages):
            return key, index
    return None


def activity(data, slot, mind, rules, day_number, source_rows, reactions=None):
    records = data["records"]
    previous = records[-1] if records else {}
    body = rhythm(slot)
    serial = data["serial"]
    held = {k for k, v in rules.items() if v in ("pause", "abandon")}
    recent = [x.get("topic") for x in records[-3:]]
    if rules.get("all") == "pause":
        return None
    if body.resting or (slot.hour == 22 and serial % 3 != 0):
        return {"kind": "rest", "topic": "quiet", "note": "给今天留一小段空白，先不赶进度。"}
    # 卡片只是准备好的虚拟作品。没有送达时，不能说对方收到了。
    if (day_number in (7, 14, 30, 50, 100, 200, 365, 500, 730, 1000)
            and not any(r.get("day") == day_number and r["kind"] == "card" for r in records)):
        if "story" in held:
            return None
        card = {"kind": "card", "topic": "story", "note": verse(slot.toordinal(), card=True), "day": day_number,
                "feeling": "怀念"}
        if mind:
            # 只借用已核实的共同经历。保留来源供撤回后整张失效。
            for moment in reversed(mind.story.moments):
                if moment.at > slot or moment.topic in held or rules.get(moment.topic) == "mute":
                    continue
                if moment.key == "completed" and moment.topic in SUBJECTS and (slot - moment.at).days <= 14:
                    card.update(sources=list(moment.sources), context=moment.topic)
                    card["note"] += " 想记下我们一起" + SUBJECTS[moment.topic].activity + "的那一天。"
                    break
        return card
    if mind and slot.hour in (16, 19, 22) and previous.get("kind") != "reflect":
        if margin := margins.write(data, slot, mind, rules):
            return margin
        for moment in reversed(mind.story.moments):
            if moment.key not in ("keepsake", "repair", "open") or moment.at > slot:
                continue
            if (slot - moment.at).days > 10 or moment.topic in held or rules.get(moment.topic) == "mute":
                continue
            if any(set(r.get("sources", ())) & set(moment.sources) for r in records):
                continue
            note = {"keepsake": "想给他珍惜的那个片刻留一枚虚拟书签，先把日期写下来。",
                    "repair": "想了想那次说开的误会。下次没听清，我愿意先承认不确定。",
                    "open": "我想明白了一点，给我留时间把话说完，比替我选好答案更让我安心。"}[moment.key]
            return {"kind": "reflect", "topic": moment.topic or "share", "note": note,
                    "sources": list(moment.sources), "feeling": "怀念"}
    if slot.hour in (12, 16) and source_rows and "learn" not in held and rules.get("learn") != "mute":
        lesson = next((item for item in reversed(source_rows) if item[0] <= slot
                       and item[1] not in data.get("studied", ())
                       and not any(item[1] in r.get("sources", []) for r in records)), None)
        if lesson:
            _, mid, subject = lesson
            return {"kind": "lesson", "topic": "learn", "sources": [mid], "subject": subject,
                    "note": "把他分享的知识做成一张复习卡，留一个需要核对的问题。", "feeling": "好奇"}

    # 兴趣有持续性。连做同一件事后暂时降权，有时写点东西或换一本。
    wanted = {w.topic for w in mind.wishes.values() if w.active and w.own and not w.paused and w.updated <= slot} if mind else set()
    if mind:
        held.update(w.topic for w in mind.wishes.values() if w.status == "dismissed" and w.updated <= slot)
    if "privacy" in (mind.motives if mind else {}) and mind.motives["privacy"].since <= slot:
        return {"kind": "rest", "topic": "quiet", "note": "想自己安静一会儿，给未完的事留点时间。"}
    scores = {}
    today = {item["topic"] for item in records if item.get("slot", "")[:10] == slot.date().isoformat()}
    if len(today.intersection(TOPICS)) >= 2 + (day_number % 3 != 0):
        return {"kind": "rest", "topic": "quiet", "note": "今天先留在这儿。下一步明天再想。"}
    for index, topic in enumerate(TOPICS):
        if topic in held or topic in today:
            continue
        if topic == "play" and (data["progress"].get("echo", {}).get("page") != len(LIBRARY["echo"].pages)
                                or day_number < 8):
            continue
        if finished(topic, data.get("projects", {}).get(topic, 0)):
            continue
        if topic == "book" and next_page(data, topic) is None and any(
                data["progress"].get(name, {}).get("version") != work.version
                or data["progress"].get(name, {}).get("page") != len(work.pages)
                for name, work in LIBRARY.items() if work.topic == "book"):
            continue
        value = ((slot.toordinal() + serial * 3 + index * 5) % 11) / 10
        value += 1.5 * (topic in wanted) + 1.4 * (topic == data.get("interest"))
        value += .65 * (reactions or {}).get(topic, 0)
        value += 1.3 * (topic == "book" and slot.hour in (8, 19))
        value += 4 * (topic == "book" and not records)
        value += 1.6 * (topic == "tea" and slot.hour == 12)
        value += 1.2 * (topic == "story" and slot.hour == 22)
        value -= .8 * recent.count(topic) + 1.5 * (previous.get("topic") == topic)
        last = next((i for i, item in enumerate(reversed(records[-15:])) if item["topic"] == topic), 15)
        value += min(len(records), last) * .16
        if rules.get("interest") == "change" and previous.get("topic") == topic:
            value -= 4
        if rules.get(topic) == "resume" and topic not in recent:
            value += 4
        scores[topic] = value
    if not scores or max(scores.values()) < -.7:
        return {"kind": "rest", "topic": "quiet", "note": "今天先停一下，没有勉强自己找新事做。"}
    topic = max(scores, key=scores.get)
    page = next_page(data, topic)
    if not page:
        count = data.setdefault("projects", {}).get(topic, 0)
        data["projects"][topic] = count + 1
        return project_step(topic, count)
    name, index = page
    return {"kind": "read" if topic == "book" else "practice", **read_page(name, index)}


def describe(record):
    if record.get("project"):
        return (f"虚拟练习《{record['project']}》的第{record['step']}步（{record['stage']}）。"
                f"这一步已经做出的内容是「{record['note']}」")
    if record.get("work"):
        work = LIBRARY[record["work"]]
        page = record["page"]
        progress = f"读到《{work.title}》第{page}段，共{len(work.pages)}段"
        if page == len(work.pages):
            progress += "，这篇已经读完"
        return (progress + "。原文片段「" + record["excerpt"] + "」"
                + "这是你对这一段的想法「" + record["note"] + "」")
    label = {"card": "准备好、还不能假设已送达的纪念小卡片", "write": "写成的一小段原创草稿",
             "reflect": "从仍可见的对话整理出的想法", "lesson": "根据搭档转述做的复习卡，未经外部核实",
             "rest": "虚拟作息里的空白"}[record["kind"]]
    return label + "「" + record["note"] + "」"
