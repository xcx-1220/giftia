"""Fit the small dialogue head only on the three invented lines per example."""

from __future__ import annotations

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from giftia import semantic
from giftia.turn_model import LABELS, features, inputs, predict

HERE = Path(__file__).resolve().parent
TARGET = HERE.parent / "giftia/turn_weights.json"


def frozen():
    return TARGET.read_text(encoding="utf8").encode()


def read(part):
    rows, key = [], None
    for line in (HERE / f"turns_{part}.txt").read_text(encoding="utf8").splitlines():
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            key = LABELS.index(line[1:-1])
        else:
            lines = tuple(line.split("|"))
            if key is None or len(lines) != 3 or not all(x.strip() for x in lines):
                raise ValueError(f"Malformed row {part} {line!r}")
            rows.append((lines, key))
    if set(k for _, k in rows) != set(range(len(LABELS))):
        raise ValueError("Missing category")
    return rows


def distinct(*batches):
    lines = [re.sub(r"\W+", "", "|".join(x).casefold()) for rows in batches for x, _ in rows]
    if len(set(lines)) != len(lines):
        raise ValueError("Repeated scene")


def encode(e, rows, center=None):
    np = e.np
    raw = np.stack([e.encode(inputs(*triple)) for triple, _ in rows])
    if center is None:
        center = raw.mean(axis=0, dtype=np.float64)
    X = np.stack([features(np, row[0], vectors, center) for row, vectors in zip(rows, raw)])
    return X, np.asarray([i for _, i in rows]), center


def solve(np, train, expected, dev):
    # Deterministic multinomial regression. Balance classes even when a split grows.
    w = np.zeros((train.shape[1], len(LABELS)))
    b = np.zeros(len(LABELS))
    target = np.eye(len(LABELS))[expected]
    counts = np.bincount(expected)[expected, None] * len(LABELS)
    for _ in range(450):
        scores = train @ w + b
        e = np.exp(scores - scores.max(axis=1, keepdims=True))
        error = (e / e.sum(axis=1, keepdims=True) - target) / counts
        w -= 8 * (train.T @ error + 0.00086 * w)
        b -= error.sum(axis=0)
    return w, b, dev @ w + b


def fit(e):
    np = e.np
    train, dev = read("train"), read("dev")
    distinct(train, dev)
    x, y, center = encode(e, train)
    v, z, _ = encode(e, dev, center)
    w, b, scores = solve(np, x, y, v)
    pred = scores.argmax(axis=1)
    gap = np.diff(np.sort(scores, axis=1)[:, -2:], axis=1).ravel()
    cutoff = {}
    for i, label in enumerate(LABELS):
        # 保留在开发集上至少三条、且没有误用的区间。分不清时不干预。
        cutoff[label] = 100
        for j in range(8, 81):
            ok = (pred == i) & (gap >= j / 10)
            if np.sum(ok) >= 3 and np.all(pred[ok] == z[ok]):
                cutoff[label] = j / 10
                break
    right = int(np.sum(pred == z))
    print("train", len(x), "dev", len(v), "raw correct", right, cutoff)
    for (triple, label), guess, margin in zip(dev, pred, gap):
        if label != guess:
            print("dev miss", LABELS[label], LABELS[guess], round(float(margin), 2), triple)
    scale = 100000

    def freeze(a):
        return np.rint(a * scale).astype(np.int32).tolist()

    return (
        json.dumps(
            dict(
                encoder=semantic.VERSION,
                labels=LABELS,
                scale=scale,
                center=freeze(center),
                weights=freeze(w.T),
                bias=freeze(b),
                cutoff=cutoff,
            ),
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    ).encode("utf8")


def compare(e, split="test"):
    train, dev, tests = (read(k) for k in ("train", "dev", split))
    distinct(train, dev, tests, read("test") if split != "test" else ())
    examples, counts = [], Counter()
    for i, (triple, j) in enumerate(tests):
        result = predict(*triple)
        actual = "defer" if not result.kind else "correct" if result.kind == LABELS[j] else "wrong"
        counts[actual] += 1
        examples.append(dict(row=i, expected=LABELS[j], **vars(result), result=actual))
    # Compare removal of the previous pair using the same labelled examples.
    x, y, center = encode(e, train)
    v, z, _ = encode(e, tests, center)
    cols = list(range(512, 1024)) + list(range(1024 + 8, 1024 + 8 + 14))
    _, _, single = solve(e.np, x[:, cols], y, v[:, cols])
    return dict(
        data={
            k: sha256((HERE / f"turns_{k}.txt").read_text(encoding="utf8").encode()).hexdigest()
            for k in ("train", "dev", split)
        },
        sizes=[len(train), len(dev), len(tests)],
        weights=sha256(frozen()).hexdigest(),
        latest_only=int((single.argmax(axis=1) == z).sum()),
        combined=sum(t["top"] == t["expected"] for t in examples),
        selective=dict(counts),
        predictions=examples,
    )


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--fit", action="store_true")
    mode.add_argument("--report", type=Path)
    cli.add_argument("--split", choices=("test", "transfer"), default="test")
    a = cli.parse_args()
    encoder = semantic.load(semantic.root())
    if encoder is None:
        raise SystemExit("Prepare the local BGE encoder before running this offline experiment")
    if a.fit:
        TARGET.write_bytes(fit(encoder))
        print(sha256(frozen()).hexdigest())
    elif a.report:
        report = compare(encoder, a.split)
        print({k: v for k, v in report.items() if k not in ("data", "predictions")})
        a.report.write_bytes((json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode())
    elif fit(encoder) != frozen():
        raise SystemExit("Rebuild differs from current weights")
    else:
        print("reproducible", sha256(frozen()).hexdigest())
