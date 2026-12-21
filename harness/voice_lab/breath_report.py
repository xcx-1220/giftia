"""Summarise the frozen R5/R6 comparison. Read only the synthetic records from the voice study."""
from __future__ import annotations

from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from statistics import median
import json

import numpy as np

from breath import script
from distribute_sixth import (ADAPTER, AUDIO, CLIPS, FRAMES, GAIN, START, TARGET, OLD, NEW, signature,
                              audio_files, verify_model)
from intonation import describe
from synthesize import SIXTH, examples, key, partition
from voice_guard import CHARS, SOFT, matches


def load(path):
    return json.loads(path.read_bytes())


def checks(rows):
    """One synthesis may be checked twice, the second time with its original pauses."""
    out = []
    for row in rows:
        trials = []
        for parts, takes in zip(row["reads"], row["takes"], strict=True):
            trials.append([take.get("checks", [heard]) for heard, take in zip(parts, takes, strict=True)])
        out.append(trials)
    return out


def counts(rows, dictionary):
    totals = Counter()
    accepted = []
    runs = checks(rows)
    for row, trials in zip(rows, runs, strict=True):
        totals["firstScan"] += int(row["firstPass"] and all(not t or len(t[0]) == 1 for t in trials))
        for i, attempts in enumerate(trials):
            totals["extraSynthesis"] += max(0, len(attempts) - 1)
            totals["extraPauseChecks"] += sum(len(a)-1 for a in attempts)
            totals["noWaveform"] += sum(a == [None] for a in attempts)
            if row["ok"]:
                if attempts:
                    accepted.append((row["parts"][i], attempts[-1][-1]))
                else:
                    totals["preverifiedClips"] += 1
    totals.update(dynamicDelivered=len(accepted), exact=0, fewerChars=0, fewerNonSoft=0, completePinyin=0,
                  preverifiedClips=0, noWaveform=0)
    for text, heard in accepted:
        wanted, found = CHARS.findall(text), CHARS.findall(heard)
        totals["exact"] += int(wanted == found)
        totals["fewerChars"] += int(len(found) < len(wanted))
        totals["fewerNonSoft"] += int(sum(c not in SOFT for c in found) < sum(c not in SOFT for c in wanted))
        totals["completePinyin"] += int(matches(text, heard, dictionary, complete=True))
    return dict(totals)


def comparison(work, group, dictionary):
    lines = script(group)
    rows = [dict(index=i, mood=m, line=line) for i, (m, line) in enumerate(lines)]
    stats = {}
    for version, name, expected in (("r5", "baseline", START), ("r6", "combined", TARGET)):
        location = work / group / name
        if group == "dev" and version == "r6" and (work / "finaldev" / name).exists():
            location = work / "finaldev" / name
        if group == "long" and version == "r6" and (work / "longfinal" / name).exists():
            location = work / "longfinal" / name
        audit = load(location / "audit.json")
        for item, src, trial in zip(rows, audit, checks(audit), strict=True):
            if (src["weights"], src["line"], src["mood"]) != (expected, item["line"], item["mood"]):
                raise ValueError("Unexpected release or script")
            log = {field: src[field] for field in ("parts", "reads", "ok", "firstPass", "segments")}
            log["scans"] = trial
            item[version] = log
            if src["ok"]:
                log["digest"] = signature(location / f"{item['index']:02}.wav")
            elif group == "blind":
                take = load(work / "extra" / name / f"{item['index']:02}.json")
                if take["weights"] != expected or take["line"] != item["line"] or not take["takes"][-1]["ok"]:
                    raise ValueError("Unexpected supplementary take")
                log["supplement"] = take["takes"]
        stats[version] = dict(describe(audit), readback=counts(audit, dictionary))
        if group == "blind":
            stats[version]["byMood"] = {m: describe([r for r in audit if r["mood"] == m])
                                       for m in sorted({r["mood"] for r in audit})}
    return stats, rows


def report(root, work, output):
    for package in (OLD, NEW):
        verify_model(root / package)
    audio_files(root / NEW)
    dictionary = load(root / NEW / "model/pinyin.json")
    train, rejected = Counter(), []
    for i, (_, line) in enumerate(examples(SIXTH)):
        path = work / "frozen" / (key(line) + ".npz")
        if not path.is_file():
            rejected.append(i)
            continue
        part = partition(SIXTH, i)
        with np.load(path, allow_pickle=False) as record:
            if str(record["split"]) != part:
                raise ValueError("Split mismatch")
            train[part] += 1
            train[part+"Frames"] += len(record["frames"])
    training = dict(source="384 original synthetic lines; no dialogue, recordings or user activity.",
                    counts=dict(train), rejected=rejected, heads=load(work / "training.json"),
                    dev=load(work / "evaluation-dev.json"), selectedGain=GAIN, check=load(work / "evaluation-check.json"))
    summary = dict(training=training, release=dict(base=START, target=TARGET, adapter=ADAPTER, frames=FRAMES,
                   audio=AUDIO, clips=CLIPS, deltaBytes=(work / "r6.delta").stat().st_size,
                   deltaSha256=signature(work / "r6.delta")))
    for key_name, path in (("pilot", "pilot"), ("weakerGainPilot", "gain45"), ("beforePauseRepair", "dev")):
        early = work / path / "combined" / "audit.json"
        if key_name == "beforePauseRepair" and not (work / "finaldev/combined/audit.json").exists():
            continue
        if early.exists():
            rows = load(early)
            summary[key_name] = dict(total=len(rows), first=sum(r["firstPass"] for r in rows), failures=[
                {k: r[k] for k in ("line", "parts", "reads")} for r in rows if not r["ok"]])
    transcripts = {"notes": [
        "Zero-based entries from the independent R6 script. Shorter transcripts are ASR flags, not a human omission count.",
        "Reads include all acoustic attempts. An empty list denotes a preverified clip, null denotes no waveform.",
        "Scans preserve the first read and any recheck with original pauses. Neither version retries unverified audio in the browser.",
        "Timing is local. Estimated waits assume one-segment prefetch without network delay. Naturalness needs personal listening.",
        "Supplementary offline takes do not change the recorded production pass rates."]}
    for group in ("dev", "blind", "long"):
        result, rows = comparison(work, group, dictionary)
        summary[group] = result
        if group != "dev":
            transcripts[group] = rows
        if group == "long" and (work / "longfinal").exists():
            before = load(work / "long/combined/audit.json")
            summary["beforeComplementRepair"] = describe(before)
            for row, original in zip(rows, before, strict=True):
                if row["r6"]["parts"] != original["parts"]:
                    row["r6BeforeComplementRepair"] = {k: original[k] for k in ("parts", "reads", "ok", "firstPass")}
    latency = load(work / "times.json")
    serial = load(work / "serial.json")[0]
    if [item["digest"] for item in latency[1]["warm"]] != [item["digest"] for item in serial["warm"]]:
        raise ValueError("Serial and overlapped outputs differ")
    summary["worker"] = dict(installed=latency, serialR6=serial,
                             medianStopMs=round(median(s["stopMs"] for s in latency[1]["stops"]), 2))
    for group in ("switch", "handoff"):
        if (work / (group + ".json")).exists():
            summary["worker"][group] = load(work / (group + ".json"))
    output.mkdir(parents=True, exist_ok=True)
    for filename, item in (("breath.json", summary), ("breath-reads.json", transcripts)):
        (output / filename).write_text(json.dumps(item, ensure_ascii=False, indent=1)+"\n", encoding="utf8")
        print(filename, signature(output / filename))


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    for arg in ("root", "work", "output"):
        cli.add_argument(arg, type=Path)
    report(**vars(cli.parse_args()))
