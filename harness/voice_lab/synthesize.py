"""只合成仓库中的原创对白。使用已有汐音音色，目标码不来自真人录音或聊天。"""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import re
import time

import numpy as np


SCRIPT = Path(__file__).resolve().parents[1] / "voice_sources" / "spoken.txt"
FOURTH = SCRIPT.with_name("continuity.txt")
FIFTH = SCRIPT.with_name("intonation.txt")
SIXTH = SCRIPT.with_name("breath.txt")
SEVENTH = SCRIPT.with_name("focus.txt")
EIGHTH = SCRIPT.with_name("exchange.txt")
NINTH = SCRIPT.with_name("intake.txt")
SPEED = {"bright": 1.17, "shy": 1.11, "curious": 1.15, "tender": 1.1, "thoughtful": 1.08,
         "firm": 1.13, "calm": 1.12, "quiet": 1.06}
SOFTER = {"bright": 1.14, "shy": 1.05, "curious": 1.12, "tender": 1.05, "thoughtful": 1.05,
          "firm": 1.10, "calm": 1.08, "quiet": 1.00}


def options(parser, *, first=SCRIPT):
    """One mutually exclusive script selector shared by all four training steps."""
    bank = parser.add_mutually_exclusive_group()
    parser.set_defaults(script=first)
    for name, path in (("fourth", FOURTH), ("fifth", FIFTH), ("sixth", SIXTH),
                       ("seventh", SEVENTH), ("eighth", EIGHTH), ("ninth", NINTH)):
        if path != first:
            bank.add_argument("--" + name, dest="script", action="store_const", const=path, help=path.name)


def annotated(script=SCRIPT):
    group, seen = None, set()
    for text in script.read_text(encoding="utf8").splitlines():
        if text.startswith("["):
            group = text[1:-1]
        elif text:
            focus = None
            if script in (SEVENTH, EIGHTH, NINTH):
                match = re.fullmatch(r"([^<>]*)<([\u3400-\u9fff]+)>([^<>]*)", text)
                if not match:
                    raise ValueError("Expected one focus mark per line: " + text)
                before, strong, after = match.groups()
                start = len(re.findall(r"[\u3400-\u9fff]", before))
                focus = start, start + len(strong)
                text = before + strong + after
            if group not in SPEED or text in seen or len(text) > 26:
                raise ValueError(text)
            seen.add(text)
            yield group, text, focus


def examples(script=SCRIPT):
    for group, text, _ in annotated(script):
        yield group, text


def key(text):
    return sha256(text.encode()).hexdigest()[:20]


def partition(script, i):
    """Every block of six contains separate stories. R4 onward reserve an additional sealed row."""
    if script in (FOURTH, FIFTH, SIXTH, SEVENTH, EIGHTH, NINTH) and i % 6 == 4:
        return "check"
    return "dev" if i % 6 == 5 else "train"


def make(source, output, script=SCRIPT):
    import sherpa_onnx as speech

    voices = source / "voices.bin"
    model = source / "model.onnx"
    if sha256(voices.read_bytes()).hexdigest() != "e64a5a581d8c2a350d848f51c3121657cd83aa07ed6109172177345874a7244c":
        raise ValueError("Wrong voice bank")
    if sha256(model.read_bytes()).hexdigest() != "99db0bc8fd0c5033d249fe922db16768b71b4a6b26cfd93d206fbf66c76efb5f":
        raise ValueError("Wrong teacher graph")
    output.mkdir(parents=True, exist_ok=True)
    bank = np.memmap(voices, dtype="<f4", mode="r").reshape(103, 510, 256)
    target = sum(bank[i] * w for i, w in [(28, .40), (4, .21), (55, .18), (31, .21)])
    preset = output / "synthetic.bin"
    np.pad(target[None], ((0, 102), (0, 0), (0, 0))).tofile(preset)
    kokoro = speech.OfflineTtsKokoroModelConfig(
        model=str(model), voices=str(preset), tokens=str(source / "tokens.txt"), lang="zh",
        lexicon=",".join(str(source / f"lexicon-{lang}.txt") for lang in ("zh", "us-en")),
        data_dir=str(source / "espeak-ng-data"))
    config = speech.OfflineTtsConfig(
        model=speech.OfflineTtsModelConfig(kokoro=kokoro, num_threads=2, provider="cpu"),
        rule_fsts=",".join(str(source / f"{item}-zh.fst") for item in ("phone", "date", "number")),
        max_num_sentences=1, silence_scale=.5)
    engine = speech.OfflineTts(config)
    start = time.monotonic()
    for i, (group, text) in enumerate(examples(script), 1):
        dest = output / (key(text) + ".npy")
        if dest.is_file():
            continue
        audio = engine.generate(text, sid=0, speed=(SOFTER if script in (SIXTH, SEVENTH, EIGHTH, NINTH) else SPEED)[group])
        if audio.sample_rate != 24000:
            raise ValueError("Expected 24 kHz")
        np.save(dest, np.asarray(audio.samples, dtype=np.float32), allow_pickle=False)
        if i % 16 == 0:
            print("synthesized", i, round(time.monotonic() - start, 1), flush=True)
    print("Complete", i, flush=True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("kokoro", type=Path)
    parser.add_argument("out", type=Path)
    options(parser)
    args = parser.parse_args()
    make(args.kokoro, args.out, args.script)
