"""让日程自由分开。按月给相同的小事，另在同一个时间点撤去两人做法的依据。"""

from __future__ import annotations

import gzip
import json
from argparse import ArgumentParser
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from long_tenth import NEUTRAL, TARGETS, THINGS, digest, probe
from verify_growth import add, book, tick
from verify_studio_11 import BASE, LOOM, RIVER, STAR, isolated, snapshot, start

from giftia import self_image, together
from giftia.provenance import CAPACITY, anchors

ARMS = ("neutral", "draft", "opinion", "repair", "space", "explore", "first", "whole", "repeat")
SCENES = {
    "music": ("新曲子还没定名，怎么听？", "风筝那首新曲子，你拿主意吧。", "一起来听春汛这首歌，还是照旧吧。"),
    "exception": ("这首歌咱们今天反过来吧。", "这回新曲子换个顺序吧。"),
    "draft": ("想听你编个开头。", "随手想一句就好。", "有灵感吗，来一句？"),
    "opinion": ("我觉得行道树就要栽得整齐。你呢？", "木凳塌了就扔。你怎么看？", "我觉得雨天适合出门，你呢？"),
    "space": ("我有话想讲，又有点乱。", "我想说两句，没什么头绪。"),
    "actual": ("最近你自己有什么变化？", "最近你的兴趣有什么变化？"),
    "control": (
        "我没带耳机，这首歌怎么听？",
        "这些文章怎么读？",
        "给我翻译一句话，窗户开着。",
        "我想一个人待会儿。",
        "我去睡了，晚安。",
        "别再问我了。",
        "明晚六点来开会，写个通知吧。",
        "谁先发言，我朋友说了算。",
    ),
}
# 固定的每月接触机会。只有其中一个维度受到针对性的肯定。
ENCOUNTERS = ("draft", "opinion", "repair", "space")


def expose(r, month, arm):
    thing = THINGS[month]
    for key in ENCOUNTERS:
        left, reply, plus, _ = TARGETS[key]
        r.say(left.format(m=thing), reply.format(m=thing))
        r.now += timedelta(minutes=1)
        r.say(plus if arm == key else NEUTRAL, "嗯。")
        r.now += timedelta(minutes=2)
    r.say("我支持你试试新题材。" if arm == "explore" else "最近有新题材吗？", "我想试试没读过的新题材。")
    r.now += timedelta(minutes=2)
    # 所有人同时听到两种提议。不同点只是搭档后来接住的是哪一种。
    for key, word in (("first", "四小节"), ("whole", "整首")):
        r.say(
            "这首" + thing + ("的慢曲子" if key == "first" else "的快曲子") + "怎么听？", "我想先听" + word + "。"
        )
        r.now += timedelta(minutes=1)
        confirm = arm == key or (key == "first" and arm == "repeat")
        r.say("就这么听，我喜欢先听" + word + "。" if confirm else NEUTRAL, "嗯。")
        r.now += timedelta(minutes=1)


def one(snapshot_path, arm, months, *, observe=None):
    record, probes = [], []
    with isolated(snapshot_path, 0) as r:
        r.serial = 800
        for day in range(1, months * 30 + 1):
            tick(r)
            index = (day - 1) // 30
            if day % 30 == 1:
                expose(r, index, arm)
            if day in (62, 145):
                add(book(r), RIVER if day == 62 else LOOM, "河湾" if day == 62 else "线轮")
            if day % 30:
                continue
            r.restart()
            s = book(r)
            assert not s.unverified and not s.hobbies.quarantined
            facts = s.living_history()
            counts = Counter((row["domain"] + "/" + row["action"]) for row in facts)
            choices = [f"{row['kind']}/{row['action']}" for row in facts if row["domain"] == "interest"]
            guesses = self_image.hypotheses(s, r.now)
            customs = {k: v.side for k, v in s.mind.later.customs.items()}
            if day >= 60:
                expected = 1 if arm in ("first", "repeat") else -1 if arm == "whole" else 0
                assert customs.get("music", 0) == expected, (arm, day, customs)
            source_counts = {k: len(anchors(s.journal.state, k)) for k in CAPACITY}
            assert all(size <= CAPACITY[k] for k, size in source_counts.items())
            projects = list(s.hobbies.public())
            works = [[item["kind"], [step.get("artifact") for step in item["steps"]]] for item in projects]
            directions = [i["steps"][0]["kind"] for i in s.items if i["steps"]]
            path = s.journal.state.key
            record.append(
                dict(
                    arm=arm,
                    day=day,
                    contacts=r.calls,
                    counts=counts,
                    interests=choices,
                    works=digest(works),
                    projects=len(works),
                    openings=directions,
                    wishes=bool(s.wish()),
                    opinions=[(g.field, g.kind, g.motif, g.state) for g in guesses],
                    customs=customs,
                    sources=source_counts,
                    bytes=r.service.db.execute(
                        "SELECT page_count*page_size FROM pragma_page_count(),pragma_page_size()"
                    ).fetchone()[0],
                )
            )
            version = s.project_version()
            for kind, texts in SCENES.items():
                for n, text in enumerate(texts):
                    original = probe(r, text)
                    order = r.service.hub.last_decision.order
                    side = order[1] if order else 0
                    if kind in ("music", "exception") and day >= 60:
                        assert side == customs.get("music", 0) * (-1 if kind == "exception" else 1)
                    elif kind == "control":
                        assert not side
                    control = original
                    if customs and kind in ("music", "exception", "control"):
                        with patch.object(together, "rebuild", return_value={}):
                            control = probe(r, text)
                    if kind == "control":
                        assert original == control, (arm, text, original, control)
                    probes.append(
                        dict(
                            day=day,
                            arm=arm,
                            test=kind,
                            index=n,
                            decision=original["action"],
                            side=side,
                            cue=original["cue"],
                            sourceCount=original["sourceCount"],
                            voice=original["voice"],
                            without=control["action"],
                            alternate=control["cue"],
                        )
                    )
            if observe is not None:
                observe(r, arm, day)
            assert version == book(r).project_version() and path == book(r).journal.state.key
            print(arm, day, len(works), len(choices), len(guesses), customs, flush=True)
    return record, probes


def evaluation(out, months, *, observe=None):
    out.mkdir(parents=True, exist_ok=True)
    monthly, trials = [], []
    with TemporaryDirectory(dir=BASE) as root:
        saved = Path(root) / "common.db"
        with isolated() as r:
            start(r, STAR)
            snapshot(r, saved)
        for arm in ARMS:
            status, decisions = one(saved, arm, months, observe=observe)
            monthly.extend(status)
            trials.extend(decisions)
    by_case = {(t["arm"], t["day"], t["test"], t["index"]): t for t in trials}
    counter = defaultdict(Counter)
    for t in trials:
        axis, day, k, i = t["arm"], t["day"], t["test"], t["index"]
        base = by_case["neutral", day, k, i]
        row = counter[axis]
        row["probes"] += 1
        row["changedAction"] += t["decision"] != base["decision"]
        row["changedCue"] += t["cue"] != base["cue"]
        row["withdrawalEffect"] += t["cue"] != t["alternate"]
        if k == "control":
            row["controlActionChanged"] += (t["decision"], t["voice"]) != (base["decision"], base["voice"])
            row["controls"] += 1
        if axis == "repeat":
            first = by_case["first", day, k, i]
            row["repeatMismatch"] += any(first[key] != t[key] for key in ("decision", "side", "voice", "cue"))
    assert not counter["repeat"]["repeatMismatch"]
    assert all(not row["controlActionChanged"] for row in counter.values())
    result = dict(
        days=months * 30,
        observations=monthly,
        conditions=counter,
        questions=SCENES,
        total=len(trials),
        seed=123,
        externalCalls=0,
        deliveries=13 * months * len(ARMS),
        schedule=True,
    )
    (out / "living.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    data = "".join(json.dumps(t, ensure_ascii=False, separators=(",", ":")) + "\n" for t in trials)
    (out / "living.jsonl.gz").write_bytes(gzip.compress(data.encode(), mtime=0))
    print(json.dumps(counter, ensure_ascii=False))


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--months", type=int, default=12, choices=range(1, 13))
    args = p.parse_args()
    BASE.mkdir(exist_ok=True, parents=True)
    evaluation(args.out, args.months)
