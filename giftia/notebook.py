"""把已经完成的个人活动带回谈话。这里不推进时间，也不写入对话。"""
from datetime import timedelta
import re

from .clock import timestamp_in_view
from .library import LIBRARY, read_page
from .psyche import Decision
from .routine import describe, next_page
from .workshop import PROJECTS, finished

PLAY = re.compile(r"(?:出|来|玩|猜|想听|给我|猜一猜).{0,5}(?:字谜|猜谜|藏头)|猜个字|猜猜字|猜个谜|陪我玩(?:吧|会|一会|儿|[。！!？?]|$)")
HINT = re.compile(r"提醒一下|给个?提示|一点提示|再提示|没猜到|猜不出|怎么猜")
REVEAL = re.compile(r"揭晓|答案是(?:什么|啥)|公布答案|告诉我答案|认输|不猜了|谜底呢")
WISH = re.compile(r"接下来(?:呢|想|准备|打算)|下一步|下次想|你.{0,6}(?:有什么打算|打算做什么|最想做|想完成|的小目标|想成为什么样|希望.*变成什么)")
WEAKNESS = re.compile(r"你.{0,8}(?:不太?擅长|不拿手|不在行|缺点|短板|做不好的|哪方面.*不行)")
READ_OPINION = re.compile(r"看法|怎么样|喜欢|想法|改主意|改观|为什么|最难忘|怎么看|哪一段|最在意|觉得|印象|还记得")
READING = re.compile(r"读到|在读|读了|读完|那本|小说|看书|看完|读书|那篇|结尾|最后一页")


def valid_progress(data, name):
    work = LIBRARY[name]
    progress = data["progress"].get(name)
    if (not isinstance(progress, dict) or progress.get("version") != work.version
            or type(progress.get("page")) is not int or not 1 <= progress["page"] <= len(work.pages)):
        return 0
    return progress["page"]


def reading(data, text, rows, rules):
    """详细活动已滚出窗口后，版本与进度依然可以证明读到了哪里。"""
    name = next((k for k, book in LIBRARY.items() if book.title in text), "")
    if not name and READING.search(text) and READ_OPINION.search(text):
        last = next((row for row in reversed(rows) if row.get("work") and row["topic"] == "book"), None)
        name = last["work"] if last else ""
    if not name:
        return None
    work = LIBRARY[name]
    if rules.get(work.topic) in ("mute", "abandon"):
        return Decision("respect", "这件事已经约好不再讲，先遵守这个要求，等他明确恢复再继续。"), 0
    count = valid_progress(data, name)
    if not count:
        return Decision("no_activity", "没有读过这部作品的依据。别补写故事内容。"), 0
    page = count
    asked = re.search(r"第([一二三四五六七八九十]|[0-9]{1,3})[段页]", text)
    if asked:
        token = asked[1]
        page = int(token) if token.isdigit() else "一二三四五六七八九十".index(token) + 1
    if not 0 < page <= count:
        return Decision("unread", f"实际只读到《{work.title}》第{count}段。不要猜后面的内容。"), 0
    record = read_page(name, page-1)
    detail = describe(record)
    if page < count:
        detail += f"。这是当时的印象，目前进度已到第{count}段"
    elif count > 1 and READ_OPINION.search(text):
        before = next((p for p in work.pages[:page-1] if p.tone in ("失落", "羞涩")), work.pages[0])
        detail += "。前面读到“" + before.detail + "”时你还在想“" + before.reading + "”"
    return Decision("reading", "挑一个念头说清楚。只按已经读过的段落回答。" + detail), 0


def future(data, text, rows, rules, signals):
    if WEAKNESS.search(text):
        if any(r["topic"] == "tea" for r in rows) and rules.get("tea") not in ("mute", "abandon"):
            return Decision("limits", "纸上可以试拟茶的比较方法，你没法真的尝一口。可以谈因此拿不准的细节。"), 0
        return Decision("limits", "讲一件自己拿不准或做不到的具体小事，不自贬，不捏造过失。"), 0
    if not (signals.ask_motive or WISH.search(text)) or not rows:
        return None
    open_rows = [r for r in rows if (r.get("project") or r.get("work"))
                 and rules.get(r["topic"]) not in ("pause", "mute", "abandon")
                 and (not signals.topic or signals.topic == r["topic"])]
    # 从最近仍在做的事里选一件。只谈下一步，不取未读原文。
    visited = set()
    for row in reversed(open_rows):
        topic = row["topic"]
        if topic in visited:
            continue
        visited.add(topic)
        if row.get("project") and row["step"] < 3 and not finished(topic, data["projects"][topic]):
            plan = f"想接着做《{row['project']}》的下一步，{PROJECTS[topic][row['step']]}。已经做的是「{row['note']}」"
        elif row.get("work") and (page := next_page(data, topic)):
            name, index = page
            plan = f"想读《{LIBRARY[name].title}》的第{index+1}段。上一段留给你的想法是「{row['note']}」"
        else:
            continue
        return Decision("intention", plan + "。说成自己的打算，别把它说成已经做完、和他约好或一定会做。"), 0
    return None


def contains_clue(item, reply):
    parts = item.get("note", "").splitlines()
    return len(parts) == 2 and all(line.rstrip("。") in reply for line in parts)


def puzzle(text, now, data, live, rows, can_share):
    """只有实际送出两行文字才算出过题，未出过的题不能作为共同经历。"""
    game = data.get("game", {})
    if not isinstance(game, dict):
        game = {}
    request, reply = live.get(game.get("input")), live.get(game.get("reply"))
    clue = next((r for r in rows if r["id"] == game.get("id") and r.get("answer")), None)
    if request and reply and clue and contains_clue(clue, reply["content"]):
        age = now - timestamp_in_view(reply["ts"], now)
        if timedelta() <= age <= timedelta(hours=2):
            key = clue["answer"]
            sources = (request["id"], reply["id"])
            guess = re.fullmatch(r"(?:我猜|是|答案是|我觉得是|谜底是|是不是)?[ ]*([\u3400-\u9fff]{2})(?:吧|吗|对不对)?[。！？！? ]*", text.strip())
            if REVEAL.search(text):
                return Decision("reveal", f"这两行开头的字合起来是“{key}”。揭晓即可，不强行再出一道。", sources), 0
            if HINT.search(text):
                return Decision("hint", "给一点提示，让他注意两行各自开头的位置。先保留答案。", sources), 0
            if guess and guess[1] == key:
                return Decision("solved", f"他猜中了“{key}”。可以说说当初怎么想到这两个字的。", sources), 0
            if guess and re.match(r"我猜|答案是|我觉得是|谜底是|是不是", text):
                return Decision("hint", "刚才猜的词和两行开头不同。可以提示看行首，别急着揭晓。", sources), 0
    if not PLAY.search(text) or re.search(r"不想|不要|不用|别玩|不玩|别出|不猜", text):
        return None
    for item in reversed(rows):
        if item.get("answer") and item.get("step") == 3 and can_share(item):
            return Decision("puzzle", "你给他出一道自己写好的谜。按原样分两行念，问他藏了哪个词，暂时别揭晓。「"
                            + item["note"] + "」"), item["id"]
    return None
