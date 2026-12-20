"""Same-text development comparisons and sealed pair rendering. Every failure remains in the audit."""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
from statistics import median
from time import monotonic
import json
import sys
import wave

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from compare import LINES
from voice_engine import Voice, Unclear, encode
from voice_phrasing import phrases, pause_ms

LONG_DEV = (
    ("calm", "等我一下，还剩两行。我想看完这一页，再慢慢听你说今天的事情。"),
    ("shy", "这段……先别往下翻。我还想把开头那句话改一改，再给你看。"),
    ("curious", "咦，这颗小石子是从哪里来的？上一次，我还以为它是一颗种子呢。"),
    ("bright", "被我猜中啦！你要是再晚一点开口，我都要开始怀疑自己了。"),
    ("tender", "今天就先到这里吧。想歇一会儿的话，杯子放在那边就好。"),
    ("quiet", "我还想坐一会儿。你要是困了，可以先去睡，我会把灯调暗一点。"),
    ("firm", "我还是想留着最后那句。没有它，我总觉得前面那几行都白写了。"),
    ("thoughtful", "汐音记的是星期二，下午三点四十五。不是今天，也不是上午。"),
)
DEV = (*LINES, *LONG_DEV)
VERSIONS = {"baseline": (3, False), "phrasing": (3, True), "weights": (4, False), "combined": (4, True)}


def read_wav(path):
    with wave.open(str(path)) as audio:
        assert audio.getnchannels() == 1 and audio.getframerate() == 24000 and audio.getsampwidth() == 2
        return np.frombuffer(audio.readframes(audio.getnframes()), dtype="<i2").astype(np.float32)/32768.


def measure(pcm):
    frames = pcm[:len(pcm)//240*240].reshape(-1, 240)
    level = np.sqrt(np.mean(frames**2, axis=1))
    ref = np.quantile(level, .9)
    active = level[level > max(ref*.085, .0008)]
    intervals = np.flatnonzero(level > max(ref*.03, .0008))
    if len(intervals) < 4 or not len(active):
        raise Unclear
    return dict(seconds=round(len(pcm)/24000, 3), peak=round(float(np.max(abs(pcm))), 5),
                rms=round(float(np.sqrt((active**2).mean())), 6),
                onset=int(intervals[0])*10, tail=int(len(frames)-1-intervals[-1])*10,
                gap=int(np.diff(intervals).max()-1)*10)


def synth(engine, mood, line, linked):
    start = monotonic()
    reads, attempts, segments, sounds = [], [], [], []
    source = engine.check.transcribe
    def track(pcm):
        reads.append(source(pcm))
        return reads[-1]
    engine.check.transcribe = track
    chunks = phrases(line, linked=linked)
    profile = {"expression": mood, "linked": linked}
    profile["pauseMs"] = {"quiet": 320, "shy": 265, "tender": 250, "firm": 185, "curious": 155,
                          "bright": 125, "thoughtful": 265}.get(mood, 180)
    row = dict(mood=mood, line=line, parts=chunks, reads=attempts, segments=segments, ok=False)
    try:
        for j, text in enumerate(chunks):
            more = j + 1 < len(chunks)
            reads.clear()
            try:
                audio = engine.say(text, mood, linked=linked, more=more, continuation=bool(j))
            finally:
                attempts.append(list(reads))
            if not j:
                row["first"] = round(monotonic()-start, 3)
            segments.append(measure(audio))
            sounds.append(audio)
            if more:
                sounds.append(np.zeros(24*pause_ms(text, profile), dtype=np.float32))
        if not sounds:
            raise Unclear()
        result = np.concatenate(sounds)
        row.update(measure(result), ok=True)
    except Unclear:
        result = None
    finally:
        engine.check.transcribe = source
    row["time"] = round(monotonic()-start, 3)
    row["firstPass"] = row["ok"] and all(len(a) == 1 for a in attempts)
    return row, result


def summary(rows):
    good = [r for r in rows if r["ok"]]
    levels = [20*np.log10(b["rms"]/a["rms"]) for r in good for a, b in zip(r["segments"], r["segments"][1:])]
    return {"total": len(rows), "firstPass": sum(r["firstPass"] for r in rows), "usable": len(good),
            "firstMedian": median(r["first"] for r in good) if good else None,
            "betweenDb": round(float(median(map(abs, levels))), 3) if levels else None,
            "peak": max((r["peak"] for r in good), default=0),
            "gapMedian": median(r["gap"] for r in good if len(r["parts"]) > 1)
            if any(len(r["parts"]) > 1 for r in good) else None,
            "failures": [i for i, r in enumerate(rows) if not r["ok"]]}


def render(base, directory, name, script):
    folder = directory / name
    folder.mkdir(parents=True, exist_ok=True)
    audit = folder / "audit.json"
    rows = json.loads(audit.read_text(encoding="utf8")) if audit.exists() else []
    weights = sha256((base / "q.data").read_bytes()).hexdigest()
    engine = Voice(base)
    _, linked = VERSIONS[name]
    for index, (mood, text) in enumerate(script):
        if index < len(rows):
            saved = rows[index]
            assert (saved["mood"], saved["line"], saved["weights"]) == (mood, text, weights)
            continue
        row, samples = synth(engine, mood, text, linked)
        row.update(weights=weights)
        if row["ok"]:
            (folder / f"{index:02}.wav").write_bytes(encode(samples, np))
        rows.append(row)
        tmp = audit.with_suffix(".part")
        tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf8")
        tmp.replace(audit)
        if index%8 == 7 or not row["ok"]:
            print(name, index+1, summary(rows), flush=True)
    print("done", name, summary(rows), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("v3", type=Path)
    cli.add_argument("v4", type=Path)
    cli.add_argument("directory", type=Path)
    cli.add_argument("--blind", action="store_true")
    cli.add_argument("--only", nargs="+", choices=VERSIONS)
    args = cli.parse_args()
    script = DEV
    if args.blind:
        from listening import trials
        script = trials()
    for version in args.only or (["baseline", "combined"] if args.blind else VERSIONS):
        render(args.v3 if VERSIONS[version][0] == 3 else args.v4, args.directory, version, script)
