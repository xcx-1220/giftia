"""Development-only R7 first-attempt probes. No sealed text, saved messages or device recordings."""
from argparse import ArgumentParser
from pathlib import Path
import json

from cadence import script
from intonation import Voice, Unclear, encode, np, first_and_last
from voice_engine import NAME_LEAD, short_name
from voice_phrasing import phrases


FOLLOW = (
    "拼图终于拼完了。", "旁边还有一朵呢。", "摊主给我留了颗糖。", "看，我还给它画了两只脚。",
    "门口的猫也在听。", "这条小路竟然通到你家。", "我还会折一只千纸鹤。", "原来你早就看到了。",
    "西瓜已经切好了。", "刚好赶上大晴天。", "海上有一艘红色的船。", "风把种子送到窗台上了。",
    "七点的太阳特别好看。", "旁边还多了一排座椅。", "别急，我还有一张。", "听听这段旋律。",
    "你猜我给它取了个什么名字？", "它正好飞到我的手上了。", "苹果上面还有一片绿叶。", "可以再接着画了！",
)


def compare(model, folder, mode):
    engine = Voice(model)
    engine.calibrated_openings = False
    emit, transcribe = engine.frames, engine.check.transcribe
    rows = []
    folder.mkdir(parents=True, exist_ok=False)

    def prompt(line, key, seed, *, lead=(), **options):
        if mode == "follow":
            seed = choice
            lead = np.asarray(NAME_LEAD[:1], np.int32) if choice == 1729 else ()
        elif line.startswith("汐音"):
            lead = np.asarray(NAME_LEAD, np.int32)
        else:
            lead = np.asarray(NAME_LEAD[:1], np.int32) if mode == "silent" else ()
        if mode == "alternate":
            seed = 1729 if seed != 1729 else 1225
        rows[-1].update(style=key, seed=seed, prefix=len(lead))
        return emit(line, key, seed, lead=lead, **options)

    def read(pcm):
        heard = transcribe(pcm)
        rows[-1]["transcript"] = heard
        return heard

    engine.frames, engine.check.transcribe = prompt, read
    items = [("bright", line) for line in FOLLOW] if mode == "follow" else script("dev")
    for i, (mood, line) in enumerate(items):
        parts = phrases(line, seventh=True, expression=mood, pilot=True)
        if mode == "follow":
            parts = [line] * 4
        for j, text in enumerate(parts):
            choice = (1729, 1234, 3107, 8521)[j] if mode == "follow" else None
            if short_name(text, seventh=True, expression=mood):
                continue
            row = dict(index=i, part=j, text=text, mood=mood, ok=False)
            rows.append(row)
            try:
                pcm = engine._take(text, mood, seventh=True, more=bool(choice) or j+1 < len(parts),
                                   continuation=bool(choice) or bool(j), single=True)
                sound = engine.downsample(pcm, 2, np)
                row.update(ok=True, edgesDb=first_and_last(sound))
                (folder / f"{i}-{j}.wav").write_bytes(encode(sound, np))
            except Unclear:
                pass
            (folder / "read.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf8")
            if len(rows) % 12 == 0:
                print(mode, len(rows), sum(r["ok"] for r in rows), flush=True)
    print(mode, len(rows), "first pass", sum(r["ok"] for r in rows), flush=True)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("model", type=Path)
    cli.add_argument("folder", type=Path)
    cli.add_argument("mode", choices=("silent", "alternate", "follow"))
    compare(**vars(cli.parse_args()))
