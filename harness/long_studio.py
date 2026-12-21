"""隔离的书房耐久与真实程序往返。只使用本机合成身份，拒绝任何外连。"""

from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
from argparse import ArgumentParser
from collections import Counter
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

from psyche_replay import START, Replay
from verify_growth import act, add, book, tick
from verify_hobbies import BASE, SAY, SEED, visible
from verify_living import STORY, TITLE, together
from web_studio import compact_view

from giftia import crafts
from giftia.hobbies import MAX_INSPECTION_TRACKS, WEEKLY_COST, WEEKLY_VISITS
from giftia.provenance import fingerprint
from giftia.studio import LIMIT

OLD = "0049a5e073eb"
PREVIOUS = BASE / "base"
REPORT = Path(__file__).resolve().parent / "evaluation" / "tenth" / "long_studio.json"
BEFORE = 366
TRIAL_DAYS = 1095
LEGACY = r"""
from contextlib import closing
from datetime import timedelta
import json
from pathlib import Path
import sys
from unittest.mock import patch
from psyche_replay import START, Replay
from verify_growth import book, act, add
from verify_hobbies import live
import giftia.studio
assert Path(giftia.studio.__file__).resolve().parents[1] == Path(sys.argv[3]).resolve()
root = Path.cwd()
options = json.loads(sys.argv[2])
with patch("socket.socket.connect", side_effect=AssertionError("unexpected connection")), closing(Replay(root)) as r:
    if sys.argv[1] == "create":
        s = live(r, options["days"], seed=options["seed"])
        assert r.calls == 1
        result = dict(view=s.view(""), history=s.hobby_history(), choices=s.hobby_choices())
        (root / "previous.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    else:
        r.now = START + timedelta(days=options["day"])
        s = book(r)
        assert options["hide"] not in str(s.view(""))
        for kind, ident, *fields in options["actions"]:
            act(book(r).use_route(options.get("route", "")), {"id": ident}, kind, **(fields[0] if fields else {}))
        if options.get("add"):
            add(book(r), "我在候车室里换了一张明信片。门外响起一阵急促的脚步，列车长提着灯，沿站台向北走去。", options["add"])
        if options.get("advance"):
            r.now += timedelta(days=1)
            r.service.hub.advance_daily_life(r.now)
        r.restart()
        assert options["hide"] not in str(book(r).view(""))
        assert not r.calls
"""


def previous(folder, action, **options):
    """旧源码只读。临时库、输出、解释器缓存都不向旧源码目录写。"""
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper() in {"PATH", "SYSTEMROOT", "COMSPEC", "PATHEXT", "WINDIR", "LANG"}
    }
    env.update(
        TEMP=str(folder),
        TMP=str(folder),
        HOME=str(folder),
        USERPROFILE=str(folder),
        PYTHONUTF8="1",
        PYTHONPATH=os.pathsep.join((str(PREVIOUS), str(PREVIOUS / "harness"))),
    )
    subprocess.run(
        [sys.executable, "-B", "-s", "-c", LEGACY, action, json.dumps(options), str(PREVIOUS)],
        cwd=folder,
        env=env,
        check=True,
        timeout=900,
    )


def compatible(old, new):
    if isinstance(old, list):
        return len(old) == len(new) and all(compatible(u, v) for u, v in zip(old, new))
    if isinstance(old, dict):
        return all(k in new and compatible(v, new[k]) for k, v in old.items())
    return old == new


def restore(folder, day):
    r = Replay(folder)
    r.now = START + timedelta(days=day)
    r.serial = day * 100
    return r


def upgrade():
    if not (PREVIOUS / "giftia" / "studio.py").is_file():
        raise SystemExit(f"先把 {OLD} 的 giftia、config、harness 与 web 导出至 {PREVIOUS}")
    with TemporaryDirectory(dir=BASE, prefix="projects-upgrade-") as tmp:
        root = Path(tmp)
        previous(root, "create", days=BEFORE, seed=SEED)
        prior = json.loads((root / "previous.json").read_text(encoding="utf-8"))
        with closing(restore(root, BEFORE)) as r:
            s = book(r)
            prior["view"].pop("version")
            assert compatible(prior["view"], s.view(""))
            assert json.loads(json.dumps(s.hobby_history())) == prior["history"]
            assert s.hobby_choices() == prior["choices"]
            before = len(visible(s))
            assert before and not any(row["domain"] == "taste" for row in s.living_history())
            old_piece = next(p for p in visible(s) if p["duet"]["canStart"] and p["kept"])
            together(s, old_piece, 1, 1)
            first = add(book(r), STORY, TITLE)
            question = add(
                book(r),
                "那家晴天照相馆的橱窗上为什么写错了一个字？修伞店的师傅每天都能看见对面的玻璃。",
                "多出来的一横",
            )
            pause = add(
                book(r),
                "我想从沿街的蓝布招牌上找出从前的名字。店主把竹竿收回去，却把旧招牌留给了我。",
                "店主的旧招牌",
            )
            for _ in range(44):
                tick(r)
            act(book(r), first, "reading_mark", page=2)
            act(book(r), first, "reading_talk", page=1, topic="pause")
            s = book(r)
            original = next(p for p in visible(s) if p["id"] == old_piece["id"])
            assert original["duet"]["branch"]["steps"]
            expected = next(i for i in s.view("")["items"] if i["id"] == first["id"])
            assert expected["read"] == expected["pages"]
            assert not expected["reading"]["canAuthor"] and expected["reading"]["together"] == 1
            held = json.loads(s.snapshot)["longReadingV1"]["body"]
            assert len(held["items"]["only"]) == 1 and s.snapshot.count(TITLE) == 1
            held_projects = len(held["projects"]["only"])
            assert held_projects >= 1
            current_day = (r.now - START).days
            old_pin = old_piece["id"]
        # 旧版可修改可见条目。不能靠隐藏字段把已移除的短篇或旧控制填回来。
        previous(
            root,
            "edit",
            day=current_day,
            hide=TITLE,
            add="旧程序里临时加入的材料",
            actions=[("remove", question["id"]), ("pause", pause["id"])],
        )
        with closing(restore(root, current_day)) as r:
            s = book(r)
            assert not s.unverified
            works = s.view("")["items"]
            assert any(i["title"] == "旧程序里临时加入的材料" for i in works)
            assert s.find(pause["id"])["state"] == "pause"
            assert question["id"] not in str(s.view(""))
            restored = next(it for it in works if it["id"] == first["id"])
            assert restored["reading"] == expected["reading"]
            assert next(p for p in visible(s) if p["id"] == old_pin) == original
            act(s, first, "remove")
            r.restart()
            s = book(r)
            assert all(v not in s.snapshot for v in (TITLE, first["id"], question["id"], STORY[:50]))
            assert s.find(pause["id"])["state"] == "pause"
            assert next(p for p in visible(s) if p["id"] == old_pin) == original
        return {
            "fromCommit": OLD,
            "previousDays": BEFORE,
            "oldWorks": before,
            "oldSteps": len(prior["history"]),
            "oldChoices": len(prior["choices"]),
            "unchangedOriginals": True,
            "oldHistory": fingerprint(prior["history"]),
            "elapsedAfterUpgrade": current_day - BEFORE,
            "protectedWorkCount": held_projects,
            "restoredTalks": 1,
            "rollbackChecks": [
                "v9-write",
                "new-short-book",
                "old-pause",
                "old-removal",
                "old-artifact-duet",
                "same-reading-before-and-after",
                "no-copy-after-removal",
            ],
        }


def logbook(length, *, weather):
    chunks = []
    if weather:
        places = ("水泵房", "码头", "岗亭", "运河", "防波堤")
        motions = ("风向变了", "雨停了", "浪头绕过了拐角", "门楣上有一线亮光")
    else:
        places = ("印刷室", "装订台", "库房", "木工房", "展柜")
        motions = ("重新裁了纸", "旧版的痕迹还在", "边缘留下两格空白", "改掉了一段太密的线")
    size = 0
    while size < length:
        i = len(chunks)
        bit = (
            f"第 {i + 1} 次观察　{places[i % len(places)]}\n"
            f"{motions[(i * 7) % len(motions)]}。先标好第 {i % 12 + 1} 个位置，再把两个记录分别放在左右两边。"
            f"和前一回相比，这一回多出 {i % 3 + 1} 处变化。值班的人决定再看一会儿。\n\n"
        )
        chunks.append(bit)
        size += len(bit)
    return "".join(chunks)[:length].rstrip()


def wire(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


def years():
    durations, points, introduced, marked, public, attempts = [], [], [], set(), {}, []
    with TemporaryDirectory(dir=BASE, prefix="projects-years-") as tmp, closing(Replay(Path(tmp))) as r:
        book(r).set_decision_seed(SEED)
        r.say(SAY)
        restarts = 0
        publications = {
            128: (TITLE, STORY),
            385: ("运河的换班纸", logbook(18_000, weather=True)),
            738: ("装订室记录", logbook(60_000, weather=False)),
        }
        for day in range(1, TRIAL_DAYS + 1):
            started = perf_counter()
            tick(r)
            durations.append((perf_counter() - started) * 1000)
            if day in publications:
                name, text = publications[day]
                item = add(book(r), text, name)
                introduced.append(item)
            if day % 4 == 0:
                for item in introduced:
                    if item["id"] in marked:
                        continue
                    s = book(r)
                    if len(s.reading.notes[item["id"]]) >= 3:
                        act(s, item, "reading_mark", page=4)
                        act(book(r), item, "reading_talk", page=2, topic=("pause", "turn", "echo")[len(marked)])
                        marked.add(item["id"])
            if day in (96, 262, 439, 676, 812, 977, 1065):
                options = [p for p in visible(book(r)) if p["duet"]["canStart"]]
                for kind in ("weave", "melody", "nonogram") if day == 96 else ("",):
                    p = next(it for it in options if not kind or it["kind"] == kind)
                    n = 2 if day == 96 and kind == "melody" else 1
                    slot = 3 if n == 2 else 1
                    together(book(r), p, n, slot)
                    attempts.append([day, p["kind"], n, slot])
            if day % 73 == 0 or day in publications:
                s = book(r)
                assert not s.unverified and not s.hobbies.quarantined
                before = fingerprint(s.view(""), s.room(), s.hobby_history(), s.living_history(), s.hobby_choices())
                r.restart()
                restarts += 1
                s = book(r)
                assert before == fingerprint(
                    s.view(""), s.room(), s.hobby_history(), s.living_history(), s.hobby_choices()
                )
                for step in s.hobby_choices():
                    assert not public.get(step["day"]) or public[step["day"]] == step
                    public[step["day"]] = step
            if day % 365 == 0:
                s = book(r)
                start = (r.now - timedelta(days=364)).date().isoformat()
                history, items = s.hobby_history(), s.view("")
                annual = [row for row in history if row["at"][:10] >= start]
                assert len(items["items"]) <= LIMIT and len(s.hobbies.index) < MAX_INSPECTION_TRACKS
                assert {"idea", "draft", "revise", "finish"} <= {row["action"] for row in annual}
                assert any(row["artifact"] for row in annual)
                latest = [
                    p for p in visible(s) if any(r.get("artifact") and r["at"][:10] >= start for r in p["steps"])
                ]
                compact = compact_view(items)
                assert len(compact["items"]) == len(items["items"])
                for compact_item, full in zip(compact["items"], items["items"]):
                    pages = compact_item["reading"]["pages"]
                    assert dict(compact_item, text="".join(pages), readPages=pages[: full["read"]]) == full
                current = {
                    "day": day,
                    "tracks": len(s.hobbies.index),
                    "slots": len(items["items"]),
                    "genres": Counter(p["kind"] for p in latest),
                    "newDrafts": sum(bool(row["artifact"]) for row in annual),
                    "done": sum(row["action"] == "finish" for row in annual),
                    "techniqueUse": sum(bool(row["learnedFrom"]) for row in annual),
                    "preserved": sum(
                        row["kind"] == "keep" and row.get("protected", False)
                        for p in s.hobbies.public()
                        for row in p["steps"]
                        if row["at"][:10] >= start
                    ),
                    "archiveBytes": len(s.snapshot.encode()),
                    "viewBytes": wire(items),
                    "pagesBytes": wire(compact),
                    "roomBytes": wire(s.room()),
                    "databaseBytes": r.path.stat().st_size,
                    "traceLength": len(s.hobbies.data["trace"]),
                }
                assert current["traceLength"] <= 400
                assert current["pagesBytes"] < current["viewBytes"]
                points.append(current)
                print("合成日历", day, current, flush=True)
        s = book(r)
        assert r.calls == 1 and len(marked) == 3
        assert s.room()["revision"] == s.revision
        totals, shared = Counter(), Counter()
        all_events = {}
        for p in visible(s):
            for row in p["steps"]:
                if art := row.get("artifact"):
                    assert crafts.valid(art, p["kind"])
                    totals[p["kind"]] += 1
                if row["kind"] not in ("resume",):
                    assert row["at"][:10] not in all_events
                    all_events[row["at"][:10]] = row["kind"]
            if b := p["duet"]["branch"]:
                shared[b["state"]] += 1
                old = next(row["artifact"] for row in p["steps"] if row.get("version") == b["version"])
                for op in b["steps"]:
                    if work := op.get("artifact"):
                        assert crafts.valid(work, p["kind"]) and work != old
                        assert crafts.units(work)[b["spot"] - 1] == crafts.units(old)[b["spot"] - 1]
                        shared[op["kind"]] += 1
                    assert op["at"][:10] not in all_events
                    event = op["kind"]
                    if event == "stop":
                        event = "give" if b["steps"][0]["kind"] == "make" else "make"
                    all_events[op["at"][:10]] = "duet_" + event
                if b["favorite"] == "other":
                    shared["differentFavorite"] += 1
        assert set(totals) == set(crafts.KINDS) and shared["make"] and shared["give"]
        assert all(public[d]["chosen"] == action for d, action in all_events.items())
        spent = {date.fromisoformat(k): row["spent"] for k, row in public.items()}
        for day in spent:
            recent = [spent.get(day - timedelta(days=i), 0) for i in range(7)]
            assert sum(recent) <= WEEKLY_COST and sum(bool(c) for c in recent) <= WEEKLY_VISITS
        volumes = []
        for item in introduced:
            current = s.find(item["id"])
            n = item["pages"]
            assert [r["page"] for r in s.reading.notes[item["id"]]] == list(range(1, n + 1))
            reading = s.reading.view(current)
            assert reading["partner"] == 4 and reading["together"] == 2
            assert not reading["canAuthor"] and not current["attempts"]
            volumes.append({"characters": len(item["text"]), "pages": n, "read": n, "partner": 4, "together": 2})
        assert s.journal.store.state_get(s.key, "") == s.snapshot
        return {
            "days": TRIAL_DAYS,
            "restarts": restarts,
            "initialSyntheticDialogue": r.calls,
            "weekly": {"steps": WEEKLY_VISITS, "units": WEEKLY_COST},
            "choiceDays": len(public),
            "art": totals,
            "collaboration": shared,
            "authorizations": attempts,
            "books": volumes,
            "annual": points,
            "recording": fingerprint(s.hobby_history()),
            "tickMs": {
                "median": round(statistics.median(durations), 1),
                "p95": round(sorted(durations)[int(len(durations) * 0.95)], 1),
            },
        }


def main():
    cli = ArgumentParser(description=__doc__)
    single = cli.add_mutually_exclusive_group()
    single.add_argument("--upgrade", action="store_true", help="只验证旧版建库、升级、回退写入与再次升级")
    single.add_argument("--years", action="store_true", help="只做三年合成生活回放")
    cli.add_argument("--write", action="store_true", help="两项都通过时写维护报告")
    args = cli.parse_args()
    if args.write and (args.years or args.upgrade):
        cli.error("只接受两项均通过的完整报告。")
    BASE.mkdir(exist_ok=True, parents=True)
    report = {"seed": SEED, "synthetic": True, "externalCalls": 0}
    with patch("socket.socket.connect", side_effect=AssertionError("unexpected connection")):
        if not args.years:
            report["upgrade"] = upgrade()
            print("往返验证", report["upgrade"], flush=True)
        if not args.upgrade:
            report["calendar"] = years()
            print("耐久验证", report["calendar"], flush=True)
    if args.write:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
