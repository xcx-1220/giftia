"""Identical synthetic start, equal clocks and messages. Only daily opportunities vary.
No network calls. A scratch directory with new synthetic databases is required.
"""

from __future__ import annotations

from argparse import ArgumentParser
from collections import Counter
from contextlib import closing, contextmanager
from datetime import timedelta
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
from shutil import copyfile
import sqlite3
from tempfile import TemporaryDirectory
from time import perf_counter

from psyche_replay import START, Replay
from verify_growth import book
from giftia.hobby_practice import chance
from giftia.provenance import fingerprint

# Chosen before measuring any results. Neither names nor numbers appear in prompts.
ARMS = "ABCDE"
SEEDS = {k: f"sea-{i + 1:02}" for i, k in enumerate(ARMS)}
COMMON = "tidal-182"
MID, END = 182, 365
MESSAGES = (
    "今天出门穿了那件蓝外套。",
    "换了条路回家。",
    "午饭吃的面条。",
    "到家了，车站人挺少的。",
    "今天下午出了会儿太阳。",
    "楼下的小店重新开了。",
    "今天换了个杯子。",
    "洗好的衣服收进来了。",
    "今天风挺大。",
    "刚把桌面收拾干净了。",
    "早上喝了杯牛奶。",
    "雨停了，街上还有点水。",
    "这边今天放晴了。",
    "刚才去寄了个快递。",
    "今天比昨天凉快一点。",
    "外卖到楼下了。",
    "早饭是小米粥。",
    "这几天入夜早了。",
    "下午吃了个梨。",
    "刚乘电梯上来。",
    "这周倒是过得挺快。",
    "今天换了双鞋。",
    "早上起床看见一只麻雀。",
    "今天穿了件白衬衫。",
    "从楼下散步回来了。",
    "窗台上多了盆葱。",
    "路过的那家店换了招牌。",
)
CALENDAR = {14 * i: (text, "嗯。") for i, text in enumerate(MESSAGES)}


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest(obj):
    return sha256(canonical(obj).encode()).hexdigest()


def save(r, path):
    if path.exists():
        raise FileExistsError(path)
    with closing(sqlite3.connect(path)) as copy:
        r.service.db.backup(copy)


@contextmanager
def branch(src, day=0):
    with TemporaryDirectory() as tmp:
        path = Path(tmp)
        copyfile(src, path / "dialogue.db")
        with closing(Replay(path)) as r:
            r.now = START + timedelta(days=day, minutes=int(day in CALENDAR))
            yield r


def advance(r, start, stop, *, restart=31):
    for day in range(start, stop + 1):
        r.now = START + timedelta(days=day)
        if restart and day % restart == 0:
            r.restart()
        r.service.hub.advance_daily_life(r.now)
        if day in CALENDAR:
            r.now += timedelta(minutes=1)
            r.say(*CALENDAR[day], key=f"daily-{day}")


def trace(s, first):
    h, c = s.hobby_history(), s.hobby_choices()
    boundary = (START + timedelta(days=MID)).date().isoformat()
    for turn in c:
        seed = fingerprint("daily-opportunity-v1", first if turn["day"] <= boundary else COMMON)
        for o in turn["options"]:
            assert o["opportunity"] == chance(seed, turn["day"], o["kind"], o["action"]), (o, turn["day"])
    assert len({x["day"] for x in c}) == len(c)
    # Recheck stable summaries and public visibility. Never export databases or internal IDs.
    assert h == s.hobby_history() and c == s.hobby_choices()
    return dict(history=[{k: v for k, v in step.items() if k != "sources"} for step in h], choices=c)


def counts(items, key):
    return dict(sorted(Counter(x[key] for x in items).items()))


def describe(info):
    h, c = info["history"], info["choices"]
    made = [s for s in h if s["artifact"]]
    transfer = [s for s in h if s["learnedFrom"]]
    # Freeze all eligible options on each observed day and zero only the practice term.
    changed = 0
    for t in c:
        active = max(t["options"], key=lambda o: o["score"])
        off = max(t["options"], key=lambda o: o["score"] - o["practice"])
        incumbent = (t["kind"], t["chosen"])
        assert incumbent == (active["kind"], active["action"])
        changed += incumbent != (off["kind"], off["action"])
    return dict(
        digest=digest(info),
        decisions=len(c),
        spent=sum(t["spent"] for t in c),
        changed=changed,
        actions=counts(c, "chosen"),
        ideas=counts([s for s in h if s["action"] == "idea"], "kind"),
        pieces=counts(made, "kind"),
        unique_artifacts=len({s["artifact"] for s in made}),
        methods=len(transfer),
        improved=sum(s["improved"] is True for s in transfer),
        no_gain=sum(s["improved"] is False for s in transfer),
        children=sum(s["action"] == "idea" and s["originKind"] in ("weave", "melody", "nonogram") for s in h),
    )


def compare(a, b, *, begin=MID + 1, end=END):
    def days(info):
        return {
            x["day"]: (x["kind"], x["chosen"])
            for x in info["choices"]
            if (START + timedelta(days=begin)).date().isoformat()
            <= x["day"]
            <= (START + timedelta(days=end)).date().isoformat()
        }

    left, right = days(a), days(b)
    shared = left.keys() & right.keys()
    diff = sorted(k for k in shared if left[k] != right[k])

    def offers(info):
        return {
            t["day"]: sorted((o["kind"], o["action"], o["cost"]) for o in t["options"]) for t in info["choices"]
        }

    ac, bc = offers(a), offers(b)
    same = {day for day in shared if ac[day] == bc[day]}

    def artifacts(info):
        return {
            t["artifact"]
            for t in info["history"]
            if t["artifact"]
            and (START + timedelta(days=begin)).date().isoformat()
            <= t["at"][:10]
            <= (START + timedelta(days=end)).date().isoformat()
        }

    aw, bw = artifacts(a), artifacts(b)
    return dict(
        both=len(shared),
        different=len(diff),
        one_only=len(left.keys() ^ right.keys()),
        same_options=len(same),
        same_options_different=len(same.intersection(diff)),
        same_artifacts=len(aw & bw),
        all_artifacts=len(aw | bw),
        first=diff[0] if diff else None,
    )


def study(dst):
    dst.mkdir(parents=True, exist_ok=False)
    first = dst / "origin.db"
    with TemporaryDirectory() as temp, closing(Replay(Path(temp))) as r:
        r.say(*CALENDAR[0], key="daily-0")
        assert not book(r).hobby_history()
        save(r, first)
    started = perf_counter()
    traces, effects = {}, {}
    for arm, seed in SEEDS.items():
        mid = dst / f"{arm}-mid.db"
        for variant, learn, restart in (("", True, 31), ("-off", False, 31), ("-replay", True, 19)):
            with branch(first) as r:
                book(r).set_decision_seed(seed, learn=learn)
                advance(r, 1, MID, restart=restart)
                if not variant:
                    save(r, mid)
                book(r).set_decision_seed(COMMON)
                advance(r, MID + 1, END, restart=restart)
                assert r.calls == len(CALENDAR) - 1
                data = trace(book(r), seed)
                if variant == "-replay":
                    assert traces[arm] == data, (arm, "replay mismatch")
                    continue
                if not variant:
                    save(r, dst / f"{arm}.db")
                if not learn:
                    assert not any(s["learnedFrom"] for s in data["history"])
                    assert not any(o["practice"] for t in data["choices"] for o in t["options"])
                traces[arm + variant] = data
        # A within-arm intervention. Same first 182 days, same opportunity stream after,
        # technique reuse and practice term removed, completed works left in place.
        with branch(mid, MID) as r:
            book(r).set_decision_seed(COMMON, learn=False)
            advance(r, MID + 1, END)
            traces[arm + "-switch"] = trace(book(r), seed)
        for part in ("choices", "history"):
            date = "day" if part == "choices" else "at"

            def before(label, part=part, date=date):
                return [
                    d
                    for d in traces[label][part]
                    if d[date][:10] <= (START + timedelta(days=MID)).date().isoformat()
                ]

            assert before(arm) == before(arm + "-switch")
        effects[arm] = dict(
            full=compare(traces[arm], traces[arm + "-off"], begin=1),
            later=compare(traces[arm], traces[arm + "-switch"]),
        )
        print(arm, round(perf_counter() - started, 1), describe(traces[arm]), effects[arm], flush=True)
        for name in (arm, arm + "-switch", arm + "-off"):
            (dst / (name + ".json")).write_text(canonical(traces[name]) + "\n", encoding="utf8")
    pairs = {a + b: compare(traces[a], traces[b]) for a, b in combinations(ARMS, 2)}
    last = {a + b: compare(traces[a], traces[b], begin=END - 59) for a, b in combinations(ARMS, 2)}
    report = dict(
        first=SEEDS,
        later=COMMON,
        days=END,
        switch_after=MID,
        messages=len(CALENDAR),
        calendar=digest(CALENDAR),
        replays=len(SEEDS),
        paths={k: describe(t) for k, t in traces.items()},
        paired=effects,
        across=pairs,
        final60=last,
    )
    print("replayed", len(SEEDS), "pairs", pairs, "last", last)
    (dst / "summary.json").write_bytes((json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode())


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("scratch", type=Path)
    study(cli.parse_args().scratch)
