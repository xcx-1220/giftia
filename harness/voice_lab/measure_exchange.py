"""Separate R8 acoustic envelope effects from weights, segmentation and browser playback."""

import json
import sys
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from statistics import median

import numpy as np
from scipy.signal import resample_poly

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from listening_eighth import scripts
from marathon import paragraphs
from study import measure, read_wav
from voice_engine import Voice, finish
from voice_lab.distribute_sixth import R8
from voice_lab.eighth_words import SOURCE, prompts
from voice_phrasing import phrases


def soft_hz(pcm):
    """Coarse pitch estimate only. A 40 ms span with no strong periodic component is skipped."""
    wave = resample_poly(pcm, 1, 3)
    blocks = np.lib.stride_tricks.sliding_window_view(wave, 320)[::80].copy()
    blocks -= blocks.mean(axis=1, keepdims=True)
    envelope = np.sqrt(np.mean(blocks**2, axis=1))
    active = blocks[envelope > max(0.012, np.quantile(envelope, 0.86) * 0.24)]
    active *= np.hanning(320)
    corr = np.fft.irfft(abs(np.fft.rfft(active, n=640, axis=1)) ** 2, n=640, axis=1)
    corr /= np.maximum(corr[:, 0:1], 1e-10)
    pitches = []
    for row in corr:
        # About 105–445 Hz. Choose the first strong peak to avoid counting the next period.
        peaks = np.flatnonzero((row[18:77] > row[17:76]) & (row[18:77] >= row[19:78])) + 18
        if len(peaks):
            good = peaks[row[peaks] >= max(0.55, 0.87 * max(row[peaks]))]
            if len(good):
                pitches.append(8000 / int(good[0]))
    return round(median(pitches), 1) if pitches else None


def signal(pcm):
    """Level of the loudest 130 ms after an onset or a pause, relative to digital full scale."""
    stats = measure(pcm)
    blocks = pcm[: len(pcm) // 240 * 240].reshape(-1, 240)
    norm = np.sqrt(np.mean(blocks**2, axis=1))
    voiced = np.flatnonzero(norm > max(0.0009, 0.033 * float(np.quantile(norm, 0.88))))
    starts = voiced[np.r_[0, np.flatnonzero(np.diff(voiced) >= 12) + 1]]
    energies = [float(np.sqrt(np.mean(norm[i + 4 : i + 17] ** 2))) for i in starts if i + 4 < len(norm)]
    stats["pickupDb"] = round(20 * np.log10(max(energies)), 3)
    return stats


def envelope(root, output):
    base = root / R8.NEW
    R8.verify_model(base)
    R8.audio_files(base)
    voice = Voice(base / "model")
    bank = json.loads((SOURCE / "eighth_short.json").read_bytes())
    rows = []
    for tag, text, mood in prompts():
        raw = voice.decode(bank[tag], chunk=8)
        old = finish(raw, mood, np, seventh=True, text=text)
        new = finish(raw, mood, np, eighth=True, text=text)
        if len(old) != len(new):
            raise ValueError("Level control changed timing")
        a, b = (signal(voice.downsample(pcm, 2, np)) for pcm in (old, new))
        rows.append(
            {
                "tag": tag,
                "seconds": a["seconds"],
                "before": a["pickupDb"],
                "after": b["pickupDb"],
                "changed": not np.array_equal(old, new),
            }
        )
    scales = {key: round(float(np.quantile([r[key] for r in rows], 0.95)), 3) for key in ("before", "after")}
    lab = {
        "sameDuration": len(rows),
        "changed": sum(r["changed"] for r in rows),
        "loudestPickupP95Db": scales,
        "rows": rows,
    }
    print("envelope", len(rows), lab["changed"], scales, flush=True)
    output.write_text(json.dumps(lab, ensure_ascii=False, indent=1), encoding="utf8")


def level_report(work):
    metrics = {}
    for release, name in (("r7", "baseline"), ("r8", "combined")):
        folder = work / "blind" / name
        people = []
        for i, row in enumerate(json.loads((folder / "audit.json").read_bytes())):
            pcm = read_wav(folder / f"{i:02}.wav")
            stats = signal(pcm)
            stats.update(
                index=i,
                expression=row["mood"],
                fixed=all(s["fixed"] for s in row["segments"]),
                hz=soft_hz(pcm),
                sameWords=i in (0, 4, 8, 12, 16, 20),
            )
            people.append(stats)
        metrics[release] = {
            "rows": people,
            "hzMedian": median(r["hz"] for r in people if r["hz"] is not None),
            "pickupP95Db": round(float(np.quantile([r["pickupDb"] for r in people], 0.95)), 3),
            "activeRmsMedian": round(float(median(r["rms"] for r in people)), 5),
        }
    return metrics


def segmentation():
    groups = {k: scripts(k) for k in ("pilot", "challenge", "ordinary", "blind", "followup")}
    groups["story"] = tuple(paragraphs())
    result = {}
    for kind, rows in groups.items():
        count = Counter()
        for mood, line in rows:
            old = phrases(line, seventh=True, expression=mood)
            new = phrases(line, eighth=True, expression=mood)
            if "".join(old) != "".join(new):
                raise ValueError("Segmentation changed the spoken words")
            count.update({"lines": 1, "changed": int(old != new), "r7Parts": len(old), "r8Parts": len(new)})
        result[kind] = dict(count)
    return result


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("work", type=Path)
    args = cli.parse_args()
    measures = {"blind": level_report(args.work), "segments": segmentation()}
    (args.work / "levels.json").write_text(json.dumps(measures, ensure_ascii=False, indent=1), encoding="utf8")
    envelope(args.root, args.work / "envelope.json")
