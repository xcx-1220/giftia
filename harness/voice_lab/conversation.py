"""Rehearse a fictional exchange and a short story. Only the assistant side is synthesized."""
from argparse import ArgumentParser
from pathlib import Path
import json

from intonation import Voice, render_line, SEVENTH, SIXTH, encode, np

# Two turns use original positive examples from harness/rapport_train.txt. No private recordings or prompts.
DIALOGUE = (
    ("今天比平常早了两个小时回家。", "curious", "怎么了，家里有事吗？"),
    ("你想多了，下午放假。", "shy", "哎，是我想岔了。"),
    ("回家路上画了幅小画。猜猜画的什么？", "thoughtful", "让我猜猜。窗外那片云？"),
    ("差不多。我给乌云添了条细细的金边。", "bright", "那条金边我光听着就喜欢。"),
    ("粗一点好，还是细一点好？", "calm", "我选细的，像是风刚吹上去的。"),
    ("那就听你的。给这幅画起个名字吧。", "shy", "叫它，风没拿稳的线，好不好？"),
)
READING = (
    ("quiet", "今天的海边没有风。摊主把那一排风车插在沙地上，自己搬了张凳子，坐在旁边看书。"
              "一个小女孩走过去，问他，今天还能看见风车转吗？"
              "他想了想，拔起一支递给她。你拿着它，往前跑两步试试。"),
)
EXPRESSIONS = tuple((mood, "我想把这张留给你。") for mood in ("shy", "bright", "tender", "quiet"))


def recordings(root, output, seventh=True):
    base = root / (SEVENTH if seventh else SIXTH)
    engine = Voice(base / "model")
    output.mkdir(parents=True, exist_ok=False)
    for kind, items, gap in (("dialogue", [row[1:] for row in DIALOGUE], 580),
                             ("reading", READING, 0), ("expressions", EXPRESSIONS, 540)):
        report, pieces = [], []
        for idx, (mood, text) in enumerate(items):
            row, pcm = render_line(engine, base, mood, text, True, sixth=True, seventh=seventh)
            if kind == "dialogue":
                row["prompt"] = DIALOGUE[idx][0]
            report.append(row)
            (output / f"{kind}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf8")
            if row["ok"]:
                (output / f"{kind}-{idx}.wav").write_bytes(encode(pcm, np))
                if pieces:
                    pieces.append(np.zeros(gap*24, np.float32))
                pieces.append(pcm)
            else:
                print("unclear", kind, text, row["reads"], flush=True)
        if all(r["ok"] for r in report):
            name = "xiyin-qianxia" if seventh else "xiyin-qinglan"
            sound = np.concatenate(pieces)
            (output / f"{name}-{kind}.wav").write_bytes(encode(sound, np))
            print(kind, len(sound)/24000, "seconds", flush=True)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--sixth", action="store_true")
    args = cli.parse_args()
    recordings(args.root, args.folder, not args.sixth)
