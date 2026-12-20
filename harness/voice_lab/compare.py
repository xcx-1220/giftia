"""Render an independent listening bank on the same host, including failed first attempts."""
import argparse
import json
from pathlib import Path
import sys
from time import monotonic
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from voice_engine import Voice, Unclear, render

LINES = (
    ("shy", "你回来啦。"),
    ("bright", "你回来啦。"),
    ("tender", "你回来啦。"),
    ("quiet", "你回来啦。"),
    ("shy", "画得有点歪，先不许笑我。"),
    ("bright", "哇，窗台上那棵小葱居然开花了！"),
    ("thoughtful", "写到这儿，我又想把结尾删掉了。"),
    ("firm", "我还是觉得，应该让她自己选。"),
    ("quiet", "那我把声音放轻一点。"),
    ("tender", "先躺一会儿吧，今天可以偷个懒。"),
    ("curious", "咦，这个脚印是从哪儿来的？"),
    ("calm", "我刚才想起一句没说完的话。"),
    ("firm", "等等，那个说法我还不太确定。"),
    ("bright", "猜错了，最后一个是留给你的。"),
    ("thoughtful", "我想试试把这个故事倒过来写。"),
    ("quiet", "晚一点见，路上慢慢走。"),
    ("shy", "其实我是有一点期待的。"),
    ("tender", "想休息的话就去休息吧。"),
    ("curious", "那为什么纸船没有沉下去呢？"),
    ("calm", "今天是十二月二十一号，星期一。"),
    ("bright", "看来你的运气比我好多了呀！"),
    ("shy", "你先看前半段，后半段还没写呢。"),
    ("firm", "这件事，让我再考虑一下。"),
    ("tender", "我知道你已经很努力了。"),
    ("quiet", "睡不着也没关系，我们聊点别的。"),
    ("curious", "要是明天还下雨，你想去哪儿？"),
    ("thoughtful", "是我记反了，应该先打伞。"),
    ("calm", "下班前我又看了一遍那个 PDF。"),
    ("bright", "再往前走两步，就能看见海了！"),
    ("shy", "嗯，我有件小事想问问你。"),
    ("firm", "我不喜欢这个玩笑。"),
    ("tender", "要不要把那首歌再放一遍？"),
    ("quiet", "灯就先亮着吧，我还想看两页。"),
    ("curious", "这次是用 DeepSeek 吗？"),
    ("thoughtful", "我想了一下，还是第二版好。"),
    ("calm", "下午三点四十五分在门口见。"),
)


def compare(model, folder):
    folder.mkdir(exist_ok=False, parents=True)
    start = monotonic()
    engine = Voice(model)
    print("loaded", round(monotonic() - start, 2), flush=True)
    original = engine.check.transcribe
    reads = []

    def track(pcm):
        reads.append(original(pcm))
        return reads[-1]

    engine.check.transcribe = track
    results = []
    for index, (mood, line) in enumerate(LINES):
        reads.clear()
        start = monotonic()
        duration = 0
        try:
            audio = render(engine, line, mood)
            duration = round((len(audio) - 44) / 48000, 3)
            (folder / f"{index:02}.wav").write_bytes(audio)
        except Unclear:
            pass
        row = dict(mood=mood, text=line, seconds=duration, reads=reads.copy(),
                   elapsed=round(monotonic() - start, 3))
        print(index, json.dumps(row, ensure_ascii=False), flush=True)
        results.append(row)
        (folder / "audit.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf8")
    print("first read accepted", sum(bool(r["seconds"]) and len(r["reads"]) == 1 for r in results),
          "with retry", sum(bool(r["seconds"]) for r in results),
          "median", median(r["elapsed"] for r in results), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("model", type=Path)
    cli.add_argument("folder", type=Path)
    args = cli.parse_args()
    compare(args.model, args.folder)
