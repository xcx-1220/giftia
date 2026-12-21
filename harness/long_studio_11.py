"""十一阶段隔离生活回放。与第十版真实程序往返，换题材和寿命读数，验证可撤回的实物进展。"""

from __future__ import annotations

import json
from argparse import ArgumentParser
from collections import Counter
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

import long_studio as legacy
from verify_growth import act, add, book, tick
from verify_hobbies import live, visible
from verify_living import STORY, TITLE, together
from verify_studio_11 import (
    BASE,
    LOOM,
    RIVER,
    ROOT,
    STAR,
    display,
    isolated,
    offers,
    read_tie,
    replace_season,
    snapshot,
    start,
    study,
)
from web_studio import compact_view

from giftia import crafts, figures, interests
from giftia.hobbies import (
    MAX_INSPECTION_TRACKS,
    MAX_STEPS,
    WEEKLY_COST,
    WEEKLY_VISITS,
    selected,
    versions,
)
from giftia.provenance import fingerprint
from giftia.studio import LIMIT
from giftia.studio_archive import STUDIES

COMMIT = "58d80e52a1a0"
OUTPUT = Path(__file__).resolve().parent / "evaluation" / "eleventh" / "studio.json"
SEED = 123
TRIALS = [("测量星空", STAR), ("修船笔记", RIVER), ("织线学校", LOOM)]


def upgrade():
    """十版建库。新版试出新项目，旧版切换共读授权或删除来源，再次升级仍应照办。"""
    previous = ROOT / "base"
    if not (previous / "giftia" / "studio.py").exists():
        raise SystemExit(f"将 {COMMIT} 的 giftia、config、harness 与 web 只读导出到 {previous}")
    days = 366
    with TemporaryDirectory(dir=BASE, prefix="round-trip-") as temp, patch.object(legacy, "PREVIOUS", previous):
        folder = Path(temp)
        legacy.previous(folder, "create", days=days, seed=SEED)
        old = json.loads((folder / "previous.json").read_text(encoding="utf-8"))
        with closing(legacy.restore(folder, days)) as r:
            s = book(r)
            old["view"].pop("version")
            assert legacy.compatible(old["view"], s.view(""))
            assert json.loads(json.dumps(s.hobby_history())) == old["history"]
            assert s.hobby_choices() == old["choices"]
            assert not any(row["domain"] == "interest" for row in s.living_history())
            assert not s.room()["keepsake"] and not offers(s)
            before = len(visible(s))
            first = next(p for p in visible(s) if p["kept"])
            item = add(s, STAR, "测量星空")
            for n in range(1, 181):
                tick(r)
                if n % 10 == 0:
                    s = book(r)
                    candidate = study(s, item)
                    if candidate and versions(candidate):
                        break
            assert candidate and versions(candidate)
            days += n
            # 由搭档把实际初稿放上书桌，不预设她以后愿意完成或收藏。
            number = 1
            act(s, candidate, "project_pin", number=number)
            s = book(r)
            assert s.room()["project"]["id"] == candidate["id"]
            original = next(p for p in visible(s) if p["id"] == candidate["id"])
            count = len(json.loads(s.snapshot)[STUDIES]["body"]["only"])
            assert s.snapshot.count(STAR) == 1
        legacy.previous(
            folder,
            "edit",
            day=days,
            hide=candidate["id"],
            actions=[("reading_toggle", item["id"], {"allow": False})],
        )
        with closing(legacy.restore(folder, days)) as r:
            s = book(r)
            assert not s.unverified and not s.reading.available(s.find(item["id"]))
            assert candidate["id"] not in str((s.room(), s.view("")))
            act(s, item, "reading_toggle", allow=True)
            s = book(r)
            assert next(p for p in visible(s) if p["id"] == candidate["id"]) == original
            assert s.room()["project"]["id"] == candidate["id"]
        legacy.previous(
            folder,
            "edit",
            day=days,
            hide=candidate["id"],
            add="十版新增便笺",
            actions=[("project_pin", first["id"], {"number": 1}), ("remove", item["id"])],
        )
        with closing(legacy.restore(folder, days)) as r:
            s = book(r)
            assert not s.unverified and not s.hobbies.quarantined
            assert "十版新增便笺" in str(s.view(""))
            assert s.room()["project"]["id"] == first["id"] and s.room()["project"]["number"] == 1
            assert candidate["id"] not in str(s.view(""))
            s.save()
            r.restart()
            s = book(r)
            assert all(v not in s.snapshot for v in (candidate["id"], item["id"], STAR[:18]))
            assert s.room()["project"]["id"] == first["id"]
        return dict(
            previousCommit=COMMIT,
            previousDays=366,
            works=before,
            steps=len(old["history"]),
            choices=len(old["choices"]),
            matchingOriginals=True,
            previousHistory=fingerprint(old["history"]),
            elapsedAfterUpgrade=days - 366,
            protectedNewWorks=count,
            oldToggleHidesNewWork=True,
            resumeWithoutRecreation=True,
            oldRemovalRevokesNewWork=True,
            oldPinAndAdditionPreserved=True,
            noRetroactiveInvitations=True,
        )


def materials():
    comparison = []
    for title, text in TRIALS:
        with isolated() as r:
            source = start(r, text, title)
            for _ in range(127):
                tick(r)
            s = book(r)
            base = study(s, source)
            assert base
            original = base["steps"][0]["figure"]
            result = []
            for p in s.hobbies.public():
                first = p["steps"][0]
                if interests.course(s.hobbies, p) != base["key"] or "figure" not in first or not versions(p):
                    continue
                attempts = [figures.mark(v["artifact"]) for v in versions(p)]
                decision = selected(p)
                assert first["figure"]["shape"] == original["shape"]
                for v in versions(p):
                    assert crafts.valid(v["artifact"], p["kind"])
                result.append(
                    dict(
                        kind=p["kind"],
                        origin=first["study"],
                        measurements=attempts,
                        kept=decision,
                        retained=figures.ranks(attempts[decision - 1]) == original["shape"] if decision else None,
                    )
                )
            assert result and r.calls == 1
            record = dict(
                topic=title, segment=original["start"], relativeLengths=original["shape"], projects=result
            )
            assert title not in str(s.living_history()) and text[:16] not in str(s.hobbies.data)
            removed = {p["id"] for p in s.hobbies.public() if interests.course(s.hobbies, p) == base["key"]}
            other = next(p for p in s.hobbies.public() if p["id"] not in removed)
            act(s, source, "remove")
            r.restart()
            s = book(r)
            assert all(i not in s.snapshot for i in removed)
            assert other["id"] in s.hobbies.index
            comparison.append(dict(record, revoked=len(removed), unrelatedSurvived=True))
    assert len({tuple(t["relativeLengths"]) for t in comparison}) == len(TRIALS)
    assert any(len(row["projects"]) == 3 for row in comparison)
    return comparison


def seasons():
    """同一天、同一份原档。每组只替换寿命读数，随后由日程自己选择。"""
    with TemporaryDirectory(dir=BASE, prefix="seasons-") as temp:
        path = Path(temp) / "day96.db"
        with isolated() as r:
            s = live(r, 96)
            display(s, offers(s)[0])
            snapshot(r, path)
        outcomes = {}
        for scenario in ("early", "settled", "near", "closed", "expired"):
            with isolated(path, 96) as r:
                saved = book(r)
                with replace_season(r, scenario):
                    if scenario != "settled":
                        try:
                            saved.room()
                            raise AssertionError("old studio still open")
                        except PermissionError:
                            pass
                    if scenario in ("closed", "expired"):
                        for op in [lambda: book(r), saved.wish, saved.living_history, saved.room]:
                            try:
                                op()
                                raise AssertionError("closed session visible")
                            except PermissionError:
                                pass
                        outcomes[scenario] = dict(visible=False)
                        continue
                    s = book(r)
                    assert s.journal.season == scenario
                    start_date = r.now.date()
                    for _ in range(75):
                        tick(r)
                    s = book(r)
                    if scenario == "early":
                        assert s.wish() is None
                    history = [r for r in s.hobby_history() if date.fromisoformat(r["at"][:10]) > start_date]
                    returns = [
                        row
                        for row in s.living_history()
                        if row["domain"] == "interest" and row["action"] == "return"
                    ]
                    outcomes[scenario] = dict(
                        visible=True,
                        steps=len(history),
                        revisedOld=len(returns),
                        firstReturnDay=(date.fromisoformat(returns[0]["at"][:10]) - start_date).days
                        if returns
                        else None,
                        newIdeas=sum(row["action"] == "idea" for row in history),
                        choices=fingerprint([(r["at"], r["kind"], r["action"]) for r in history]),
                    )
                    assert not r.calls
        assert not outcomes["early"]["revisedOld"]
        assert outcomes["near"]["choices"] != outcomes["settled"]["choices"]
        assert outcomes["near"]["revisedOld"]
        return dict(snapshotDay=96, days=75, sameOpportunities=True, conditions=outcomes)


def progress(s):
    events = s.living_history()
    return fingerprint(s.view(""), s.room(), s.wish(), events, s.hobby_choices())


def calendar():
    """不改日程或替她挑项目。只在预设日期添加原创材料、点选已有版本、做双向展示。"""
    books = {
        0: ("测量星空", STAR),
        128: (TITLE, STORY),
        292: ("修船笔记", RIVER),
        385: ("运河换班记录", legacy.logbook(18_000, weather=True)),
        605: ("织线学校", LOOM),
        738: ("装订室记录", legacy.logbook(60_000, weather=False)),
    }
    marks = set()
    publications, years, durations, months = [], [], [], []
    restarts = corners = together_count = 0
    decisions = {}
    with isolated() as r:
        publications.append(start(r, STAR, "测量星空"))
        for day in range(1, 1096):
            t = perf_counter()
            tick(r)
            durations.append((perf_counter() - t) * 1000)
            if day in books:
                title, text = books[day]
                publications.append(add(book(r), text, title))
            if day % 4 == 0:
                for item in publications:
                    if item["id"] in marks or item["pages"] < 4:
                        continue
                    s = book(r)
                    if len(s.reading.notes[item["id"]]) >= 3:
                        act(s, item, "reading_mark", page=4)
                        act(book(r), item, "reading_talk", page=2, topic=("pause", "turn", "echo")[len(marks)])
                        marks.add(item["id"])
            if day in (135, 345, 550, 709, 932):
                s = book(r)
                candidates = [p for p in visible(s) if p["duet"]["canStart"] and p["kept"]]
                if candidates:
                    together(s, candidates[0], candidates[0]["kept"], 1)
                    together_count += 1
            if day in (125, 305, 615, 904):
                s = book(r)
                if candidates := offers(s):
                    chosen = candidates[0]
                    display(s, chosen)
                    s = book(r)
                    k = s.room()["keepsake"]
                    assert k == s.view("")["keepsake"]
                    assert k["artifact"] == versions(chosen)[k["number"] - 1]["artifact"]
                    corners += 1
            if day in (145, 360, 640, 994):
                s = book(r)
                if k := s.room()["keepsake"]:
                    display(s, next(p for p in offers(s) if p["id"] == k["id"]), False)
                    assert book(r).room()["keepsake"] is None
            if day % 73 == 0 or day in books:
                s = book(r)
                assert not s.unverified and not s.hobbies.quarantined
                before = progress(s)
                r.restart()
                restarts += 1
                s = book(r)
                assert before == progress(s)
                for row in s.hobby_choices():
                    assert row["day"] not in decisions or row == decisions[row["day"]]
                    decisions[row["day"]] = row
            if day % 30 == 0 or day == 1095:
                s = book(r)
                period = 30 if day % 30 == 0 else 15
                history = [
                    v
                    for v in s.living_history()
                    if v["domain"] == "interest"
                    and date.fromisoformat(v["at"][:10]) > r.now.date() - timedelta(days=period)
                ]
                months.append(dict(day=day, actual=Counter(v["action"] for v in history)))
            if day % 365 == 0:
                s = book(r)
                since = (r.now - timedelta(days=364)).date().isoformat()
                view = s.view("")
                assert len(view["items"]) <= LIMIT and len(s.hobbies.index) <= MAX_INSPECTION_TRACKS
                assert len(s.hobby_choices()) <= 400
                events = [v for v in s.living_history() if v["domain"] == "interest" and v["at"][:10] >= since]
                current = [v for v in s.hobby_history() if v["at"][:10] >= since]
                assert {"idea", "draft", "revise", "finish"} <= {r["action"] for r in current}
                years.append(
                    dict(
                        day=day,
                        totalProjects=len(s.hobbies.index),
                        events=Counter(v["action"] for v in events),
                        newDrafts=sum(bool(row["artifact"]) for row in current),
                        kept=sum(row["action"] == "keep" for row in current),
                        finished=sum(row["action"] == "finish" for row in current),
                        books=len(view["items"]),
                        traceLength=len(s.hobby_choices()),
                        bytesStored=len(s.snapshot.encode()),
                        bytesView=legacy.wire(view),
                        bytesCompact=legacy.wire(compact_view(view)),
                        bytesRoom=legacy.wire(s.room()),
                    )
                )
                print("合成回放", years[-1], flush=True)
        s = book(r)
        assert r.calls == 1 and len(marks) == 3 and corners and together_count
        actions, metrics, shared = set(), Counter(), Counter()
        for p in s.hobbies.public():
            assert len(versions(p)) <= 3 and len(p["steps"]) <= MAX_STEPS
            for row in p["steps"] + p.get("duetV1", {}).get("steps", []):
                day = row["at"][:10]
                assert day not in actions and decisions[day]["spent"] > 0
                actions.add(day)
                if work := row.get("artifact"):
                    assert crafts.valid(work, p["kind"])
            for event in p.get("duetV1", {}).get("steps", []):
                shared[event["kind"]] += 1
            marker = p["steps"][0].get("figure")
            if marker:
                metrics["open"] += 1
                metrics["transfer"] += int(p["steps"][0]["study"] == "move")
                if selected(p):
                    chosen = versions(p)[selected(p) - 1]["artifact"]
                    metrics["retained" if figures.retained(chosen, marker) else "changed"] += 1
            for step in versions(p):
                if back := step.get("reprise"):
                    original = versions(p)[back["number"] - 1]["artifact"]
                    later = step["artifact"]
                    assert original != later
                    assert crafts.units(original)[back["spot"] - 1] == crafts.units(later)[back["spot"] - 1]
                    metrics["independentReturns"] += 1
                    latest = next((r for r in p["steps"] if r["kind"] == "keep" and r["at"] > step["at"]), None)
                    if latest:
                        metrics["oldChosen" if latest["number"] == back["number"] else "changedPick"] += 1
        assert metrics["transfer"] and metrics["independentReturns"] and metrics["retained"]
        assert actions == {day for day, d in decisions.items() if d["spent"]}
        spent = {date.fromisoformat(d): item["spent"] for d, item in decisions.items()}
        for d in spent:
            recent = [spent.get(d - timedelta(days=i), 0) for i in range(7)]
            assert sum(recent) <= WEEKLY_COST and sum(bool(c) for c in recent) <= WEEKLY_VISITS
        volumes = []
        for item in publications:
            key = item["id"]
            notes = s.reading.notes[key]
            assert len(notes) == item["pages"]
            volumes.append(dict(characters=len(item["text"]), pages=item["pages"], read=len(notes)))
        return dict(
            days=1095,
            restarts=restarts,
            originalDialogue=r.calls,
            annual=years,
            periods=months,
            books=volumes,
            sharedTurns=shared,
            duets=together_count,
            cornerPlacements=corners,
            independent=metrics,
            weekly=dict(steps=WEEKLY_VISITS, units=WEEKLY_COST),
            opportunityDays=len(decisions),
            actionDays=len(actions),
            history=fingerprint(s.hobby_history()),
            tickMs=dict(
                median=round(median(durations), 2), p95=round(sorted(durations)[int(len(durations) * 0.95)], 2)
            ),
        )


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    tests = {
        "upgrade": upgrade,
        "reading": read_tie,
        "materials": materials,
        "seasons": seasons,
        "calendar": calendar,
    }
    cli.add_argument("--only", choices=tests)
    options = cli.parse_args()
    if options.write and options.only:
        cli.error("只记录全部检查均通过的结果。")
    BASE.mkdir(exist_ok=True, parents=True)
    report = dict(seed=SEED, synthetic=True, externalCalls=0)
    with patch("socket.socket.connect", side_effect=AssertionError("unexpected connection")):
        for name, test in tests.items():
            if not options.only or name == options.only:
                report[name] = test()
                print(name, report[name] if name != "calendar" else report[name]["independent"], flush=True)
    if options.write:
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
