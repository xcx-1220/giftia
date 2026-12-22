"""Fit small, reversible acoustic head updates on synthetic pairs, merge into a separate INT8 package."""
import argparse
import json
from pathlib import Path
import shutil

import numpy as np

from synthesize import examples, key, SCRIPT, FOURTH, FIFTH, SIXTH, SEVENTH, EIGHTH, NINTH, partition, options
from merge import HEADS, LOCAL, RANK, projections, merge, array_hash

def split(work, script=SCRIPT, *, focus=None, returns=None):
    train, dev = [], []
    for i, (label, text) in enumerate(examples(script)):
        part = partition(script, i)
        if part == "check":
            continue
        path = work / "frozen" / (key(text) + ".npz")
        if not path.exists():
            continue
        with np.load(path, allow_pickle=False) as example:
            if ((part == "dev") != bool(example["validation"])
                    or (script in (FOURTH, FIFTH, SIXTH, SEVENTH, EIGHTH, NINTH) and str(example["split"]) != part)):
                raise ValueError("Invalid split")
            group = dev if i % 6 == 5 else train
            group.append((example["hidden"], example["frames"][:, :HEADS], label))
            if script in (SEVENTH, EIGHTH, NINTH) and part == "train" and focus is not None:
                focus.append(example["focus"])
            if script in (EIGHTH, NINTH) and part == "train" and returns is not None:
                returns.append(example["returns"])
    print("pairs", len(train), len(dev), flush=True)
    if len(train) < 100 or len(dev) < 20:
        raise ValueError("Incomplete example bank")
    return tuple((np.concatenate(xs).astype(np.float32), np.concatenate(ys).astype(np.int64), list(map(len, ys)), moods)
                 for xs, ys, moods in (zip(*train), zip(*dev)))


def accent(count):
    """Give attacks and releases extra supervision without increasing short-line weight."""
    i = np.arange(count)
    distance = np.minimum(i, count - i - 1)
    weight = 1. + .6 * np.maximum(0., 1. - distance / 4.)
    return (weight / weight.mean()).astype(np.float32)


def breath(counts, moods):
    """Reduce the dominance of long lines, with extra attention to quiet attacks and releases."""
    marks = []
    median = float(np.median(counts))
    for frames, mood in zip(counts, moods, strict=True):
        duration = min(1.4, max(.8, (median / frames) ** .5))
        soft = 1.2 if mood in ("quiet", "tender", "shy") else 1.
        marks.append(accent(frames) * (duration * soft))
    weights = np.concatenate(marks)
    return weights / weights.mean()


def emphasis_weights(counts, moods, focus):
    """Preserve the R6 duration and release supervision while rewarding the marked syllables."""
    if any(mark.shape != (size,) or not np.all((mark >= 0) & (mark <= 1))
           for mark, size in zip(focus, counts, strict=True)):
        raise ValueError("Invalid acoustic annotation")
    weights = breath(counts, moods) * (1 + .75 * np.concatenate(focus))
    return weights / weights.mean()


def exchange_weights(counts, moods, focus, returns):
    """Avoid treating a stressed opening as two unrelated multiplicative bonuses."""
    if any(mark.shape != (size,) or not np.all((mark >= 0) & (mark <= 1))
           for mark, size in zip(returns, counts, strict=True)):
        raise ValueError("Invalid pause annotation")
    weights = emphasis_weights(counts, moods, focus)
    weights *= 1. + .62 * np.concatenate(returns) * (1 - .6 * np.concatenate(focus))
    return weights / weights.mean()


def intake_weights(counts, moods, focus, returns):
    """Emphasize the first 240 ms of soft replies, normalized across the complete corpus."""
    weights = exchange_weights(counts, moods, focus, returns)
    opening = np.concatenate([np.maximum(0., 1. - np.arange(count, dtype=np.float32) / 3.)
                              * (.85 if mood in ("quiet", "shy", "tender") else .45)
                              for count, mood in zip(counts, moods, strict=True)])
    weights *= 1. + opening * (1. - .5 * np.concatenate(focus))
    return weights / weights.mean()


def train(base, work, destination, script=SCRIPT):
    import torch
    import torch.nn.functional as F

    torch.set_num_threads(3)
    torch.manual_seed(20261220)
    focus, returns = [], []
    (x, y, counts, moods), (vx, vy, _, _) = split(work, script, focus=focus, returns=returns)
    emphasis = torch.from_numpy(np.concatenate([accent(n) for n in counts])) if script == FIFTH else None
    if script == SIXTH:
        emphasis = torch.from_numpy(breath(counts, moods))
    if script == SEVENTH:
        emphasis = torch.from_numpy(emphasis_weights(counts, moods, focus))
        print("marked frames", int((np.concatenate(focus) >= .5).sum()), flush=True)
    if script in (EIGHTH, NINTH):
        weigh = intake_weights if script == NINTH else exchange_weights
        emphasis = torch.from_numpy(weigh(counts, moods, focus, returns))
        print("marked frames", int((np.concatenate(focus) >= .5).sum()),
              "return frames", int((np.concatenate(returns) >= .5).sum()), flush=True)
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
                if emphasis is not None:
                    pointwise = F.nll_loss(student, target[rows], reduction="none")
                    nll = (pointwise * emphasis[rows]).mean()
                else:
                    nll = F.nll_loss(student, target[rows])
                loss = nll + .2 * distance + .015 * delta.square().mean()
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("adapter", type=Path)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--gain", type=float, default=1.)
    parser.add_argument("--heads", type=int, default=HEADS)
    options(parser)
    args = parser.parse_args()
    if args.candidate is None:
        train(args.base, args.work, args.adapter, args.script)
    else:
        shutil.copytree(args.base, args.candidate)
        print(merge(args.candidate, args.adapter, args.gain, args.heads))
