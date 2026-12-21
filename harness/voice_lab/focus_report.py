"""Cross-check a local R7 study and export the measurements, including blocked utterances."""
from __future__ import annotations

from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from statistics import median
import json
import re

import numpy as np

from breath_report import checks, counts, load
from cadence import script
from distribute_sixth import R7, signature
from intonation import describe
from marathon import BOOK, paragraphs, summary as endurance
from synthesize import SEVENTH, annotated, key, partition
from voice_guard import matches


def require(condition, note):
    if not condition:
        raise ValueError(note)


def training(work):
    totals, rejected = Counter(), []
    for index, (_, text, _) in enumerate(annotated(SEVENTH)):
        split = partition(SEVENTH, index)
        location = work / "frozen" / (key(text)+".npz")
        if not location.is_file():
            rejected.append(index)
            continue
        with np.load(location, allow_pickle=False) as row:
            n = len(row["frames"])
            require(str(row["split"]) == split and len(row["focus"]) == n, "Frozen split or focus mismatch")
            totals[split] += 1
            totals[split+"Frames"] += n
            totals[split+"Marked"] += int((row["focus"] >= .5).sum())
    result = dict(source=signature(SEVENTH), counts=dict(totals), rejected=rejected,
                  heads=load(work/"training.json"), dev=load(work/"evaluation-dev.json"),
                  selectedGain=R7.GAIN, check=load(work/"evaluation-check.json"))
    if (work/"encode.log").is_file():
        skipped = re.findall(r"skip (\d+) (alignment|transcript)", (work/"encode.log").read_text(encoding="utf8"))
        if sorted(int(i) for i, reason in skipped) == rejected:
            result["reasons"] = dict(Counter(reason for i, reason in skipped))
    require([row["gain"] for row in result["check"]] == [0, R7.GAIN], "Holdout gain")
    pilots = {}
    for strength in (45, 65, 80):
        source = work / f"gain{strength}/dev/combined/audit.json"
        if source.is_file():
            rows = load(source)
            require([(r["mood"], r["line"]) for r in rows] == list(script("dev")), "Pilot data")
            pilots[str(strength/100)] = dict(weights=rows[0]["weights"], passed=sum(r["ok"] for r in rows),
                                             firstPass=sum(r["firstPass"] for r in rows),
                                             blocked=[i for i, r in enumerate(rows) if not r["ok"]])
    if pilots:
        require(pilots[str(R7.GAIN)]["weights"] == R7.TARGET, "Pilot weights differ from the release")
        result["pilots"] = pilots
    return result


def openings(work):
    def compact(rows):
        return dict(total=len(rows), passed=sum(r["ok"] for r in rows),
                    medianStartDb=round(median(r["edgesDb"][0] for r in rows if r["ok"]), 3))
    results = {}
    for trial in ("silent", "alternate", "follow"):
        source = work/trial/"read.json"
        if not source.is_file():
            continue
        rows = load(source)
        key = "seed" if trial == "follow" else "mood"
        results[trial] = dict(overall=compact(rows), by=key, groups={
            str(name): compact([r for r in rows if r[key] == name]) for name in sorted({r[key] for r in rows})})
    return results


def describe_reads(rows, dictionary, seventh):
    stats = counts(rows, dictionary)
    # The last read after a split is a full-waveform scan too, not a pause-only recheck.
    stats["extraScans"] = stats.pop("extraPauseChecks", 0)
    accepted = [(part, attempts[-1]) for row in rows if row["ok"]
                for part, attempts in zip(row["parts"], row["reads"], strict=True) if attempts]
    stats["includingLexical"] = sum(matches(text, heard, dictionary, complete=True, lexical=seventh)
                                    for text, heard in accepted)
    stats["longestFirstMs"] = round(max((r["first"] for r in rows if r["ok"]), default=0)*1000)
    stats["longestInternalGapMs"] = max((s["gap"] for r in rows if r["ok"] for s in r["segments"]), default=0)
    return dict(describe(rows), readback=stats)


def comparison(work, group, dictionary):
    lines = script(group)
    samples = [dict(index=i, mood=mood, line=line) for i, (mood, line) in enumerate(lines)]
    stats = {}
    for name, folder, expected in (("r6", "baseline", R7.START), ("r7", "combined", R7.TARGET)):
        first = work/group/folder
        repeated = work/("final-"+group)/folder
        previous = name + ("BeforePacing" if group in ("dev", "long") else "BeforeRepair")
        tries = [(name, first)]
        if name == "r7" and repeated.exists():
            tries = [(previous, first), (name, repeated)]
        for label, base in tries:
            audit = load(base/"audit.json")
            for sample, row, scans in zip(samples, audit, checks(audit), strict=True):
                require((row["weights"], row["line"], row["mood"]) == (expected, sample["line"], sample["mood"]),
                        "Wrong release, text or mood")
                record = {k: row[k] for k in ("parts", "reads", "ok", "firstPass", "segments")}
                record["scans"] = scans
                ident = f'{sample["index"]:02}'
                if row["ok"]:
                    record["digest"] = signature(base/(ident+".wav"))
                elif group == "blind":
                    extra = work/"extra"/folder
                    take = load(extra/(ident+".json"))
                    require(take["weights"] == expected and take["line"] == row["line"] and take["takes"][-1]["ok"],
                            "Unexpected supplementary take")
                    record["supplement"] = take["takes"]
                    record["supplementDigest"] = signature(extra/(ident+".wav"))
                if (label == name and len(tries) == 2 and
                        all(record[key] == sample[previous][key] for key in ("parts", "reads", "ok"))):
                    old = sample.pop(previous)
                    if old.get("digest") != record.get("digest"):
                        record["beforeDigest"] = old["digest"]
                sample[label] = record
            stats[label] = describe_reads(audit, dictionary, name == "r7")
            if label == name and group == "blind":
                stats[label]["byMood"] = {m: describe([r for r in audit if r["mood"] == m])
                                          for m in sorted({r["mood"] for r in audit})}
    return stats, samples


def continuous(work):
    overview, details = {}, {}
    for version in ("r6", "r7"):
        initial = work/"marathon"/version/"trace.json"
        later = work/"final-marathon"/version/"trace.json"
        tries = [(version+"BeforeRepair", initial), (version, later)] if later.exists() else [(version, initial)]
        paced = work/"paced"/version/"trace.json"
        if paced.exists():
            tries[-1] = (version+"BeforePacing", tries[-1][1])
            tries.append((version, paced))
        for label, path in tries:
            trace = load(path)
            rows = trace.pop("rows")
            require(trace["voice"] == version and trace["source"] == signature(BOOK), "Wrong long reading")
            expected = list(range(1, len(list(paragraphs())) + 1))
            require([r["paragraph"] for r in rows if r["part"] == 1] == expected and
                    [r["paragraph"] for r in rows if not r["ok"] or not r["more"]] == expected,
                    "The long reading has not finished")
            stats = trace.pop("summary")
            require(json.loads(json.dumps(endurance(rows))) == stats, "Inconsistent endurance totals")
            # Include interruptions at chapter boundaries above. Also show joins within surviving paragraphs.
            gaps = [r["extraMs"] for r in rows if r["ok"] and r["part"] > 1]
            stats.update(inParagraphJoins=len(gaps), inParagraphOver100ms=sum(t > 100 for t in gaps),
                         worstInParagraphMs=max(gaps, default=0))
            overview[label] = dict(trace, **stats)
            details[label] = [{k: v for k, v in r.items() if k != "memory"} for r in rows]
    return overview, details


def report(root, work, output):
    for version in (R7.OLD, R7.NEW):
        R7.verify_model(root/version)
    R7.audio_files(root/R7.NEW)
    dictionary = load(root/R7.NEW/"model/pinyin.json")
    release = dict(base=R7.START, target=R7.TARGET, adapter=R7.ADAPTER, frames=R7.FRAMES,
                   audio=R7.AUDIO, clipsIncludingPreview=R7.CLIPS, deltaBytes=(work/"r7.delta").stat().st_size,
                   deltaSha256=signature(work/"r7.delta"))
    result = dict(training=training(work), release=release, openings=openings(work))
    reads = {"notes": [
        "Synthetic scripts only. No recording, user message, production session or user votes.",
        "Indices start at zero except in the continuous reading, where paragraph and part numbers start at one.",
        "Reads include failed generation attempts. Empty lists denote approved public clips. Null means no waveform.",
        "Scans include original-pause rechecks. For split recovery the last scan is the check of the combined audio.",
        "BeforeRepair keeps the earlier failures. Repeated items are regressions, not additional unseen data.",
        "Any offline supplement used for blind comparison does not turn a blocked production item into a pass.",
        "Estimated waits exclude network and playback. Continuous uses a real-time clock, one worker and no device."]}
    for group in ("dev", "blind", "long", "names", "followup", "initials"):
        stats, rows = comparison(work, group, dictionary)
        result[group] = stats
        if group != "dev":
            reads[group] = rows
    result["continuous"], reads["continuous"] = continuous(work)
    latency = load(work/"times.json")
    serial = load(work/"serial.json")[0]
    switches = load(work/"switch.json")
    require([v["version"] for v in switches] == ["r3", "r4", "r5", "r6", "r7", "r3"] and
            all(v["previousExited"] for v in switches), "Lost voice switch")
    require([v["digest"] for v in latency[1]["warm"]] == [v["digest"] for v in serial["warm"]],
            "Serial output mismatch")
    result["worker"] = dict(installed=latency, serial=serial, switch=switches,
                            handoff={"r6": load(work/"handoff6.json"), "r7": load(work/"handoff.json")})
    for version in ("6", "7"):
        result["demoR"+version] = {kind: describe(load(work/("dialog"+version)/(kind+".json")))
                                    for kind in ("dialogue", "reading", "expressions")}
    output.mkdir(exist_ok=True, parents=True)
    for filename, values in (("focus.json", result), ("focus-reads.json", reads)):
        target = output/filename
        target.write_text(json.dumps(values, ensure_ascii=False, indent=1)+"\n", encoding="utf8")
        print(filename, signature(target))


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    for arg in ("root", "work", "output"):
        cli.add_argument(arg, type=Path)
    report(**vars(cli.parse_args()))
