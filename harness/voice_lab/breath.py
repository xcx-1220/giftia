"""Independent R5/R6 listening, release regressions and samples. Accept no user-supplied script."""
from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path
import json

from intonation import DEV, SIXTH, Unclear, encode, np, render, Voice
from listening_sixth import LONG, trials

PAIR = ("r5", "r6")


def script(group):
    if group == "dev":
        from listening_fifth import LONG as previous
        from name_check import NAMES
        return [*DEV, *NAMES, *previous]
    if group == "pilot":
        from listening_fifth import trials as previous
        from name_check import NAMES
        initial = previous(pilot=True)
        return [*DEV, *NAMES, *(initial[i] for i in (13, 21, 28, 31))]
    if group == "blind":
        return trials()
    return LONG


def samples(root, directory):
    """Generate four inflections of the same dynamic sentence at their original relative levels."""
    directory.mkdir(parents=True, exist_ok=False)
    engine = Voice(root / SIXTH / "model")
    pieces, rows = [], []
    for mood in ("shy", "bright", "tender", "quiet"):
        if pieces:
            pieces.append(np.zeros(14400, np.float32))
        line = "我想多陪你一会儿。"
        try:
            sound = engine.say(line, mood, sixth=True)
        except Unclear as exc:
            raise ValueError(f"Blocked take {mood}") from exc
        rows.append(dict(expression=mood, line=line, seconds=round(len(sound)/24000, 3)))
        pieces.append(sound)
    (directory / "xiyin-qinglan-expressions.wav").write_bytes(encode(np.concatenate(pieces), np))
    (directory / "expressions.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf8")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("directory", type=Path)
    cli.add_argument("group", choices=("dev", "pilot", "blind", "long", "samples"))
    cli.add_argument("--only", type=str, choices=PAIR)
    args = cli.parse_args()
    if args.group == "samples":
        samples(args.root, args.directory)
    else:
        lines = script(args.group)
        for name in ([args.only] if args.only else PAIR):
            render(args.root, args.directory, name, lines, pair=PAIR)
