"""Check the selected scripts after actual INT8 rounding. Read the holdout only at the locked gain."""
import argparse
from pathlib import Path
import json

import numpy as np
import torch
from torch.nn.functional import cross_entropy

from synthesize import examples, key, FOURTH, FIFTH, SIXTH, SEVENTH, EIGHTH, NINTH, partition, options
from merge import projections, HEADS, array_hash, LOCAL


def bank(folder, split, script=FOURTH, *, focus=None, returns=None):
    result = []
    for i, (label, text) in enumerate(examples(script)):
        if partition(script, i) != split:
            continue
        p = folder / "frozen" / (key(text) + ".npz")
        if not p.exists():
            continue
        with np.load(p, allow_pickle=False) as z:
            if str(z["split"]) != split:
                raise ValueError("Invalid split")
            result.append((z["hidden"], z["frames"][:, :HEADS], label))
            if script in (SEVENTH, EIGHTH, NINTH) and focus is not None:
                focus.append(z["focus"])
            if script in (EIGHTH, NINTH) and returns is not None:
                returns.append(z["returns"])
    if len(result) < 32:
        raise ValueError("Not enough held-out examples")
    x, y, moods = zip(*result)
    return np.concatenate(x).astype(np.float32), np.concatenate(y).astype(np.int64), list(map(len, y)), moods


def score(base, work, adapter, split, gains, script=FOURTH):
    torch.set_num_threads(3)
    focus, returns = [], []
    x, y, counts, moods = bank(work, split, script, focus=focus, returns=returns)
    with np.load(adapter, allow_pickle=False) as p:
        if str(p["weights"]) != array_hash(base / "q.data") or str(p["graph"]) != array_hash(base / LOCAL):
            raise ValueError("Unexpected weights")
        a, b = [p[k].astype(np.float32) for k in ("left", "right")]
    scores = {g: [] for g in gains}
    for h, (_, q, scale) in enumerate(projections(base)):
        v = torch.from_numpy(x[:, h].copy())
        z = torch.from_numpy(y[:, h].copy())
        delta = a[h] @ b[h]
        for g in gains:
            w = np.clip(np.rint(q + g * delta / scale), -127, 127) * scale
            scores[g].append(cross_entropy(v @ torch.from_numpy(w), z, reduction="none").numpy())
    losses = {g: np.mean(np.stack(val), 0) for g, val in scores.items()}
    def per_utterance(arr):
        return np.array([part.mean() for part in np.split(arr, np.cumsum(counts)[:-1])])
    rows = [{"gain": g, "frames": len(y), "examples": len(counts), "loss": round(float(val.mean()), 6),
             "improved": int((per_utterance(val) < per_utterance(losses[0])).sum())} for g, val in losses.items()]
    if script in (FIFTH, SIXTH, SEVENTH, EIGHTH, NINTH):
        for row in rows:
            parts = np.split(losses[row["gain"]], np.cumsum(counts)[:-1])
            for key, span in (("onset", slice(0, 4)), ("release", slice(-4, None))):
                row[key] = round(float(np.mean(np.concatenate([p[span] for p in parts]))), 6)
            if script in (SEVENTH, EIGHTH, NINTH):
                marked = np.concatenate(focus) >= .5
                row["focus_frames"] = int(marked.sum())
                row["focus"] = round(float(losses[row["gain"]][marked].mean()), 6)
                row["rest"] = round(float(losses[row["gain"]][~marked].mean()), 6)
            if script in (EIGHTH, NINTH):
                pickup = np.concatenate(returns) >= .5
                row["returns_frames"] = int(pickup.sum())
                row["returns"] = round(float(losses[row["gain"]][pickup].mean()), 6)
            if script in (SIXTH, SEVENTH, EIGHTH, NINTH):
                soft = [p for p, m in zip(parts, moods) if m in ("quiet", "shy", "tender")]
                if script == NINTH:
                    beginnings = np.concatenate([p[:3] for p in soft])
                    row["soft_onset_frames"] = len(beginnings)
                    row["soft_onset"] = round(float(beginnings.mean()), 6)
                short = [p for p in parts if len(p) <= 25]  # 25 frames at 12.5 Hz, including teacher pauses
                for key, subset in (("soft", soft), ("short", short)):
                    row[key] = round(float(np.mean(np.concatenate(subset))), 6) if subset else None
                    row[key + "_examples"] = len(subset)
    print(json.dumps({split: rows}, ensure_ascii=False))
    (work / ("evaluation-" + split + ".json")).write_text(json.dumps(rows, indent=2), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("adapter", type=Path)
    parser.add_argument("--check", type=float)
    options(parser, first=FOURTH)
    args = parser.parse_args()
    score(args.base, args.work, args.adapter, "check" if args.check else "dev",
          [0, args.check] if args.check else [0, .25, .45, .65, .8, 1.0], args.script)
