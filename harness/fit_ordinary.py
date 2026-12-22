"""只用原创完整故事。对同一个开头，结尾可以值得留，也可以适合停在前一句。"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

from giftia import ordinary as o
from giftia import phrasing as older
from giftia.rapport import SPLIT

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "giftia/ordinary_weights.json"


def examples(parts):
    seen = set()
    for row in (HERE / "ordinary_pairs.txt").read_text(encoding="utf8").splitlines():
        part, scene, a, b, c, head, keep, extra = row.split("|")
        if scene in seen or part not in ("train", "dev", "test") or keep == extra or not all(row.split("|")):
            raise ValueError(scene)
        seen.add(scene)
        if part not in parts:
            continue
        for last, remove in ((keep, False), (extra, True)):
            yield part, scene, (a, b, c), head, last, remove


def dot(x, w):
    return sum(a * b for a, b in zip(x, w, strict=True))


def build():
    train = list(examples({"train"}))
    dev = list(examples({"dev"}))
    data = [(o.features(t, h, last), float(remove)) for _, _, t, h, last, remove in train]
    winner = None
    for penalty in (0.002, 0.01, 0.03, 0.06):
        w = [0.0] * len(o.FEAT)
        # 完整批次的逻辑回归。一次相同大小的删减与保留，避免偏爱短句。
        for _ in range(420):
            grad = [penalty * x if i else 0.0 for i, x in enumerate(w)]
            for x, positive in data:
                e = (1 / (1 + math.exp(-dot(x, w))) - positive) / len(data)
                for k, v in enumerate(x):
                    grad[k] += e * v
            w = [a - 0.85 * b for a, b in zip(w, grad)]
        scores = [(dot(o.features(t, h, last), w), remove) for _, _, t, h, last, remove in dev]
        candidates = {}
        for threshold in (0.5, 1.0, 1.5, 2.0, 2.5, 3.0):
            fp = sum(not gold and margin >= threshold for margin, gold in scores)
            hits = sum(gold and margin >= threshold for margin, gold in scores)
            candidates.setdefault((-fp, hits), []).append(threshold)
        best = max(candidates)
        levels = candidates[best]
        # 先保护具体好问题。只比开发故事，同样结果选稳定区间的中点，避免边缘微调。
        key = (*best, len(levels), penalty)
        if winner is None or key > winner[0]:
            winner = (key, w, (levels[0] + levels[-1]) / 2)
    key, weights, threshold = winner
    artifact = {
        "version": 1,
        "features": o.FEAT,
        "weights": [round(v, 8) for v in weights],
        "threshold": threshold,
        "penalty": key[3],
        "counts": [len(train), len(dev)],
        "input": hashlib.sha256(json.dumps(train + dev, ensure_ascii=False).encode()).hexdigest(),
    }
    return json.dumps(artifact, ensure_ascii=False, separators=(",", ":")) + "\n"


def report():
    for part in ("train", "dev", "test"):
        checked = Counter()
        for _, scene, triple, head, last, remove in examples({part}):
            parts = SPLIT.split(head + last)
            for name, decision in (
                ("11trim", older.trim("plain", triple, parts)),
                ("12", o.keep_prefix(triple, parts)),
            ):
                shortened = bool(decision and decision == head)
                checked[(name, "cut" if remove else "keep", shortened == remove)] += 1
                if name == "12" and shortened != remove:
                    print(part, scene, "miss" if remove else "wrong_cut", last)
        print(
            part,
            *[
                (name, aim, checked[name, aim, True], checked[name, aim, False])
                for name in ("11trim", "12")
                for aim in ("cut", "keep")
            ],
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    content = build()
    if args.check:
        if OUT.read_text(encoding="utf8") != content:
            raise SystemExit("ordinary_weights.json drifted")
    else:
        OUT.write_text(content, encoding="utf8", newline="\n")
    if args.report:
        report()
