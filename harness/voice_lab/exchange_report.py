"""Compile measurements only from the fixed R7/R8 scripts. No server or conversation is read."""

from __future__ import annotations

import json
import re
import sys
from argparse import ArgumentParser
from collections import Counter
from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
from statistics import median
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from distribute_sixth import R7, R8, signature
from exchange_session import script
from exchange_session import summary as mixed_summary
from listening_eighth import scripts
from marathon import summary as story_summary
from pickup_probe import LINES, VARIANTS
from synthesize import EIGHTH, examples, key, partition
from voice_lab.eighth_words import prompts

GROUPS = ("pilot", "ordinary", "public", "blind", "challenge", "recheck", "followup")
VERSIONS = {"r7": ("baseline", R7), "r8": ("combined", R8)}


def read(path):
    return json.loads(path.read_bytes())


def recorded(path, key, archive):
    data = path.read_bytes()
    if not 44 < len(data) < 600000 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("Invalid archived readback")
    if archive is not None:
        archive.writestr(key, data)
    return {"file": key, "sha256": sha256(data).hexdigest()}


def onset_probe(base, archive):
    rows = []
    log = (base / "ltest.log").read_text("utf8").splitlines()
    expected = [(i, text, seed, mark) for i, text in enumerate(LINES) for seed, mark in VARIANTS]
    for (i, text, seed, mark), line in zip(expected, log, strict=True):
        index, variant, status, reference, *heard = line.split(maxsplit=4)
        if (i, text, seed) != (int(index), reference, int(variant)) or status not in ("True", "False"):
            raise ValueError("Unexpected soft onset trial")
        row = {"text": text, "seed": seed, "prefix": mark, "ok": status == "True"}
        if heard:
            name = f"{i}-{seed}.wav"
            row["heard"] = heard[0]
            row.update(recorded(base / "ltest" / name, f"soft-onset/{name}", archive))
        rows.append(row)
    return rows


def records(base, version, group, archive):
    name, release = VERSIONS[version]
    folder = base / group / name
    rows = read(folder / "audit.json")
    report = read(folder / "summary.json")
    fixed = []
    if group == "repair":
        # Retain the failed first dialogue and supplementary story diagnoses before the /l/ retry.
        rubric = (
            *scripts("recheck"),
            ("calm", "铜管也跟着响了。可那声音很短，"),
            ("calm", "两种我都试过了，您想听听看吗？"),
        )
    else:
        rubric = scripts(group)
    for i, (item, row) in enumerate(zip(rubric, rows, strict=True)):
        if item != (row["mood"], row["line"]) or row["weights"] != release.TARGET:
            raise ValueError("Incorrect script or release")
        if row["ok"]:
            row["audioSha256"] = signature(folder / f"{i:02d}.wav")
            if all(p["fixed"] for p in row["segments"]):
                fixed.append(row["first"])
        inspected = []
        for p, part in enumerate(row["takes"], 1):
            for n, take in enumerate(part, 1):
                for check, heard in enumerate(take.get("checks", []), 1):
                    wav = f"{i:02d}-{p}-{n}-{check}.wav"
                    entry = recorded(folder / "attempts" / wav, f"{group}/{version}/{wav}", archive)
                    entry["heard"] = heard
                    inspected.append(entry)
        row["readback"] = inspected
    if report["total"] != len(rows) or report["usable"] != sum(r["ok"] for r in rows):
        raise ValueError("Partial report")
    report["wholeFixed"] = len(fixed)
    report["wholeFixedMedianMs"] = round(1000 * median(fixed), 2) if fixed else None
    report["fixedParts"] = sum(p["fixed"] for row in rows for p in row["segments"])
    report["readbackWaves"] = sum(len(row["readback"]) for row in rows)
    return report, rows


def run_stats(base, version, *, replay=False):
    folder = (base / "replay" if replay else base) / "dialogues" / version
    report = read(folder / "turns.json")
    r = report["turns"]
    for i, ((prompt, style, reply), line) in enumerate(zip(script(), r, strict=True)):
        if (line["input"], line["mood"], line["text"]) != (prompt, style, reply):
            raise ValueError("Unknown dialogue")
        if line["ok"]:
            line["sha256"] = signature(folder / f"{i:02d}.wav")
    if not r[6].get("interruption", {}).get("refusedLateRead"):
        raise ValueError("The stopped read was not checked")

    def first(turn):
        return turn["segments"][0]["playheadMs"]

    latencies = [round(first(t) - t["inputEndMs"], 2) for t in r if t["ok"]]
    signal = r[6]["segments"][0]["playheadEndMs"]
    stats = {
        "turns": len(r),
        "complete": sum(b["ok"] for b in r),
        "asrCorrections": sum(b["requiredCorrection"] for b in r),
        "medianAsrMs": round(median(t["asrDoneMs"] - t["inputEndMs"] for t in r), 2),
        "medianInputEndToPlayheadMs": round(median(latencies), 2),
        "inputEndToPlayheadMs": latencies,
        "interruption": r[6]["interruption"],
        "stopToNextPlayheadMs": round(first(r[7]) - signal, 2) if r[7]["ok"] else None,
        "interruptionInputEndToPlayheadMs": round(first(r[7]) - r[7]["inputEndMs"], 2) if r[7]["ok"] else None,
    }
    return stats, report


def training(base):
    split = {}
    skipped = []
    for index, (style, text) in enumerate(examples(EIGHTH)):
        p = base / "frozen" / (key(text) + ".npz")
        if not p.exists():
            skipped.append(index)
            continue
        group = partition(EIGHTH, index)
        with np.load(p, allow_pickle=False) as row:
            if str(row["split"]) != group:
                raise ValueError("Unexpected acoustic split")
            split.setdefault(group, Counter()).update(
                {
                    "rows": 1,
                    "frames": len(row["frames"]),
                    "stressFrames": int((row["focus"] >= 0.5).sum()),
                    "pickupFrames": int((row["returns"] >= 0.5).sum()),
                    "softRows": int(style in ("shy", "quiet", "tender")),
                    "shortRows": int(len(row["frames"]) <= 25),
                }
            )
    skipped_log = {}
    for line in (base / "encode.log").read_text("utf8").splitlines():
        m = re.fullmatch(r"skip (\d+) (alignment|onset|transcript)", line)
        if m:
            skipped_log[int(m[1])] = m[2]
    if sorted(skipped_log) != skipped:
        raise ValueError("Teacher omissions do not match")
    return {
        "sourceSha256": signature(EIGHTH),
        "split": split,
        "skipped": skipped_log,
        "reasons": Counter(skipped_log.values()),
        "gain": R8.GAIN,
        "heads": read(base / "training.json"),
        "dev": read(base / "evaluation-dev.json"),
        "check": read(base / "evaluation-check.json"),
    }


def collect(base, destination, *, archive=None, replay=False):
    archive_zip = ZipFile(archive, "x", compression=ZIP_DEFLATED, compresslevel=4) if archive else nullcontext()
    clips = list(prompts())
    report = {
        "source": "original synthetic voice scripts, offline, no account or physical microphone",
        "humanVotes": 0,
        "training": training(base),
        "release": {
            "id": R8.NEW,
            "baseWeights": R8.START,
            "weights": R8.TARGET,
            "adapter": R8.ADAPTER,
            "publicFrames": R8.FRAMES,
            "publicPcm": R8.AUDIO,
            "clips": len(clips) - 1,
            "wholeTexts": len({t for _, t, _ in clips}) - 1,
            "delta": signature(base / "r8.delta"),
            "bytes": (base / "r8.delta").stat().st_size,
        },
        "levels": read(base / "levels.json"),
        "envelope": read(base / "envelope.json"),
    }
    detail = {}
    report["readings"] = {}
    report["dialogues"] = {}
    report["story"] = {}
    report["mixed"] = {}
    with archive_zip as z:
        if (base / "ltest.log").exists():
            report["onsetProbe"] = onset_probe(base, z)
        for v in VERSIONS:
            readings = report["readings"][v] = {}
            bank = detail[v] = {}
            for group in GROUPS:
                readings[group], bank[group] = records(base, v, group, z)
            report["dialogues"][v], bank["dialogues"] = run_stats(base, v, replay=v == "r8" and replay)
            if replay and v == "r8":
                report["dialogues"]["r8Before"], bank["dialoguesBefore"] = run_stats(base, v)
                readings["repair"], bank["repair"] = records(base, v, "repair", z)
            story = read(base / "story" / v / "trace.json")
            if story["voice"] != v or json.loads(json.dumps(story_summary(story["rows"]))) != story["summary"]:
                raise ValueError("Invalid long reading")
            bank["story"] = story.pop("rows")
            report["story"][v] = story
            session = read(base / "mixed" / v / "mixed.json")
            if (
                session["voice"] != v
                or session["elapsedSeconds"] < 1800
                or not session["rows"]
                or session["rows"][-1]["kind"] == "interrupted"
                or json.loads(json.dumps(mixed_summary(session))) != session["summary"]
            ):
                raise ValueError("Mixed session has not completed")
            bank["mixed"] = session.pop("rows")
            stops = [r["interruption"] for r in bank["mixed"] if "interruption" in r]
            if not stops or not all(r["stopped"] and r["refusedLateRead"] for r in stops):
                raise ValueError("A cancelled reply could be revived")
            session["interruptions"] = {
                "active": sum(r["active"] for r in stops),
                "refusedLateRead": sum(r["refusedLateRead"] for r in stops),
                "medianDrainedMs": round(median(r["drainedMs"] for r in stops), 2),
                "maxDrainedMs": max(r["drainedMs"] for r in stops),
            }
            report["mixed"][v] = session
        paired = min(len(detail[v]["mixed"]) for v in VERSIONS)
        if any(
            a["kind"] != b["kind"] or a["mood"] != b["mood"]
            for a, b in zip(detail["r7"]["mixed"][:paired], detail["r8"]["mixed"][:paired], strict=True)
        ):
            raise ValueError("The mixed rehearsal order changed")
        report["pairedMixed"] = {v: mixed_summary({"rows": detail[v]["mixed"][:paired]}) for v in VERSIONS}
        if z is not None:
            z.writestr(
                "index.json",
                json.dumps(
                    {
                        **{
                            v: {g: b for g, b in detail[v].items() if g in (*GROUPS, "repair")}
                            for v in VERSIONS
                        },
                        "onsetProbe": report.get("onsetProbe", []),
                    },
                    ensure_ascii=False,
                    indent=1,
                ).encode("utf8"),
            )
    report["latency"] = {
        k: read(base / (k + ".json")) for k in ("times", "switch", "handoff", "handoff7", "smoke")
    }
    if archive:
        report["readbackArchive"] = {"sha256": signature(archive), "bytes": archive.stat().st_size}
    destination.mkdir(exist_ok=True, parents=True)
    for name, data in (("exchange.json", report), ("exchange-reads.json", detail)):
        path = destination / name
        with path.open("x", encoding="utf8", newline="\n") as f:
            json.dump(
                data,
                f,
                ensure_ascii=False,
                indent=1,
                separators=(",", ": "),
                allow_nan=False,
            )
            f.write("\n")
        print(name, path.stat().st_size, flush=True)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("destination", type=Path)
    cli.add_argument("--replay", action="store_true", help="Retain the original and the corrected R8 dialogues")
    cli.add_argument("--archive", type=Path, help="Optional new offline ZIP of synthetic readback WAVs")
    collect(**vars(cli.parse_args()))
