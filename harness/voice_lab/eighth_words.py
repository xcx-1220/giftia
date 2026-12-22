"""R8/R9 public audio bank. Only this closed list of fully synthetic prompts can be prepared."""

from __future__ import annotations

import json
import sys
from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from voice_engine import (
    EXCHANGE,
    INTAKE,
    NAME_LEAD,
    PREVIEW,
    PROFILES,
    Unclear,
    Voice,
    encode,
    finish,
    isolated_sound,
    short_name,
    soften_onset,
)
from voice_lab.sixth_words import SEVENTH_PICKS, SOURCE
from voice_lab.sixth_words import prompts as previous


def prompts(ninth=False):
    contexts = INTAKE if ninth else EXCHANGE
    yield PREVIEW, PREVIEW, "shy"
    for text, styles in contexts.items():
        for mood in styles:
            yield f"turn:{mood}:{text}", text, mood
    for tag, text, mood in previous(True):
        if text != PREVIEW and text not in contexts:
            yield tag, text, mood


# Selected from the audition script. Reject all isolated pulses even when ASR accepts the wording.
PICKS = {
    PREVIEW: ("shy", 2257),
    "turn:calm:我知道啦": ("calm", 1729),
    "turn:shy:我知道啦": ("shy", 2807),
    "turn:thoughtful:我知道啦": ("thoughtful", 1729),
    "turn:bright:我知道啦": ("bright", 1729),
    "turn:quiet:我知道啦": ("quiet", 1234),
    "turn:firm:我知道啦": ("firm", 5423),
    "turn:tender:我知道啦": ("tender", 1225),
    "turn:curious:我知道啦": ("curious", 1729),
}
SEEDS = (1729, 3107, 1225, 2807, 1234, 8521, 5423, 2257)


def checked(engine, text, mood, frames, *, ninth=False):
    if not 4 <= len(frames) <= 5 * len(text) + 10 or any(len(row) != 16 for row in frames):
        raise Unclear()
    np = engine.np
    pcm = finish(engine.decode(frames, chunk=8), mood, np, eighth=True, ninth=ninth, text=text)
    if not text.startswith("汐音"):
        soften_onset(pcm, engine.check.readings.get(text[0], ()), np)
    if isolated_sound(pcm, text, np):
        raise Unclear()
    if not engine.check.accepts(text, np.pad(pcm, (0, 9600)), complete=True, lexical=True):
        raise Unclear()
    audio = engine.downsample(pcm, 2, np)
    if len(audio) < 5400 or np.max(abs(audio)) > 0.965:
        raise Unclear()
    return encode(audio, np)


def takes(engine, tag, text, mood, *, ninth=False):
    name = "mood_" + mood
    options = [(name, PROFILES[mood][2]), *((name, seed) for seed in SEEDS)]
    if tag in PICKS:
        options.insert(0, ("mood_" + PICKS[tag][0], PICKS[tag][1]))
    elif tag in SEVENTH_PICKS:
        previous_style, seed = SEVENTH_PICKS[tag]
        options.insert(0, ("mood_" + previous_style, seed))
    if text not in (INTAKE if ninth else EXCHANGE):
        options.extend([("mood_calm", 2807), ("mood_tender", 1225), ("steady", 1729), ("musing", 2807)])
    lead = engine.np.asarray(NAME_LEAD, dtype=engine.np.int32) if text.startswith("汐音") else ()
    line = text if text.endswith(("。", "？")) else text + ("！" if mood == "bright" else "。")
    for style, seed in dict.fromkeys(options):
        try:
            frames = engine.frames(line, style, seed, lead=lead)
            yield style, seed, [row.tolist() for row in frames], checked(engine, text, mood, frames, ninth=ninth)
        except Unclear:
            continue


def audition(model, folder, *, ninth=False):
    """Keep recordings grouped by intended expression, independent of the final public bank."""
    folder.mkdir(parents=True, exist_ok=False)
    engine = Voice(model)
    for tag, text, mood in prompts(ninth):
        if text not in (PREVIEW, "嗯" if ninth else "我知道啦"):
            continue
        for style, seed, _, data in takes(engine, tag, text, mood, ninth=ninth):
            key = "preview" if text == PREVIEW else mood
            (folder / f"{key}-{style}-{seed}.wav").write_bytes(data)
            print(key, style, seed, round((len(data) - 44) / 48000, 3), flush=True)


def generate(model, folder, *, learn=False, ninth=False):
    target = folder / "short"
    target.mkdir(parents=True, exist_ok=True)
    engine = Voice(model)
    filename = "ninth_short.json" if ninth else "eighth_short.json"
    approved = (folder if learn else SOURCE) / filename
    records = json.loads(approved.read_bytes()) if approved.exists() else {}
    expected = {tag for tag, _, _ in prompts(ninth)}
    if not (records.keys() <= expected if learn else records.keys() == expected):
        raise ValueError("Unexpected public answers")
    old = "eighth_short.json" if ninth else "seventh_short.json"
    baseline = json.loads((SOURCE / old).read_bytes()) if learn else {}
    seen = defaultdict(list)
    paths = set()
    for tag, text, mood in prompts(ninth):
        if tag in records:
            data = checked(engine, text, mood, records[tag], ninth=ninth)
        else:
            for style, seed, frames, data in takes(engine, tag, text, mood, ninth=ninth):
                if frames not in seen[text]:
                    print(tag, style, seed, len(frames), flush=True)
                    records[tag] = frames
                    break
            else:
                if tag not in baseline or (not ninth and text in EXCHANGE):
                    raise Unclear(tag)
                records[tag] = baseline[tag]
                data = checked(engine, text, mood, records[tag], ninth=ninth)
                print(tag, "rechecked previous take", flush=True)
            approved.write_text(json.dumps(records, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
        if records[tag] in seen[text]:
            raise ValueError("Identical contextual variants")
        seen[text].append(records[tag])
        path = (
            folder / "preview.wav"
            if tag == PREVIEW
            else target / short_name(text, eighth=True, ninth=ninth, expression=mood if tag != text else None)
        )
        if path in paths:
            raise ValueError("Duplicate audio destination")
        paths.add(path)
        path.write_bytes(data)
    print("verified", len(expected) - 1, "answers and preview", flush=True)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("model", type=Path)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--ninth", action="store_true")
    task = cli.add_mutually_exclusive_group()
    task.add_argument("--learn", action="store_true")
    task.add_argument("--audition", action="store_true")
    args = cli.parse_args()
    if args.audition:
        audition(args.model, args.folder, ninth=args.ninth)
    else:
        generate(args.model, args.folder, learn=args.learn, ninth=args.ninth)
