"""Controlled comparisons on synthetic audio only. No listener score, microphone or chat history."""
from __future__ import annotations

import json
import sys
from argparse import ArgumentParser
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from intonation import first_and_last, render_line
from listening_ninth import HANDOFF, PAIR, STYLES
from measure_exchange import signal, soft_hz
from study import encode
from voice_engine import EIGHTH, NINTH, Voice, finish
from voice_lab.distribute_sixth import R9
from voice_lab.eighth_words import SOURCE, prompts


def stats(wave):
    row = signal(wave)
    row["startDb"], row["endDb"] = first_and_last(wave)
    row["medianPitchHz"] = soft_hz(wave)
    return row


def levels(root):
    """Decode the same R9 codes only once. Keep inference, words and time fixed."""
    folder = root / NINTH
    R9.verify_model(folder)
    R9.audio_files(folder)
    engine = Voice(folder / "model")
    codes = json.loads((SOURCE / "ninth_short.json").read_bytes())
    rows = []
    for tag, text, mood in prompts(True):
        raw = engine.decode(codes[tag], chunk=8)
        pair = []
        for ninth in (False, True):
            sound = finish(raw, mood, np, eighth=True, ninth=ninth, text=text)
            pair.append(engine.downsample(sound, 2, np))
        before, after = pair
        if len(before) != len(after) or not np.isfinite(after).all() or abs(after).max() > .97:
            raise ValueError("Changed timing or invalid output")
        rows.append({"tag": tag, "mood": mood, "changed": not np.array_equal(before, after),
                     "before": stats(before), "after": stats(after)})
        if len(rows) % 32 == 0:
            print("compared", len(rows), flush=True)
    return rows


def handoffs(root, version, output):
    """Separate prebuilt, dynamic, connected and punctuation-only effects on an identical text."""
    folder = root / (NINTH if version == "r9" else EIGHTH)
    engine = Voice(folder / "model")
    clips = output / version
    clips.mkdir(parents=True, exist_ok=False)
    rows = []
    for mood in STYLES:
        for kind in ("fixed", "live", "joined", "comma"):
            line = HANDOFF.replace("嗯。", "嗯，", 1) if kind == "comma" else HANDOFF
            parts = [line] if kind in ("joined", "comma") else [line[:2], line[2:]]
            row, wave = render_line(engine, folder, mood, line, True, sixth=True, seventh=True, eighth=True,
                                    ninth=version == "r9", parts=parts, use_bank=kind == "fixed")
            row.update(kind=kind, voice=version)
            if row["ok"]:
                if row["segments"][0]["fixed"] != (kind == "fixed"):
                    raise ValueError("Incorrect short-answer path")
                (clips / f"{mood}-{kind}.wav").write_bytes(encode(wave, np))
                if len(parts) == 2:
                    head, tail = row["segments"]
                    row["estimatedWaitMs"] = round(max(0., (tail["time"] - head["seconds"] / row["playbackRate"])
                                                           * 1000 - head["pause"]), 1)
                    row["stepDb"] = round(20 * np.log10(tail["rms"] / head["rms"]), 2)
                else:
                    row["estimatedWaitMs"] = 0
                row["levels"] = stats(wave)
            rows.append(row)
            print(version, mood, kind, row["ok"], row.get("estimatedWaitMs"), flush=True)
    return rows


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("work", type=Path)
    cli.add_argument("kind", choices=("levels", "handoffs"))
    args = cli.parse_args()
    report = args.work / (args.kind + ".json")
    if report.exists():
        raise FileExistsError(report)
    if args.kind == "levels":
        result = levels(args.root)
    else:
        result = {v: handoffs(args.root, v, args.work / "handoffs") for v in PAIR}
    report.write_text(json.dumps(result, ensure_ascii=False, indent=1, allow_nan=False), encoding="utf8")
