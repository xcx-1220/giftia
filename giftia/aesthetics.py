"""选择一稿时，把练习的数字和想留住的一处分别比较。只根据真稿作判断。"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import groupby, pairwise

from . import crafts

THEME = {"melody": "contrast", "weave": "space", "nonogram": "beginning"}
# 同一个「留下」在三个问题里的方向不同。长色带给眼睛留白，明朗的第一步让人容易起笔。
LANDMARK = {"melody": 1, "weave": -1, "nonogram": 1}
AIMS = {
    "melody": (
        "想把散开的音慢慢接上，先让一句话能唱完。",
        "想试试跳得很远的两个音，接起来和直接跳过去，哪种更像这首曲子。",
        "想在平顺的地方留一次突然的起伏，让那一小节先冒出来。",
    ),
    "weave": (
        "想把太长的色带拆开，让中间和边上的颜色都看得清。",
        "想比比连着的一片颜色和细密的针脚，哪种更衬中间的纹样。",
        "想在细碎的花纹间留一小段单色，给眼睛歇一歇。",
    ),
    "nonogram": (
        "想收掉太显眼的提示，还能一步一步把它推完。",
        "想试试第一行就给足提示，和要来回看几次，玩起来有什么差别。",
        "想留一行一看就能填的提示，先让人有地方下笔。",
    ),
}
WHY = {
    "melody": ("直接跳过去，那一下反而醒目。", "把这一下接起来，我更喜欢前后连着的感觉。"),
    "weave": ("这块地方素一点，旁边的小花纹更显眼。", "把长色带拆开一点，旁边的纹样也能透出来。"),
    "nonogram": ("我舍不得这个起点，想让人能先落一笔。", "我想把第一步藏得深些，给人多留一点自己推的乐趣。"),
}


def goal(kind, pattern):
    """只用这次获准的分句长短、格数或音高。先定想试的方向，看到稿子后仍可以改主意。"""
    edges = list(pairwise(pattern))
    if not edges:
        return 0
    if kind == "melody":
        # 一串数本来就跳来跳去，试着连起来。相邻的数多半接近，想留一点反差。
        count = sum(abs(a - b) <= 3 for a, b in edges)
    elif kind == "weave":
        count = sum(a != b for a, b in edges)
    else:
        # 分句长短相差很大，先让人找到能落笔的地方。
        count = sum(abs(a - b) >= 3 for a, b in edges)
    ratio = count / len(edges)
    return 1 if ratio >= 0.68 else -1 if ratio <= 0.32 else 0


def aim(kind, target):
    return AIMS[kind][target + 1]


def features(work):
    """每个特征都有可人工核对的位置。同一稿重算，不拿另一稿的第几音指代它。"""
    if work["type"] == "melody":
        notes = work["notes"]
        tick = 0
        number = [0] * 8
        for i, (pitch, duration, _) in enumerate(notes[:-1]):
            bar = tick // 16
            number[bar] += bool(pitch)
            other = notes[i + 1][0]
            distance = abs(other - pitch)
            if pitch and other and distance > 5:
                name = "往上" if other > pitch else "往下"
                label = f"第 {bar + 1} 小节第 {number[bar]} 个音{name}跳了 {distance} 个半音"
                yield (bar, tick, pitch, other), distance, label
            tick += duration
        return
    rows = work["rows"]
    for axis, lines in (("行", rows), ("列", crafts._columns(rows))):
        for i, row in enumerate(lines, 1):
            if work["type"] == "nonogram":
                clue = crafts._clue(row)
                if not clue or sum(clue) + len(clue) - 1 == len(row):
                    label = f"第 {i} {axis}只看提示就能填完"
                    yield (axis, i, row), sum(clue), label
            else:
                start = 1
                for color, run in groupby(row):
                    size = sum(1 for _ in run)
                    if size >= 5:
                        label = f"第 {i} {axis}从第 {start} 格起，连着 {size} 格都是同一种颜色"
                        yield (axis, i, start, size, color), size, label
                    start += size


@dataclass(frozen=True)
class Choice:
    index: int
    reason: str
    lean: int = 0
    protected: bool = False
    feature: str = ""


def choose(works, target, *, hint=0, joint=False):
    """用现有版本作两次对照。技术评分相同，合稿可以靠确实不同的细节胜出。

    比较锚点只能来自原稿。搭档指定的位置负责约束改稿，不能替她表态。
    """
    kind = works[0]["type"]
    measured = [crafts.measure(work) for work in works]
    best = min(range(len(works)), key=lambda i: (measured[i], -i if joint else i))
    base = {key: (weight, name) for key, weight, name in features(works[0])}
    actual = [{f[0] for f in features(work)} for work in works]
    missing = [f for f in base if f not in actual[best]]
    if missing:
        feature = max(missing, key=lambda key: base[key][0])
        preserve = [n for n, group in enumerate(actual) if feature in group]
        older = min(preserve, key=lambda i: (measured[i], -i if joint else i))
        sign = LANDMARK[kind]
        prefer = target > 0 or target == 0 and hint == sign
        number = older if prefer else best
        mark = base[feature][1]
        if prefer and measured[older] > measured[best]:
            note = f"另有一稿，{crafts.METRICS[kind]}少 {measured[older] - measured[best]} 处。"
        else:
            note = ""
        note += (mark if prefer else "原先" + mark) + "。" + WHY[kind][0 if prefer else 1]
        return Choice(number, note, sign if prefer else -sign, prefer, mark)
    if measured[best] < measured[0]:
        note = f"{crafts.METRICS[kind]}从 {measured[0]} 处减到了 {measured[best]} 处。"
        return Choice(best, note)
    if joint:
        where = next(
            (
                i + 1
                for i, (first, last) in enumerate(zip(crafts.units(works[0]), crafts.units(works[best])))
                if first != last
            ),
            0,
        )
        if where:
            return Choice(best, crafts.label(kind, where) + "换过了。这一处和原来不一样，我想多留一会儿。")
    return Choice(best, "我还拿不准改动有没有用。先留着最初的样子。")
