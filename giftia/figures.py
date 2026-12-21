"""把连续三截的相对长短试进三种作品。作品能否保留这个念头，直接在稿件上重算。"""

from __future__ import annotations

from itertools import groupby

from . import crafts


def ranks(values):
    order = sorted(set(values))
    return [order.index(x) + 1 for x in values]


def notice(pattern):
    """从前十六个分句里挑一处局部反差。三截等长或只差一个字时不强行开题。"""
    best = None
    for start in range(len(pattern) - 2):
        values = pattern[start : start + 3]
        a, b, c = shape = ranks(values)
        spread = max(values) - min(values)
        if spread < 2:
            continue
        score = ((a - b) * (b - c) < 0, a == c, min(12, spread), -start)
        if best is None or score > best[0]:
            best = score, dict(shape=shape, start=start + 1)
    return best[1] if best else None


def name(figure):
    a, b, c = figure["shape"]
    if b < min(a, c):
        return "中间短一下"
    if b > max(a, c):
        return "把中间那一下拉长"
    if len({a, b, c}) == 3:
        return "一截比一截长" if a < c else "一截比一截短"
    if a == b:
        return "在末尾拖一拍" if a < c else "结尾收短一点"
    return "开头多停一下" if a > b else "开头短一点"


def purpose(kind, figure, source=""):
    """素材只用于观察相对关系，任何独立稿都不含书名、词句或人物。"""
    if source:
        where = f"上回的{crafts.KINDS[source]}里有个地方，我想换种做法，看看还能不能认出来。"
    else:
        start = figure["start"]
        where = f"我把那一页开头按停顿拆开，读到第 {start} 到 {start + 2} 截，留意到一个节奏。"
    how = {
        "melody": "我想让开头三个音照着这个长短来，第五小节再回来一次。",
        "weave": "前三行从左边起针，我想让换色之前的针数跟着变。",
        "nonogram": "我想把它藏进前三行的黑格里，试试只靠提示还能不能推出来。",
    }[kind]
    return where + name(figure) + "。" + how


def mark(work):
    """每一版都从实际音符或格子重读。首小节与第五小节不再呼应也算丢掉了一部分。"""
    kind = work["type"]
    if kind == "melody":
        bars = crafts.units(work)
        lengths = [[duration for pitch, duration, _ in bars[n][:3] if pitch] for n in (0, 4)]
        if len(lengths[0]) == 3 and lengths[0] == lengths[1]:
            return lengths[0]
    elif kind == "weave":
        return [len(list(next(groupby(line))[1])) for line in work["rows"][:3]]
    elif all(len(clues) == 1 for clues in work["across"][:3]):
        return [clues[0] for clues in work["across"][:3]]
    return []


def retained(work, figure):
    return ranks(mark(work)) == figure["shape"]


def transfer(work, figure):
    if figure and retained(work, figure):
        return dict(shape=ranks(mark(work)), start=0)


def _sound(work, shape):
    # 两小节里各保留五个音，每小节十六个十六分音符。节拍和首尾音高都不动。
    first = [2 * n for n in shape]
    remaining = 16 - sum(first)
    lengths = [*first, remaining // 2, remaining - remaining // 2]
    notes = [list(note) for note in work["notes"]]
    for bar in (0, 4):
        indexes = crafts.bars(work)[bar]
        if len(indexes) != len(lengths):
            return None
        for i, duration in zip(indexes, lengths):
            notes[i][1] = duration
    return dict(work, notes=notes)


def _cloth(work, shape):
    rows = list(work["rows"])
    for i, length in enumerate(shape):
        half = "0" * length + "1" + rows[i][length + 1 : len(rows) // 2]
        rows[i] = rows[-i - 1] = half + half[::-1]
    return dict(work, rows=rows)


def _grid(work, shape):
    """前三行各放一段黑格。只试少数几种对齐方式，逐一从行列提示解题。"""
    n = len(work["rows"])
    for alignment in ((0, 1, 2), (1, 1, 1), (2, 1, 0), (0, 0, 0), (2, 2, 2), (0, 2, 0), (2, 0, 2)):
        rows = list(work["rows"])
        for y, length in enumerate(shape):
            left = (n - length) * alignment[y] // 2
            rows[y] = ("0" * left + "1" * length).ljust(n, "0")
        if crafts.rounds(tuple(rows)):
            return crafts._board(rows)


def arrange(work, figure):
    """返回实际验过的初稿与说明。验不过时保留普通练习作为对照，不冒充成功。"""
    kind, shape = work["type"], figure["shape"]
    trial = {"melody": _sound, "weave": _cloth, "nonogram": _grid}[kind](work, shape)
    if not trial or not crafts.valid(trial, kind) or not retained(trial, figure):
        return work, "那三截的长短没排进去。我先按原来的办法做了一稿，把它留作对照。"
    lengths = "、".join(map(str, mark(trial)))
    note = {
        "melody": f"开头三个音分别占 {lengths} 个十六分音符。第五小节我把这三下又写了一次。",
        "weave": f"从左边起，前三排各走 {lengths} 格才换色。右边也照着排了一遍。",
        "nonogram": f"前三行各有 {lengths} 格连成一段。遮住答案，只用两边的提示也能填完。",
    }[kind]
    return trial, note


def compare(figure, previous, current):
    before, after = (retained(work, figure) for work in (previous, current))
    if before and after:
        return "最初那三下的长短还认得出来。"
    if after:
        return "这回那三下的长短总算排进去了。"
    if before:
        return "可是，最早想试的那三下也跟着变了。"
    return "试了两次，那三下的长短还是没排进去。"


def recover(works, figure):
    """旧办法打破了最初的关系时，沿改稿重排。与已有稿相同不产生额外版本。"""
    if not figure or len(works) != 2 or retained(works[-1], figure):
        return
    arranged, note = arrange(works[-1], figure)
    if arranged not in works and retained(arranged, figure):
        return arranged, note
