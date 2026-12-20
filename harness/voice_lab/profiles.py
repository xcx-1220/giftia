"""Rebuild conditioned references from training lines only. Indices are zero-based in spoken.txt."""
import argparse
import json
from pathlib import Path

import numpy as np

from synthesize import examples, key

CHOICES = {
    "shy": 28, "bright": 72, "thoughtful": 112, "firm": 176, "quiet": 159, "tender": 51,
    "curious": 139, "calm": 1,
}


def select(work):
    bank = list(examples())
    profiles = {}
    for group, index in CHOICES.items():
        label, line = bank[index]
        with np.load(work / "frozen" / (key(line) + ".npz"), allow_pickle=False) as source:
            if label != group or source["validation"] or index % 6 == 5:
                raise ValueError("Expected a training line from the same group")
            profiles[group] = source["frames"].tolist()
    return profiles


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(select(args.work), separators=(",", ":")) + "\n", encoding="utf8", newline="\n")
