"""Probe spelling, counting and soft onsets. Never sample the final confirmation panel."""
from __future__ import annotations

import json
import re
import sys
from argparse import ArgumentParser
from pathlib import Path

if __package__:
    from .listening_eighth import CHALLENGE, FOLLOWUP
else:
    from listening_eighth import CHALLENGE, FOLLOWUP

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from voice_engine import NAME_LEAD, Voice, Unclear, spelling_break
from voice_phrasing import phrases

PILOT = (
    CHALLENGE[0], CHALLENGE[20], CHALLENGE[5], CHALLENGE[16],
    ("calm", "小雨，雨伞的雨，大小的小。"), ("shy", "今天翻到第35页了。"),
    ("calm", "华灯，华丽的华，灯火的灯。"), ("shy", "我看到了第205页。"),
    ("thoughtful", "苏晴说她还在重庆。"), FOLLOWUP[2],
    ("tender", "练了这么久，站在那里的时候一定很紧张吧。"),
    ("tender", "梨花落在窗前了。"),
    ("quiet", "猫窝已经铺好了。"),
    ("bright", "她刚带回来三盆花！"),
    ("tender", "年年都来海边看看吧。"),
    ("shy", "我想把最后一行圈起来。"),
)


# Calibration alone. The independent confirmation set lives in listening_ninth.
SHORT = (
    ("quiet", "留一点给她。"), ("quiet", "慢慢走。"), ("quiet", "那我睡了。"), ("quiet", "猫醒了。"),
    ("quiet", "楼下安静了。"), ("quiet", "灯关掉了。"), ("quiet", "夜里有雨。"), ("quiet", "没事的呀。"),
    ("tender", "梨汤煮好了。"), ("tender", "来晚了呀。"), ("tender", "那边凉快。"), ("tender", "你听得到吗？"),
    ("tender", "她先回去了。"), ("tender", "放我这边。"), ("tender", "妈妈还没来。"), ("tender", "牛奶凉了。"),
    ("shy", "我还没想好。"), ("shy", "留个位置。"), ("shy", "真的是我吗？"), ("shy", "你怎么知道。"),
    ("shy", "你先来吧。"), ("shy", "那也不错。"), ("shy", "给你看看。"), ("shy", "慢点嘛。"),
    ("calm", "那就明天。"), ("calm", "门关上了。"), ("calm", "放到这里。"), ("calm", "旁边还有。"),
    ("calm", "我拿那张。"), ("calm", "还是下午。"), ("calm", "我再看看。"), ("calm", "好像不是。"),
    ("bright", "猜对了！"), ("bright", "风来了！"), ("bright", "两份都要！"), ("bright", "给我给我！"),
    ("thoughtful", "难怪呢。"), ("thoughtful", "没印象了。"), ("thoughtful", "我想一下。"), ("thoughtful", "我再找找。"),
    ("curious", "后来怎样？"), ("curious", "你选哪张？"), ("curious", "是这样呀？"), ("curious", "还有谁来？"),
    ("firm", "我不换。"), ("firm", "还没轮到我。"), ("firm", "我不喜欢。"), ("firm", "我自己来。"),
)
SETTINGS = ((2807, 0), (1729, 1), (8521, 0), (1225, 1), (3107, 0), (1225, 0), (2257, 1), (1234, 0))


def short_variants(text, mood):
    for seed, lead in SETTINGS:
        yield "mood_" + mood, seed, text, lead


# The existing speaker references are also probed with weak onsets and an ambiguous return verb.
EDGES = (
    ("quiet", "猫醒了。"), ("quiet", "猫咪在门口。"), ("quiet", "猫窝已经铺好了。"),
    ("quiet", "慢慢走。"), ("quiet", "留一点给她。"), ("quiet", "楼下安静了。"),
    ("calm", "那就明天。"), ("calm", "那边空着。"), ("tender", "梨汤煮好了。"),
    ("thoughtful", "我要去还书。"), ("calm", "记得去还书。"),
    ("thoughtful", "那是还书。"), ("tender", "他明天还书。"),
)


def edge_variants(text, mood):
    if "还书" in text:
        for seed in (1225, 1729, 2807, 8521):
            yield "mood_" + mood, seed, text, 0
            yield "mood_" + mood, seed, text.replace("还书", "，还书"), 0
            yield "mood_" + mood, seed, text.replace("还书", "环书"), 0
    else:
        for seed in (1225, 1729, 2807):
            yield "mood_" + mood, seed, "…" + text, 0
            yield "mood_" + mood, seed, text, 1
            yield "mood_tender", seed, text, 0
            yield "mood_calm", seed, text, 1
            yield "steady", seed, text, 0


# Additional production-like failures, kept separate from the sealed confirmation panel.
WEAK = (
    ("quiet", "猫醒了。"), ("quiet", "猫咪在门口。"), ("quiet", "猫窝已经铺好了。"),
    ("quiet", "猫睡着啦。"), ("quiet", "慢一点也行。"), ("quiet", "留一块给我。"),
    ("quiet", "奶茶还烫。"), ("quiet", "慢慢来吧。"), ("quiet", "米是热的。"),
    ("quiet", "门快关啦。"), ("quiet", "那里有个洞。"), ("quiet", "你先睡吧。"),
    ("tender", "来得正好。"), ("tender", "老师在等呢。"), ("tender", "梨汤煮好了。"),
)


def weak_variants(text, mood):
    for seed in (1225, 1729, 2807):
        yield "mood_" + mood, seed, text, 2
        yield "mood_" + mood, seed, "…" + text, 0
        yield "mood_tender", seed, text, 0
        yield "mood_calm", seed, text, 1


def variants(text, mood):
    key = "mood_" + mood
    lead = len(NAME_LEAD) if text.startswith("汐音") else 0
    for seed in (2807, 8521, 5423, 1234, 2257, 3107):
        yield key, seed, text, lead
    if spelling_break(text) != text:
        breath = spelling_break(text)
        for seed in (3107, 1225, 2807, 8521):
            yield key, seed, breath, lead
        yield key, 1225, text, 0
        yield key, 1729, breath, 0
    elif "第" in text:
        for change in ("，第", "…第"):
            yield key, 1225, text.replace("第", change, 1), lead
    for seed in (1225, 1729, 2807):
        yield key, seed, "…" + text, 0
        yield key, seed, text, 1


def run(model, path, *, short=False, edges=False, weak=False):
    voice = Voice(model)
    frames, read = voice.frames, voice.check.transcribe
    data = []
    settings = weak_variants if weak else edge_variants if edges else short_variants if short else variants
    for mood, text in (WEAK if weak else EDGES if edges else SHORT if short else PILOT):
        text = phrases(text, ninth=True, expression=mood)[0]
        trial = {"mood": mood, "text": text, "trials": []}
        data.append(trial)
        for key, seed, prompt, lead in settings(text, mood):
            if len(prompt) > 26:
                continue
            spoken = prompt.replace("环书", "还书") if edges else prompt
            if re.sub(r"\W+", "", spoken) != re.sub(r"\W+", "", text):
                raise ValueError("The spoken words must not change")
            take = dict(key=key, seed=seed, prompt=prompt, lead=lead, transcripts=[])
            trial["trials"].append(take)

            def fixed(_text, _key, _seed, **kw):
                padding = NAME_LEAD[:1] * lead if weak else NAME_LEAD[:lead]
                kw["lead"] = voice.np.asarray(padding, dtype=voice.np.int32) if lead else ()
                return frames(prompt, key, seed, **kw)

            def log(audio):
                transcript = read(audio)
                take["transcripts"].append(transcript)
                return transcript

            voice.frames, voice.check.transcribe = fixed, log
            try:
                voice._take(text, mood, seventh=True, eighth=True, ninth=True, single=True)
                take["ok"] = True
            except Unclear:
                take["ok"] = False
            finally:
                voice.frames, voice.check.transcribe = frames, read
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf8")
        print(mood, text, " ".join(str(i) for i, t in enumerate(trial["trials"]) if t["ok"]), flush=True)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("model", type=Path)
    cli.add_argument("output", type=Path)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--short", action="store_true")
    mode.add_argument("--edges", action="store_true")
    mode.add_argument("--weak", action="store_true")
    args = cli.parse_args()
    run(args.model, args.output, short=args.short, edges=args.edges, weak=args.weak)
