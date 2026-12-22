"""Measure synthetic dialogue, real readback and interruption without a microphone or an account.
The playhead follows the decoded wave duration. Browser playback events are measured separately.
"""

from __future__ import annotations

import json
import re
import sys
import wave
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from statistics import median
from time import perf_counter, sleep
from types import SimpleNamespace
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent))
from latency_sixth import memory, service
from marathon import paragraphs

PROMPTS = Path(__file__).resolve().parents[1] / "voice_sources" / "prompt_eighth.txt"
REPLIES = (
    ("bright", "那我先猜一个，第二名？"),
    ("thoughtful", "我还想逗你来着。说真的，差一点最让人难受了。"),
    ("tender", "练了这么久，站在那里的时候一定很紧张吧。"),
    ("curious", "怎么了，是不是身体不舒服？"),
    ("shy", "哎，是我猜错了。那你多出来的两小时怎么过的？"),
    ("bright", "一片红叶呀。夹进书里，今天就有书签了。"),
    ("quiet", "那天，老人坐在码头边等船。海风把他的帽子吹到了水里，船也慢慢靠了岸。"),
    ("calm", "好，你说。"),
    ("thoughtful", "我觉得他会回去。帽子可以再买，想见的人还在那里。"),
)


def script():
    prompts = [s for s in PROMPTS.read_text("utf8").splitlines() if s and not s.startswith("[")]
    return [(prompt, *reply) for prompt, reply in zip(prompts, REPLIES, strict=True)]


def sleep_until(when):
    delay = when - perf_counter()
    if delay > 0:
        sleep(delay)


def samples(data):
    with wave.open(BytesIO(data)) as f:
        if (f.getframerate(), f.getnchannels(), f.getsampwidth()) != (24000, 1, 2):
            raise ValueError("Expected 24 kHz mono PCM16")
        return f.readframes(f.getnframes())


def history(text, mood):
    return SimpleNamespace(
        owner=True,
        ordinary=lambda ids: {"script": {"reply": text, "presence": {"expression": mood, "pauseMs": 180}}},
    )


def read(item, voice, token, index):
    request = {"voice": voice, "id": "script", "playback": token, "part": index}
    started = perf_counter()
    text, profile, more = before = service.authorized(item, request, view="rehearsal")
    clip = service.short_name(
        text, **{k: v for k, v in profile.items() if k in ("fifth", "sixth", "seventh", "eighth", "ninth", "expression")}
    )
    fixed = bool(clip and (service.package(voice) / "short" / clip).is_file())
    try:
        data = service.synthesize(text, profile)
    except service.Unclear:
        data = None
    if before != service.authorized(item, request, view="rehearsal"):
        raise ValueError("Committed test reply changed")
    ready = perf_counter()
    pcm = samples(data) if data else b""
    row = {
        "part": index + 1,
        "text": text,
        "style": profile["expression"],
        "fixed": fixed,
        "more": more,
        "ok": bool(pcm),
        "audioMs": round(len(pcm) / 48),
        "generationMs": round((ready - started) * 1000, 2),
        "pauseMs": service.pause_ms(text, profile) if more else 0,
    }
    if voice == "r9" and pcm:
        # Synthetic fixture only. Compare the same passage across a long rehearsal without
        # collecting any playback information from the deployed service.
        row["pcmSha256"] = sha256(pcm).hexdigest()
    return row, pcm


def write_audio(destination, raw):
    with wave.open(str(destination), "wb") as f:
        f.setparams((1, 2, 24000, 0, "NONE", "NONE"))
        f.writeframes(raw)


def interrupt(item, voice, token, index, at):
    """Stop a genuinely running prefetch at the playhead boundary. No sound goes to a speaker."""
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(read, item, voice, token, index)
        sleep_until(at)
        before = perf_counter()
        active = service.READER.active == service.playback_key("rehearsal", token, voice)
        service.interrupt(item, {"voice": voice, "stop": token}, view="rehearsal")
        signalled = perf_counter()
        try:
            pending.result(timeout=23)
            completed = True  # A prefetched buffer is discarded even if it has already arrived.
        except service.VoiceInterrupted:
            completed = False
        if active and completed:
            raise ValueError("An active cancelled prefetch delivered audio")
        try:
            read(item, voice, token, index)
            raise ValueError("A delayed request revived a cancelled playhead")
        except service.VoiceInterrupted:
            pass
        return {
            "active": active,
            "discardedReadyBuffer": completed,
            "stopped": True,
            "signalMs": round(1000 * (signalled - before), 2),
            "drainedMs": round(1000 * (perf_counter() - before), 2),
            "refusedLateRead": True,
        }


def dialogues(root, voice, folder):
    import numpy as np
    from scipy.signal import resample_poly

    folder.mkdir(parents=True, exist_ok=False)
    start = perf_counter()

    def elapsed():
        return round((perf_counter() - start) * 1000, 2)

    report = {"voice": voice, "source": sha256(PROMPTS.read_bytes()).hexdigest(), "turns": []}
    service.READER.close()
    service.prepare(voice)
    try:
        for i, (prompt, mood, reply) in enumerate(script()):
            data = np.load(
                root / "incoming" / (sha256(prompt.encode()).hexdigest()[:20] + ".npy"), allow_pickle=False
            )
            raw = np.clip(resample_poly(data, 2, 3) * 32767, -32767, 32767).astype("<i2").tobytes()
            if not np.isfinite(data).all() or data.ndim != 1 or len(raw) > 480000:
                raise ValueError("Bad synthetic utterance")
            row = {
                "index": i + 1,
                "scene": 1 + i // 3,
                "input": prompt,
                "text": reply,
                "mood": mood,
                "segments": [],
            }
            report["turns"].append(row)
            service.LISTENER.prepare()
            row["inputStartMs"] = elapsed()
            sleep(len(data) / 24000)
            row["inputEndMs"] = elapsed()
            result = service.transcribe(raw)
            row.update(asrDoneMs=elapsed(), rawTranscript=result["text"], uncertain=result["uncertain"])
            # A scripted dummy listener always explicitly confirms the displayed line.
            row["requiredCorrection"] = result["uncertain"] or result["text"] != re.sub(r"\W+", "", prompt)
            item, token = history(reply, mood), uuid4().hex
            row["scriptSelectedMs"] = elapsed()
            part, due = 0, 0.0
            output = bytearray()
            while True:
                begun = elapsed()
                partrow, pcm = read(item, voice, token, part)
                partrow.update(synthesisStartMs=begun, readyMs=elapsed())
                row["segments"].append(partrow)
                if not pcm:
                    break
                sleep_until(due)
                partrow["playheadMs"] = elapsed()
                if i == 6 and part == 0:
                    if not partrow["more"] or len(pcm) < 48000:
                        raise ValueError("Interruption requires a long story")
                    offset = 0.52
                    partrow["playheadEndMs"] = partrow["playheadMs"] + round(offset * 1000)
                    cut = np.frombuffer(pcm[: int(offset * 48000)], dtype="<i2").copy()
                    cut[-192:] = np.rint(cut[-192:] * np.linspace(1, 0, 192))
                    output.extend(cut.tobytes())
                    row["interruption"] = interrupt(item, voice, token, part + 1, perf_counter() + offset)
                    row["stoppedMs"] = elapsed()
                    break
                delay = partrow["pauseMs"]
                due = perf_counter() + len(pcm) / 48000 + delay / 1000
                partrow["playheadEndMs"] = partrow["playheadMs"] + partrow["audioMs"]
                output.extend(pcm)
                output.extend(bytes(48 * delay))
                if not partrow["more"]:
                    sleep_until(due)
                    break
                part += 1
            row.update(turnEndMs=elapsed(), ok=all(r["ok"] for r in row["segments"]))
            if row["ok"]:
                write_audio(folder / f"{i:02d}.wav", output)
            (folder / "turns.json").write_text(
                json.dumps(report, ensure_ascii=False, indent=1), encoding="utf8"
            )
            print(voice, "turn", i + 1, row["ok"], row["rawTranscript"], flush=True)
    finally:
        service.READER.close()
        service.LISTENER.clear()


def cycle():
    from listening_eighth import CHALLENGE, ORDINARY, PUBLIC, trials

    scenes = list(paragraphs())
    pairs = trials()
    for i in range(32):
        yield "dialog", pairs[i]
        if i % 2 == 0:
            yield "short", PUBLIC[i // 2]
        if i < len(ORDINARY):
            yield "ordinary", ORDINARY[i]
        yield "names", CHALLENGE[i]
        if i % 4 == 0:
            yield "interrupted", REPLIES[6]
            yield "resume", REPLIES[7]
        if i % 3 == 0:
            yield "story", scenes[i // 3]


def summary(report):
    parts = [p for turn in report["rows"] for p in turn["segments"]]
    waits = [p["extraMs"] for p in parts if p.get("part", 0) > 1 and p["ok"]]
    fixed = [p["generationMs"] for p in parts if p["fixed"] and p["ok"]]
    dynamic = [p["generationMs"] for p in parts if not p["fixed"] and p["ok"]]
    return {
        "turns": len(report["rows"]),
        "parts": len(parts),
        "ok": sum(p["ok"] for p in parts),
        "audioMs": sum(p.get("playedMs", 0) for p in parts),
        "joins": len(waits),
        "waitsOver100ms": sum(n > 100 for n in waits),
        "waitMs": round(sum(waits), 2),
        "maxWaitMs": max(waits, default=0),
        "interrupts": sum("interruption" in r for r in report["rows"]),
        "fixed": len(fixed),
        "fixedMedianMs": round(median(fixed), 2) if fixed else None,
        "dynamic": len(dynamic),
        "dynamicMedianMs": round(median(dynamic), 2) if dynamic else None,
        "blocked": [(i + 1, r["kind"]) for i, r in enumerate(report["rows"]) if not r["ok"]],
    }


def mixed(voice, folder, seconds=1800):
    """Independent 1x rehearsal. End only at a reply boundary. A failed part ends that one reply."""
    folder.mkdir(parents=True, exist_ok=False)
    report = {"voice": voice, "minimumSeconds": seconds, "rows": [], "workerReplacements": 0}
    service.READER.close()
    start = perf_counter()
    worker = None
    try:
        while perf_counter() - start < seconds:
            for kind, (mood, line) in cycle():
                item, token = history(line, mood), uuid4().hex
                row = {"kind": kind, "mood": mood, "segments": []}
                report["rows"].append(row)
                due, index = 0.0, 0
                while True:
                    segment, pcm = read(item, voice, token, index)
                    current = service.READER.process
                    if current and worker is not None and current is not worker:
                        report["workerReplacements"] += 1
                    worker = current
                    row["segments"].append(segment)
                    if not pcm:
                        sleep_until(due)
                        break
                    segment["extraMs"] = round(max(0.0, perf_counter() - due) * 1000, 2) if due else 0
                    sleep_until(due)
                    segment["playedMs"] = segment["audioMs"]
                    if kind == "interrupted" and index == 0:
                        if not segment["more"]:
                            raise ValueError("Expected a pending part")
                        segment["playedMs"] = 520
                        row["interruption"] = interrupt(item, voice, token, index + 1, perf_counter() + 0.52)
                        break
                    due = perf_counter() + (segment["audioMs"] + segment["pauseMs"]) / 1000
                    if not segment["more"]:
                        sleep_until(due)
                        break
                    index += 1
                row["ok"] = all(p["ok"] for p in row["segments"])
                if worker:
                    report["memory"] = memory()
                report.update(elapsedSeconds=round(perf_counter() - start, 2), summary=summary(report))
                (folder / "mixed.json").write_text(
                    json.dumps(report, ensure_ascii=False, indent=1), encoding="utf8"
                )
                print(voice, len(report["rows"]), kind, row["ok"], report["elapsedSeconds"], flush=True)
                if perf_counter() - start >= seconds and kind != "interrupted":
                    break
                sleep(0.35)
    finally:
        service.READER.close()


def repeat_blocked(voice, source, folder):
    """Retest only the synthetic lines stopped in a measured run, without editing its result."""
    trace = json.loads(source.read_bytes())
    if trace["voice"] != voice or trace["elapsedSeconds"] < 1800:
        raise ValueError("Expected a completed mixed run")
    pattern, attempts = list(cycle()), []
    folder.mkdir(parents=True, exist_ok=False)
    try:
        for index, turn in enumerate(trace["rows"]):
            if turn["ok"]:
                continue
            kind, (mood, line) = pattern[index % len(pattern)]
            previous = turn["segments"][-1]
            if previous["ok"] or (kind, mood) != (turn["kind"], turn["mood"]):
                raise ValueError("Mismatch with synthetic script")
            row, pcm = read(history(line, mood), voice, uuid4().hex, previous["part"] - 1)
            if any(row[k] != previous[k] for k in ("part", "text", "style", "more")):
                raise ValueError("Failed part changed")
            row["turn"] = index + 1
            if pcm:
                write_audio(folder / f"{index+1}.wav", pcm)
            attempts.append(row)
            print(index + 1, row["ok"], row["generationMs"], flush=True)
    finally:
        service.READER.close()
    (folder / "retested.json").write_text(json.dumps(attempts, ensure_ascii=False, indent=1), "utf8")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path, help="Workspace with synthetic incoming prompts")
    cli.add_argument("kind", choices=("dialogues", "mixed", "retest"))
    cli.add_argument("voice", choices=("r7", "r8", "r9"))
    args = cli.parse_args()
    selected = args.root / args.kind / args.voice
    if args.kind == "dialogues":
        dialogues(args.root, args.voice, selected)
    elif args.kind == "retest":
        repeat_blocked(args.voice, args.root / "mixed" / args.voice / "mixed.json", selected)
    else:
        mixed(args.voice, selected)
