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


def load(folder, version, task, *, corrected=False, ninth=False):
    variant = "baseline" if version == ("r8" if ninth else "r7") else "combined"
    if ninth and task in (0, 5):
        from listening_ninth import CONTEXT as cues, scripts
        from distribute_sixth import R9
        group = "context" if task == 0 else "joins"
        source = folder / group / variant
        rows = json.loads((source / "audit.json").read_bytes())
        prompts = [text for _, _, text in cues] if task == 0 else ["平静", "安静", "害羞", "轻声"]
        expected = R9.START if version == "r8" else R9.TARGET
        for i, (prompt, pair, row) in enumerate(zip(prompts, scripts(group), rows, strict=True)):
            if not row["ok"] or (row["mood"], row["line"]) != pair or row["weights"] != expected:
                raise ValueError("Unknown take or failed quality check")
            yield prompt, row["line"], read_wav(source / f"{i:02d}.wav")
        return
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


def build(folder, output, *, corrected=False, samples=None, ninth=False):
    scenes = [
        ("同一句，我知道啦", "提醒、夸奖、无奈、开心、困意和一点小别扭。"),
        ("普通的几句话", "听听她平常的说法，有没有不必要的重音。"),
        *DIALOGUE,
        ("海边的修理铺", "听她一口气说完一节。注意换气和每段开头的音色。"),
    ]
    versions = ("r8", "r9") if ninth else ("r7", "r8")
    if ninth:
        if corrected:
            raise ValueError("The R8 replay flag is only for the historical R7/R8 packet")
        scenes[0] = ("原来是这样啊", "猜错、听懂、被逗、小小失望、被看穿和释然。同一句话，放在六种前情里。")
        scenes[5] = ("嗯。我想想。", "听听短答和解释是否连在一起。这里保留音频里的气口，去掉了合成时的等待。")
    flips = [False, True] * 3
    Random(20261222 if ninth else 20261221).shuffle(flips)
    rows = []
    for task, (title, note) in enumerate(scenes):
        matched = []
        takes = [list(load(folder, version, task, corrected=corrected, ninth=ninth)) for version in versions]
        if ninth and task == 0:
            # Equal level even across the six contexts, not just between the two versions.
            level = min(.08, *(.89 * measure(wave)["rms"] / np.max(abs(wave))
                                for group in takes for _, _, wave in group))
            takes = [[(p, t, w * np.float32(level / measure(w)["rms"])) for p, t, w in group] for group in takes]
        for version, take in zip(versions, takes, strict=True):
            signal, cues = join(take, 620 if task < 2 else 780)
            if not ninth and version == "r8" and samples and task in (0, 2, 4):
                samples.mkdir(exist_ok=True, parents=True)
                (samples / ("xiyin-wanxi-" + NAMES[task] + ".wav")).write_bytes(encode(signal, np))
            if ninth and version == "r9" and samples and task in (0, 2, 4, 5):
                samples.mkdir(exist_ok=True, parents=True)
                name = "handoff" if task == 5 else NAMES[task]
                (samples / ("xiyin-qingting-" + name + ".wav")).write_bytes(encode(signal, np))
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
    if ninth:
        page = page.replace("晚汐", "轻汀").replace("浅夏", "晚汐")
        page = page.replace("第三组有一版的「练」第一次没通过校读，这里保留调整后完整重测的读法。",
                            "第一组的六种说法也逐句配平。听到的前情来自文字提示，合成器只接收对应的语气。")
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
    parser.add_argument("--ninth", action="store_true")
    build(**vars(parser.parse_args()))
