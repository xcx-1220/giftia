"""只整理朗读副本。标点、长度和离线学到的分句倾向共同决定换气处。"""
from __future__ import annotations

import re
import unicodedata

from voice_break_model import WEIGHTS

LIMIT = 26
END = "。！？!?"
SOFT = "，、；：,;:"
CLOSING = "」』”’）》】)]"
OPENING = "「『“‘（《【(["
CHINESE = r"\u3400-\u9fff"
READABLE = re.compile(f"[{CHINESE}A-Za-z0-9]")
DIGITS = "零一二三四五六七八九"
NUMERAL = DIGITS + "十百千万亿两点"
TRANSLATE = str.maketrans("0123456789", DIGITS)
PIVOTS = ("可是", "不过", "要是", "但是", "只是", "因为", "所以", "其实", "如果", "那就", "然后",
          "等到", "虽然", "反而", "还是", "不然", "也许", "原来", "后来", "直到", "结果", "毕竟",
          "有没有", "我想", "你想", "我也", "可我", "我就", "我才", "你就", "不如", "好像", "而且")
# 「她撑不过冬天」里的「不过」是动词补语，不能按转折词处理。
COMPLEMENT = re.compile(r"[撑熬赶听看说读写受压唱拿放忍走跑躲比打记找学想弄挤追转握接等爬忙]"
                        r"[不得](?:下去|出来|明白|起来|清楚|过|见|懂|清|住|起|到|开|完|动|惯|了|下|去|来|出|上|着)")
SPOKEN_UNIT = re.compile(
    rf"(?:百分之)?(?:负)?[{NUMERAL}]+(?:摄氏度|平方米|分钟|小时|公里|千米|公斤|厘米|秒|页|号|岁|元|块)?"
    r"|汐音|重来|重新|不对|说错了|我是说|等一下|对不起|我记错了|原来如此|我想想|更准确地说")


def features(text, boundary):
    """训练和推理共用。只看分界附近的字，不记忆整句。"""
    left, right = text[boundary - 1], text[boundary]
    yield "bias"
    yield "l" + left
    yield "r" + right
    yield "ll" + text[max(0, boundary - 2):boundary]
    yield "rr" + text[boundary:boundary + 2]
    yield "lr" + left + right
    for i, group in enumerate(("啊呀呢吗呐吧啦哎哦噢嘛呢", "的地得", "你我他她它谁", "就才先也又还再都未不别想敢能把被和跟在给",
                               "了过着", "这那每个一两有", "前后时天晚里边上来去完", "但可而却要因如然等所")):
        if left in group:
            yield "<" + str(i)
        if right in group:
            yield ">" + str(i)
    if left == right:
        yield "repeat"
    if text.startswith(PIVOTS, boundary):
        yield "pivot"


def number(raw):
    if len(raw) >= 9 or (len(raw) > 1 and raw.startswith("0")):
        return raw.translate(TRANSLATE)
    value = int(raw)
    if value < 10:
        return DIGITS[value]
    for unit, symbol in ((10000, "万"), (1000, "千"), (100, "百"), (10, "十")):
        if value >= unit:
            i, j = divmod(value, unit)
            head = "" if unit == 10 and i == 1 else number(str(i))
            tail = "" if not j else ("零" if j * 10 < unit else "") + number(str(j))
            if i and 10 <= j <= 19 and unit > 10:
                tail = ("零" if j * 10 < unit else "") + "一" + number(str(j))
            return head + symbol + tail


def clock(match):
    hour, minute, seconds = match.groups()
    tail = "整" if minute == "00" and not seconds else number(minute) + "分"
    if seconds:
        tail += number(seconds) + "秒"
    return number(str(int(hour))) + "点" + tail


def quantities(match):
    sign, whole, fraction, unit = match.groups()
    value = number(whole)
    if fraction:
        value += "点" + fraction.translate(TRANSLATE)
    if unit == "%":
        value = "百分之" + value
    elif unit == "°C":
        value += "摄氏度"
    return ("负" if sign else "") + value


def spoken_symbols(raw):
    """Expand numeric ranges before a minus sign, decimal or percent sign can lose its context."""
    raw = raw.replace("〇", "零").replace("−", "-")
    # 先保留时间段的连接词。整零秒和整零分只念一次「零」，05 仍念「零五」。
    raw = re.sub(r"(?<=\d)\s*[-–—~至]\s*(?=(?:[01]?\d|2[0-3]):[0-5]\d)", "到", raw)

    def precise(match):
        minute, second = ("零" if value == "00" else number(value) for value in match.groups()[1:])
        return number(str(int(match[1]))) + "点" + minute + "分" + second + "秒"

    raw = re.sub(r"(?<![\d:])([01]?\d|2[0-3]):([0-5]\d):([0-5]\d)(?!\d)", precise, raw)
    raw = re.sub(r"(?<![.\d])(-?\d+(?:\.\d+)?)\s*%?\s*[-–—~至到]\s*(-?\d+(?:\.\d+)?)\s*%",
                 r"\1%到\2%", raw)
    raw = re.sub(r"(?<=\d)\s*[~–—]\s*(?=-?\d)", "到", raw)
    raw = re.sub(r"¥\s*(-?\d+(?:,\d{3})*(?:\.\d+)?)(?![\d.]|,\d{3}|\s*元)", r"\1元", raw)
    raw = re.sub(r"(?<=[0-9])\s*(km|cm|kg|°[cC])\b",
                 lambda m: {"km":"公里", "cm":"厘米", "kg":"公斤", "°c":"摄氏度"}[m[1].lower()],
                 raw, flags=re.ASCII | re.I)
    return raw


def clean(raw, *, seventh=False):
    # 不让引文编号、代码块、图片地址、表情或 Markdown 语法变成台词。
    raw = re.sub(r"(?s)(?:```|~~~).*?(?:```|~~~|\Z)", "\n", raw)
    raw = re.sub(r"!?\[([^\]\n]*)\]\((?:https?://|/)[^)\n]*\)", r"\1", raw)
    raw = re.sub(r"(?i)https?://[^\s，。！？、；：）】」<>]+|[A-Z0-9_.+-]+@[A-Z0-9.-]+\.[A-Z]+", "", raw)
    raw = re.sub(r"\[(?:p|m)\.\d+\]|`[^`\n]*(?:[=/{}<>]|::)[^`\n]*`", "", raw)
    raw = re.sub(r"(?m)^[ \t]*(?:[-+*#>]+|\d{1,3}[.)、])[ \t]+", "", raw)
    raw = unicodedata.normalize("NFKC", raw)
    if seventh:
        raw = spoken_symbols(raw)
    raw = re.sub(r"(?<![a-z])xiyin(?![a-z])", "汐音", raw, flags=re.ASCII | re.I)
    raw = re.sub(r"(?<=\d)\s*[-—~至]\s*(?=\d{1,2}:\d\d)", "到", raw)
    raw = re.sub(r"(?<=\d)\s*[-~]\s*(?=\d+%)", "到", raw)
    raw = re.sub(r"(\d{1,2})月(\d{1,2})(?=[日号])",
                 lambda m: number(str(int(m[1]))) + "月" + number(str(int(m[2]))), raw)
    raw = re.sub(r"\b([12]\d{3})[-/.](0?[1-9]|1[0-2])[-/.](0?[1-9]|[12]\d|3[01])(?!\d)",
                 lambda m: m[1].translate(TRANSLATE) + "年" + number(str(int(m[2]))) + "月" +
                 number(str(int(m[3]))) + "日", raw, flags=re.ASCII)
    raw = re.sub(r"(?<![0-9])(?:[12][0-9]{3})(?=年)", lambda m: m[0].translate(TRANSLATE), raw)
    raw = re.sub(r"(?<!\d)([01]?[0-9]|2[0-3]):([0-5][0-9])(?::([0-5][0-9]))?(?!\d)", clock, raw)
    raw = re.sub(r"(?<=[0-9])[,](?=[0-9]{3}(?:\D|$))", "", raw)
    raw = re.sub(r"((?<![0-9])-)?([0-9]+)(?:\.([0-9]+))?(%|°C)?", quantities, raw)
    raw = re.sub(r"(?<=[一二三四五六七八九零十百千万亿])[-–—](?=[一二三四五六七八九零十百千万亿])", "到", raw)
    raw = re.sub(r"\.{2,}|…+|—+", "…", raw)
    raw = re.sub(r"\.+", "。", raw)
    raw = raw.translate(str.maketrans(",;:?!()", "，；：？！（）"))
    raw = re.sub(fr"[^{CHINESE}a-zA-Z{END}{SOFT}…「」『』“”‘’（）《》【】\s]", "", raw)
    raw = re.sub(r"([。！？；，、：…])(?:[。！？；，、：…])+", r"\1", raw)
    lines = []
    for line in raw.splitlines():
        line = " ".join(line.split())
        if not READABLE.search(line):
            continue
        if lines and lines[-1].rstrip(CLOSING)[-1:] not in END + SOFT + "…":
            lines[-1] += "。"
        lines.append(line)
    return "".join(lines)


def boundary_cost(text, i):
    a, b = text[i - 1], text[i]
    if b in END + SOFT + CLOSING + "…" or a in OPENING:
        return 90
    if a in END or a in CLOSING and i >= 2 and text[i - 2] in END:
        return -5
    if a in SOFT + "…":
        return -2
    if (text[max(0, i - 3):i].endswith(PIVOTS) or b in "的得地了着过"
            or (a in "我你他她它" and text[max(0, i - 4):i - 1].endswith(PIVOTS))):
        return 20
    if text.startswith(PIVOTS, i):
        return .5
    if a.isspace() or b.isspace():
        return 14 if text[i:].lstrip().startswith(("的", "得", "地")) else 4
    if (a.isascii() and b.isascii()) or (a in NUMERAL and b in NUMERAL + "个年月日号秒分时度元岁"):
        return 65
    score = sum(WEIGHTS.get(key, 0) for key in features(text, i))
    return 8 - max(-4, min(4, score)) * 1.8


CORRECTION = ("等等", "不对", "我说错了", "我记错了", "是我听错", "我听错了", "我说反了",
              "我弄错了", "是我弄错了", "说真的", "认真说", "不开玩笑了", "我刚才没听清")


def spoken_mood(parts, index, mood):
    """用当前这条回复里的明确改口收起玩笑。保留夜里轻声、安慰、本人边界等语气。"""
    if mood not in ("bright", "curious", "calm", "shy"):
        return mood
    for i in range(index, -1, -1):
        clause = parts[i].lstrip(" ，…")
        if clause.startswith(CORRECTION):
            if i == index:
                return "thoughtful"
            return "calm" if mood in ("bright", "curious") else mood
    return mood


def phrases(text, *, linked=False, fifth=False, sixth=False, seventh=False, eighth=False, ninth=False,
            expression=None, pilot=False):
    eighth = eighth or ninth
    seventh = seventh or eighth
    text = clean(text, seventh=seventh)
    if not text:
        return []
    sixth = sixth or seventh
    fifth = fifth or sixth
    linked = linked or fifth
    n = len(text)
    early = 0
    if fifth:
        # 完整的短答可先播，逗号、引文、问号的语气不能拿陈述句录音替代。
        from voice_engine import short_name
        end = re.search("[。！？]", text[:12])
        if end and short_name(text[:end.end()], fifth=True, sixth=sixth, seventh=seventh, eighth=eighth, ninth=ninth,
                              expression=expression):
            rest = text[end.end():]
            paired = sixth and short_name(rest, sixth=True, seventh=seventh, eighth=eighth, ninth=ninth, expression=expression)
            # 短应之后的一句若来不及合成，整句共用一次开口，减少答应之后突然停顿。
            enough = len(READABLE.findall(rest)) >= 5
            if eighth and len(text[:end.end()]) <= 4 and len(text) <= 17:
                enough = False
            if ninth and len(READABLE.findall(text[:end.end()])) <= 3:
                # 「嗯」或「我想想」的时长常短于下一段的合成时间。保持同一口气，避免说完短答又空等。
                enough = False
            if paired or enough:
                early = end.end()
    # 动态规划同时看下一口气，避免把最后两三个字单独留给下一次合成。
    cost, cut = [0.] * (n + 1), [n] * n
    units = [0.]
    for ch in text:
        units.append(units[-1] + (0 if ch.isspace() else .45 if ch.isascii() else 1))
    breaks = [0.] + [boundary_cost(text, i) for i in range(1, n)] + [0.]
    if sixth:
        for word in COMPLEMENT.finditer(text):
            for boundary in range(word.start()+1, word.end()):
                breaks[boundary] += 65
    if seventh:
        for word in SPOKEN_UNIT.finditer(text):
            for boundary in range(word.start()+1, word.end()):
                breaks[boundary] += 75
    if eighth:
        for phrase in CORRECTION:
            for word in re.finditer(phrase, text):
                if word.start() and text[word.start()-1] in END + SOFT + "…":
                    breaks[word.start()] -= 7
                for boundary in range(word.start()+1, word.end()):
                    breaks[boundary] += 60
    for start in range(n - 1, -1, -1):
        target = 15 if not start else 18
        if linked:
            target = 15 if not start else 20
        if fifth:
            # 短答可直接播放。它后面的第一段也要尽量趁这口气准备好。
            target = 11 if early and start == early else 12 if not start else 18
        if sixth:
            target = 10 if start == early else 16
        if seventh:
            target = 10 if start == early else 15
        best = float("inf")
        for end in range(start + 1, min(n, start + LIMIT) + 1):
            size = units[end] - units[start]
            loss = 11 + .14 * max(0, size - target) ** 2 + .7 * max(0, 9 - size) ** 2
            if size > 19 and not any(c in text[start:end - 1] for c in "。！？；，：…"):
                loss += (size - 19) * 1.6
            loss += cost[end] + breaks[end]
            if linked and end < n:
                # 优先完整语义和自然衔接，避免逗号后留下孤立的称呼、虚词或半个时间。
                if text[end-1] in END and size >= 7:
                    loss -= 1.8
                elif text[end-1] in "、，" and size < 12:
                    loss += 3
                if text[end-1] in NUMERAL and text[end] in NUMERAL + "时分秒元块号月日页岁度":
                    loss += 75
                if text[end-1:end+1] == "汐音" or text[end-1] in "不没未别无":
                    loss += 65
                if text.startswith(("可我", "可是", "不过", "等一下", "算了"), end):
                    loss -= 2.8
                if fifth and start == early and text[end-1] in END and size >= 6:
                    loss -= 4
                if sixth:
                    # 第一段先找完整的句号。相邻两段太悬殊时，预取来不及，容易突然停住。
                    following = units[cut[end]] - units[end]
                    loss += .18 * max(0, following - 1.45 * size) ** 2
                    if start == early and text[end-1] in END and size >= 6:
                        loss -= 5
                    if text[end-1] in "，；" and size >= 9 and following >= 8:
                        loss -= 2.5
                    if seventh:
                        # 下一段不能暖机时只播很长的一口气。修正、转折优先留在标点完整的一侧。
                        loss += .30 * max(0, following - 1.28 * size) ** 2
                        if text[end-1] in "。！？，；…" and text.startswith(
                                ("等等", "不对", "我说错了", "我是说", "我记错了", "还是"), end):
                            loss -= 3
                        elif text[end-1] not in END + SOFT + CLOSING + "…":
                            loss += 3 if pilot else 10
                # 连读时只预取下一段。长段一旦重读，常会等到上一段结束还没准备好。
                # 仍允许长专名或数字作为整体，优先把能在标点处分开的两句拆短。
                if seventh and not pilot:
                    loss += .4 * max(0, size - 19) ** 2
            if loss < best:
                best, cut[start] = loss, end
        cost[start] = best
    start = early
    parts = [text[:early]] if early else []
    while start < n:
        part = text[start:cut[start]].strip()
        if READABLE.search(part):
            parts.append(part)
        start = cut[start]
    return parts


def pause_ms(text, profile):
    mark = text.rstrip(CLOSING)[-1:]
    base = 270 if mark in END else 295 if mark == "…" else 130 if mark in SOFT else 65
    adjust = min(65, max(-35, ((profile or {}).get("pauseMs", 180) - 180) * .42))
    if profile and (profile.get("sixth") or profile.get("seventh") or (profile.get("eighth") or profile.get("ninth"))):
        mood = profile.get("expression")
        gap = 105 if mark in END else 215 if mark == "…" else 84 if mark in "；：" else 29 if mark in SOFT else 0
        if mark in END and mood in ("quiet", "shy", "tender", "thoughtful"):
            gap += 32
        if mark in "！？" and mood in ("bright", "curious"):
            gap -= 30
        if profile.get("seventh") or (profile.get("eighth") or profile.get("ninth")):
            if mark in "，、":
                gap = 17
            elif mark in END:
                gap -= 18
            if text.rstrip(END + SOFT + CLOSING + "…").endswith(("我说错了", "等等", "我记错了", "不对", "等一下")):
                gap = max(gap, 92)
        if ((profile.get("eighth") or profile.get("ninth"))
                and text.rstrip(END + SOFT + CLOSING + "…").endswith(CORRECTION)):
            gap = max(gap, 125)
        return max(0, round(gap + adjust * (.75 if mark in END + "…" else .35)))
    if profile and profile.get("fifth"):
        # 音频本身留有气口。这里只补足标点和当下语势需要的间隔。
        mood = profile.get("expression")
        gap = 128 if mark in END else 205 if mark == "…" else 86 if mark in "；：" else 34 if mark in SOFT else 0
        if mark in END:
            if mood in ("bright", "curious"):
                gap -= 42 if mark in "！？" else 18
            elif mood in ("quiet", "shy", "thoughtful"):
                gap += 26
        return max(0, round(gap + adjust * (.82 if mark in END + "…" else .36)))
    if profile and profile.get("linked"):
        base = 218 if mark in END else 270 if mark == "…" else 104 if mark in SOFT else 58
        if mark in "！？" and profile.get("expression") in ("curious", "bright"):
            base -= 42
        return max(0, round(base + adjust * .58 - 95))
    # 合成器首尾已留过渡和余音。
    return max(0, round(base + adjust - 125))
