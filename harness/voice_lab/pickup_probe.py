"""Reproduce two attempts at the soft /l/ onset. These are development lines only."""

from __future__ import annotations

import sys
from argparse import ArgumentParser
from pathlib import Path

from exchange_session import REPLIES

LINES = (
    REPLIES[2][1],
    "练习的时候一定很累吧。",
    "路上有什么好玩的事？",
    "凉一点再慢慢地喝吧。",
    "林子里的风吹到外面来了。",
    "来到这里一定很辛苦。",
    "亮着灯就能看见你啦。",
    "留一口热水吧。",
    "两张票都拿到了吗？",
    "累了就先把书放下。",
    "蓝色的好像更合适。",
    "柳树下有个小秋千。",
)
VARIANTS = ((2807, ""), (5423, "…"))


def run(package, destination):
    import numpy as np

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from voice_engine import Unclear, Voice, encode, finish, isolated_sound
    from voice_lab.distribute_sixth import R8

    R8.verify_model(package)
    engine = Voice(package / "model")
    destination.mkdir(parents=True, exist_ok=False)
    for index, text in enumerate(LINES):
        for seed, mark in VARIANTS:
            try:
                frames = engine.frames(mark + text, "mood_tender", seed)
                pcm = finish(engine.decode(frames, chunk=8), "tender", np, eighth=True, text=text)
                scan = np.pad(pcm, (0, 4800))
                heard = engine.check.transcribe(scan)
                ok = engine.check.accepts(text, scan, complete=True, lexical=True)
                ok = ok and not isolated_sound(pcm, text, np)
                (destination / f"{index}-{seed}.wav").write_bytes(encode(engine.downsample(pcm, 2, np), np))
                print(index, seed, ok, text, heard, flush=True)
            except Unclear:
                print(index, seed, False, text, flush=True)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("package", type=Path)
    cli.add_argument("destination", type=Path)
    run(**vars(cli.parse_args()))
