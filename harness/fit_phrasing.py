"""中文成对排序。只用原创训练对拟合，开发集选择正则，验收与迁移题只在 --report 读取。"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

import fit_rapport

from giftia import phrasing, rapport

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "giftia/phrasing_weights.json"
PARTS = ("train", "dev", "test", "transfer")


def rows(part):
    samples = []
    for line in (HERE / f"phrasing_{part}.txt").read_text(encoding="utf-8").splitlines():
        name, decision, a, b, c, good, other = line.replace("\\n", "\n").split("|")
        if (
            decision not in {"better", "split", "tie", "keep", "bad"}
            or name not in phrasing.LABELS
            or not all((a, b, c, good, other))
            or good == other
        ):
            raise ValueError(line)
        samples.append((name, (a, b, c), good, other, decision))
    return samples


def diff(k, t, a, b):
    return [x - y for x, y in zip(phrasing.features(k, t, a), phrasing.features(k, t, b), strict=True)]


def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def fit():
    new = [(k, t, a, b) for k, t, a, b, label in rows("train") if label == "better"]
    rehearsal = fit_rapport.read("train")
    cases = new + rehearsal
    dev = [diff(k, t, a, b) for k, t, a, b, label in rows("dev") if label in ("better", "keep")]
    d = [diff(*row) for row in cases]
    factors = [2 if i < len(new) else 1 for i in range(len(cases))]
    norm = sum(factors)
    candidates = []
    for lam in (0.004, 0.01, 0.025):
        w = [0.0] * len(d[0])
        for epoch in range(200):
            gradient = [-lam * v for v in w]
            for row, cost in zip(d, factors, strict=True):
                p = cost / (norm * (1 + math.exp(min(50, dot(row, w)))))
                for i, value in enumerate(row):
                    if value:
                        gradient[i] += p * value
            w = [v + 2 * g for v, g in zip(w, gradient)]
        loss = sum(math.log1p(math.exp(-dot(row, w))) for row in dev)
        candidates.append((loss, lam, w))
    _, penalty, best = min(candidates)
    record = dict(
        revision=1,
        fresh=len(new),
        rehearsal=len(rehearsal),
        scale=100000,
        penalty=penalty,
        weights=[round(100000 * v) for v in best],
    )
    return json.dumps(record, separators=(",", ":")) + "\n"


def report():
    seen = set()
    result = {}
    for part in PARTS:
        data = rows(part)
        stats = Counter()
        changes = []
        for k, t, a, b, label in data:
            for line in (t[0], t[-1]):
                key = re.sub(r"\W", "", line)
                if key in seen:
                    raise ValueError("跨故事重复 " + line)
                seen.add(key)
            stats[label] += 1
            if label not in ("better", "keep"):
                continue
            old = rapport.prefer(k, t, a, b)
            new = phrasing.prefer(k, t, a, b)
            stats["scored"] += 1
            stats["tenth_right"] += int(old > 0)
            stats["eleventh_right"] += int(new > 0)
            if new <= 0 or old <= 0:
                changes.append(dict(scene=k, last=t[2], original=old, current=new))
        result[part] = dict(n=len(data), **stats, examples=changes)
    result["existing"] = {}
    for part in ("test", "transfer"):
        data = fit_rapport.read(part)
        result["existing"][part] = dict(
            n=len(data),
            original=sum(rapport.prefer(*row) > 0 for row in data),
            current=sum(phrasing.prefer(*row) > 0 for row in data),
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    for cmd in ("train", "check", "report"):
        g.add_argument("--" + cmd, action="store_true")
    args = p.parse_args()
    if args.report:
        report()
    else:
        raw = fit().encode()
        if args.train:
            OUT.write_bytes(raw)
        if raw != OUT.read_bytes():
            raise ValueError("weights did not reproduce")
        print(hashlib.sha256(raw).hexdigest())
