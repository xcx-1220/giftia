"""离线训练接话分类器与成对偏好排序。--train 只接触训练集和开发集。"""

import json
import re
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

from giftia import rapport as R
from giftia import semantic

HERE = Path(__file__).resolve().parent
OUTPUT = HERE.parent / "giftia/rapport_weights.json"
SPLITS = ("train", "dev", "test", "transfer")


def read(part):
    content = (
        (HERE / f"rapport_{part}.txt").read_text(encoding="utf8").strip().splitlines()
    )
    result = []
    for line in content:
        name, a, b, c, chosen, rejected = line.replace("\\n", "\n").split("|")
        if (
            name not in R.LABELS
            or not all(x.strip() for x in (a, b, c, chosen, rejected))
            or chosen == rejected
        ):
            raise ValueError(line)
        result.append((name, (a, b, c), chosen, rejected))
    return result


def disjoint(*sets):
    seen = set()
    for data in sets:
        for _, triple, _, _ in data:
            identity = re.sub(r"\W", "", triple[-1])
            if identity in seen:
                raise ValueError("Repeated message " + triple[-1])
            seen.add(identity)


def train_direction(model, train, dev):
    np = model.np
    triples = [r[1] for r in train + dev]
    z = [model.encode(R.inputs(*t)) for t in triples]
    center = np.mean(z[: len(train)], axis=0, dtype=np.float64)
    x = np.stack([R.encoding(np, t, v, center) for t, v in zip(triples, z)])
    expected = np.array([R.LABELS.index(r[0]) for r in train])
    target = np.eye(len(R.LABELS))[expected]
    counts = np.bincount(expected)[expected, None] * len(R.LABELS)
    w, b = np.zeros((x.shape[1], len(R.LABELS))), np.zeros(len(R.LABELS))
    for _ in range(520):
        scores = x[: len(train)] @ w + b
        e = np.exp(scores - scores.max(axis=1, keepdims=True))
        error = (e / e.sum(axis=1, keepdims=True) - target) / counts
        w -= 7 * (x[: len(train)].T @ error + 0.00084 * w)
        b -= error.sum(axis=0)
    held = x[len(train) :] @ w + b
    winners = held.argmax(axis=1)
    margins = np.diff(np.sort(held)[:, -2:], axis=1).ravel()
    y = np.array([R.LABELS.index(r[0]) for r in dev])
    cutoff = {}
    for j, kind in enumerate(R.LABELS):
        # 至少两条且未误接才开放；不合格的方向留给旧流程。
        cutoff[kind] = 100
        for point in range(10, 61):
            active = (winners == j) & (margins >= point / 10)
            if np.sum(active) >= 2 and np.all(y[active] == j):
                cutoff[kind] = point / 10
                break
    print("dev", int(np.sum(y == winners)), len(y), "thresholds", cutoff)
    for (_, t, _, _), a, c, g in zip(dev, y, winners, margins):
        if a != c:
            print("uncertain", R.LABELS[a], R.LABELS[c], round(float(g), 2), t[-1])
    return w.T, b, center, cutoff


def train_pairs(np, train):
    d = np.asarray([R.quality(k, t, a) for k, t, a, _ in train], float)
    d -= np.asarray([R.quality(k, t, b) for k, t, _, b in train], float)
    # Bradley–Terry，只有同一上下文的成对分差有意义。
    w = np.zeros(d.shape[1])
    for _ in range(600):
        p = 1 / (1 + np.exp(np.clip(d @ w, -50, 50)))
        w += 2 * (d.T @ p / len(train) - 0.007 * w)
    return w


def fit():
    train, dev = read("train"), read("dev")
    disjoint(train, dev)
    model = semantic.load(semantic.root())
    if model is None:
        raise ValueError("local encoder unavailable")
    np = model.np
    w, b, center, cutoff = train_direction(model, train, dev)
    p = train_pairs(np, train)
    scale = 100000

    def quantize(x):
        return np.rint(x * scale).astype(np.int32).tolist()

    record = {
        "encoder": semantic.VERSION,
        "scale": scale,
        "labels": R.LABELS,
        "center": quantize(center),
        "weights": quantize(w),
        "bias": quantize(b),
        "cutoff": cutoff,
        "preference": quantize(p),
        "pairs": len(train),
    }
    return json.dumps(record, separators=(",", ":")) + "\n"


def results(split):
    rows = []
    for label, t, a, b in read(split):
        pred = R.predict(t)
        delta = R.prefer(label, t, a, b)
        rows.append(
            {
                "text": t[-1],
                "expected": label,
                "prediction": pred.kind,
                "best": pred.first,
                "margin": pred.gap,
                "preference": delta,
            }
        )
    used = [r for r in rows if r["prediction"]]
    return {
        "total": len(rows),
        "raw": sum(r["best"] == r["expected"] for r in rows),
        "accepted": len(used),
        "correct": sum(r["prediction"] == r["expected"] for r in used),
        "preferred": sum(r["preference"] > 0 for r in rows),
        "ties": sum(r["preference"] == 0 for r in rows),
        "rows": rows,
    }


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    opts = cli.add_mutually_exclusive_group()
    opts.add_argument("--train", action="store_true")
    opts.add_argument("--check", action="store_true")
    opts.add_argument("--report", type=Path)
    args = cli.parse_args()
    if args.train:
        OUTPUT.write_bytes(fit().encode())
    elif args.check:
        assert fit() == OUTPUT.read_text(encoding="utf8")
        print("reproduced classification and pairwise preference")
    else:
        disjoint(*(read(s) for s in SPLITS))
        record = {
            "sha256": sha256(OUTPUT.read_text(encoding="utf8").encode()).hexdigest()
        }
        for part in SPLITS[1:]:
            record[part] = results(part)
            print(part, {k: v for k, v in record[part].items() if k != "rows"})
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(
                json.dumps(record, ensure_ascii=False, indent=2) + "\n",
                encoding="utf8",
                newline="\n",
            )
