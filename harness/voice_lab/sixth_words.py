"""Regenerate only the signed public R6/R7 answers. No free-form text or audio inputs."""
from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from voice_engine import (ANSWERS, SOFT_ANSWERS, FIRST_WORDS, FIXED, PREVIEW, PROFILES, NAME_LEAD,
                          REPLIES, GENTLE, LIVELY,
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
ADDITIONS = {
    "thoughtful": "等等 等我一下 稍等 我说错了 我说反了 我记错了 让我重说 我再想想 这样啊 原来是这样".split(),
    "tender": "我听见了 我在听呢 我在呀 没关系呀 不急 没事啦 在呀 慢慢说".split(),
    "shy": "嗯，好呀 我也想 我想听".split(),
    "bright": "好呀好呀 我来了 来了 我回来啦 明白啦 真的呀 来啦 好久不见呀 再见啦".split(),
    "curious": "为什么？ 怎么啦 是这样吗？ 你呢？ 后来呢？ 想听吗？ 嗯嗯？ 你说呢？".split(),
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


# Regular generation already passed transcription for these public clips. Select cleaner takes by ear too.
SEVENTH_PICKS = {
    PREVIEW: ("shy", 2257), "不行": ("firm", 1729), "你继续": ("calm", 2807),
    "别急": ("tender", 3107), "嗯": ("calm", 8521), "嗯嗯": ("calm", 1729),
    "嗯，好": ("calm", 2807), "嗯？": ("curious", 8521), "太好了": ("bright", 3107),
    "好啦": ("calm", 1234), "对不起": ("thoughtful", 1729), "慢慢来": ("tender", 2807),
    "我听着呀": ("tender", 2807), "我在": ("tender", 8521), "我在呢": ("tender", 8521),
    "我想想": ("thoughtful", 3107), "我懂": ("thoughtful", 8521), "我懂了": ("thoughtful", 8521),
    "我知道": ("calm", 5423), "抱歉": ("thoughtful", 3107), "早安呀": ("bright", 2807),
    "是吗？": ("curious", 8521), "晚安": ("tender", 8521), "晚安呀": ("quiet", 8521),
    "晚安啦": ("quiet", 1225), "欢迎回家": ("bright", 3107), "欢迎回来": ("bright", 1729),
    "没事的": ("tender", 8521), "等一下": ("thoughtful", 1729), "说吧": ("calm", 1234),
    "说来听听": ("calm", 1729), "谢谢": ("shy", 2807), "谢谢你": ("shy", 2807),
    "辛苦了": ("tender", 8521), "辛苦啦": ("tender", 2807), "soft:嗯嗯": ("quiet", 8521),
    "soft:在呢": ("quiet", 1729), "soft:慢慢来": ("quiet", 1225), "soft:我在呢": ("quiet", 3107),
    "soft:晚安": ("calm", 1729), "soft:没关系": ("quiet", 3107), "不急": ("tender", 8521),
    "你说呢？": ("curious", 1729), "嗯哼": ("shy", 1729), "嗯，好呀": ("shy", 3107),
    "想听吗？": ("curious", 1729), "明白啦": ("calm", 2807), "真的呀": ("bright", 2807),
    "等我一下": ("thoughtful", 3107), "soft:你慢慢说": ("quiet", 1729), "soft:慢慢说": ("quiet", 3107),
    "soft:我也想你": ("quiet", 8521), "soft:我在听呢": ("quiet", 1225), "soft:我明白了": ("quiet", 3107),
    "soft:没关系呀": ("quiet", 3107), "bright:可以呀": ("bright", 8521), "bright:好": ("bright", 1234),
    "bright:我也是": ("bright", 3107), "bright:我来了": ("calm", 3107), "bright:明白啦": ("bright", 1729),
}


def prompts(seventh=False):
    yield PREVIEW, PREVIEW, "shy"
    for text in sorted(FIXED | FIRST_WORDS | ANSWERS):
        mood = next((key for book in (EMOTIONS, STYLES) for key, words in book.items() if text in words), "calm")
        yield text, text, mood
    for text in sorted(SOFT_ANSWERS):
        yield "soft:" + text, text, "quiet"
    if seventh:
        for text in sorted(REPLIES):
            mood = next((key for key, words in ADDITIONS.items() if text in words), "calm")
            yield text, text, mood
        for text in sorted(GENTLE):
            yield "soft:" + text, text, "quiet"
        for text in sorted(LIVELY):
            yield "bright:" + text, text, "bright"


def checked(engine, text, mood, frames, *, seventh=False):
    if not 4 <= len(frames) <= 5 * len(text) + 10 or any(len(row) != 16 for row in frames):
        raise Unclear()
    np = engine.np
    sound = finish(engine.decode(frames, chunk=8 if seventh else 12), mood, np, sixth=True, seventh=seventh, text=text)
    if not text.startswith("汐音"):
        soften_onset(sound, engine.check.readings.get(text[0], ()), np)
    if not engine.check.accepts(text, np.pad(sound, (0, 9600)), complete=True, lexical=seventh):
        raise Unclear()
    audio = engine.downsample(sound, 2, np)
    if len(audio) < 5400 or np.max(abs(audio)) > .965:
        raise Unclear()
    return encode(audio, np)


def candidate(engine, text, mood, previous, soft, *, seventh=False, lively=False):
    """Select only fully checked takes from the licensed synthetic speaker."""
    name = "mood_" + mood
    fallback = "mood_tender" if soft else "mood_calm"
    choices = [(name, PROFILES[mood][2]), (name, 1729), (name, 3107), (name, 1225), (name, 2807),
               (name, 1234), (fallback, 2807), (fallback, 1225), ("soft", 1234), ("musing", 2807),
               ("steady", 1729), ("steady", 2807), ("steady", 1225), ("mood_shy", 1729)]
    tag = "bright:" + text if lively else "soft:" + text if soft else text
    pick = SEVENTH_PICKS.get(tag) if seventh else PICKS.get(tag)
    if pick:
        choices.insert(0, ("mood_" + pick[0], pick[1]))
    lead = engine.np.asarray(NAME_LEAD, dtype=engine.np.int32) if text.startswith("汐音") else ()
    line = text if text.endswith(("。", "？")) else text + ("！" if lively else "。")
    for style, seed in dict.fromkeys(choices):
        try:
            frames = engine.frames(line, style, seed, lead=lead)
            audio = checked(engine, text, mood, frames, seventh=seventh)
            print(tag, mood, style, seed, len(frames), flush=True)
            return [row.tolist() for row in frames], audio
        except Unclear:
            continue
    if (seventh or not soft) and tag in previous:
        print(tag, mood, "recheck previous public take", flush=True)
        return previous[tag], checked(engine, text, mood, previous[tag], seventh=seventh)
    raise Unclear(text)


def generate(model, folder, *, learn=False, seventh=False):
    target = folder / "short"
    target.mkdir(parents=True, exist_ok=True)
    engine = Voice(model)
    previous = {}
    if learn:
        for name in (("sixth_short.json",) if seventh else ("short.json", "fifth_short.json")):
            previous.update(json.loads((SOURCE / name).read_bytes()))
    records = (folder if learn else SOURCE) / ("seventh_short.json" if seventh else "sixth_short.json")
    frames = json.loads(records.read_bytes()) if records.exists() else {}
    expected = {tag for tag, _, _ in prompts(seventh)}
    if not (frames.keys() <= expected if learn else frames.keys() == expected):
        raise ValueError("Unexpected public answers")
    for tag, text, mood in prompts(seventh):
        if tag in frames:
            audio = checked(engine, text, mood, frames[tag], seventh=seventh)
        else:
            frames[tag], audio = candidate(engine, text, mood, previous, tag.startswith("soft:"),
                                           seventh=seventh, lively=tag.startswith("bright:"))
            records.write_text(json.dumps(frames, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
        if text == PREVIEW:
            path = folder / "preview.wav"
        else:
            # Default recordings use their base key even when their primary mood is already quiet.
            path = target / short_name(text, sixth=True, seventh=seventh, expression=mood if tag != text else None)
        path.write_bytes(audio)
    if any(frames[text] == frames[tag] for tag, text, _ in prompts(seventh) if tag != text):
        raise ValueError("Mood-specific takes must be distinct")
    print("verified", len(expected) - 1, "answers and preview", flush=True)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("model", type=Path)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--learn", action="store_true", help="Select and store the public synthetic reference frames")
    cli.add_argument("--seventh", action="store_true", help="Use the R7 public answers and the 8-frame decoder")
    generate(**vars(cli.parse_args()))
