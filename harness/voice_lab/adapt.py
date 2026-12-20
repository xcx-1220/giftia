"""Fit small, reversible acoustic head updates on synthetic pairs, merge into a separate INT8 package."""
import argparse
import json
from pathlib import Path
import shutil

import numpy as np

from synthesize import examples, key
from merge import HEADS, LOCAL, RANK, projections, merge, array_hash

def split(work):
    train, dev = [], []
    for i, (label, text) in enumerate(examples()):
        path = work / "frozen" / (key(text) + ".npz")
        if not path.exists():
            continue
        with np.load(path, allow_pickle=False) as example:
            if (i % 6 == 5) != bool(example["validation"]):
                raise ValueError("Invalid split")
            group = dev if i % 6 == 5 else train
            group.append((example["hidden"], example["frames"][:, :HEADS]))
    print("pairs", len(train), len(dev), flush=True)
    if len(train) < 100 or len(dev) < 20:
        raise ValueError("Incomplete example bank")
    return tuple((np.concatenate(xs).astype(np.float32), np.concatenate(ys).astype(np.int64))
                 for xs, ys in (zip(*train), zip(*dev)))


def train(base, work, destination):
    import torch
    import torch.nn.functional as F

    torch.set_num_threads(3)
    torch.manual_seed(20261220)
    (x, y), (vx, vy) = split(work)
    print("training frames", len(y), "development frames", len(vy), flush=True)
    report = []
    a, b = [], []
    for index, (_, q, scale) in enumerate(projections(base)):
        w = torch.from_numpy(q * scale)
        hidden = torch.from_numpy(np.ascontiguousarray(x[:, index]))
        target = torch.from_numpy(y[:, index])
        val = torch.from_numpy(np.ascontiguousarray(vx[:, index]))
        labels = torch.from_numpy(vy[:, index])
        start = float(F.cross_entropy(val @ w, labels))
        # An additive, rank-limited update to the pre-trained [768, 1024] acoustic projection.
        left = torch.nn.Parameter(torch.randn(768, RANK) * .012)
        right = torch.nn.Parameter(torch.zeros(RANK, 1024))
        optimizer = torch.optim.AdamW([left, right], lr=.002, weight_decay=.08)
        logits = hidden @ w
        best = (start, 0, np.zeros((768, RANK), dtype=np.float32), np.zeros((RANK, 1024), dtype=np.float32))
        for epoch in range(1, 19):
            for rows in torch.randperm(len(y)).split(256):
                base_logits = logits[rows]
                delta = (hidden[rows] @ left) @ right
                student = F.log_softmax(base_logits + delta, dim=-1)
                # A small trust region discourages copying a single synthetic teacher's quirks.
                distance = F.kl_div(student, base_logits.softmax(dim=-1), reduction="batchmean")
                loss = F.nll_loss(student, target[rows]) + .2 * distance + .015 * delta.square().mean()
                optimizer.zero_grad(set_to_none=True)
                loss.backward()
                torch.nn.utils.clip_grad_norm_([left, right], 1.)
                optimizer.step()
            with torch.no_grad():
                l = left.detach().numpy().astype("<f2").astype(np.float32)
                r = right.detach().numpy().astype("<f2").astype(np.float32)
                actual = np.clip(np.rint(q + (l @ r) / scale), -127, 127) * scale
                score = float(F.cross_entropy(val @ torch.from_numpy(actual), labels))
                if score < best[0] - .0002:
                    best = score, epoch, l.copy(), r.copy()
                if epoch - best[1] >= 4:
                    break
        print(index, "nats", round(start, 5), "->", round(best[0], 5), "epoch", best[1], flush=True)
        report.append(dict(head=index, baseline=start, fitted=best[0], epoch=best[1]))
        a.append(best[2])
        b.append(best[3])
    np.savez(destination, left=np.asarray(a, dtype="<f2"), right=np.asarray(b, dtype="<f2"),
             weights=array_hash(base / "q.data"), graph=array_hash(base / LOCAL))
    (work / "training.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print("mean nats", np.mean([r["baseline"] for r in report]), "->",
          np.mean([r["fitted"] for r in report]), flush=True)


def merge(base, adapter, gain=1., limit=HEADS):
    """Apply only inside an unpublished build. Re-merging over changed weights is rejected."""
    data = base / "q.data"
    if not 0 < gain <= 2 or not 1 <= limit <= HEADS or data.stat().st_nlink != 1 or data.is_symlink():
        raise ValueError("Unsafe candidate or invalid adapter settings")
    with np.load(adapter, allow_pickle=False) as params:
        if array_hash(data) != str(params["weights"]) or array_hash(base / LOCAL) != str(params["graph"]):
            raise ValueError("Adapter and base release differ")
        a, b = (params[name].astype(np.float32) for name in ("left", "right"))
        if (a.shape != (HEADS, 768, RANK) or b.shape != (HEADS, RANK, 1024)
                or not np.isfinite(a).all() or not np.isfinite(b).all()):
            raise ValueError("Unexpected adapter")
    updates = []
    for i, (pos, quantized, scale) in enumerate(projections(base)):
        if i == limit:
            break
        delta = gain * (a[i] @ b[i])
        q = np.rint(quantized + delta / scale).clip(-127, 127).astype(np.int8)
        updates.append((pos, q.tobytes()))
    with data.open("r+b") as file:
        for start, values in updates:
            file.seek(start)
            file.write(values)
    return array_hash(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("adapter", type=Path)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--gain", type=float, default=1.)
    parser.add_argument("--heads", type=int, default=HEADS)
    args = parser.parse_args()
    if args.candidate is None:
        train(args.base, args.work, args.adapter)
    else:
        shutil.copytree(args.base, args.candidate)
        print(merge(args.candidate, args.adapter, args.gain, args.heads))
