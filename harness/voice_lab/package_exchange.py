"""Create six matched listening pairs with role-labelled cues. No network, real account or vote."""

from __future__ import annotations

import json
from argparse import ArgumentParser
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
from random import Random

from exchange_session import paragraphs, script
from listening_eighth import CONTEXT, ORDINARY, trials
from study import encode, measure, np, read_wav

DIALOGUE = (
    ("差一点就赢了", "从笑着猜名次，到听见你说已经练了很久。"),
    ("提早回家", "听错了缘由，改口以后接着聊红叶。"),
    ("先不读了", "读到半秒被打断，先停，再聊故事里的人。"),
)
NAMES = ("context", "ordinary", "playful", "apology", "interrupted", "reading")


def load(folder, version, task, *, corrected=False):
    variant = "baseline" if version == "r7" else "combined"
    if task == 0 or task == 1:
        group = "blind" if task == 0 else "ordinary"
        source = folder / group / variant
        rows = json.loads((source / "audit.json").read_bytes())
        prompts = CONTEXT if task == 0 else [""] * len(ORDINARY)
        steps = range(0, 24, 4) if task == 0 else range(len(ORDINARY))
        for prompt, i in zip(prompts, steps, strict=True):
            mood, line = trials()[i] if task == 0 else ORDINARY[i]
            if not rows[i]["ok"] or (rows[i]["mood"], rows[i]["line"]) != (mood, line):
                raise ValueError("Only use checked, published listening rows")
            yield prompt, line, read_wav(source / f"{i:02d}.wav")
    elif 2 <= task <= 4:
        source = (folder / "replay" if corrected and version == "r8" else folder) / "dialogues" / version
        turns = json.loads((source / "turns.json").read_bytes())["turns"]
        base = (task - 2) * 3
        for i in range(base, base + 3):
            prompt, mood, reply = script()[i]
            row = turns[i]
            if not row["ok"] or (row["input"], row["mood"], row["text"]) != (prompt, mood, reply):
                raise ValueError("Only use complete checked dialogues")
            if i == 6:
                if not row["interruption"]["stopped"] or not row["interruption"]["refusedLateRead"]:
                    raise ValueError("The cancelled continuation must stay silent")
                reply = "那天……"
            yield prompt, reply, read_wav(source / f"{i:02d}.wav")
    elif task == 5:
        source = folder / "story" / version
        rows = json.loads((source / "trace.json").read_bytes())["rows"]
        if not any(r["paragraph"] == 1 and r["ok"] and not r["more"] for r in rows):
            raise ValueError("First story chapter was not completed")
        yield "《海边的修理铺》第一节", next(paragraphs())[1], read_wav(source / "00.wav")


def join(turns, pause):
    cues, sound = [], []
    elapsed = 0
    for prompt, reply, wave in turns:
        if sound:
            sound.append(np.zeros(pause * 24, np.float32))
            elapsed += pause
        cues.append({"start": elapsed, "prompt": prompt, "reply": reply})
        sound.append(wave)
        elapsed += round(len(wave) / 24)
    return np.concatenate(sound), cues


def build(folder, output, *, corrected=False, samples=None):
    scenes = [
        ("同一句，我知道啦", "提醒、夸奖、无奈、开心、困意和一点小别扭。"),
        ("普通的几句话", "听听她平常的说法，有没有不必要的重音。"),
        *DIALOGUE,
        ("海边的修理铺", "听她一口气说完一节。注意换气和每段开头的音色。"),
    ]
    flips = [False, True] * 3
    Random(20261221).shuffle(flips)
    rows = []
    for task, (title, note) in enumerate(scenes):
        matched = []
        for version in ("r7", "r8"):
            signal, cues = join(load(folder, version, task, corrected=corrected), 620 if task < 2 else 780)
            if version == "r8" and samples and task in (0, 2, 4):
                samples.mkdir(exist_ok=True, parents=True)
                (samples / ("xiyin-wanxi-" + NAMES[task] + ".wav")).write_bytes(encode(signal, np))
            rms = measure(signal)["rms"]
            matched.append((signal, cues, rms))
        if [(c["prompt"], c["reply"]) for c in matched[0][1]] != [
            (c["prompt"], c["reply"]) for c in matched[1][1]
        ]:
            raise ValueError("Mismatched dialogue")
        target = min(0.087, *[0.9 * rms / np.max(abs(signal)) for signal, _, rms in matched])
        pair = []
        for signal, cues, rms in matched:
            samples16 = encode(signal * np.float32(target / rms), np)
            rms_after = measure(np.frombuffer(samples16[44:], dtype="<i2").astype(np.float32) / 32768.0)["rms"]
            if abs(20 * np.log10(rms_after / target)) > 0.12:
                raise ValueError("Mismatched listening levels")
            pair.append({"audio": "data:audio/wav;base64," + b64encode(samples16).decode(), "cues": cues})
        rows.append(
            {
                "title": title,
                "note": note,
                "target": 0 if flips[task] else 1,
                "pair": pair[::-1] if flips[task] else pair,
            }
        )
    page = Path(__file__).with_name("exchange_offline.html").read_text("utf8")
    payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    output.parent.mkdir(exist_ok=True, parents=True)
    with output.open("x", encoding="utf8", newline="\n") as f:
        f.write(page.replace("___PAIRS___", payload))
    print("groups", len(rows), "bytes", output.stat().st_size, "id", sha256(payload.encode()).hexdigest()[:16])


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--corrected", action="store_true", help="Use the replay after adjusting the R8 soft l onset."
    )
    parser.add_argument("--samples", type=Path)
    build(**vars(parser.parse_args()))
