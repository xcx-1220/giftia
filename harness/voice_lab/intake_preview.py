"""Check whether the small change after the greeting is a synthesis or a playback boundary.

Keep the public words and shy speaker reference fixed. No user text, recording or external service.
"""
from __future__ import annotations

import json
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

from eighth_words import PREVIEW, Unclear, Voice, checked, encode
from measure_exchange import soft_hz
from study import measure
from voice_engine import EIGHTH, NINTH
from voice_phrasing import pause_ms

MOOD = "shy"
SEEDS = (2257, 1729, 1225, 2807, 3107)
FIRST, SECOND = PREVIEW.split("。", 1)


def samples(data):
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE" or len(data) < 10800:
        raise ValueError("Invalid preview")
    return np.frombuffer(data[44:], dtype="<i2").astype(np.float32) / 32768


def boundary(wave):
    """A coarse pause estimate near the end of the greeting. Never infer perceived identity."""
    stats = measure(wave)
    frames = wave[:len(wave) // 240 * 240].reshape(-1, 240)
    rms = np.sqrt(np.mean(frames ** 2, axis=1))
    active = np.flatnonzero(rms > max(.001, float(np.quantile(rms, .88)) * .043))
    gaps = [(a, b) for a, b in zip(active, active[1:]) if .18 < a / len(frames) < .42 and b - a >= 6]
    if not gaps:
        return stats
    a, b = max(gaps, key=lambda pair: pair[1] - pair[0])
    before, after = wave[:(a+1)*240], wave[b*240:]
    stats.update(greetingMs=int((a+1)*10), gapMs=int((b-a-1)*10), beforeHz=soft_hz(before),
                 afterHz=soft_hz(after), stepDb=round(float(20*np.log10(measure(after)["rms"]/measure(before)["rms"])), 2))
    return stats


def render(voice, mode, seed):
    def say(prompt, target):
        frames = voice.frames(prompt, "mood_" + MOOD, seed)
        return checked(voice, target, MOOD, frames, ninth=True)
    if mode in ("period", "comma"):
        return say(PREVIEW if mode == "period" else FIRST + "，" + SECOND, PREVIEW)
    opening = samples(say(FIRST + "。", FIRST + "。"))
    rest = samples(say(SECOND, SECOND))
    ms = pause_ms(FIRST + "。", {"ninth": True, "expression": MOOD})
    return encode(np.concatenate((opening, np.zeros(ms * 24, np.float32), rest)), np)


def run(root, output):
    output.mkdir(parents=True, exist_ok=False)
    voice = Voice(root / NINTH / "model")
    rows = []
    trials = [("r8", None), ("r9", None)]
    trials.extend((mode, seed) for seed in SEEDS for mode in ("period", "comma", "split"))
    for mode, seed in trials:
        name = mode if seed is None else f"{mode}-{seed}"
        row = {"name": name, "seed": seed, "ok": False}
        rows.append(row)
        try:
            if seed is None:
                data = (root / (EIGHTH if mode == "r8" else NINTH) / "preview.wav").read_bytes()
            else:
                data = render(voice, mode, seed)
            wave = samples(data)
            # Recheck the complete audio, including the junction for the two-part condition.
            pcm = np.pad(resample_poly(wave, 2, 1), (0, 9600))
            row.update(heard=voice.check.transcribe(pcm))
            if not voice.check.accepts(PREVIEW, pcm, complete=True, lexical=True):
                raise Unclear()
        except Unclear:
            print(name, "blocked", flush=True)
            continue
        row.update(ok=True, sha256=sha256(data).hexdigest(), **boundary(wave))
        (output / (name + ".wav")).write_bytes(data)
        print(name, row.get("gapMs"), row.get("stepDb"), row.get("beforeHz"), row.get("afterHz"), flush=True)
    (output / "preview.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1, allow_nan=False), "utf8")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("output", type=Path)
    run(**vars(cli.parse_args()))
