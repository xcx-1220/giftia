"""Train a tiny preference model over two complete candidates. Pure Python, no live data."""

import argparse
import json
import math
from pathlib import Path

from giftia.endings import SCENES, features

ROOT = Path(__file__).resolve().parent
TARGET = ROOT.parent / "giftia/ending_weights.json"


def data(part):
    rows = []
    label = None
    for raw in (ROOT / f"endings_{part}.txt").read_text(encoding="utf8").splitlines():
        if raw.startswith("#") or not raw.strip():
            continue
        if raw in ("[stop]", "[keep]"):
            label = int(raw == "[stop]")
            continue
        kind, prefix, tail = raw.split("|")
        assert label in (0, 1) and kind in SCENES
        rows.append(((1, *features(kind, prefix, tail)), label, raw))
    return rows


def train(train_set):
    weights = [0.0] * len(train_set[0][0])
    for _ in range(500):
        grad = [0.003 * x for x in weights]
        for row, expected, _ in train_set:
            score = sum(a * b for a, b in zip(row, weights))
            delta = (1 / (1 + math.exp(-score)) - expected) / len(train_set)
            for i, x in enumerate(row):
                grad[i] += delta * x
        weights = [w - 1.25 * d for w, d in zip(weights, grad)]
    return [round(w, 7) for w in weights]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fit", action="store_true")
    args = p.parse_args()
    training, tests = data("train"), data("test")
    assert len({s for _, _, s in training + tests}) == len(training) + len(tests)
    w = train(training)
    raw = (json.dumps(dict(version=1, weights=w), separators=(",", ":")) + "\n").encode()
    if args.fit:
        TARGET.write_bytes(raw)
    else:
        assert TARGET.read_text(encoding="utf8").encode() == raw, "weights not reproducible"
    scores = [(sum(a * b for a, b in zip(x, w)), y, s) for x, y, s in tests]
    print("training", len(training), "test", len(scores), "correct", sum((v >= 1.8) == y for v, y, _ in scores))
    for v, y, s in scores:
        if (v >= 1.8) != y:
            print("miss", round(v, 3), s)
