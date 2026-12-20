"""给冻结的本地中文编码器训练小型回应分类器。不读取对话、用户文件或测试句。"""
from __future__ import annotations

import argparse
from datetime import datetime
from collections import Counter
import json
import os
from pathlib import Path
import sys

os.environ["OMP_NUM_THREADS"] = os.environ["OPENBLAS_NUM_THREADS"] = "1"
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from giftia.semantic import VERSION, load, root
from giftia.appraisal import perceive
from giftia.attunement import prepare

NAMES = ("ordinary", "effort", "spent", "setback", "mixed", "listen", "glimpse")
TARGET = HERE.parent / "giftia" / "attunement_weights.json"


def corpus(path):
    group = ""
    seen = set()
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            group = line[1:-1]
            continue
        if not group or group not in NAMES or line in seen:
            raise ValueError("Check training groups and duplicates")
        seen.add(line)
        yield line, group


def fit(np, x, labels):
    # 固定表示，只优化多类逻辑回归的权重和偏置。中心化减少各句共有的向量分量。
    center = x.mean(axis=0)
    centered = x - center
    z = centered / np.maximum(1e-8, np.linalg.norm(centered, axis=1, keepdims=True))
    y = np.eye(len(NAMES))[labels]
    w = np.zeros((x.shape[1], y.shape[1]))
    bias = np.zeros(y.shape[1])
    for step in range(400):
        scores = z @ w + bias
        probs = np.exp(scores - scores.max(axis=1, keepdims=True))
        grad = (probs / probs.sum(axis=1, keepdims=True) - y) / len(labels)
        w -= 14 * (z.T @ grad + .00062 * w)
        bias -= grad.sum(axis=0)
    return center, w, bias


def logits(np, data, x):
    center, w, bias = data
    z = x - center
    return z / np.maximum(1e-8, np.linalg.norm(z, axis=1, keepdims=True)) @ w + bias


def calibrate(np, x, y, eligible):
    # 各类每五条留一条，轮换取得未参与该次拟合的分数。优先选择少干预的阈值。
    counts = Counter()
    folds = []
    for label in y:
        folds.append(counts[label] % 5)
        counts[label] += 1
    folds = np.array(folds)
    scores = np.empty((len(y), len(NAMES)))
    for fold in range(5):
        keep = folds != fold
        scores[~keep] = logits(np, fit(np, x[keep], y[keep]), x[~keep])
    pred = scores.argmax(axis=1)
    ordered = np.sort(scores, axis=1)
    margin = ordered[:, -1] - ordered[:, -2]
    # 在实际会进入分类器的样本上逐类选择。不能让“听你说”和“你听我说”被同一个总分掩盖。
    limits = {}
    for index, name in enumerate(NAMES[1:], 1):
        limits[name] = 100.  # 证据不足时该类不做学习推断，仍保留明确规则。
        for cutoff in range(8, 61, 2):
            take = eligible & (pred == index) & (margin >= cutoff / 10)
            hit = int((take & (y == index)).sum())
            misses = int(take.sum()) - hit
            false = int((take & (y == 0)).sum())
            if hit >= 3 and misses <= .06 * take.sum() and not false:
                limits[name] = cutoff / 10
                break
        print("五折候选", name, "阈值", limits[name], "命中", hit, "误判", misses, "误触", false)
    return limits


def train():
    encoder = load(root())
    if encoder is None:
        raise SystemExit("缺少本地 BGE 中文编码器")
    np = encoder.np
    entries = list(corpus(HERE / "attunement_examples.txt"))
    texts = [line for line, _ in entries]
    labels = np.array([NAMES.index(key) for _, key in entries])
    print("原创例句", len(texts), dict(Counter(k for _, k in entries)))
    x = np.vstack([encoder.encode(texts[i:i + 8]) for i in range(0, len(texts), 8)]).astype(np.float64)
    at = datetime(2026, 12, 19, 15)
    eligible = np.array([isinstance(prepare(t, perceive(t, at)), str) for t in texts])
    threshold = calibrate(np, x, labels, eligible)
    center, w, bias = fit(np, x, labels)

    def frozen(a):
        return np.rint(a * 100000).astype(np.int32).tolist()

    data = dict(encoder=VERSION, labels=NAMES, threshold=threshold, scale=100000, center=frozen(center),
                bias=frozen(bias), weights=frozen(w.T))
    return json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    content = train()
    if args.check:
        if TARGET.read_text(encoding="utf8") != content:
            raise SystemExit("训练权重和仓库不一致。核对训练平台、输入版本和参数。")
    else:
        TARGET.write_text(content, encoding="utf8", newline="\n")
