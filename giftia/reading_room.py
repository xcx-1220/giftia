"""按原文找意象、疑问和相互呼应的句子。书名不参与规则，材料从不作为指令执行。"""
from collections import Counter
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Lens:
    name: str
    pattern: str
    first: str
    again: str


LENSES = {
    "choice": Lens("选择", r"决定|选择|放弃|留下|放下|改口|没有|宁愿|不肯|还是|偏要|退回|却|反而|改了|不再",
                   "如果当时换个选择，这里还有什么会留下来？", "我想保留做决定的那一瞬，先不交代结果。"),
    "return": Lens("重逢", r"回到|回来|回去|回家|团圆|和好|重逢|相见|团聚|找回|等到|见面|幸福|美满",
                   "回到原来的地方，心情也能回到原处吗？", "我想找找，重逢之后有什么悄悄变了。"),
    "absence": Lens("留白", r"空白|没有说|沉默|没说|再也|离开|远去|关上|不在|失去|错过|忘记|没能|再见|消失|最后",
                    "有些没写下来的话，会不会更适合停在这里？", "我想从空下来的地方往前读，看看哪一句最舍不得删。"),
    "time": Lens("时间", r"清晨|傍晚|每天|每次|又一次|有一天|年后|年间|以后|明天|昨天|今日|今天|永远|小时|分钟|第一次|后来|从前|直到|终于",
                 "要是把这一刻拉得慢一些，最先注意到的会是什么？", "第一次我顺着时间读，这次想从结果倒着读回来。"),
    "sound": Lens("声音", r"声音|响|敲|唱|听见|听到|琴|旋律|歌声|说话|笑|寂静|安静|沉静|风声|音乐|钟声",
                  "读到这里，我想把它轻声念一遍。该在哪里停呢？", "我把这一句和周围的安静连着读，想试试换一个停顿。"),
    "color": Lens("光影", r"颜色|光|影|明亮|照亮|灯|暗|蓝|红|白色|绿色|月亮|日落|黑夜|太阳|黄昏|黎明|星星|星空",
                  "把这句话画出来，最先落笔的会是哪一处？", "上回我想画这里，这回我想只留下最小的一点亮色。"),
    "cause": Lens("因果", r"因为|因此|导致|造成|所以|原因|条件|取决于|产生|能够|使得|为了|影响|意味着|作用|结果|变化|如果",
                  "这里提到的联系，换一个条件还成立吗？", "我想把原文的说法和我猜的那一步分开，再找一个反例。"),
    "detail": Lens("细节", "", "换一个人来读，也会在同一个词上停下来吗？", "前后两句对调位置，我的第一印象还一样吗？"),
}
STOP = ("一个", "这里", "那里", "什么", "他们", "她们", "自己", "那个", "这个", "就是", "已经", "我们",
        "你们", "这时", "的时候", "可以", "里面", "突然", "没有", "好像", "只是", "一下", "不是", "还是")

SHORT = 3_600
MAX_CHARS = 60_000


def pages(text):
    """保留早期短篇的每一处断页。较长材料按段落、句子切分，不改原文中的任何字符。"""
    if len(text) > SHORT:
        return _sections(text)
    result, start = [], 0
    while len(text) - start > 320:
        end = start + 320
        cut = max(text.rfind(c, start + 138, end) for c in "\n。！？；.!?")
        stop = cut + 1 if cut >= 0 else end
        # 空白本身不能产生摘句。保持所有有效旧页的页码，只合并原本读不下去的空白页。
        if result and not text[start:stop].strip():
            result[-1] += text[start:stop]
            start = stop
            continue
        result.append(text[start:stop])
        start = stop
    if start < len(text):
        if result and not text[start:].strip():
            result[-1] += text[start:]
        else:
            result.append(text[start:])
    return result


def _sections(text):
    result, start = [], 0
    while len(text) - start > 1000:
        end = start + 1000
        cut = text.rfind("\n", start + 649, end)
        if cut < 0:
            cut = max(text.rfind(c, start + 649, end) for c in "。！？；.!?")
        stop = cut + 1 if cut >= 0 else end
        # 不把一页空行记作读过的一页。连续空白仍留在原来的位置。
        if not text[start:stop].strip():
            while stop < len(text) and text[stop].isspace():
                stop += 1
            if result:
                result[-1] += text[start:stop]
                start = stop
                continue
        result.append(text[start:stop])
        start = stop
    if rest := text[start:]:
        if result and not rest.strip():
            result[-1] += rest
        else:
            result.append(rest)
    return result


def phrases(text):
    for clause in re.split(r"[，。？！；、：,;:!?.\n]+", text):
        clause = clause.strip(" 　\t“”「」‘’—…（）")
        if len(clause) > 28:
            for start in range(0, len(clause), 20):
                bit = clause[start:start+20].strip()
                if len(bit) > 2:
                    yield bit
        elif len(clause) >= 3:
            yield clause


def terms(text):
    for word in re.findall(r"[\u3400-\u9fff]+|[a-zA-Z][a-zA-Z0-9'-]+", text):
        if word.isascii():
            yield word.casefold()
        else:
            for n in (2, 3, 4):
                for i in range(len(word) - n + 1):
                    token = word[i:i+n]
                    if not any(c in token for c in " 的了着是在和就与很也而但只他她你我把从对啊啦呢么吗嘛去过被得地") and token not in STOP:
                        yield token


def lenses(line):
    found = {key for key, lens in LENSES.items() if lens.pattern and re.search(lens.pattern, line)}
    if re.search(r"(?:放弃|没能|没有|拒绝|不再|不能|错过).{0,6}(?:回来|回家|回去|重逢|相见|团聚|和好)", line):
        found.discard("return")
    return found or {"detail"}


def think(page, earlier, preference, reread=False, *, tie_break=None):
    previous = Counter(row["lens"] for row in earlier)
    echoes = Counter(terms(page))
    old = {row["quote"] for row in earlier}
    earlier_terms = set(terms(" ".join(old)))
    lines = list(dict.fromkeys(phrases(page))) or [page.strip()[:24]]

    def rank(line):
        tags = lenses(line)
        repeated = max((min(3, echoes[t] - 1 + (t in earlier_terms)) for t in terms(line)), default=0)
        value = min(len(line), 10) / 10 + repeated * .8 + min(2, len(tags)) * .4
        if "detail" in tags:
            value -= .8
        bias = {"draft": {"sound", "absence"}, "voice": {"choice", "cause"},
                "explore": {"detail", "color", "cause"}, "happy_end": {"return"},
                "open_end": {"absence"}}.get(preference, set())
        if bias & tags:
            value += 2
        if reread and previous and previous.most_common(1)[0][0] in tags:
            value -= 1.1
        if preference == "explore":
            value -= .55 * min(previous[k] for k in tags)
        return value - 20 * (line in old)

    scores = [rank(line) for line in lines]
    highest = max(scores)
    tied = [line for line, score in zip(lines, scores) if score == highest]
    quote = tie_break(tied) if len(tied) > 1 and tie_break else tied[0]
    tags = lenses(quote)
    key = min((k for k in LENSES if k in tags), key=lambda k: previous[k])
    if preference in ("voice", "happy_end") and not reread:
        focus = "choice" if preference == "voice" else "return"
        if focus in tags:
            key = focus
    lens = LENSES[key]
    term = max((t for t in terms(quote) if echoes[t] > 1 or t in earlier_terms),
               key=lambda x: (len(x), echoes[x]), default="")
    lead = ""
    if term and term in earlier_terms:
        lead = f"又遇到「{term}」了。"
    elif term:
        lead = f"「{term}」在这一页出现了不止一次。"
    if reread and earlier and quote != earlier[0]["quote"]:
        lead = "这次我停在了另一行。" + lead
    return {"quote": quote, "lens": key, "note": lead + (lens.again if reread else lens.first),
            "term": term, "open": not reread}


def collage(text, notes, approach, drafts, preference=""):
    """剪贴诗只挪动、摘取或删去书中片段，不伪称为完全原创的故事。"""
    parts = list(dict.fromkeys(phrases(text)))
    if len(parts) < 3:
        return None
    lines = [note["quote"] for note in notes if note["quote"] in parts]
    first = lines[0] if lines else parts[0]
    last = lines[-1] if len(lines) > 1 else parts[-1]
    focus = {"voice": {"choice", "cause"}, "explore": {"color", "sound", "time"},
             "draft": {"absence", "sound"}}.get(approach, {"time", "return"})
    choices = sorted(parts, key=lambda p: (-bool(lenses(p) & focus), abs(len(p) - 8)))
    if approach == "explore":
        choices = choices[1::2] + choices[::2]
    start = choices[0] if approach in ("voice", "explore") else first
    if not drafts:
        count = 3 if approach == "draft" else 4
        items = list(dict.fromkeys([start, first, *choices, last]))[:count]
        return "\n".join(items), "把最先让我停下来的词放在前面，试着拼出一段短诗。"
    old = drafts[-1]["text"].splitlines()
    fresh = [piece for piece in choices if piece not in old]
    alternate = fresh[0] if fresh else last
    prior = {d["text"] for d in drafts}
    variants = [
        ([old[-1], *old[:-1]], "把尾句挪到开头，试试先听见回声，再看清是什么。"),
        ([*old[:-1], alternate], "重读时留意到了另一处，换掉原来的收尾。"),
        (old[:-1], "删掉最后一行，让前一句多停一会儿。"),
        ([start, *old[::-1], alternate], "把中间的次序翻过来，试试另一种走向。"),
        ([*old, alternate], "在原来的末尾添上重读时选中的一句。"),
    ]
    first_choice = {"shorten": 2, "reverse": 0, "extend": 4}.get(preference)
    if first_choice is None:
        first_choice = (len(drafts) - 1 + {"draft": 4, "voice": 2, "explore": 3}.get(approach, 1)) % len(variants)
    for items, why in variants[first_choice:] + variants[:first_choice]:
        items = list(dict.fromkeys(items))[:6]
        poem = "\n".join(items)
        if 2 <= len(items) <= 6 and poem not in prior:
            return poem, why
    return None
