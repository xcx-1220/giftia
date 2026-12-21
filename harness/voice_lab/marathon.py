"""Run the original coastal story through the installed reader at 1x, one WAV ahead. No audio device."""
from __future__ import annotations

from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from statistics import median
from time import perf_counter, sleep
from types import SimpleNamespace
from uuid import uuid4
import json
import re
import sys
import wave

sys.path.insert(0, str(Path(__file__).resolve().parent))
from latency_sixth import service, memory

BOOK = Path(__file__).resolve().parents[1] / "voice_sources" / "tide_reading.txt"


def paragraphs():
    chunks = BOOK.read_text(encoding="utf8").strip().split("\n\n")
    for block in chunks:
        head, line = block.splitlines()
        if head not in ("[calm]", "[shy]", "[tender]", "[quiet]", "[bright]", "[thoughtful]", "[curious]", "[firm]"):
            raise ValueError("Only the approved synthetic script is supported")
        yield head[1:-1], line


def summary(rows):
    delivered = [row for row in rows if row["ok"]]
    complete = [r["paragraph"] for r in delivered if not r["more"]]
    times = [r["generationMs"] for r in delivered]
    waits = [r["extraMs"] for r in delivered[1:]]
    streak, longest = 0, 0
    for row in rows:
        streak = streak + row["audioMs"] if row["ok"] else 0
        longest = max(longest, streak)
    mem = {}
    for row in rows:
        for key, value in row["memory"].items():
            if key in ("peakWorkingSetMiB", "peakCommitMiB", "VmPeakMiB", "VmHWMMiB"):
                mem[key] = max(mem.get(key, 0), value)
    return dict(delivered=len(delivered), completeParagraphs=len(complete), attempted=len(rows),
                blocked=[(r["paragraph"], r["part"]) for r in rows if not r["ok"]],
                audioMs=sum(r["audioMs"] for r in delivered), longestUnblockedAudioMs=longest,
                plannedMs=sum(r["pauseMs"] for r in delivered), coldMs=times[0] if times else None,
                medianSegmentMs=round(median(times), 2) if times else None,
                extraCount=sum(t > 0 for t in waits), extraTotalMs=round(sum(waits), 2),
                extraOver100ms=sum(t > 100 for t in waits), maxExtraMs=max(waits, default=0),
                memory=mem, processReplacements=sum(r["newWorker"] for r in rows))


def assemble(folder, version):
    """Join all checked audio with planned pauses, no network gaps, and a subtitle per utterance."""
    source = folder/version
    report = json.loads((source/"trace.json").read_bytes())
    rows = report["rows"]
    story = list(paragraphs())
    if (report["source"] != sha256(BOOK.read_bytes()).hexdigest() or report["voice"] != version
            or not rows or not all(r["ok"] for r in rows) or summary(rows)["completeParagraphs"] != len(story)):
        raise ValueError("An incomplete or different script cannot be exported")

    def stamp(ms):
        seconds, frac = divmod(ms, 1000)
        minutes, seconds = divmod(seconds, 60)
        return f"{minutes//60:02}:{minutes%60:02}:{seconds:02},{frac:03}"

    elapsed, captions, chapters, cues = 0, [], [], []
    for i, (mood, line) in enumerate(story):
        parts = service.phrases(line, sixth=True, seventh=version in ("r7", "r8"), eighth=version == "r8", expression=mood)
        records = [row for row in rows if row["paragraph"] == i+1]
        before = elapsed
        for j, (part, row) in enumerate(zip(parts, records, strict=True)):
            if (j+1 != row["part"] or len(part) != row["characters"] or (j+1 < len(parts)) != row["more"]
                    or row["audioMs"] <= 0 or row["pauseMs"] < 0):
                raise ValueError("Speech segments no longer correspond to the checked script")
            end = elapsed + row["audioMs"]
            captions.append(f"{len(captions)+1}\n{stamp(elapsed)} --> {stamp(end)}\n{part}\n\n")
            cues.append(dict(start=elapsed, end=end, text=part, chapter=i))
            elapsed = end + row["pauseMs"]
        with wave.open(str(source/f"{i:02d}.wav")) as chapter:
            if ((chapter.getnchannels(), chapter.getsampwidth(), chapter.getframerate()) != (1, 2, 24000)
                    or chapter.getnframes() != (elapsed-before)*24):
                raise ValueError("Chapter duration or encoding changed")
            data = chapter.readframes(chapter.getnframes())
            if len(data) != (elapsed-before)*48:
                raise ValueError("Truncated audio")
            chapters.append(data)
    data = BytesIO()
    with wave.open(data, "wb") as out:
        out.setparams((1, 2, 24000, 0, "NONE", "NONE"))
        for chapter in chapters:
            out.writeframesraw(chapter)
    return data.getvalue(), captions, cues


def export(folder, version, destination):
    subtitles = destination.with_suffix(".srt")
    if destination.suffix.lower() != ".wav" or destination.exists() or subtitles.exists():
        raise ValueError("Choose a fresh WAV and subtitle destination")
    data, captions, _ = assemble(folder, version)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("xb") as f:
        f.write(data)
    with subtitles.open("x", encoding="utf8") as output:
        output.writelines(captions)
    print("seconds", (len(data)-44)/48000, "captions", len(captions), "sha256", sha256(data).hexdigest())


def record(version, output):
    if not service.available(version):
        raise ValueError("Run the installed reader")
    output.mkdir(parents=True, exist_ok=False)
    story = list(paragraphs())
    characters = sum(len(re.findall("[一-鿿]", line)) for _, line in story)
    report = dict(voice=version, paragraphs=len(story), characters=characters,
                  source=sha256(BOOK.read_bytes()).hexdigest(), speed=1, rows=[])
    service.READER.close()
    start, due, last_worker = perf_counter(), 0., None
    try:
        for index, (mood, text) in enumerate(story):
            # Each paragraph represents a new fictional, already visible reply. One outstanding request at most.
            history = SimpleNamespace(owner=True, ordinary=lambda ids: {
                "read": {"reply": text, "presence": {"expression": mood, "pauseMs": 180}}})
            key = uuid4().hex
            part = 0
            with wave.open(str(output / f"{index:02d}.wav"), "wb") as out:
                out.setparams((1, 2, 24000, 0, "NONE", "NONE"))
                while True:
                    req = {"voice": version, "id": "read", "part": part, "playback": key}
                    begun = perf_counter()
                    sentence, profile, more = service.authorized(history, req, view="synthetic")
                    try:
                        data = service.synthesize(sentence, profile)
                    except service.Unclear:
                        data = None
                    if (sentence, profile, more) != service.authorized(history, req, view="synthetic"):
                        raise RuntimeError("Authorization changed")
                    ready = perf_counter()
                    worker = service.READER.process
                    row = dict(paragraph=index+1, part=part+1, more=more, ok=data is not None, memory=memory(),
                               newWorker=last_worker is not None and worker is not last_worker,
                               generationMs=round(1000*(ready-begun), 2), characters=len(sentence))
                    report["rows"].append(row)
                    last_worker = worker
                    if data is None:
                        # The browser would not read the rest of this reply. Start the next one independently.
                        print(version, "blocked", index+1, part+1, sentence, flush=True)
                        break
                    with wave.open(BytesIO(data)) as pcm:
                        if (pcm.getnchannels(), pcm.getsampwidth(), pcm.getframerate()) != (1, 2, 24000):
                            raise ValueError("Unexpected reader output")
                        count = pcm.getnframes()
                        frames = pcm.readframes(count)
                    delay = service.pause_ms(sentence, profile) if more else 420
                    late = max(0., ready-due) if due else 0.
                    # Wait for the previous WAV and its planned gap, then allow exactly one new prefetch.
                    if ready < due:
                        sleep(due-ready)
                    due = perf_counter() + count/24000 + delay/1000
                    row.update(audioMs=round(count/24), pauseMs=delay, extraMs=round(late*1000, 2))
                    out.writeframes(frames)
                    out.writeframes(bytes(delay*48))
                    if not more:
                        break
                    part += 1
            report.update(summary=summary(report["rows"]), elapsedSeconds=round(perf_counter()-start, 2))
            (output / "trace.json").write_text(json.dumps(report, indent=1), encoding="utf8")
            print(version, "paragraph", index+1, "audio seconds", round(report["summary"]["audioMs"]/1000, 1),
                  "delays >100ms", report["summary"]["extraOver100ms"], flush=True)
        if due > perf_counter():
            sleep(max(0, due-perf_counter()))
        report["elapsedSeconds"] = round(perf_counter()-start, 2)
        (output / "trace.json").write_text(json.dumps(report, indent=1), encoding="utf8")
        print(version, report["summary"], flush=True)
    finally:
        service.READER.close()


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--only", choices=("r6", "r7", "r8"))
    cli.add_argument("--export", type=Path, help="Join a completed run of --only into a new WAV and matching SRT")
    args = cli.parse_args()
    if args.export:
        if not args.only:
            cli.error("--export requires --only")
        export(args.folder, args.only, args.export)
        raise SystemExit()
    for selected in ([args.only] if args.only else ("r7", "r6")):
        record(selected, args.folder / selected)
