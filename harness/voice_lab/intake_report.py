"""Compile only the known synthetic phase 12 voice runs, including failed and repeated takes."""
from __future__ import annotations

import json
import math
from argparse import ArgumentParser
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from statistics import median
from zipfile import ZIP_DEFLATED, ZipFile

from distribute_sixth import R8, R9, signature
from exchange_session import cycle, script, summary as mixed_stats
from listening_ninth import GROUPS, HANDOFF, PAIR, STYLES, scripts
from synthesize import NINTH, annotated, key, partition

VERSIONS = {"r8": ("baseline", R8), "r9": ("combined", R9)}


def read(file):
    return json.loads(file.read_bytes())


def write(file, value, *, compact=False):
    with file.open("x", encoding="utf8", newline="\n") as stream:
        json.dump(value, stream, indent=None if compact else 1, ensure_ascii=False,
                  separators=(",", ":") if compact else None, allow_nan=False)
        stream.write("\n")


def dist(values):
    """Median and nearest-rank 90th percentile, with sample count. Never turn missing data into zero."""
    ordered = sorted(values)
    if not ordered:
        return {"n": 0, "median": None, "p90": None}
    return {"n": len(ordered), "median": round(median(ordered), 3),
            "p90": round(ordered[math.ceil(len(ordered) * .9) - 1], 3)}


def preserve_wave(archive, path, entry):
    data = path.read_bytes()
    if not (44 < len(data) < 600000 and data[:4] == b"RIFF" and data[8:12] == b"WAVE"):
        raise ValueError("Unexpected audio")
    archive.writestr(entry, data)
    return {"file": entry, "sha256": sha256(data).hexdigest()}


def transcript(folder, group, version, archive=None, label="final"):
    name, release = VERSIONS[version]
    source = folder / group / name
    rows = read(source / "audit.json")
    report = read(source / "summary.json")
    if report["total"] != len(rows) or report["usable"] != sum(r["ok"] for r in rows):
        raise ValueError("Incomplete run")
    archived = 0
    for index, (row, pair) in enumerate(zip(rows, scripts(group), strict=True)):
        if (row["mood"], row["line"]) != pair or row["weights"] != release.TARGET:
            raise ValueError("Unexpected script or weights")
        if row["ok"]:
            row["audioSha256"] = signature(source / f"{index:02}.wav")
        if archive is not None:
            for part, tries in enumerate(row["takes"], 1):
                for attempt, take in enumerate(tries, 1):
                    for check in range(1, len(take.get("checks", ())) + 1):
                        wav = f"{index:02}-{part}-{attempt}-{check}.wav"
                        entry = f"{label}/{version}/{group}/{wav}"
                        recorded = preserve_wave(archive, source / "attempts" / wav, entry)
                        take.setdefault("audit", []).append(recorded)
                        archived += 1
    report["archived"] = archived
    report["fixedSegments"] = sum(p["fixed"] for row in rows for p in row["segments"])
    report["dynamicFirstMs"] = dist(1000 * r["first"] for r in rows if r["ok"] and not r["segments"][0]["fixed"])
    report["failedLines"] = [r["line"] for r in rows if not r["ok"]]
    return report, rows


def web(trace, version, *, cuts):
    turns = trace["turns"]
    if (trace["voice"] != version or trace["microphoneCalls"] or len(turns) != (6 if cuts else 9)
            or not all(t["confirmed"] and t["segments"] for t in turns)):
        raise ValueError("Browser, ASR or input route did not finish")
    planned = {1: "opening", 3: "middle", 5: "join"} if cuts else {7: "fixed"}
    for no, row in enumerate(turns, 1):
        if row.get("cut") != planned.get(no):
            raise ValueError("Missing cut")
        if no in planned:
            if row["played"] != 1 or not row["stop"]["refusedLateRead"]:
                raise ValueError("Old audio resumed after stop")
        if cuts and no % 2 == 0 and ("室友" not in row["reply"] or "室友" not in row["asr"]):
            raise ValueError("The correction was not represented in the fixture")
    def elapsed(turn, start, end):
        return turn[end] - turn[start]
    pairs = (
        ("captureTailMs", "lastInputSignalMs", "inputEndMs"),
        ("asrMs", "inputEndMs", "asrDoneMs"),
        ("scriptSelectionMs", "asrDoneMs", "scriptSelectedMs"),
        ("textArrivalMs", "scriptSelectedMs", "textReadyMs"),
        ("automatedClickMs", "textReadyMs", "readClickMs"),
        ("playerToDigitalMs", "playingMs", "firstSignalMs"),
        ("inputEndToDigitalMs", "inputEndMs", "firstSignalMs"),
        ("lastInputToDigitalMs", "lastInputSignalMs", "firstSignalMs"),
    )
    metrics = {name: dist(elapsed(t, start, end) for t in turns) for name, start, end in pairs}
    first = [(t, next(p for p in t["parts"] if "readyMs" in p)) for t in turns]
    metrics.update(
        clickToWorkerMs=dist(p["synthesisStartMs"] - t["readClickMs"] for t, p in first),
        firstSynthesisMs=dist(p["readyMs"] - p["synthesisStartMs"] for _, p in first),
        firstFixedMs=dist(p["readyMs"] - p["synthesisStartMs"] for _, p in first if p["fixed"]),
        firstDynamicMs=dist(p["readyMs"] - p["synthesisStartMs"] for _, p in first if not p["fixed"]),
        readyToPlayingMs=dist(t["playingMs"] - p["readyMs"] for t, p in first),
        pausedMs=dist(s["stopToPausedMs"] for s in trace["interruptions"]),
        lastSignalAfterStopMs=dist(s["lastSignalAfterStopMs"] for s in trace["interruptions"]),
        joinsMs=dist(b["first"] - a["last"] for t in turns
                     for a, b in zip(t["segments"], t["segments"][1:]) if "last" in a and "first" in b),
        interruptions=trace["interruptions"], phoneSpeakerMs=None, bluetoothMs=None, chatModelMs=None,
        longestClockErrorMs=round(trace["clockRttMs"] / 2, 2), microphoneCalls=trace["microphoneCalls"],
    )
    return metrics


def mixed(trace):
    rows = trace["rows"]
    if trace["elapsedSeconds"] < 1800 or trace["minimumSeconds"] != 1800:
        raise ValueError("Not a complete half-hour rehearsal")
    pattern = list(cycle())
    repeated = defaultdict(list)
    for i, row in enumerate(rows):
        pos = i % len(pattern)
        if (row["kind"], row["mood"]) != (pattern[pos][0], pattern[pos][1][0]):
            raise ValueError("Unexpected rehearsal order")
        if "interruption" in row and not row["interruption"]["refusedLateRead"]:
            raise ValueError("Stopped part returned")
        for p in row["segments"]:
            if p["ok"] and row["kind"] != "interrupted":
                repeated[(pos, p["part"], p["text"])].append(p)
    duplicates = [r for r in repeated.values() if len(r) >= 2]
    timing = mixed_stats(trace)
    timing.update(
        elapsedSeconds=trace["elapsedSeconds"], workerReplacements=trace["workerReplacements"],
        memory=trace["memory"], repeatedParts=len(duplicates),
        maxRepeatedDurationDriftMs=max((abs(v[-1]["audioMs"] - v[0]["audioMs"]) for v in duplicates), default=None),
        waitMsDistribution=dist(p["extraMs"] for r in rows for p in r["segments"] if p["ok"] and p["part"] > 1),
        repeatedPcmChanges=sum(v[0]["pcmSha256"] != v[-1]["pcmSha256"] for v in duplicates
                               if "pcmSha256" in v[0]) if any("pcmSha256" in v[0] for v in duplicates) else None,
    )
    return timing


def training(work):
    totals, accepted = Counter(), Counter()
    labels = {}
    for i, (mood, text, _) in enumerate(annotated(NINTH)):
        part = partition(NINTH, i)
        totals[part] += 1
        name = key(text)
        if name in labels:
            raise ValueError("Repeated training text")
        present = (work / "frozen" / f"{name}.npz").is_file()
        if present:
            accepted[part] += 1
        labels[name] = {"part": part, "mood": mood, "accepted": present}
    dev = read(work / "evaluation-dev.json")
    check = read(work / "evaluation-check.json")
    if (len(labels) != 384 or min(dev, key=lambda row: row["loss"])["gain"] != R9.GAIN
            or [r["gain"] for r in check] != [0, R9.GAIN]
            or check[-1]["examples"] != accepted["check"] or dev[0]["examples"] != accepted["dev"]):
        raise ValueError("Missing validation or unexpected gain selection")
    return {"script": signature(NINTH), "total": totals, "accepted": accepted, "gain": R9.GAIN,
            "heads": read(work / "training.json"), "dev": dev, "check": check}, labels


def level_stats(rows):
    if len(rows) != R9.CLIPS or not all(r["before"]["seconds"] == r["after"]["seconds"] for r in rows):
        raise ValueError("Missing clip or changed duration")
    metrics = {"sameDuration": len(rows), "changed": sum(r["changed"] for r in rows)}
    for side in ("before", "after"):
        stats = [r[side] for r in rows]
        metrics[side] = {k: dist(r[k] for r in stats if r[k] is not None)
                         for k in ("startDb", "endDb", "rms", "peak", "medianPitchHz", "pickupDb")}
        metrics[side]["weakestOpeningP10Db"] = sorted(r["startDb"] for r in stats)[math.ceil(len(stats)*.1)-1]
        metrics[side]["maxPeak"] = max(r["peak"] for r in stats)
    return metrics


def paired_levels(final, records):
    """Use the same delivered phrases on both sides. Pitch is not a speaker or preference score."""
    from measure_exchange import signal, soft_hz
    from study import read_wav

    fields = ("pitchHz", "peak", "rms", "pickupDb", "openingDb", "endingDb", "syllablesPerSec", "seconds")
    pairs = {}
    for group in ("blind", "context", "fresh", "dialogue", "confirmation", "unseen"):
        aligned = list(zip(*(records[v][group] for v in PAIR), strict=True))
        selected = [i for i, pair in enumerate(aligned) if all(row["ok"] for row in pair)]
        metrics = pairs[group] = {"included": len(selected), "total": len(aligned)}
        for version in PAIR:
            measurements = []
            for index in selected:
                row = records[version][group][index]
                file = final / group / VERSIONS[version][0] / f"{index:02}.wav"
                wave = read_wav(file)
                values = signal(wave)
                values.update(pitchHz=soft_hz(wave), openingDb=row["segments"][0]["edgesDb"][0],
                              endingDb=row["segments"][-1]["edgesDb"][1], syllablesPerSec=row["syllablesPerSec"])
                row["measurements"] = values
                measurements.append(values)
            metrics[version] = {field: dist(r[field] for r in measurements if r[field] is not None) for field in fields}
    return pairs


def variants(trials, final, voice, archive):
    result = {}
    for key in ("fixed", "live", "joined", "comma"):
        group = [r for r in trials if r["kind"] == key]
        usable = [r for r in group if r["ok"]]
        if tuple(r["mood"] for r in group) != STYLES:
            raise ValueError("Missing handoff")
        expected = HANDOFF.replace("嗯。", "嗯，", 1) if key == "comma" else HANDOFF
        if any(r["voice"] != voice or r["line"] != expected for r in group):
            raise ValueError("Unexpected script")
        for row in usable:
            name = f"handoffs/{voice}/{row['mood']}-{key}.wav"
            row["audio"] = preserve_wave(archive, final / name, name)
        result[key] = {"usable": len(usable), "firstPass": sum(r["firstPass"] for r in group),
                       "firstMs": dist(1000 * r["first"] for r in usable),
                       "extraWaitMs": dist(r["estimatedWaitMs"] for r in usable),
                       "absStepDb": dist(abs(r["stepDb"]) for r in usable if "stepDb" in r)}
    return result


def preview_trials(final, archive):
    from intake_preview import SEEDS
    rows = read(final / "preview/preview.json")
    names = ["r8", "r9", *(f"{kind}-{n}" for n in SEEDS for kind in ("period", "comma", "split"))]
    for row, name in zip(rows, names, strict=True):
        if row["name"] != name:
            raise ValueError("Unexpected preview")
        if row["ok"]:
            path = f"preview/{name}.wav"
            saved = preserve_wave(archive, final / path, path)
            if row["sha256"] != saved["sha256"]:
                raise ValueError("Changed preview")
    return rows


def compile_runs(work, final, destination, archive, *, current_only=False):
    data = {"scripts": {}, "mixed": {}, "firstRehearsal": {}, "dialogues": {}}
    overview, data["labels"] = training(work)
    result = {
        "source": "synthetic only, no chat model, no external service, no human listener or physical device",
        "release": {"name": R9.NEW, "base": R9.START, "target": R9.TARGET, "adapter": R9.ADAPTER,
                    "codes": R9.FRAMES, "audio": R9.AUDIO, "manifest": R9.MODEL, "clips": R9.CLIPS,
                    "package": signature(work / "r9.delta"), "packageBytes": (work / "r9.delta").stat().st_size},
        "training": overview, "tests": {}, "firstRehearsal": {}, "voices": {},
        "listenerPreference": None, "phone": None, "bluetooth": None,
    }
    data["levels"] = read(work / "levels.json")
    result["levels"] = level_stats(data["levels"])
    data["handoffs"] = read(final / "handoffs.json")
    result["preview"] = preview_trials(final, archive)
    data["benchmark"] = read(final / "benchmark.json")
    data["probes"] = {key: read(work / f"{key}.json") for key in ("probe", "short-probe", "edge-probe", "weak-probe")}
    result["probes"] = {k: {"rows": len(r), "attempts": sum(len(t["trials"]) for t in r)}
                        for k, r in data["probes"].items()}
    early = () if current_only else (
        ("initialWeights", work / "first", ("pilot", "ordinary", "challenge", "followup")),
        ("beforeShortCalibration", work, GROUPS[:-2]),
        ("afterShortCalibration", work / "rechecked", ("fresh", "dialogue", "ordinary")),
    )
    for label, folder, groups in early:
        result["firstRehearsal"][label], data["firstRehearsal"][label] = {}, {}
        for group in groups:
            report, records = transcript(folder, group, "r9", archive, label)
            result["firstRehearsal"][label][group] = report
            data["firstRehearsal"][label][group] = records

    for voice in PAIR:
        scores = result["tests"][voice] = {}
        data["scripts"][voice] = {}
        for group in GROUPS:
            report, records = transcript(final, group, voice, archive)
            scores[group] = report
            data["scripts"][voice][group] = records

        trace = read(final / "mixed" / voice / "mixed.json")
        data["mixed"][voice] = trace["rows"]
        bench = [r for r in data["benchmark"] if r["version"] == voice]
        if len(bench) != 10 or trace["voice"] != voice:
            raise ValueError("Incomplete reader comparison")
        current = result["voices"][voice] = {
            "mixed": mixed(trace),
            "handoff": variants(data["handoffs"][voice], final, voice, archive),
            "processMs": {k: dist(r[k]["milliseconds"] for r in bench) for k in ("cold", "warm", "fixed")},
        }
        repeat = final / "retest" / voice / "retested.json"
        if repeat.exists():
            retries = read(repeat)
            if [r["turn"] for r in retries] != [i for i, _ in current["mixed"]["blocked"]]:
                raise ValueError("Missing retest")
            for row in retries:
                if row["ok"]:
                    path = f"retest/{voice}/{row['turn']}.wav"
                    row["audio"] = preserve_wave(archive, final / path, path)
            current["retested"] = retries
        turns = data["dialogues"][voice] = read(final / "dialogues" / voice / "turns.json")["turns"]
        for (prompt, style, reply), turn in zip(script(), turns, strict=True):
            if (turn["input"], turn["mood"], turn["text"]) != (prompt, style, reply):
                raise ValueError("Unexpected dialogue")
        current["offlineTurns"] = {"n": len(turns), "ok": sum(t["ok"] for t in turns),
                                   "transcriptEdits": sum(t["requiredCorrection"] for t in turns),
                                   "interruption": turns[6]["interruption"]}
        for mode in ("live", "cut"):
            file = f"{mode}-{voice}.json"
            trial = read(final / file)
            current[mode] = web(trial, voice, cuts=mode == "cut")
            write(destination / ("intake-" + file), trial)
            archive.write(final / file, f"browser/{file}")

    result["matched"] = paired_levels(final, data["scripts"])
    common = min(len(rows) for rows in data["mixed"].values())
    result["samePrefix"] = {v: mixed_stats({"rows": rows[:common]}) for v, rows in data["mixed"].items()}
    for mode in ("switch", "handoff", "latency"):
        result[mode] = read(final / f"{mode}.json")
    if [r["version"] for r in result["switch"]] != [f"r{i}" for i in range(3, 10)] + ["r3"]:
        raise ValueError("All installed versions must be exercised")
    if not current_only:
        initial = read(work / "mixed/r9/mixed.json")
        if initial["rows"] != data["mixed"]["r9"]:
            raise ValueError("Do not overwrite the original pressure measurement")
        result["voices"]["r9"]["mixed"]["stage"] = "before final short and long soft-voice retry ordering, concurrent CPU load"
        result["initialWeb"], data["initialWeb"] = {}, {}
        for mode in ("live", "cut"):
            trial = read(work / f"{mode}-r8.json")
            data["initialWeb"][mode] = trial
            result["initialWeb"][mode] = web(trial, "r8", cuts=mode == "cut")
    story = final / "story/r9/trace.json"
    if story.exists():
        trace = data["story"] = read(story)
        result["story"] = trace["summary"] | {"elapsedSeconds": trace["elapsedSeconds"]}
    return result, data


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path)
    cli.add_argument("final", type=Path)
    cli.add_argument("destination", type=Path)
    cli.add_argument("archive", type=Path)
    cli.add_argument("--current-only", action="store_true", help="Omit historical attempts from a clean rerun")
    args = cli.parse_args()
    args.destination.mkdir(exist_ok=True, parents=True)
    args.archive.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(args.archive, "x", compression=ZIP_DEFLATED, compresslevel=1) as archive:
        report, detail = compile_runs(args.work, args.final, args.destination, archive, current_only=args.current_only)
        write(args.destination / "intake-reads.json", detail, compact=True)
        archive.write(args.destination / "intake-reads.json", "intake-reads.json")
    report["archive"] = {"sha256": signature(args.archive), "bytes": args.archive.stat().st_size}
    write(args.destination / "intake.json", report)
    print("compiled", report["archive"])
