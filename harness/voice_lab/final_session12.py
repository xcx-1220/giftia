"""复核轻汀混合长测。只读虚构台本的计时与数字摘要，全程不需要语音引擎。"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
import json
from math import ceil
from pathlib import Path
from statistics import median
from exchange_session import cycle, summary

ROOT = Path(__file__).resolve().parents[1] / "evaluation/twelfth/completion/voice"


def distribution(values):
    seq = sorted(values)
    return dict(n=len(seq), median=round(median(seq), 3), p90=seq[ceil(.9 * len(seq)) - 1], maximum=max(seq))


def inspect(trace, *, complete):
    rows = trace["rows"]
    schedule = list(cycle())
    assert trace["voice"] == "r9" and trace["minimumSeconds"] == 1800
    assert trace["summary"] == summary(trace)
    assert (trace["elapsedSeconds"] >= 1800) == complete
    if complete:
        assert len(rows) >= 2 * len(schedule)
    repeated = defaultdict(list)
    parts, stops = [], []
    for i, row in enumerate(rows):
        pos = i % len(schedule)
        kind, (mood, _) = schedule[pos]
        assert (kind, mood) == (row["kind"], row["mood"])
        assert row["ok"] and row["segments"] and (kind == "interrupted") == ("interruption" in row)
        if kind == "interrupted":
            cut = row["interruption"]
            assert cut["refusedLateRead"] and cut["stopped"] and not (cut["active"] and cut["discardedReadyBuffer"])
            assert rows[i + 1]["kind"] == "resume" and rows[i + 1]["ok"]
            stops.append(cut)
        for n, p in enumerate(row["segments"], 1):
            assert p["part"] == n and p["ok"] and p["audioMs"] > 0 and len(p["pcmSha256"]) == 64
            assert p["more"] == (kind == "interrupted" or n < len(row["segments"]))
            assert p["playedMs"] == (520 if kind == "interrupted" else p["audioMs"])
            parts.append(p)
            if kind != "interrupted":
                repeated[pos, n, p["text"]].append(p)
    groups = [g for g in repeated.values() if len(g) > 1]
    return dict(durationSeconds=trace["elapsedSeconds"], cycleLength=len(schedule), completeCycles=len(rows)//len(schedule),
                **trace["summary"], workerReplacements=trace["workerReplacements"], memory=trace["memory"],
                kinds=Counter(r["kind"] for r in rows), lateReadRefused=len(stops),
                signalMs=distribution(s["signalMs"] for s in stops), drainedMs=distribution(s["drainedMs"] for s in stops),
                dynamicMs=distribution(p["generationMs"] for p in parts if not p["fixed"]),
                waitsMs=distribution(p["extraMs"] for p in parts if p["part"] > 1),
                repeats=len(groups), changedSamples=sum(len({p["pcmSha256"] for p in g}) > 1 for g in groups),
                maxDurationDifferenceMs=max((max(p["audioMs"] for p in g)-min(p["audioMs"] for p in g) for g in groups), default=None))


def compare(pilot, interrupted, final):
    a = inspect(interrupted, complete=False)
    b = inspect(final, complete=True)
    assert pilot["voice"] == "r9" and pilot["summary"] == json.loads(json.dumps(summary(pilot)))
    problems = []
    for i, row in enumerate(pilot["rows"]):
        if row["ok"]:
            continue
        old = row["segments"][-1]
        matches = []
        for n, rerun in enumerate(final["rows"]):
            if n % b["cycleLength"] != i % b["cycleLength"]:
                continue
            segment = rerun["segments"][old["part"] - 1]
            assert all(old[key] == segment[key] for key in ("text", "part", "style", "more"))
            assert segment["ok"]
            matches.append(dict(turn=n + 1, ms=segment["generationMs"]))
        assert any(m["turn"] == i + 1 for m in matches)
        problems.append(dict(turn=i+1, text=old["text"], failedMs=old["generationMs"], repeated=matches))
    assert [r["turn"] for r in problems] == [108, 131]
    return dict(earlier=pilot["summary"], incomplete=a, final=b, retested=problems,
                realSpeakerMs=None, bluetoothMs=None, humanVotes=None)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--import-traces", type=Path, nargs=3, metavar=("EARLIER", "INTERRUPTED", "FULL"))
    cli.add_argument("--out", type=Path, default=ROOT)
    ns = cli.parse_args()
    output = ns.out / "report.json"
    archive = ns.out / "synthetic.json.gz"
    if ns.import_traces:
        traces = [json.loads(p.read_bytes()) for p in ns.import_traces]
        data = compare(*traces)
        ns.out.mkdir(parents=True, exist_ok=True)
        if output.exists() or archive.exists():
            cli.error("Use a new output directory")
        packed = json.dumps(traces, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
        archive.write_bytes(gzip.compress(packed, mtime=0))
        output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8", newline="\n")
    else:
        data = compare(*json.loads(gzip.decompress(archive.read_bytes())))
        assert data == json.loads(output.read_bytes())
    print(data["final"]["ok"], data["final"]["lateReadRefused"], data["final"]["changedSamples"], data["retested"])


if __name__ == "__main__":
    main()
