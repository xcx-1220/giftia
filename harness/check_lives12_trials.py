"""只读每月合成快照。先重放原题，再单独遮住相应经历或共同听法。"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timedelta
from hashlib import sha256
from unittest.mock import patch

import verify_studio_11 as studio
from check_lives12 import HERE, LOCK, archive, args, branch, protocol, read, save
from long_tenth import probe
from verify_growth import book

from giftia import psyche_history


def code_id():
    files = {}
    for name in (
        "ordinary",
        "appraisal",
        "attention",
        "encounters",
        "psyche_history",
        "reading_trials",
        "hobby_practice",
    ):
        source = HERE.parent / f"giftia/{name}.py"
        files[name] = sha256(source.read_text(encoding="utf8").encode()).hexdigest()
    return files


@contextmanager
def view(ns, row):
    path = branch(ns.folder, row["arm"], row["day"])
    with (
        patch.object(studio, "BASE", ns.folder),
        studio.isolated(path, row["day"]) as r,
    ):
        r.now = datetime.fromisoformat(row["at"])
        yield r


def observe(r, text):
    value = probe(r, text)
    decision = r.service.hub.last_decision
    value["default"] = not decision.action
    value["hasOrder"] = bool(decision.order)
    return value


@contextmanager
def mask(purpose, hidden):
    lookup = psyche_history.anchors
    removed = set()

    def omit(state, key):
        refs = lookup(state, key)
        if key != purpose:
            return refs
        removed.update(refs.keys() & hidden)
        return {pair: source for pair, source in refs.items() if pair not in hidden}

    with patch.object(psyche_history, "anchors", omit):
        yield removed


def unchanged(r):
    s = book(r)
    return (
        s.journal.state.key,
        s.project_version(),
        r.service.db.execute("SELECT count(*) FROM messages").fetchone()[0],
        r.calls,
    )


def measure(ns, month, items):
    arm = month["arm"]
    with view(ns, month) as r:
        before = unchanged(r)
        s = book(r)
        history = s.mind.later.experiences
        relevant = {tuple(e.ids[-2:]) for e in history if e.axis == arm}
        other = set(psyche_history.anchors(s.journal.state, "together"))
        rows = [
            {
                "arm": arm,
                "day": month["day"],
                "test": key,
                "column": i,
                "original": observe(r, text),
            }
            for key, pair in items.items()
            for i, text in enumerate(pair)
        ]
        r.restart()
        for row in reversed(rows):
            row["replay"] = observe(r, items[row["test"]][row["column"]])
        for purpose, pairs in (("reception", relevant), ("together", other)):
            if not pairs:
                continue
            with mask(purpose, pairs) as removed:
                for row in rows:
                    text = items[row["test"]][row["column"]]
                    row[purpose] = observe(r, text)
                    row[purpose + "Count"] = len(removed)
                assert removed == pairs, (arm, purpose, removed, pairs)
        assert before == unchanged(r)
        return rows


def dialogue(ns, month, story, variant):
    with view(ns, month) as r:
        # 换接入名和换输入文案分开测。都用脚本，无模型或网络请求。
        if variant == "route":
            r.cfg = replace(r.cfg, model=replace(r.cfg.model, name="synthetic-B"))
            r.restart()
        lines = []
        for text, candidate in (
            (story["start"], story["openers"][int(variant == "words")]),
            (story["next"], story["answer"]),
        ):
            r.now += timedelta(seconds=20)
            calls = r.calls
            r.say(text, candidate)
            hub = r.service.hub
            lines.append(
                {
                    "text": text,
                    "candidate": candidate,
                    "scriptCalled": r.calls > calls,
                    "delivered": hub.last_reply_text,
                    "action": hub.last_decision.action or "wait",
                    "voice": getattr(hub.last_shift, "kind", ""),
                }
            )
        return lines


def run(ns):
    spec = protocol()
    items = {**spec["cases"], **spec["controls"]}
    months = read(ns.months or ns.out / "months.jsonl.gz")
    ns.out.mkdir(parents=True, exist_ok=True)
    report = {"protocol": LOCK, "seed": ns.seed, "externalCalls": 0, "code": code_id()}
    if not ns.confirm:
        save(ns.out / "run.json", report)
    results = []
    for month in months:
        if ns.confirm:
            with view(ns, month) as r:
                for name, pair in items.items():
                    for i, text in enumerate(pair):
                        results.append(
                            {
                                "arm": month["arm"],
                                "day": month["day"],
                                "test": name,
                                "column": i,
                                "original": observe(r, text),
                            }
                        )
        else:
            results.extend(measure(ns, month, items))
        print(month["arm"], month["day"], len(results), flush=True)
    if ns.confirm:
        old = read(ns.out / "probes.jsonl.gz")
        assert len(old) == len(results) == 2808
        report["observations"] = len(results)
        report["changed"] = [
            a for a, b in zip(results, old) if any(a[k] != b[k] for k in a)
        ]
    else:
        archive(ns.out / "probes.jsonl.gz", results)
    if not ns.alternate:
        follow = []
        for month in months:
            if month["day"] not in (180, 360):
                continue
            for story in spec["dialogue"]:
                result = {
                    k: dialogue(ns, month, story, k)
                    for k in ("fixed", "repeat", "words", "route")
                }
                follow.append(
                    dict(
                        arm=month["arm"], day=month["day"], case=story["name"], **result
                    )
                )
            print("dialogue", month["arm"], month["day"], flush=True)
        if ns.confirm:
            saved = read(ns.out / "dialogue.jsonl.gz")
            assert len(saved) == len(follow) == 72
            report["dialogues"] = len(follow)
            report["changedDialogues"] = [a for a, b in zip(follow, saved) if a != b]
        else:
            archive(ns.out / "dialogue.jsonl.gz", follow)
    if ns.confirm:
        save(ns.out / "confirm.json", report)


if __name__ == "__main__":
    run(args(__doc__))
