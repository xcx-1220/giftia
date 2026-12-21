"""Regenerate only the signed public R6 answers. No free-form text or audio inputs."""
from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from voice_engine import (ANSWERS, SOFT_ANSWERS, FIRST_WORDS, FIXED, PREVIEW, PROFILES, NAME_LEAD,
                          Voice, Unclear, finish, encode, short_name, soften_onset)
from voice_lab.first_words import EMOTIONS, SOURCE

STYLES = {
    "bright": "好啊 早安呀 你回来啦 当然 对呀 没问题 好久不见".split(),
    "quiet": "晚安啦 睡吧 先不说了".split(),
    "tender": "我在这里 我听着呀 别急 慢慢来 没事的 回来了呀 辛苦了 我听到了 在呢 别担心".split(),
    "shy": "我也想你 我也一样 谢谢你 我也喜欢".split(),
    "curious": "是吗？ 然后呢？ 真的吗？ 怎么了？".split(),
    "firm": "先停一下 好，停 不行".split(),
    "thoughtful": "我懂 让我想一下 抱歉 我明白 原来如此".split(),
}

# From the public phrase audition. Keep a single take with a clear consonant or vowel for each phrase.
PICKS = {
    PREVIEW: ("shy", 1729), "原来如此": ("thoughtful", 1729), "嗯？": ("curious", 1234),
    "太好了": ("bright", 1234), "好": ("calm", 3107), "我在听": ("tender", 2807),
    "明白": ("tender", 1729), "晚安": ("calm", 1729), "晚安啦": ("tender", 1729),
    "没事的": ("tender", 8521), "谢谢你": ("shy", 1729), "我听着": ("tender", 8521),
    "不行": ("firm", 1234), "我在呢": ("tender", 3107), "嗯": ("calm", 1729), "我在": ("tender", 2807),
    "你回来啦": ("bright", 1234), "我也想你": ("shy", 1234), "谢谢": ("shy", 3107), "可以呀": ("calm", 1729),
    "soft:嗯": ("quiet", 8521), "soft:好": ("quiet", 3107), "soft:慢慢来": ("quiet", 1729),
    "soft:晚安": ("quiet", 8521),
}


def prompts():
    yield PREVIEW, PREVIEW, "shy"
    for text in sorted(FIXED | FIRST_WORDS | ANSWERS):
        mood = next((key for book in (EMOTIONS, STYLES) for key, words in book.items() if text in words), "calm")
        yield text, text, mood
    for text in sorted(SOFT_ANSWERS):
        yield "soft:" + text, text, "quiet"


def checked(engine, text, mood, frames):
    if not 4 <= len(frames) <= 5 * len(text) + 10 or any(len(row) != 16 for row in frames):
        raise Unclear()
    np = engine.np
    sound = finish(engine.decode(frames, chunk=12), mood, np, sixth=True, text=text)
    if not text.startswith("汐音"):
        soften_onset(sound, engine.check.readings.get(text[0], ()), np)
    if not engine.check.accepts(text, np.pad(sound, (0, 9600)), complete=True):
        raise Unclear()
    audio = engine.downsample(sound, 2, np)
    if len(audio) < 5400 or np.max(abs(audio)) > .965:
        raise Unclear()
    return encode(audio, np)


def candidate(engine, text, mood, previous, soft):
    """Select only fully checked takes from the licensed synthetic speaker."""
    name = "mood_" + mood
    fallback = "mood_tender" if soft else "mood_calm"
    choices = [(name, PROFILES[mood][2]), (name, 1729), (name, 3107), (name, 1225), (name, 2807),
               (name, 1234), (fallback, 2807), (fallback, 1225), ("soft", 1234), ("musing", 2807),
               ("steady", 1729), ("steady", 2807), ("steady", 1225), ("mood_shy", 1729)]
    pick = PICKS.get("soft:" + text if soft else text)
    if pick:
        choices.insert(0, ("mood_" + pick[0], pick[1]))
    lead = engine.np.asarray(NAME_LEAD, dtype=engine.np.int32) if text.startswith("汐音") else ()
    line = text if text.endswith(("。", "？")) else text + "。"
    for style, seed in dict.fromkeys(choices):
        try:
            frames = engine.frames(line, style, seed, lead=lead)
            audio = checked(engine, text, mood, frames)
            print(text, mood, style, seed, len(frames), flush=True)
            return [row.tolist() for row in frames], audio
        except Unclear:
            continue
    if not soft and text in previous:
        print(text, mood, "recheck public R5", flush=True)
        return previous[text], checked(engine, text, mood, previous[text])
    raise Unclear(text)


def generate(model, folder, *, learn=False):
    target = folder / "short"
    target.mkdir(parents=True, exist_ok=True)
    engine = Voice(model)
    previous = {}
    if learn:
        for name in ("short.json", "fifth_short.json"):
            previous.update(json.loads((SOURCE / name).read_bytes()))
    records = folder / "sixth_short.json" if learn else SOURCE / "sixth_short.json"
    frames = json.loads(records.read_bytes()) if records.exists() else {}
    expected = {tag for tag, _, _ in prompts()}
    if not (frames.keys() <= expected if learn else frames.keys() == expected):
        raise ValueError("Unexpected public answers")
    for tag, text, mood in prompts():
        if tag in frames:
            audio = checked(engine, text, mood, frames[tag])
        else:
            frames[tag], audio = candidate(engine, text, mood, previous, tag != text)
            records.write_text(json.dumps(frames, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
        if text == PREVIEW:
            path = folder / "preview.wav"
        else:
            # Default recordings use their base key even when their primary mood is already quiet.
            path = target / short_name(text, sixth=True, expression=mood if tag != text else None)
        path.write_bytes(audio)
    if any(frames[text] == frames["soft:" + text] for text in SOFT_ANSWERS):
        raise ValueError("Soft takes must be distinct")
    print("verified", len(expected) - 1, "answers and preview", flush=True)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("model", type=Path)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--learn", action="store_true", help="Select and store the public synthetic reference frames")
    generate(**vars(cli.parse_args()))
