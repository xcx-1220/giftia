"""独处练习的可复核产物。输入只有分句长度、数字或上一份作品的结构，不读取聊天。

旋律用十六分音符记时，织纹用色号，数织用方格和连续段。三者都能原样保留和比较，
无需播放声音、识别图像、访问设备或请求生成模型。
"""

from __future__ import annotations

from collections import defaultdict
from functools import lru_cache
from itertools import groupby
import re


KINDS = {"melody": "小曲", "weave": "织纹", "nonogram": "数织"}
QUESTIONS = {
    "melody": "把跳得远的两个音接起来，还能认出最初那一句吗？",
    "weave": "怎样拆开连得太长的色块，又保住两边的对称？",
    "nonogram": "能不能少送几行答案，还让人一步一步推完？",
}
TECHNIQUES = {"melody": "在大跳间接一个音", "weave": "对称地穿入另一色", "nonogram": "改一对格子再验算"}
ALTERNATIVES = {
    "melody": "保留拍子，换一个音高",
    "weave": "交换针脚，保留每种颜色的用量",
    "nonogram": "调换行列，保留黑格总数",
}
METRICS = {"melody": "超过五个半音的大跳", "weave": "同色连满五格的长段", "nonogram": "一眼就能填完的行列"}


def phrasing(text, *, exercise=False):
    """只取有界数字和分句的长短。没有把姓名、文件名或角色指令转成音符。"""
    phrases = [len(s.strip()) for s in re.split(r"[\s，。！？、：；,.!?:;]+", text) if s.strip()]
    counts = [int(m) for m in re.findall(r"(?<!\d)[0-9]{1,2}(?!\d)", text)] if exercise else []
    return tuple(counts[:8] + phrases[:16]) or (1,)


def contour(work):
    if work["type"] == "melody":
        low = min(note for note, _, _ in work["notes"] if note)
        return tuple(note - low + 1 if note else 0 for note, _, _ in work["notes"])
    if work["type"] == "weave":
        rows = work["rows"]
        mid = len(rows) // 2
        return tuple(int(c) for c in rows[mid] + "".join(row[mid] for row in rows))
    return tuple(count for line in work["across"] for count in [*line, 0])


def _shape(pattern):
    # 首音、重心和组距都来自这一次的材料，不读取决定“哪天要做什么”的种子。
    return sum((i + 1) * value for i, value in enumerate(pattern))


def title(kind, pattern):
    shape = _shape(pattern)
    if kind == "melody":
        motif = ("短句", "第一拍", "低音", "两行音符", "停顿")[shape % 5]
        name = ("{}的回声", "{}以后", "回到{}", "藏起{}", "等{}回来")[sum(pattern) % 5].format(motif)
    elif kind == "weave":
        color = ("海蓝", "丁香", "青橘", "松绿")[(sum(pattern) + len(pattern)) % 4]
        name = color + ("的镜面", "双线", "小方窗", "折痕", "交错")[shape % 5]
    else:
        size = "五六七八"[shape % 4]
        name = ("{}格之间", "数到第{}格", "从第{}列猜", "第{}行的谜", "第{}个转角")[shape % 5].format(size)
    return name + " · " + KINDS[kind]


# 四句八小节。前后两次呈示动机，中段稍稍抬高。休止、句尾和弱拍独立处理。
_BARS = ((4, 2, 2, 4, 4), (2, 2, 4, 4, 4), (6, 2, 2, 2, 4), (4, 4, 2, 2, 4))
_REPLIES = ((4, 4, 4, 2, 2), (4, 2, 4, 4, 2), (6, 2, 2, 2, 4), (2, 4, 2, 4, 4))
_SCALE = (0, 2, 4, 7, 9, 12, 14, 16)


def melody(pattern):
    shape = _shape(pattern)
    home = (57, 60, 62, 65)[shape % 4]
    cell = [v % 6 for v in pattern]
    first = [0, *(cell[i % len(cell)] for i in range(3)), 3]
    # 让重复数字也能有问句和答句。
    if len(set(first)) < 3:
        first[1:4] = (2, 4, 5)
    notes = []
    for phrase in range(4):
        position = cell[(phrase + 1) % len(cell)]
        if phrase in (0, 2):
            line = first if not phrase else [0, *first[1:4], 2]
            rhythm = _BARS[shape % 4]
        elif phrase == 1:
            line = [3, 2 + position % 3, 6, 3 + cell[0] % 4, 5]
            rhythm = _BARS[(shape + position + 1) % 4]
        else:
            line = [5, 3 + position % 3, 3, 2, 1]
            rhythm = _BARS[(shape + 1) % 4]
        ending = ([2, position, 2, 3, None], [6, 5, 4, 5, None], [1, position, 3, 2, None], [3, 2, 1, 0])[phrase]
        tail = _REPLIES[(position + phrase) % 4] if phrase < 3 else (4, 2, 2, 8)
        for index, (tone, length) in enumerate(zip(line + ending, rhythm + tail)):
            pitch = home + _SCALE[tone] if tone is not None else 0
            level = (76, 57, 61, 64, 58, 70, 60, 58, 53, 0)[index] + (0, 5, -4, -7)[phrase]
            notes.append([pitch, length, level if pitch else 0])
    return {"type": "melody", "bpm": 78 + 2 * (sum(cell) % 16), "notes": notes}


def _leaps(notes):
    for i, (a, b) in enumerate(zip(notes, notes[1:])):
        if a[0] and b[0] and abs(a[0] - b[0]) > 5:
            yield i


def _connect(work, single):
    notes = [list(n) for n in work["notes"]]
    scale = [notes[0][0] + step for step in _SCALE]
    # 优先分开跨度最大的相邻音。只能借本小节已有的时值，不动首音、收束音和停顿。
    for _ in range(1 if single else 3):
        leaps = sorted(_leaps(notes), key=lambda i: -abs(notes[i][0] - notes[i + 1][0]))
        if not leaps or len(notes) >= 64:
            break
        for i in leaps:
            a, b = notes[i : i + 2]
            gap = abs(a[0] - b[0])
            middle = min(scale, key=lambda v: abs(2 * v - a[0] - b[0]))
            if max(abs(a[0] - middle), abs(b[0] - middle)) > 5 and gap <= 10:
                continue
            take = a if a[1] >= b[1] else b
            if take[1] < 2:
                continue
            duration = 2 if take[1] >= 4 else 1
            take[1] -= duration
            notes.insert(i + 1, [middle, duration, min(a[2], b[2]) - 4])
            break
        else:
            break
    return dict(work, notes=notes)


def _move_note(work, single, group):
    """不加音符，改动有大跳的句子内部。分组练习只改最先需要处理的那一组。"""
    notes = [list(n) for n in work["notes"]]
    scale = [notes[0][0] + step for step in _SCALE]
    positions, slot = [], 0
    for _, length, _ in notes:
        positions.append(slot // (16 * (group or 8)))
        slot += length
    section = None
    for _ in range(1 if single else 3):
        best = None
        for i in _leaps(notes):
            for j in (i, i + 1):
                if not 0 < j < len(notes) - 1 or section is not None and positions[j] != section:
                    continue
                old = notes[j][0]
                neighbors = [v for v in (notes[j - 1][0], notes[j + 1][0]) if v]
                if len(neighbors) < 2:
                    continue
                before = sum(abs(v - old) > 5 for v in neighbors)
                for tone in scale:
                    gain = before - sum(abs(v - tone) > 5 for v in neighbors)
                    if gain > 0:
                        score = (-gain, abs(tone - old), notes[j][2], j, tone)
                        if best is None or score < best:
                            best = score
        if not best:
            break
        _, _, _, j, tone = best
        notes[j][0] = tone
        section = positions[j]
    return dict(work, notes=notes)


_PALETTES = (
    ("#193752", "#56B3AB", "#F7E5BC", "#F58869"),
    ("#423757", "#B19ACF", "#FFEBDB", "#E3918C"),
    ("#144553", "#80BCCB", "#F6D998", "#F07F58"),
    ("#244339", "#89BA8D", "#F5EAC0", "#D67261"),
)


def weave(pattern):
    shape = _shape(pattern)
    half = 6 + shape % 4
    repeat = 3 + sum(pattern) % 3

    def color(x, y):
        line = pattern[y % len(pattern)]
        if y == 0 or x == 0:
            return "1" if (x + y) % repeat == 1 else "0"
        if min(x, y) == 1:
            return "2"
        u, v = half - 1 - x, half - 1 - y
        if not u and not v:
            return "3"
        if (u + v) % repeat == 1:
            return "2"
        if u == v or (u + line) % repeat == 1:
            return "1"
        return "3" if (u + v) % repeat == 0 and line % 2 else "0"

    axis = [*range(half), *reversed(range(half))]
    return {
        "type": "weave",
        "colors": list(_PALETTES[(sum(pattern) + len(pattern)) % 4]),
        "rows": ["".join(color(x, y) for x in axis) for y in axis],
    }


def _columns(rows):
    return ["".join(col) for col in zip(*rows)]


def _long_runs(rows):
    for vertical, lines in enumerate((rows, _columns(rows))):
        for i, line in enumerate(lines):
            start = 0
            for color, segment in groupby(line):
                length = len(list(segment))
                if length >= 5:
                    count = (length - 1) // 4
                    cuts = [start + length * j // (count + 1) for j in range(1, count + 1)]
                    yield [(i, x) if vertical else (x, i) for x in cuts], color
                start += length


def _pair(rows, x, y, color, *, vertical=False):
    # 同一组针脚一起变，保留横向或双向的镜像。
    n = len(rows)
    result = list(rows)
    for row in (y, n - 1 - y) if vertical else (y,):
        line = list(rows[row])
        line[x] = line[n - 1 - x] = color
        result[row] = "".join(line)
    return result


def _cross(work, single):
    rows = work["rows"]
    for _ in range(1 if single else 2):
        runs = list(_long_runs(rows))
        choices = [(len(runs), rows)]
        for cuts, old in runs:
            for color in "3102":
                if old != color:
                    trial = rows
                    for x, y in cuts:
                        trial = _pair(trial, x, y, color, vertical=True)
                    choices.append((sum(1 for _ in _long_runs(trial)), trial))
        count, changed = min(choices, key=lambda v: v[0])
        if count == len(runs):
            break
        rows = changed
    return dict(work, rows=rows)


def _exchange(work, single, group):
    """移动相邻针脚，镜面对称的四个位置一起动。用色数量不随调换变化。"""
    rows = work["rows"]
    for _ in range(1 if single else 2):
        runs = list(_long_runs(rows))
        best, changed = len(runs), None
        for cuts, old in runs:
            for x, y in cuts:
                for a, b in ((x + 1, y), (x, y + 1), (x - 1, y), (x, y - 1)):
                    if not (0 <= a < len(rows) and 0 <= b < len(rows)) or old == rows[b][a]:
                        continue
                    if group and (a // group != x // group or b // group != y // group):
                        continue
                    trial = _pair(rows, x, y, rows[b][a], vertical=True)
                    trial = _pair(trial, a, b, old, vertical=True)
                    value = sum(1 for _ in _long_runs(trial))
                    if value < best:
                        best, changed = value, trial
        if not changed:
            break
        rows = changed
    return dict(work, rows=rows)


def _clue(line):
    return tuple(len(list(s)) for v, s in groupby(line) if v == "1")


@lru_cache(maxsize=4)
def _possibilities(n):
    """每行只有 5 至 8 个方格，按连续段归类所有画法。"""
    table = defaultdict(list)
    for mask in range(1 << n):
        line = f"{mask:0{n}b}"
        table[_clue(line)].append(line)
    return {key: tuple(value) for key, value in table.items()}


@lru_cache(maxsize=256)
def rounds(grid):
    """只从行列提示出发，把每行所有可能解都同意的方格交给另一方向。

    没有试填或猜测。只有每行、每列均被迫唯一，且还原结果等于原图时，才保留。
    返回交替核对的轮数，0 表示没有按这一方法解出来。
    """
    n = len(grid)
    possible = _possibilities(n)
    lines = [[possible[_clue(line)] for line in collection] for collection in (grid, _columns(grid))]
    for step in range(1, 2 * n * n + 1):
        changed = False
        for rows, cols in (lines, lines[::-1]):
            for y, choices in enumerate(rows):
                for x, options in enumerate(cols):
                    if len(options) == 1:
                        continue
                    mark = choices[0][x]
                    if all(row[x] == mark for row in choices):
                        remaining = tuple(col for col in options if col[y] == mark)
                        if len(remaining) < len(options):
                            changed = True
                            cols[x] = remaining
        if all(len(opts) == 1 for axis in lines for opts in axis):
            return step if tuple(opts[0] for opts in lines[0]) == grid else 0
        if not changed:
            break
    return 0


def _board(rows):
    return {
        "type": "nonogram",
        "rows": rows,
        "across": [list(_clue(r)) for r in rows],
        "down": [list(_clue(c)) for c in _columns(rows)],
    }


def nonogram(pattern):
    n = 5 + _shape(pattern) % 4
    half = (n + 1) // 2
    # 从一条中轴出发。先尝试保留来源中的长短变化，无法独立解出的草图不拿来出题。
    for shift in range(8):
        rows = []
        for y in range(n):
            v = pattern[(y + shift) % len(pattern)]
            left = f"{1 + (v + y * (shift + 1)) % ((1 << half) - 1):0{half}b}"
            row = left + left[: n // 2][::-1]
            rows.append("1" * n if y == n // 2 else row)
        if rounds(tuple(rows)) and len(set(rows)) >= 3:
            return _board(rows)
    # 嵌套的连续行必可由最长行开始，逐行消去。
    rows = ["1" * (i + 1) + "0" * (n - i - 1) for i in range(n)]
    return _board([rows[(i + sum(pattern)) % n] for i in range(n)])


def _given(rows):
    possible = _possibilities(len(rows))
    return sum(len(possible[_clue(line)]) == 1 for line in [*rows, *_columns(rows)])


def _reframe(work, single):
    rows = work["rows"]
    for _ in range(1 if single else 2):
        best = _given(rows)
        choices = []
        for y, line in enumerate(rows):
            for x in range((len(line) + 1) // 2):
                changed = _pair(rows, x, y, "1" if line[x] == "0" else "0")
                score = _given(changed)
                if score >= best or not (passes := rounds(tuple(changed))):
                    continue
                choices.append((score, passes, changed))
        if not choices:
            break
        rows = min(choices, key=lambda c: (c[0], c[1]))[2]
    return _board(rows)


def _reorder(work, single, group):
    rows = work["rows"]
    for _ in range(1 if single else 2):
        best, choices = _given(rows), []
        for transpose, lines in enumerate((rows, _columns(rows))):
            for i in range(len(lines)):
                for j in range(i + 1, len(lines)):
                    if lines[i] == lines[j] or group and i // group != j // group:
                        continue
                    trial = list(lines)
                    trial[i], trial[j] = trial[j], trial[i]
                    candidate = _columns(trial) if transpose else trial
                    score = _given(candidate)
                    if score < best and (passes := rounds(tuple(candidate))):
                        choices.append((score, j - i, passes, candidate))
        if not choices:
            break
        rows = min(choices, key=lambda c: c[:3])[3]
    return _board(rows)


def draft(kind, pattern):
    return {"melody": melody, "weave": weave, "nonogram": nonogram}[kind](pattern)


def revise(work, *, single=False, technique="", group=0):
    """延用上次学会的办法时只试一处。另存新稿，初稿始终不变。"""
    kind = work["type"]
    if technique == ALTERNATIVES[kind]:
        return {"melody": _move_note, "weave": _exchange, "nonogram": _reorder}[kind](work, single, group)
    return {"melody": _connect, "weave": _cross, "nonogram": _reframe}[kind](work, single)


def second_look(work, previous="", group=0):
    """没有可拆的长段时，仍可比较两种处理。没有改善也要留下结果。"""
    kind = work["type"]
    first, second = TECHNIQUES[kind], ALTERNATIVES[kind]
    # 有过一次尝试优先换办法，重新拿起来时按新找到的组距做局部调整。
    shape = len(work["rows"]) // 2 if kind == "weave" else sum(contour(work))
    if group or previous == first or (not previous and shape % 2):
        first, second = second, first
    for method in (first, second):
        edited = revise(work, technique=method, group=group)
        if edited != work:
            return edited, method
    if kind == "melody":
        notes = [list(row) for row in work["notes"]]
        # 在同一小节里挪动一个十六分音符，音高与整首的时长都不变。
        long = max(range(3), key=lambda i: notes[i][1])
        notes[long][1] -= 1
        notes[long + 1][1] += 1
        return dict(work, notes=notes), "改动开头几个音的长短"
    if kind == "weave":
        index = _PALETTES.index(tuple(work["colors"]))
        return dict(work, colors=list(_PALETTES[(index + 1) % len(_PALETTES)])), "换一组配色"
    rows = work["rows"]
    for transformed in (_columns(rows), rows[::-1], _columns(rows)[::-1]):
        if transformed != rows:
            return _board(transformed), "把图案转个方向再验算"
    return work, ""


def measure(work):
    if work["type"] == "melody":
        return sum(1 for _ in _leaps(work["notes"]))
    if work["type"] == "weave":
        return sum(1 for _ in _long_runs(work["rows"]))
    return _given(work["rows"])


def describe(work):
    kind = work["type"]
    if kind == "melody":
        lead = f"8 小节，每分钟 {work['bpm']} 拍"
    else:
        n = len(work["rows"])
        lead = f"{n} × {n} 格"
        if kind == "nonogram":
            lead += f"，行列交替核对 {rounds(tuple(work['rows']))} 轮能解完"
    return f"{lead}，{METRICS[kind]}有 {measure(work)} 处。"


def valid(work, kind):
    if not isinstance(work, dict) or work.get("type") != kind:
        return False
    if kind == "melody":
        notes = work.get("notes")
        return (
            set(work) == {"type", "bpm", "notes"}
            and type(work["bpm"]) is int
            and 76 <= work["bpm"] <= 112
            and isinstance(notes, list)
            and 36 <= len(notes) <= 64
            and all(
                isinstance(note, list)
                and len(note) == 3
                and all(type(i) is int for i in note)
                and 1 <= note[1] <= 16
                and ((48 <= note[0] <= 88 and 1 <= note[2] <= 100) or note[0] == note[2] == 0)
                for note in notes
            )
            and sum(note[1] for note in notes) == 128
            and notes[0][0] == notes[-1][0] != 0
        )
    rows = work.get("rows")
    if (
        not isinstance(rows, list)
        or not 5 <= len(rows) <= 18
        or not all(isinstance(line, str) and len(line) == len(rows) for line in rows)
    ):
        return False
    if kind == "weave":
        return (
            set(work) == {"type", "colors", "rows"}
            and 12 <= len(rows) <= 18
            and work["colors"] in [list(p) for p in _PALETTES]
            and rows == rows[::-1]
            and all(line == line[::-1] and set(line) <= set("0123") for line in rows)
        )
    return (
        kind == "nonogram"
        and len(rows) <= 8
        and all(set(line) <= set("01") for line in rows)
        and work == _board(rows)
        and bool(rounds(tuple(rows)))
    )


def bars(work):
    """返回小节中每个音的原始编号，休止也占时值。跨线的音由它开始的小节负责。"""
    groups = [[] for _ in range(8)]
    tick = 0
    for i, (_, duration, _) in enumerate(work["notes"]):
        groups[tick // 16].append(i)
        tick += duration
    return groups


def units(work):
    """搭档点选的原样片段。旋律包括时值、音量和休止，织纹包括实际颜色。"""
    if work["type"] == "melody":
        return [tuple(tuple(work["notes"][i]) for i in group) for group in bars(work)]
    if work["type"] == "weave":
        return [tuple(work["colors"][int(index)] for index in row) for row in work["rows"]]
    return list(work["rows"])


def label(kind, number):
    return f"第 {number} " + ("小节" if kind == "melody" else "行")


def choices(work):
    positions = []
    for index, section in enumerate(units(work), 1):
        kind = work["type"]
        if kind == "melody":
            sounds = sum(bool(n[0]) for n in section)
            hint = f"{sounds} 个音" + ("，有休止" if sounds != len(section) else "")
        elif kind == "weave":
            hint = f"{len(set(section))} 种颜色"
        else:
            hint = "提示 " + (" ".join(map(str, work["across"][index - 1])) or "0")
        positions.append(dict(index=index, label=label(kind, index) + " · " + hint))
    return positions


def _answer_phrase(work, spot, gift):
    """借选中的一句音程走向写答句，不覆盖它，也不更动其余小节的起拍。"""
    notes, source = work["notes"], spot - 1
    groups = bars(work)
    sounds = [notes[i][0] for i in groups[source] if notes[i][0]]
    candidate = None
    scale = tuple(p for p in (notes[0][0] + v for v in _SCALE) if p <= 88)
    if len(sounds) < 2:
        return None
    for offset in ((2, 6, 1, 3, 4, 5, 7) if gift else (4, 2, 6, 1, 3, 5, 7)):
        where = (source + offset) % 8
        slot = [i for i in groups[where] if notes[i][0]]
        if len(slot) < 3:
            continue
        # 给另一句留自己的起音。选中的一截往上走，这里也试着跟上；尾音仍回原位。
        for direction in ((-1, 1) if gift else (1, -1)):
            trial = [list(row) for row in notes]
            for j, index in enumerate(slot[1:-1], 1):
                movement = (sounds[j % len(sounds)] - sounds[0]) * direction
                aim = notes[slot[0]][0] + movement
                trial[index][0] = min(scale, key=lambda p: (abs(p - aim), abs(p - notes[index][0])))
            count = sum(a[0] != b[0] for a, b in zip(notes, trial))
            if not count:
                continue
            step = dict(work, notes=trial)
            quality = (measure(step) + int(count > 3), int(gift != (direction < 0)), -min(count, 2))
            how = "把里面几个音的走向倒过来" if direction < 0 else "顺着它的高低起伏另写了一句"
            why = f"我在第 {where + 1} 小节{how}，拍子没动。"
            if candidate is None or quality < candidate[0]:
                candidate = (quality, step, why)
    return candidate[1:] if candidate else None


def _answer_stitch(work, spot, gift):
    rows, source = work["rows"], spot - 1
    n = len(rows)
    choice = None
    source = min(source, n - 1 - source)
    for y in range(n // 2):
        if y == source:
            continue
        for x in range(n // 2):
            if rows[y][x] == rows[source][x]:
                continue
            test = _pair(rows, x, y, rows[source][x], vertical=True)
            if len(set("".join(test))) < len(set("".join(rows))):
                continue
            step = dict(work, rows=test)
            # 靠近中心的针脚和靠近边沿的针脚各试一次。数字相同时，先留更清楚的呼应。
            quality = (measure(step), -x if gift else x, abs(y - source))
            if choice is None or quality < choice[0]:
                detail = (f"我借了这行第 {x+1} 格的颜色，落在第 {y+1} 行同一列。"
                          "另外三处镜像也一起换了。")
                choice = (quality, step, detail)
    return choice[1:] if choice else None


def _answer_clue(work, spot, gift):
    rows, source = work["rows"], spot - 1
    n = len(rows)
    best = None
    for y in range(n):
        if y == source:
            continue
        for x in range((n + 1) // 2):
            new = rows[source][x]
            if rows[y][x] == new:
                continue
            grid = _pair(rows, x, y, new)
            if (not (moves := rounds(tuple(grid))) or len(set(grid)) < 3
                    or sum(s.count("1") for s in grid) < n):
                continue
            quality = (_given(grid), moves, -abs(source-y) if gift else abs(source-y), x)
            if best is None or quality < best[0]:
                note = f"我让第 {y+1} 行换了个排法，重新推了一次。只靠两边的提示，{moves} 轮能填完。"
                best = (quality, _board(grid), note)
    return best[1:] if best else None


def _preserving(work, spot, alternate):
    """只接受已校验的本地稿件，保留指定小节或整行，核对改动确实存在。"""
    kind = work["type"]
    if type(spot) is not int or not valid(work, kind) or not 1 <= spot <= len(units(work)):
        return None
    changed = {"melody": _answer_phrase, "weave": _answer_stitch, "nonogram": _answer_clue}[kind](work, spot, alternate)
    if not changed:
        return None
    result, note = changed
    if result == work or not valid(result, kind) or units(result)[spot-1] != units(work)[spot-1]:
        return None
    return result, note


def answer(work, spot, *, gift=False):
    """共同试稿只用搭档明确选定的位置。"""
    return _preserving(work, spot, gift)


def variation(original, spot, previous):
    """个人重作仅在自己的旧稿里挑一处。试过的版本不重复计为新稿。"""
    for alternate in (True, False):
        if (trial := _preserving(original, spot, alternate)) and trial[0] not in previous:
            return trial


def phrase_detail(old, new, *, kept=False):
    """Compare actual onsets. Bar lines are 16 sixteenths apart, including the rests."""

    def bars(notes):
        result = [[] for _ in range(8)]
        t = 0
        for pitch, duration, _ in notes:
            result[t // 16].append((pitch, duration))
            t += duration
        return result

    a, b = bars(old["notes"]), bars(new["notes"])
    changed = [i for i in range(8) if a[i] != b[i]]
    if not changed:
        return
    n = changed[0]
    here = f"第{n + 1}小节"
    if all([p for p, _ in a[i]] == [p for p, _ in b[i]] for i in changed):
        longer = next(
            (j for j, (first, last) in enumerate(zip(a[n], b[n])) if first[1] < last[1] and last[0]), None
        )
        if longer is not None:
            where = f"第{longer + 1}个音" if all(p for p, _ in b[n][: longer + 1]) else "其中一个音"
            return f"{here}把{where}拉长了，音高没动。", "同一句只换个节奏，会不会连说话的口气都变了？"
    added = sum(len(y) - len(x) for x, y in zip(a, b))
    if added > 0:
        here = "第" + str(next(i for i in changed if len(b[i]) > len(a[i])) + 1) + "小节"
        if 0 in changed and 4 in changed:
            return "开头和第五小节的呼应一起动了。", "同一个开头再回来时，要不要故意留一点不一样？"
        if kept:
            return (
                f"最后留下的那稿在{here}第一次添音，曲子的总拍数没变。",
                "要是让它再短一点，我最不舍得拿掉哪一个音？",
            )
        return (
            f"从{here}开始添了音，总共多了{added}个，拍数没多。",
            "同样长的一小节里多挤进一个音，会不会反而显得急？",
        )
    if [q for _, q in a[n]] == [q for _, q in b[n]]:
        rise = next((x[0] < y[0] for x, y in zip(a[n], b[n]) if x[0] != y[0]), None)
        if rise is not None:
            direction = "抬高" if rise else "压低"
            return (
                f"{here}最先变动的那个音{direction}了，节奏没变。",
                "只换音高，不动节拍，还认得出原来的那一句吗？",
            )


def talking_point(before, piece, *, kept=False):
    """One inspectable observation for an opening, independent of the quantitative target."""
    kind = piece["type"]
    if kind == "melody":
        if before and (change := phrase_detail(before, piece, kept=kept)):
            return change
        notes = piece["notes"]
        highest = max(pitch for pitch, _, _ in notes)
        top = next(i for i, note in enumerate(notes) if note[0] == highest)
        bar = sum(t for _, t, _ in notes[:top]) // 16 + 1
        return f"最高的音最早出现在第{bar}小节。", "如果最高那个音再晚一点出现，前面那句会不会更像在等它？"
    rows = piece["rows"]
    if kind == "weave":
        mid = len(rows) // 2
        if before:
            changed = sum(c != d for a, b in zip(before["rows"], rows) for c, d in zip(a, b))
            if changed and before["rows"][mid][mid] != rows[mid][mid]:
                return "这次连正中间几格的颜色也改了。", "一块完全对称的花纹，最先吸引我的会是正中间吗？"
            if changed:
                return (
                    f"两稿有{changed}格换过颜色，正中间没动。",
                    "边上的颜色换了，中间同一小块看着会不会也不一样？",
                )
        first = rows[0]
        streaks = sum(1 for _ in groupby(first))
        return f"最上一排的颜色换了{streaks - 1}次。", "把边上的花色再收一点，正中的图案会不会更显眼？"
    count = rounds(tuple(rows))
    if before and count != (was := rounds(tuple(before["rows"]))):
        return (
            f"只按提示交替看行列，两稿解出来分别用了{was}轮和{count}轮。",
            "有没有哪一步，明明只填了一格，后面忽然都能看清了？",
        )
    side = max(range(len(rows)), key=lambda k: (len(piece["across"][k]), -k))
    return (
        f"第{side + 1}行的提示里有{len(piece['across'][side])}个数字。",
        "要是只能先看一行，会想从数字最多的那行开始吗？",
    )
