"""Offline pronunciation probe for Xiyin's name, using only independent original sentences."""
from argparse import ArgumentParser
from pathlib import Path
import json

from intonation import Voice, Unclear, np
from voice_engine import PROFILES, finish

NAMES = (
    ("calm", "你好，我叫汐音。"),
    ("bright", "汐音答对了！"),
    ("tender", "汐音会慢慢听你说的。"),
    ("shy", "你刚刚叫我汐音了吗？"),
    ("thoughtful", "汐音想再读一遍开头。"),
    ("curious", "如果汐音也参加呢？"),
    ("firm", "汐音不同意这件事。"),
    ("quiet", "晚安，汐音也要休息了。"),
    ("calm", "汐音在第一页画了只鸟。"),
    ("bright", "这次换汐音来猜吧！"),
    ("shy", "汐音这个名字我很喜欢。"),
    ("thoughtful", "你可以叫我汐音。"),
)


def probe(model, output):
    engine = Voice(model)
    report = []
    for mood, text in NAMES:
        name = "mood_" + mood
        choices = [
            (name, 1729, "汐音"), (name, PROFILES[mood][2], "汐音"), ("steady", 1225, "汐音"),
            (name, 8521, "汐音"), (name, 3107, "西音"), (name, 1729, "西音"),
        ]
        takes = []
        for key, seed, spelling in choices:
            entry = dict(key=key, seed=seed, spelling=spelling, ok=False)
            takes.append(entry)
            try:
                frames = engine.frames(text.replace("汐音", spelling), key, seed)
                samples = finish(engine.decode(frames), mood, np, fifth=True)
                scan = np.pad(samples, (0, 4800))
                entry["heard"] = engine.check.transcribe(scan)
                entry["ok"] = engine.check.accepts(text, scan, strict=True, anchored=True)
            except Unclear:
                pass
        print(text, "".join("+" if t["ok"] else "-" for t in takes), flush=True)
        report.append(dict(mood=mood, text=text, takes=takes))
        output.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf8")
    for variants in [(0, 1, 2), (0, 1, 3), (0, 4, 3), (0, 5, 3), (5, 0, 3)]:
        print(variants, "first", sum(r["takes"][variants[0]]["ok"] for r in report),
              "total", sum(any(r["takes"][i]["ok"] for i in variants) for r in report))


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("model", type=Path)
    cli.add_argument("output", type=Path)
    probe(**vars(cli.parse_args()))
