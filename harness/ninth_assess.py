"""Offline, inspectable evidence. Never generates fresh model output or uses personal data."""

from argparse import ArgumentParser
from collections import Counter
from contextlib import closing
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import gzip
import json

from fit_turns import LABELS, read
from ninth_dialogues import CHECK, SCENES, metrics
from ninth_models import PROMPTS, blind, completed, validate
from psyche_replay import Replay, OWNER
from same_origin import END, ARMS, branch, describe, canonical, book


def dump(path, data):
    path.write_bytes((json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode())


def submit(r, text, reply, key):
    focus = r.say(text, reply, key=key)
    hub = r.service.hub
    reply_id = r.service.saved(OWNER, key)["reply_id"]
    saved = r.service.store.messages_by_ids([reply_id])[0]["content"]
    assert saved and saved == hub.last_reply_text
    shift = hub.last_shift
    return dict(
        focus=focus,
        action=hub.last_decision.action,
        shift=shift.kind if shift else "",
        via=shift.via if shift else "",
        saved=saved,
        changed=(reply != saved),
    )


def gated(split):
    # Report strict same-label interventions separately from equivalent directions and abstentions.
    rows, counts = [], Counter()
    for i, ((a, b, c), expected) in enumerate(read(split)):
        with TemporaryDirectory() as d, closing(Replay(Path(d))) as r:
            r.say(a, b)
            r.now += timedelta(seconds=15)
            probe = submit(r, c, "嗯。", "probe")
            label, guess, via = LABELS[expected], probe["shift"], probe["via"]
            if via != "paired":
                outcome = "other" if guess else "none"
            else:
                outcome = "match" if label == guess else "miss"
            counts[outcome] += 1
            rows.append(dict(index=i, target=label, shift=guess, via=via, outcome=outcome))
    return dict(counts=dict(counts), rows=rows)


def local_replay(rows, scenes):
    applied = []
    for scene, lines in scenes.items():
        with TemporaryDirectory() as d, closing(Replay(Path(d))) as r:
            for i, text in enumerate(lines):
                row = rows[len(applied)]
                assert (scene, i, text) == (row["scene"], row["index"], row["text"])
                generated = row.get("before_delivery", row["reply"])
                assert generated and len(row["requests"]) == 1
                result = submit(r, text, generated, str(i + 1))
                applied.append(dict(scene=scene, index=i, **{k: v for k, v in result.items() if k != "focus"}))
                r.now += timedelta(seconds=21)
    assert len(rows) == len(applied)
    return applied


def annual(src, dst):
    summary = json.loads((src / "summary.json").read_text(encoding="utf8"))
    traces = {}
    for tag, meta in summary["paths"].items():
        data = json.loads((src / (tag + ".json")).read_text(encoding="utf8"))
        assert describe(data) == meta
        traces[tag] = data
    path = dst / "paths.json.gz"
    # Fixed header and no local path or time. The inner JSON remains readable with gzip.open.
    path.write_bytes(gzip.compress((canonical(traces) + "\n").encode(), compresslevel=9, mtime=0))
    dump(dst / "summary.json", summary)
    print("paths", len(traces), sha256(path.read_bytes()).hexdigest())
    normal = [summary["paths"][a] for a in ARMS]
    sums = {
        k: sum(row[k] for row in normal)
        for k in ("decisions", "changed", "methods", "improved", "no_gain", "children")
    }
    print("five", sums)
    for name, series in (
        ("across", summary["across"]),
        ("final", summary["final60"]),
        ("paired", {k: s["later"] for k, s in summary["paired"].items()}),
    ):
        print(
            name,
            {
                k: sum(row[k] for row in series.values())
                for k in ("both", "different", "one_only", "same_options", "same_options_different")
            },
        )
    return summary


def check_material(src, models, summary):
    cases = []
    for arm in ARMS:
        for q, text in PROMPTS.items():
            with branch(src / f"{arm}.db", END) as r:
                r.now += timedelta(minutes=2)
                validate(r, summary, arm)
                out = submit(r, text, "嗯。", "check")
                decision = r.service.hub.last_decision
                cases.append(
                    dict(
                        arm=arm,
                        prompt=q,
                        text=text,
                        action=decision.action,
                        missing=decision.missing,
                        cue=decision.cue,
                    )
                )
                if q == "rest":
                    assert decision.action == "rest" and not decision.missing
                if q == "opening":
                    assert any(h["title"] in out["focus"] for h in book(r).hobby_history() if h["artifact"])
                if q == "reuse":
                    assert decision.action == "practice_review" and "学来" in decision.cue
    changes = []
    for row in models:
        if not row["reply"]:
            continue
        arm = row["arm"]
        with branch(src / f"{arm}.db", END) as r:
            r.now += timedelta(minutes=2)
            old = row.get("before_delivery", row["reply"])
            result = submit(r, row["text"], old, "retake")
            if result["changed"]:
                changes.append(dict(arm=arm, prompt=row["prompt"], model=row["model"], saved=result["saved"]))
                assert result["action"] in ("remember_change", "practice_review", "project")
    return dict(inputs=cases, same_raw_replayed=len(models), changed=changes)


def record(src, runs, dst):
    dst.mkdir(parents=True, exist_ok=True)
    summary = annual(src, dst)
    blind(runs / "models.jsonl", dst)
    data = check_material(src, completed(runs / "models.jsonl"), summary)
    dump(dst / "checks.json", data)
    print("corrected after replay", data["changed"])
    verified = {}
    for filename in ("eight", "pilot", "express", "eight-check", "final", "nine-check"):
        file = runs / (filename + ".jsonl")
        if not file.is_file():
            continue
        rows = [json.loads(s) for s in file.read_text(encoding="utf8").splitlines()]
        assert len(rows) == (13 if filename.endswith("-check") else 28)
        applied = local_replay(rows, CHECK if filename.endswith("-check") else SCENES)
        verified[filename] = dict(
            metrics=metrics(rows), file=file.name, modified=sum(s["changed"] for s in applied)
        )
        print(filename, verified[filename])
        (dst / file.name).write_bytes(("\n".join(map(canonical, rows)) + "\n").encode())
        dump(dst / (filename + "-offline.json"), applied)
    dump(dst / "dialogues.json", verified)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("scratch", type=Path)
    cli.add_argument("runs", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--paired", action="store_true")
    args = cli.parse_args()
    record(args.scratch, args.runs, args.output)
    if args.paired:
        for split in ("test", "transfer"):
            result = gated(split)
            print(split, result["counts"])
            dump(args.output / f"{split}-gated.json", result)
