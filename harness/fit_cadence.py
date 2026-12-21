"""Train or verify a local response-timing classifier on invented texts. No account access."""
from __future__ import annotations

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from giftia import semantic
from giftia.cadence import LABELS, features, head, predict

HERE = Path(__file__).resolve().parent
TARGET = HERE.parent / "giftia" / "cadence_weights.json"


def examples(part):
    label = None
    rows = []
    for s in (HERE / ("cadence_" + part + ".txt")).read_text(encoding="utf8").splitlines():
        line = s.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            label = LABELS.index(line[1:-1])
        else:
            if label is None:
                raise ValueError("Missing label")
            rows.append((line, label))
    return rows


def data(encoder, rows, center=None):
    np = encoder.np
    # Use the same per-utterance quantized encoding as the live path.
    vs = np.stack([encoder.encode([line])[0] for line, _ in rows]).astype(np.float64)
    if center is None:
        center = vs.mean(axis=0)
    x = np.stack([features(np, line, v, center) for (line, _), v in zip(rows, vs)])
    return x, np.asarray([i for _, i in rows]), center


def train(encoder):
    np = encoder.np
    train, dev = examples("train"), examples("dev")
    if len(set(t for t, _ in train+dev)) != len(train)+len(dev):
        raise ValueError("Duplicated examples")
    x, y, center = data(encoder, train)
    valid, expected, _ = data(encoder, dev, center)
    w, b = np.zeros((x.shape[1], len(LABELS))), np.zeros(len(LABELS))
    labels = np.eye(len(LABELS))[y]
    for _ in range(440):
        z = x@w+b
        p = np.exp(z-z.max(axis=1, keepdims=True))
        g = (p/p.sum(axis=1, keepdims=True) - labels) / len(y)
        w -= 10*(x.T@g + .00075*w)
        b -= g.sum(axis=0)
    scores = valid@w+b
    pred = scores.argmax(axis=1)
    diff = np.diff(np.sort(scores, axis=1)[:, -2:], axis=1).ravel()
    cutoff = {}
    for i, name in enumerate(LABELS):
        # Require at least three correct examples and no wrong intervention in calibration.
        cutoff[name] = 100
        for margin in range(8, 71, 2):
            take = (pred == i) & (diff >= margin/10)
            if sum(take) >= 3 and expected[take].tolist() == pred[take].tolist():
                cutoff[name] = margin/10
                break
    print("training", len(train), "dev", len(dev), "raw correct", int(sum(pred == expected)), cutoff)
    scale = 100000

    def freeze(a):
        return np.rint(a * scale).astype(np.int32).tolist()

    result = dict(encoder=semantic.VERSION, labels=LABELS, scale=scale, center=freeze(center), weights=freeze(w.T),
                  bias=freeze(b), cutoff=cutoff)
    return json.dumps(result, allow_nan=False, separators=(",", ":")) + "\n"


def verify():
    all_sets = [examples(p) for p in ("train", "dev", "test")]
    rows = sum(all_sets, [])
    normalized = ["".join(ch for ch in s.casefold() if ch.isalnum()) for s, _ in rows]
    if len(set(normalized)) != len(rows):
        raise ValueError([s for s, n in Counter(normalized).items() if n > 1])
    print("weights", sha256(TARGET.read_text(encoding="utf8").encode()).hexdigest())
    head.cache_clear()
    for group in ("dev", "test"):
        counter, classes = Counter(), Counter()
        for text, i in examples(group):
            guess = predict(text)
            expected = LABELS[i]
            outcome = "hit" if guess.kind == expected else "error" if guess.kind else "uncertain"
            counter[outcome] += 1
            classes[expected, outcome] += 1
            if outcome != "hit":
                print(group, outcome, expected, guess.kind or "-", guess.margin, text)
        print(group, dict(counter), "by class", dict(classes))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--train", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.train or args.check:
        encoder = semantic.load(semantic.root())
        if encoder is None:
            raise SystemExit("Use the project's locally verified Chinese encoder.")
        content = train(encoder)
        if args.train:
            TARGET.write_bytes(content.encode("utf8"))
        if args.check and TARGET.read_text(encoding="utf8") != content:
            raise SystemExit("Model file differs from the deterministic rebuild")
    verify()
