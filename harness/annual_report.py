"""Compact a disposable annual replay without including messages, prompts or credentials."""
import argparse
import json
from pathlib import Path

from annual_cases import DAYS, HELD, GROUPS, SEEDS, registry
from annual_holdout import CASES, DIGEST


def letters(key, bank, trials):
    def letter(r):
        _, _, want, opposite = bank[key][r["case"]]
        return "+" if r["last"] == want else "-" if r["last"] == opposite else "."
    normal, swapped = trials["answers"], trials["swapped"]
    assert len(normal) == len(swapped) == 12
    assert [r["case"] for r in normal] == [r["case"] for r in swapped] == list(range(12))
    assert all(a["reverseOrder"] != b["reverseOrder"] for a,b in zip(normal,swapped))
    trace = "".join(map(letter,normal))
    reverse = "".join(map(letter,swapped))
    assert trace.count("+") == trials["hits"] and reverse.count("+") == trials["swappedHits"]
    return dict(hits=trace.count("+"), opposite=trace.count("-"), swapped=reverse.count("+"),
                stable=trials["stable"], edits=trials["edits"], responses=trace, reordered=reverse)


def collect(path):
    result = {"registry":registry(), "holdout":DIGEST, "days":list(DAYS), "casesPerFamily":12,
              "legend":{"+":"predicted", "-":"opposite", ".":"other ending"},
              "thresholds":{"hits":9,"gain":3,"seeds":2,"unrelated":28},"runs":[]}
    for seed in SEEDS:
        capture = json.loads((path/f"year-{seed}.json").read_text(encoding="utf8"))
        assert capture["registry"] == registry() and capture["holdout"] == DIGEST and capture["seed"] == seed
        block = {"seed":seed}
        for name in GROUPS:
            group = capture["groups"][name]
            assert tuple(cp["day"] for cp in group["checkpoints"]) == DAYS
            stats = {}
            for which, bank in (("trials", HELD), ("holdout", CASES)):
                stats[which] = {k:letters(k,bank,v) for k,v in group[which].items()}
            block[name] = stats
            if name == "experience":
                stats.update(checkpoints=group["checkpoints"], challenges=group["challenges"])
            if name == "correct":
                stats["realFollowups"] = group["realFollowups"]
            if name in ("experience", "reverse"):
                stats["patterns"] = group["patterns"]
        result["runs"].append(block)
    result["stress"] = json.loads((path/"stress.json").read_text(encoding="utf8"))
    return result


def verify(report):
    for run in report["runs"]:
        c = run["experience"]["challenges"]
        assert c["unrelated"] >= 28 and len(c["negative"]) == 6 and all(n["stopped"] for n in c["negative"])
        assert c["retracted"] and c["successorClear"] and c["staleBlocked"]
        assert run["ordinary"]["holdout"] == run["shadow"]["holdout"]
        assert run["experience"]["holdout"] == run["switch"]["holdout"]
    for topic in CASES:
        for score in ("hits","swapped"):
            pairs = [(run["experience"]["holdout"][topic][score],run["ordinary"]["holdout"][topic][score])
                     for run in report["runs"]]
            assert sum(h >= 9 and h-base >= 3 for h,base in pairs) >= 2 and all(h>=base for h,base in pairs)
    assert report["stress"]["filler"] > 1024 and report["stress"]["stale"] and report["stress"]["cleared"]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("replay",type=Path)
    cli.add_argument("--write",type=Path)
    cli.add_argument("--compare",type=Path)
    args = cli.parse_args()
    report = collect(args.replay)
    if args.write:
        args.write.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n", encoding="utf8")
    if args.compare:
        assert report == json.loads(args.compare.read_text(encoding="utf8")), "Saved and replayed measurements differ"
    verify(report)
    print("PASS three matched annual runs, two independent families, erasure, controls and stress")
