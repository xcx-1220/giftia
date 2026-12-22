"""Compare synthetic scripts, including first attempts, readback and complete timings."""
from __future__ import annotations

from argparse import ArgumentParser
from hashlib import file_digest
from pathlib import Path
from statistics import median
from time import monotonic
import json
import re
import sys

from study import DEV, Voice, Unclear, encode, measure, read_wav, np, summary
from voice_phrasing import phrases, pause_ms, spoken_mood
from voice_engine import CANDIDATE, FIFTH, SIXTH, SEVENTH, EIGHTH, NINTH, short_name
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from giftia.presence import Presence


def describe(rows):
    result = summary(rows)
    successful = [r for r in rows if r["ok"]]
    if not successful:
        return result
    parts = [p for r in successful for p in r["segments"]]
    joins = [(r, a, b) for r in successful for a, b in zip(r["segments"], r["segments"][1:])]
    # An estimate for the single-prefetch browser path. No HTTP or real playback timing is simulated.
    waiting = [max(0, 1000*b["time"] - 1000*a["seconds"]/r["playbackRate"] - a["pause"]) for r, a, b in joins]
    result.update(firstMedian=round(result["firstMedian"], 5), deliveredParts=len(parts),
                  seconds=round(sum(r["seconds"] for r in successful), 3),
                  medianCharsPerSecond=round(median(r["syllablesPerSec"] for r in successful), 3),
                  medianStartDb=round(median(p["edgesDb"][0] for p in parts), 3),
                  medianEndDb=round(median(p["edgesDb"][1] for p in parts), 3),
                  joins=len(joins), estimatedWaits=sum(v>0 for v in waiting),
                  maxEstimatedWaitMs=round(max(waiting, default=0)),
                  medianJoinMs=median(a["tail"]+a["pause"]+b["onset"] for _, a, b in joins) if joins else None)
    return result


def first_and_last(audio):
    # Average 70 ms after the first detected consonant and 120 ms up to the last voiced edge.
    stats = measure(audio)
    start = 24 * stats["onset"]
    stop = len(audio) - 24 * stats["tail"]
    pieces = [audio[start:min(stop, start+1680)], audio[max(start, stop-2880):stop]]
    return [round(float(20*np.log10(max(.0001, np.sqrt(np.mean(x*x))) / stats["rms"])), 3) for x in pieces]


def render_line(engine, base, mood, line, fifth, *, sixth=False, seventh=False, eighth=False, ninth=False,
                count_spoken=False, record_attempt=None, parts=None, use_bank=True):
    start = monotonic()
    chunks = phrases(line, linked=True, fifth=fifth, sixth=sixth, seventh=seventh, eighth=eighth, ninth=ninth, expression=mood,
                     pilot=seventh and not engine.calibrated_openings)
    if parts is not None:
        if ("".join(parts) != "".join(chunks) or not parts or any(not 0 < len(p) <= 26 for p in parts)):
            raise ValueError("A controlled split cannot change a word or exceed the decoder budget")
        chunks = list(parts)
    profile = Presence(mood, "still", "normal").public()
    profile.update(linked=True, fifth=fifth, sixth=sixth, seventh=seventh, eighth=eighth, ninth=ninth)
    segments, sounds, attempts, takes = [], [], [], []
    row = dict(mood=mood, line=line, parts=chunks, reads=attempts, takes=takes, segments=segments, ok=False,
               playbackRate=round(1+(profile["rate"]-1)*.63, 4))
    source = engine.check.transcribe
    original = engine.frames

    def count(text, key, seed, **options):
        # Keep an empty attempt if the decoder stops before a waveform can be checked.
        attempts[-1].append(None)
        take = dict(key=key, seed=seed, lead=len(options.get("lead", ())))
        takes[-1].append(take)
        frames = original(text, key, seed, **options)
        take["frames"] = len(frames)
        return frames

    def track(pcm):
        heard = source(pcm)
        if sixth:
            takes[-1][-1].setdefault("checks", []).append(heard)
            if record_attempt:
                record_attempt(len(attempts), len(takes[-1]), len(takes[-1][-1]["checks"]), pcm)
        attempts[-1][-1] = heard
        return heard

    engine.frames = count
    engine.check.transcribe = track
    try:
        for index, text in enumerate(chunks):
            begun = monotonic()
            more = index+1 < len(chunks)
            style = spoken_mood(chunks, index, mood) if eighth else mood
            profile["expression"] = style
            clip = short_name(text, fifth=fifth, sixth=sixth, seventh=seventh, eighth=eighth, ninth=ninth, expression=style)
            fixed = bool(use_bank and clip and (base / "short" / clip).is_file())
            attempts.append([])
            takes.append([])
            if fixed:
                sound = read_wav(base / "short" / clip)
            else:
                sound = engine.say(text, style, linked=True, fifth=fifth, sixth=sixth, seventh=seventh, eighth=eighth, ninth=ninth,
                                   more=more, continuation=bool(index))
            elapsed = monotonic()-begun
            if not index:
                row["first"] = round(monotonic()-start, 4)
            delay = pause_ms(text, profile) if more else 0
            segments.append(dict(measure(sound), edgesDb=first_and_last(sound), pause=delay,
                                 time=round(elapsed, 4), fixed=fixed))
            if eighth:
                segments[-1]["style"] = style
            sounds.append(sound)
            if more:
                sounds.append(np.zeros(24*delay, dtype=np.float32))
        if not sounds:
            raise Unclear()
        audio = np.concatenate(sounds)
        row.update(measure(audio), ok=True)
        spoken = "".join(chunks) if count_spoken else line
        row["syllablesPerSec"] = round(len(re.findall("[一-鿿]", spoken)) / row["seconds"], 3)
        row["firstPass"] = all(len(r) <= 1 for r in attempts)
    except Unclear:
        row["firstPass"] = False
        audio = None
    finally:
        engine.frames = original
        engine.check.transcribe = source
    row["time"] = round(monotonic()-start, 4)
    return row, audio


def render(root, directory, version, script, *, pair=("r4", "r5"), preserve_attempts=False):
    fifth = version in ("r5", "r6", "r7", "r8", "r9")
    base = root / {"r4": CANDIDATE, "r5": FIFTH, "r6": SIXTH, "r7": SEVENTH, "r8": EIGHTH, "r9": NINTH}[version]
    folder = directory / ("combined" if version == pair[1] else "baseline")
    folder.mkdir(exist_ok=False, parents=True)
    with (base / "model/q.data").open("rb") as f:
        weights = file_digest(f, "sha256").hexdigest()
    engine = Voice(base / "model")
    rows = []
    if preserve_attempts:
        (folder / "attempts").mkdir()
    for index, (mood, text) in enumerate(script):
        raw = []
        def keep(part, take, check, wave):
            raw.append((f"{index:02}-{part}-{take}-{check}.wav", wave))
        row, audio = render_line(engine, base, mood, text, fifth, sixth=version in ("r6", "r7", "r8", "r9"),
                                 seventh=version in ("r7", "r8", "r9"), eighth=version in ("r8", "r9"),
                                 ninth=version == "r9", count_spoken="r7" in pair or "r9" in pair,
                                 record_attempt=keep if preserve_attempts else None)
        # Archive the synthetic readback inputs outside the measured interval. Never used by the service.
        for file, wave in raw:
            (folder / "attempts" / file).write_bytes(encode(engine.downsample(wave, 2, np), np))
        row.update(weights=weights)
        if audio is not None:
            (folder / f"{index:02}.wav").write_bytes(encode(audio, np))
        rows.append(row)
        (folder / "audit.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf8")
        if not row["ok"] or index%8 == 7:
            print(version, index+1, summary(rows), flush=True)
    result = describe(rows)
    (folder / "summary.json").write_text(json.dumps(result, indent=1), encoding="utf8")
    print("done", version, result, flush=True)


def showcase(root, directory):
    """The four readings use the same words. Keep their original relative levels and add no music."""
    from listening_fifth import LONG
    base = root / FIFTH
    engine = Voice(base / "model")
    directory.mkdir(parents=True, exist_ok=False)
    clips = []
    for mood, line in DEV[:4]:
        if clips:
            clips.append(np.zeros(14400, dtype=np.float32))
        clips.append(engine.say(line, mood, fifth=True))
    (directory / "xiyin-suyu-expressions.wav").write_bytes(encode(np.concatenate(clips), np))
    row, audio = render_line(engine, base, *LONG[1], True)
    if not row["ok"]:
        raise Unclear()
    (directory / "xiyin-suyu-reading.wav").write_bytes(encode(audio, np))
    (directory / "reading.json").write_text(json.dumps(row, ensure_ascii=False, indent=1), encoding="utf8")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("directory", type=Path)
    cli.add_argument("--only", nargs="+", choices=("r4", "r5"))
    tasks = cli.add_mutually_exclusive_group()
    tasks.add_argument("--blind", action="store_true")
    tasks.add_argument("--pilot", action="store_true")
    tasks.add_argument("--regression", action="store_true")
    tasks.add_argument("--stamina", action="store_true")
    tasks.add_argument("--samples", action="store_true")
    args = cli.parse_args()
    if args.samples:
        showcase(args.root, args.directory)
        raise SystemExit()
    script = DEV
    if args.blind or args.stamina or args.pilot or args.regression:
        from listening_fifth import trials, LONG
        script = LONG if args.stamina else trials(pilot=args.pilot or args.regression)
        if args.regression:
            from name_check import NAMES
            script = [*NAMES, *(script[i] for i in [13, 21, 28, 31]), DEV[-1], LONG[-1]]
    for v in args.only or ["r4", "r5"]:
        render(args.root, args.directory, v, script)
