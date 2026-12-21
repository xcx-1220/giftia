"""Build only the 47 public R5 responses and the public preview. No arbitrary text input."""
from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from voice_engine import FIRST_WORDS, FIXED, PREVIEW, PROFILES, Voice, Unclear, finish, encode, short_name

SOURCE = Path(__file__).resolve().parents[1] / "voice_sources"
EMOTIONS = {
    "bright": "太好了 欢迎回来 早呀 早安 好呀 欢迎回家".split(),
    "tender": "我在 我在呢 我听着呢 不着急 我听着 我在听 你慢慢说 没关系 辛苦啦 没事".split(),
    "thoughtful": "等一下 我想想 让我想想 我懂了 我明白了 对不起".split(),
    "quiet": "晚安 晚安呀 那就明天见 晚安，做个好梦".split(),
    "curious": "怎么啦？ 嗯？".split(),
    "shy": "想你了 谢谢 我也是 我愿意 汐音".split(),
}


def checked(engine, text, mood, frames):
    """Exactly the production contour and strict reading check. No silence added to the published files."""
    sound = finish(engine.decode(frames), mood, engine.np, fifth=True)
    scan = engine.np.pad(sound, (0, 9600))
    if not engine.check.accepts(text, scan, strict=True, anchored=True):
        raise Unclear()
    return encode(engine.downsample(sound, 2, engine.np), engine.np)


def candidate(engine, text, mood):
    # Search deterministic reference/seed pairs using only the public phrases.
    main = "mood_" + mood
    choices = [(main, PROFILES[mood][2]), (main, 1225), (main, 2807), ("steady", 1225),
               ("musing", 2807), ("soft", 1234), ("steady", 1729), ("steady", 2807), (main, 1729), ("mood_calm", 2807),
               ("mood_tender", 1234), ("mood_shy", 1729), ("musing", 1225)]
    line = text if text.endswith(("。", "？")) else text + "。"
    for key, seed in dict.fromkeys(choices):
        try:
            frames = engine.frames(line, key, seed)
            if len(frames) > 5 * len(line) + 4:
                continue
            audio = checked(engine, text, mood, frames)
            print(text, key, seed, len(frames), flush=True)
            return [row.tolist() for row in frames], audio
        except Unclear:
            continue
    raise Unclear(text)


def generate(model, folder, *, learn=False):
    engine = Voice(model)
    clips = json.loads((SOURCE / "short.json").read_bytes())
    if clips.keys() != FIXED:
        raise ValueError("Unexpected R3 fixed phrases")
    extra = {} if learn else json.loads((SOURCE / "fifth_short.json").read_bytes())
    if not learn and not FIRST_WORDS | {PREVIEW} <= extra.keys() <= FIRST_WORDS | FIXED | {PREVIEW}:
        raise ValueError("Unexpected R5 fixed phrases")
    clips.update(extra)
    target = folder / "short"
    target.mkdir(parents=True, exist_ok=True)
    for text in [PREVIEW, *sorted(FIRST_WORDS | FIXED)]:
        mood = next((key for key, words in EMOTIONS.items() if text in words), "calm")
        if text == PREVIEW:
            mood = "shy"
        try:
            if text not in clips:
                raise Unclear()
            audio = checked(engine, text, mood, clips[text])
        except Unclear:
            if not learn:
                raise ValueError(f"Invalid published phrase {text}")
            extra[text], audio = candidate(engine, text, mood)
        path = folder / "preview.wav" if text == PREVIEW else target / short_name(text, fifth=True)
        path.write_bytes(audio)
    if learn:
        (folder / "fifth_short.json").write_text(json.dumps(extra, ensure_ascii=False, separators=(",", ":")),
                                                encoding="utf8")
    print("verified", len(FIRST_WORDS | FIXED), "responses and preview")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("model", type=Path)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--learn", action="store_true", help="Pick fixed synthetic frames for the public phrases")
    generate(**vars(cli.parse_args()))
