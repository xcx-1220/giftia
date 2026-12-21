"""真实旧版连续操作与满书架普通聊天。只使用隔离的合成数据、固定答句，不发网络请求。"""

from __future__ import annotations

import json
import math
import sqlite3
import statistics
from argparse import ArgumentParser
from contextlib import closing
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

from long_studio import OLD, PREVIOUS, logbook, previous, restore
from verify_growth import act, add, book, tick
from verify_hobbies import BASE, SEED, isolated
from verify_living import current, piece, together
from verify_projects import ATLAS, STORY

from giftia.hobbies import reference
from giftia.hobby_practice import Practice
from giftia.projects import sources
from giftia.shared_reading import page_stamp
from giftia.studio import LIMIT, Studio, stamp

REPORT = Path(__file__).resolve().parent / "evaluation" / "tenth" / "studio_audit.json"
LINES = (
    ("早上我走到了桥那边。", "桥下的水是不是很安静？"),
    ("楼下传来了一阵钢琴声。", "有一点意外的背景音乐呢。"),
    ("今天午饭是番薯饭。", "听起来甜甜的。"),
    ("下午的风挺大。", "那路边的树应该晃得很厉害。"),
    ("我绕着涂鸦墙走了一圈。", "我好奇有什么颜色。"),
    ("刚刚拿到一个蓝色的水杯。", "蓝色很清爽呀。"),
)
GRANT = {"allow": True, "consent": True, "model": "fiction-v1"}


def short_shelf():
    """同一书架上的每一本都有独立交流。只让旧版做它原本支持的操作。"""
    drop, hold = ("abandon", "resume"), ("pause", "resume")
    cases = {
        "unchanged": (),
        "pauseResume": hold,
        "abandonResume": drop,
        "reread": ("reread",),
        "authorOff": ("off",),
        "authorPause": hold,
        "authorDrop": drop,
        "silentDrop": drop,
        "regrantAfterDrop": (*drop, "grant"),
        "changeProvider": ("grant",),
        "disabledOff": ("off",),
    }
    model_on = {"authorOff", "authorPause", "authorDrop", "changeProvider"}
    hidden = {"abandonResume", "authorDrop", "silentDrop", "regrantAfterDrop", "changeProvider"}
    disabled = {"silentDrop", "regrantAfterDrop", "changeProvider"}
    actions, items = [], {}
    with TemporaryDirectory(dir=BASE, prefix="projects-short-") as tmp:
        root = Path(tmp)
        with closing(restore(root, 0)) as r:
            for i, (name, commands) in enumerate(cases.items()):
                s = book(r).use_route("first-provider")
                item = items[name] = add(s, f"第{i + 1}次记录。" + STORY, f"短篇第{i + 1}则")
                act(s, item, "reading_mark", page=1)
                act(s, item, "reading_talk", page=1, topic="echo")
                if name in model_on:
                    act(s, item, "author", **GRANT)
                if name == "silentDrop":
                    act(s, item, "reading_toggle", allow=False)
                assert s.version == book(r).use_route("first-provider").version
                for op in commands:
                    if op in ("grant", "off"):
                        actions.append(("author", item["id"], GRANT if op == "grant" else {"allow": False}))
                    else:
                        actions.append((op, item["id"]))
                r.now += timedelta(days=1)
        previous(
            root, "edit", day=len(cases), hide="未导入的篇名", actions=actions, route="second-provider", advance=True
        )
        with closing(restore(root, len(cases) + 1)) as r:
            s = book(r)
            assert not s.unverified
            result = {}
            for name, original in items.items():
                item = current(s, original)
                assert item["text"] == original["text"] and item["steps"][0] == original["steps"][0]
                assert item["reading"]["together"] == item["reading"]["partner"] == int(name not in hidden), name
                assert item["reading"]["enabled"] == (name not in disabled), name
                approved = name in {"authorPause", "regrantAfterDrop", "changeProvider"}
                assert item["author"] == ("fiction-v1" if approved else False), name
                assert type(item["ready"]) is bool
                if approved:
                    expected = "first-provider" if name == "authorPause" else "second-provider"
                    assert s.find(item["id"])["route"] == expected
                if name == "reread":
                    assert item["steps"][-1]["kind"] == "again"
                result[name] = {
                    "talks": len(item["reading"]["talks"]),
                    "enabled": name not in disabled,
                    "author": approved,
                }
            s.save()
            before = s.view("")
            r.restart()
            assert book(r).view("") == before and not r.calls
            return result


def mixed_shelf():
    """短篇与长篇互相引用。把短篇的摘句做成可听的一稿，接受合作并摆到桌上。"""
    with isolated() as r:
        book(r).set_decision_seed(SEED)
        a = add(book(r), STORY, "上游短文")
        r.now += timedelta(days=1)
        b = add(book(r), ATLAS * 95, "下游长文")
        for _ in range(58):
            tick(r)
        s = book(r)
        for item, page in ((a, 1), (b, 2)):
            act(s, item, "reading_mark", page=page)
            act(s, item, "reading_talk", page=page, topic="echo")
        links = {p["id"]: p for p in s.portfolio.public() if a["id"] in sources(p)}
        parent = next(p for p in links.values() if p["steps"][0]["ref"]["id"] == a["id"])
        assert b["id"] in sources(parent)
        src = reference(parent, next(row for row in parent["steps"] if row["kind"] == "keep"), "project")
        r.now += timedelta(days=1)
        s = book(r)
        Practice(s.hobbies).perform("melody", "idea", None, src)
        s.save()
        child = next(p for p in s.hobbies.public() if p["steps"][0]["source"] == src)
        r.now += timedelta(days=1)
        s = book(r)
        Practice(s.hobbies).perform("melody", "draft", s.hobbies.index[child["id"]], None)
        s.save()
        together(s, child, 1, 1)
        act(s, child, "project_pin", number=1)
        trial = piece(s, child)
        assert trial["duet"]["canWithdraw"] and trial["pinned"] == 1
        assert not r.calls
        cases = {
            "addElsewhere": (),
            "pause": ("pause",),
            "pauseResume": ("pause", "resume"),
            "remove": ("remove",),
            "abandon": ("abandon",),
            "abandonResume": ("abandon", "resume"),
        }
        results = {}
        for name, operations in cases.items():
            with TemporaryDirectory(dir=BASE, prefix="projects-cross-") as tmp:
                root = Path(tmp)
                with closing(sqlite3.connect(root / "dialogue.db")) as output:
                    r.service.db.backup(output)
                previous(
                    root,
                    "edit",
                    day=61,
                    hide=b["title"],
                    actions=[(op, a["id"]) for op in operations],
                    add="旧版新增" if name == "addElsewhere" else "",
                )
                with closing(restore(root, 61)) as q:
                    v = book(q)
                    assert not v.unverified
                    assert current(v, b)["reading"] == current(s, b)["reading"]
                    if name == "pause":
                        assert current(v, a)["state"] == "pause" and not current(v, a)["reading"]["talks"]
                        assert all(p["id"] not in links for p in v.portfolio.public())
                        assert child["id"] not in str(v.view("")) and child["id"] not in str(v.room())
                        act(v, a, "resume")
                    if name == "addElsewhere":
                        assert any(it["title"] == "旧版新增" for it in v.items)
                    kept = name in ("addElsewhere", "pause", "pauseResume")
                    if kept:
                        assert current(v, a)["reading"] == current(s, a)["reading"]
                        assert piece(v, child) == trial
                    else:
                        assert not any(a["id"] in sources(p) for p in v.portfolio.data["tracks"])
                        assert child["id"] not in str(v.view("")) and child["id"] not in str(v.room())
                        if name != "remove":
                            assert not current(v, a)["reading"]["partner"]
                            assert current(v, a)["text"] == a["text"]
                        # 跨篇项目只撤到第一次使用短篇的地方，先前有独立来源的步骤原样保留。
                        left = {p["id"]: p["steps"] for p in v.portfolio.data["tracks"]}
                        for key, p in links.items():
                            i = next(i for i, row in enumerate(p["steps"]) if row.get("ref", {}).get("id") == a["id"])
                            assert left.get(key, []) == p["steps"][:i]
                    v.save()
                    before = v.view("")
                    q.restart()
                    v = book(q)
                    assert v.view("") == before and not q.calls
                    if name == "remove":
                        assert not any(mark in v.snapshot for mark in (a["id"], a["title"], STORY[:12]))
                    if not kept:
                        assert child["id"] not in v.snapshot
                    results[name] = {
                        "shortLinkedAfterResume": kept,
                        "longTalks": len(current(v, b)["reading"]["talks"]),
                    }
        return {"linkedProjects": len(links), "checks": results}


def capacity(size, *, populated=False):
    """最后一档是容量投影。直接填入核验用页码，不能当作自然阅读或时间推进的证据。"""
    with isolated() as r:
        r.say("周末我去过桥下。", "那里安静吗？")
        if size:
            for n in range(1, LIMIT + 1):
                content = f"第{n}册。" + logbook(size, weather=n % 2 == 0)
                add(book(r), content[:size], f"压力验证第{n}册")
        if populated:
            s = book(r)
            for item in s.items:
                for pos, part in enumerate(s.reading.book(item), 1):
                    if pos <= len(item["steps"]):
                        continue
                    row = stamp(
                        "read", r.now, page=pos, lens="detail", quote=part.strip()[:14], note="验收不同页码", proof=[]
                    )
                    row["pageStamp"] = page_stamp(s.key, item, row)
                    item["steps"].append(row)
            s.save()
        r.restart()
        times, reads = [], []
        check = Studio.require_access

        def count(studio):
            reads[-1] += 1
            return check(studio)

        with patch.object(Studio, "require_access", count):
            for line in LINES * 4:
                r.now += timedelta(minutes=1)
                reads.append(0)
                start = perf_counter()
                cue = r.say(*line)
                times.append((perf_counter() - start) * 1000)
                assert "压力验证" not in cue
            reads.append(0)
            s = book(r)
            reads.append(0)
            s.view("")
        assert r.calls == len(times) + 1
        pages = sum(map(len, s.reading.notes.values()))
        if populated:
            assert pages == sum(len(s.reading.book(item)) for item in s.items)
        return {
            "books": len(s.items),
            "charactersEach": size,
            "projectedReadMarks": populated,
            "readPages": pages,
            "storedBytes": len(s.snapshot.encode()),
            "authChecks": {"maxPerTurn": max(reads[:-2]), "open": reads[-2], "view": reads[-1]},
            "turnMs": {
                "median": round(statistics.median(times), 1),
                "p95": round(sorted(times)[math.ceil(len(times) * 0.95) - 1], 1),
                "measurements": [round(x, 1) for x in times],
            },
        }


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true", help="所有断言通过后写入验收报告")
    args = cli.parse_args()
    if not (PREVIOUS / "giftia" / "studio.py").is_file():
        cli.error(f"先把 {OLD} 的 giftia、config、harness 与 web 导出至 {PREVIOUS}")
    report = {"fromCommit": OLD, "seed": SEED, "synthetic": True, "externalCalls": 0}
    with patch("socket.socket.connect", side_effect=AssertionError("unexpected connection")):
        report["separate"] = short_shelf()
        report["mixed"] = mixed_shelf()
        runs = [capacity(size) for size in (0, 3600, 60000)] + [capacity(60000, populated=True)]
        assert all(run["authChecks"] == runs[0]["authChecks"] for run in runs)
        report["ordinaryChat"] = runs
    print(json.dumps(report, ensure_ascii=False))
    if args.write:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
