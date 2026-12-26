"""从封存记录复算指标，不连接聊天服务。"""
from argparse import ArgumentParser
from collections import Counter
from math import ceil
from statistics import median
import json

from final_dialogues12 import CASES, CONFIRM, DATA, FRESH, MAX_CALLS, independent, read, save


def grade(path, batches):
    raw = read(DATA / f"{path}.jsonl")
    assert sum(batches.values()) * 2 == len(raw)
    pool = {(r["group"], r["id"], r["way"]): r for r in raw}
    assert len(pool) == len(raw)
    report = {}
    for group, count in batches.items():
        rows = [r for r in raw if r["group"] == group]
        if group != "development":
            for item in independent("independent" if group == "new" else group):
                for way in ("keep", "extra"):
                    row = pool[group, item["id"], way]
                    assert row["raw"] == item["head"] + item[way]
                    assert row["expected"] == (row["raw"] if way == "keep" else item["head"])
        assert Counter(r["way"] for r in rows) == {"keep": count, "extra": count}
        report[group] = {
            "stories": count,
            **{key: sum(r["expected"] == r["reply"] for r in rows if r["way"] == key) for key in ("keep", "extra")},
            "unwantedCuts": [r["id"] for r in rows if r["way"] == "keep" and r["raw"] != r["reply"]],
            "unchanged": sum(r["raw"] == r["reply"] for r in rows),
        }
    return report


def live(name, expected):
    actual = read(DATA / f"{name}.jsonl")
    checks = read(DATA / ("replay.jsonl" if name == "resample" else "replay_confirmation.jsonl"))
    assert len(checks) == len(actual) == expected
    changes = []
    for raw, fixed in zip(actual, checks, strict=True):
        assert raw["scene"] == fixed["scene"] and raw["index"] == fixed["index"]
        assert raw["reply"] == fixed["delivered"] and raw["reply"] and fixed["reply"]
        assert len(raw["requests"]) == raw["calls"] == 1 and not raw.get("error")
        assert raw["requests"][0]["model"] == raw["model"]
        if name == "confirmation":
            assert raw["scene"] in CONFIRM
        if raw["scene"] in CASES:
            assert raw["text"] == CASES[raw["scene"]][raw["index"]]
        if raw["reply"] != fixed["reply"]:
            changes.append([raw["scene"], raw["index"]])
    requests = [r["requests"][0] for r in actual]
    elapsed = sorted(q["duration"] for q in requests)
    if name == "resample":
        assert len([r for r in actual if r["scene"] in FRESH]) == 12
        a, b, c = actual[-3:]
        assert all(r["scene"] == "switch" and "阿棋" not in r["reply"] and "第二稿" in r["reply"] for r in (a, b, c))
        assert "第一稿" in a["reply"] and "第一稿" in b["reply"] and "第一稿" not in c["reply"]
    return dict(calls=len(requests), models=Counter(r["model"] for r in requests),
                tokens=sum(r["usage"]["total_tokens"] for r in requests),
                medianSeconds=round(median(elapsed), 4), p90Seconds=elapsed[ceil(.9 * len(elapsed))-1],
                sameAsRaw=sum(r["reply"] == r["raw"] for r in actual), offlineChanges=changes)


def audit():
    report = {}
    for name in ("initial", "candidate", "updated", "final", "replayed_dev"):
        report[name] = grade(name, dict(development=20, new=24))
    for name in ("sealed_initial", "sealed_final", "rechecked"):
        report[name] = grade(name, dict(sealed=24))
    for name, count in (("resample", MAX_CALLS), ("confirmation", 8)):
        report[name] = live(name, count)
    key = json.loads((DATA / "key.json").read_bytes())
    votes = json.loads((DATA / "review.json").read_bytes())
    assert len({v["code"] for v in votes}) == len(votes) == len(key) == 9
    groups = {}
    for k in key:
        v, = [r for r in votes if r["code"] == k["code"]]
        answer = v["choice"]
        assert not (k["equal"] and answer in ("A", "B"))
        labels = dict(zip("AB", k["order"], strict=True))
        groups.setdefault(k["group"], Counter())[labels.get(answer, answer)] += 1
    report.update(machineReview=groups, humanReview=None)
    return report


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    report = audit()
    path = DATA / "summary.json"
    if cli.parse_args().write:
        save(path, report)
    else:
        assert json.loads(path.read_bytes()) == report
    for item, score in report.items():
        print(item, score)
