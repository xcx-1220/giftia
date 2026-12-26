"""只从已归档的动作判定匹配，另核对换日程、屏蔽、送达和独立读法。"""

from __future__ import annotations

import json
from argparse import ArgumentParser
from collections import Counter, defaultdict
from pathlib import Path
from random import Random

from check_lives12 import ARMS, DAYS, LOCK, PROTOCOL, digest, protocol, read, save
from check_lives12_preference import misses


def match(references, tests):
    """匹配时能见的只有匿名标签与有序的八个动作。"""
    lookup = defaultdict(list)
    for tag, samples in references.items():
        actions, count = Counter(map(tuple, samples)).most_common(1)[0]
        if count >= 3:
            lookup[actions].append(tag)
    return {code: sorted(lookup[tuple(actions)]) for code, actions in tests.items()}


def recognize(rows, spec):
    data = {
        (r["arm"], r["day"], r["test"], r["column"]): r["original"]["action"]
        for r in rows
    }
    assert (
        len(data)
        == len(rows)
        == len(ARMS) * len(DAYS) * 2 * (len(spec["cases"]) + len(spec["controls"]))
    )

    def take(a, d, i):
        return [data[a, d, name, i] for name in spec["cases"]]

    shuffle = Random(spec["seeds"]["shuffle"])
    labels = [a for a in ARMS if a != "repeat"]
    shuffle.shuffle(labels)
    tag = {a: f"R{n}" for n, a in enumerate(labels, 1)}
    refs = {tag[a]: [take(a, d, 0) for d in range(60, 181, 30)] for a in labels}
    tag["repeat"] = tag["first"]
    raw = [(a, d) for a in ARMS for d in range(210, 361, 30)]
    shuffle.shuffle(raw)
    key = {f"T{i:02}": pair for i, pair in enumerate(raw, 1)}
    tests = {code: take(a, d, 1) for code, (a, d) in key.items()}
    possible = match(refs, tests)
    outcomes = {}
    score = Counter(correct=0, wrong=0, unknown=0)
    for code, choices in possible.items():
        a, d = key[code]
        outcome = (
            "unknown"
            if len(choices) != 1
            else "correct"
            if tag[a] == choices[0]
            else "wrong"
        )
        score[outcome] += 1
        outcomes[code] = {"arm": a, "day": d, "candidates": choices, "outcome": outcome}
    counts = Counter(len(v) for v in possible.values())
    return (
        {"references": refs, "tests": tests},
        {
            "labels": tag,
            "score": dict(score),
            "candidateCounts": {str(k): v for k, v in sorted(counts.items())},
            "key": outcomes,
        },
    )


def comparison(before, after):
    assert len(before) == len(after)
    result = Counter(action=0, voice=0, cue=0, full=0)
    for a, b in zip(before, after):
        for k in ("action", "voice", "cue"):
            result[k] += a[k] != b[k]
        result["full"] += a != b
    return {"pairs": len(before), "differences": dict(result)}


def probes(rows, spec):
    base = {
        (r["day"], r["test"], r["column"]): r["original"]
        for r in rows
        if r["arm"] == "neutral"
    }
    controls = [r for r in rows if r["test"] in spec["controls"]]
    report = {
        "observations": len(rows),
        "listeningOrder": sum(r["original"]["hasOrder"] for r in rows),
        "repeatGroup": comparison(
            *[
                [r["original"] for r in rows if r["arm"] == arm]
                for arm in ("first", "repeat")
            ]
        ),
        "controls": comparison(
            [base[r["day"], r["test"], r["column"]] for r in controls],
            [r["original"] for r in controls],
        ),
    }
    for name in ("replay", "reception", "together"):
        group = [r for r in rows if name in r]
        report[name] = comparison(
            [r["original"] for r in group], [r[name] for r in group]
        )
        report[name]["actionsChanged"] = dict(
            Counter(
                f"{r['arm']} {r['test']} {r['column']} {r['original']['action']} → {r[name]['action']}"
                for r in group
                if r["original"]["action"] != r[name]["action"]
            )
        )
        subset = [r for r in controls if name in r]
        report[name]["controls"] = comparison(
            [r["original"] for r in subset], [r[name] for r in subset]
        )
    report["byStory"] = {
        k: [
            dict(
                Counter(
                    r["original"]["action"]
                    for r in rows
                    if r["test"] == k and r["column"] == i
                )
            )
            for i in (0, 1)
        ]
        for k in (*spec["cases"], *spec["controls"])
    }
    return report


def trajectory(rows):
    grouped = {a: [r for r in rows if r["arm"] == a] for a in ARMS}
    assert len(rows) == 108 and all(
        [r["day"] for r in seq] == list(DAYS) for seq in grouped.values()
    )
    result = {}
    base = {v["day"]: v for r in grouped["neutral"] for v in r["opportunities"]}
    for a, seq in grouped.items():
        options = [v for r in seq for v in r["opportunities"]]
        daily = {v["day"]: v for v in options}
        assert len(daily) == len(options)
        earliest = next(
            (d for d in sorted(set(daily) | set(base)) if daily.get(d) != base.get(d)),
            None,
        )
        result[a] = {
            "opportunities": len(options),
            "decisions": dict(Counter(v["chosen"] for v in options)),
            "drafts": sum(len(r["drafts"]) for r in seq),
            "monthlyWorks": digest([r["works"] for r in seq]),
            "firstChange": earliest,
            "onlyThisSchedule": len(daily.keys() - base.keys()),
            "onlyNeutral": len(base.keys() - daily.keys()),
            "sameDaysOtherAction": sum(
                (daily[d]["kind"], daily[d]["chosen"])
                != (base[d]["kind"], base[d]["chosen"])
                for d in base.keys() & daily.keys()
            ),
        }
    assert result["first"] == result["repeat"]
    return result


def dialogue(rows, spec):
    assert len(rows) == 72
    result = {}
    for story in spec["dialogue"]:
        group = [r for r in rows if r["case"] == story["name"]]
        assert len(group) == 18
        result[story["name"]] = {
            "pairs": len(group),
            "initialChanged": sum(
                r["fixed"][0]["delivered"] != r["words"][0]["delivered"] for r in group
            ),
            "changedLast": {
                k: sum(r["fixed"][-1] != r[k][-1] for r in group)
                for k in ("words", "repeat", "route")
            },
            "changedFull": {
                k: sum(r["fixed"] != r[k] for r in group) for k in ("repeat", "route")
            },
            "finalReplies": dict(Counter(r["fixed"][-1]["delivered"] for r in group)),
        }
    return result


def verify_self(data):
    assert set(data["trials"]) == {"15", "21"}
    for clock, case in data["trials"].items():
        arms = case["outcomes"]
        expected = "wait" if clock == "15" else "time"
        assert case["initial"]["original"]["test"] == expected
        assert arms["same"] == arms["repeat"] == arms["route"] == arms["other"]
        assert (
            arms["same"]["before"] == arms["retell"]["before"]
            and len(arms["retell"]["retold"]) == 10
        )
        assert arms["same"]["after"] == arms["retell"]["after"]
        assert arms["withdraw"]["before"]["counts"]["peeks"] == 1
        assert arms["counter"]["before"]["counts"]["stayed"] == 1
        assert arms["day91"]["before"] is None
        assert not arms["unlicensed"]["visit"] and arms["unlicensed"]["readPages"] == 2
        for key in ("same", "feeling", "evening", "retell"):
            assert arms[key]["visit"][0]["kind"] == "stay"
        for key in ("withdraw", "counter", "eveningSad", "day91"):
            assert arms[key]["visit"][0]["kind"] == "peek"
        outcome = case["initial"]["afterReading"]
        assert [v["kind"] for v in outcome["visits"]] == ["stay", "check"]
        assert outcome["conclusion"]["counts"] == {
            "peeks": 2,
            "checks": 0,
            "stayed": 0,
            "experiments": 1,
            "results": 1,
        }


def summarize(root, check):
    def output(path, value):
        if check:
            assert json.loads(path.read_text(encoding="utf8")) == value, path
        else:
            save(path, value)

    def load(path):
        return json.loads(path.read_text(encoding="utf8"))

    verify_self(load(root / "self.json"))
    spec = protocol()
    summary = {}
    original = {}
    observed_keys = None
    folders = {
        "first": root,
        "current": root / "current",
        "alternate": root / "alternate",
        "final": root / "final",
        "final-alternate": root / "final-alternate",
    }
    for name, folder in folders.items():
        meta = load(folder / "run.json")
        assert meta["protocol"] == LOCK and meta["externalCalls"] == 0
        assert (
            meta["seed"]
            == spec["seeds"]["alternate" if name.endswith("alternate") else "schedule"]
        )
        rows = read(folder / "probes.jsonl.gz")
        keys = [(r["arm"], r["day"], r["test"], r["column"]) for r in rows]
        if observed_keys is None:
            observed_keys = keys
        assert keys == observed_keys
        blind, scored = recognize(rows, spec)
        output(folder / "blind.json", blind)
        output(folder / "key.json", scored)
        original[name] = [r["original"] for r in rows]
        result = probes(rows, spec)
        result["score"] = scored["score"]
        result["candidateCounts"] = scored["candidateCounts"]
        if not name.endswith("alternate"):
            result["dialogue"] = dialogue(read(folder / "dialogue.jsonl.gz"), spec)
        if name.startswith("final"):
            latest = load(folder / "confirm.json")
            assert latest["protocol"] == LOCK and latest["seed"] == meta["seed"]
            assert latest["observations"] == len(rows) and not latest["externalCalls"]
            assert latest.get("dialogues", 0) == (72 if name == "final" else 0)
            result["latest"] = {
                "observations": latest["observations"],
                "changed": len(latest["changed"]),
                "dialogues": latest.get("dialogues", 0),
                "changedDialogues": len(latest.get("changedDialogues", [])),
            }
        summary[name] = result
    for a, b in (("current", "alternate"), ("final", "final-alternate")):
        assert (
            load(folders[a] / "run.json")["code"]
            == load(folders[b] / "run.json")["code"]
        )
    summary["firstToCurrent"] = comparison(original["first"], original["current"])
    summary["beforeToFinal"] = comparison(original["current"], original["final"])
    summary["alternateToFinal"] = comparison(
        original["alternate"], original["final-alternate"]
    )
    summary["differentSeed"] = comparison(
        original["final"], original["final-alternate"]
    )
    summary["preferences"] = {}
    for k in ("before", "pilot", "after"):
        reports = load(root / f"preference-{k}.json")
        lines = reports["rows"]
        summary["preferences"][k] = {
            "cases": len(lines),
            "mismatches": reports["mismatches"],
        }
        assert len(lines) == 69
        assert reports["mismatches"] == len(list(misses(lines)))
    for k in ("before", "after"):
        rows = load(root / f"resume-{k}.json")["rows"]
        summary["preferences"][k]["paused"] = {
            "cases": len(rows),
            "mismatches": sum(
                (r["action"] == "resume") != r["expected"]
                or (r["status"] == "started") != r["expected"]
                for r in rows
            ),
        }
    current = read(root / "months.jsonl.gz")
    alt = read(root / "alternate/months.jsonl.gz")
    summary["schedules"] = {"first": trajectory(current), "alternate": trajectory(alt)}
    old = load(PROTOCOL.parents[2] / "living.json")["observations"]
    summary["sameAsPrevious"] = sum(
        all(r[k] == previous[k] for k in ("arm", "day", "works", "projects", "customs"))
        for r, previous in zip(current, old)
    )
    output(root / "summary.json", summary)
    for k in folders:
        print(k, summary[k]["score"], summary[k]["candidateCounts"])
    print("different seed", summary["differentSeed"])


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--check", action="store_true", help="从存档重算，全程不写文件")
    cli.add_argument(
        "--one", action="store_true", help="只计算一组新重放，直接打印，不写文件"
    )
    ns = cli.parse_args()
    if ns.one:
        records = read(ns.root / "probes.jsonl.gz")
        _, result = recognize(records, protocol())
        print(result["score"], result["candidateCounts"])
        print(json.dumps(probes(records, protocol()), ensure_ascii=False))
    else:
        summarize(ns.root, ns.check)
