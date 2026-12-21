"""同一份临时满书架，交错运行第十、十一阶段的普通聊天和房间读取。同机负载下的有限样本。"""

from __future__ import annotations

import json
import sqlite3
import tracemalloc
from argparse import ArgumentParser
from contextlib import closing
from datetime import timedelta
from math import ceil
from pathlib import Path
from shutil import copyfile
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter, process_time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent / ".stage1" / "eleventh-20261221"
COMMIT = "58d80e52a1a0"
REPORT = Path(__file__).resolve().parent / "evaluation" / "eleventh" / "studio_capacity.json"
WORKER = """
import json
import os
from pathlib import Path
import runpy
import sys
options = json.loads(sys.argv[2])
os.environ["GIFTIA_RETRIEVAL_ROOT"] = str(Path(options["audit"]).parent / ".stage1" / "encoders")
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "2"
runpy.run_path(options["audit"])["probe"](Path(sys.argv[3]), options)
"""


def probe(source, options):
    """由隔离进程调用。版本、代码入口与被测数据库分别指定。"""
    from audit_studio import LINES
    from long_studio import logbook, wire
    from psyche_replay import Replay
    from verify_growth import add, book
    from web_studio import compact_view

    import giftia.studio as studio
    from giftia import semantic
    from giftia.shared_reading import page_stamp

    assert Path(studio.__file__).resolve().parents[1] == source.resolve()
    root = Path.cwd()
    with (
        patch("socket.socket.connect", side_effect=AssertionError("unexpected connection")),
        closing(Replay(root)) as r,
    ):
        if "build" in options:
            r.say("周末我去过桥下。", "那里安静吗？")
            with closing(sqlite3.connect(options["empty"])) as target:
                r.service.db.backup(target)
            # 沿用第十阶段的容量投影。人工填满每页的阅读标记，不把它计作主动阅读。
            for n in range(1, studio.LIMIT + 1):
                text = f"第{n}册。" + logbook(60_000, weather=n % 2 == 0)
                add(book(r), text[:60_000], f"压力验证第{n}册")
            s = book(r)
            for item in s.items:
                for pos, part in enumerate(s.reading.book(item), 1):
                    if pos > len(item["steps"]):
                        row = studio.stamp(
                            "read",
                            r.now,
                            page=pos,
                            lens="detail",
                            quote=part.strip()[:14],
                            note="验收不同页码",
                            proof=[],
                        )
                        row["pageStamp"] = page_stamp(s.key, item, row)
                        item["steps"].append(row)
            s.save()
            with closing(sqlite3.connect(options["build"])) as target:
                r.service.db.backup(target)
            return
        r.serial = 1
        # 第十版的导出目录只有源码。两版共享同一个检索模型目录，分开记录首次加载和稳态。
        start = perf_counter()
        encoder = semantic.load(semantic.root())
        if encoder:
            encoder.encode(["清早有风。"])
        warmup = round((perf_counter() - start) * 1000, 2)
        reads, wall = [], []
        check = studio.Studio.require_access

        def count(s):
            reads[-1] += 1
            return check(s)

        with patch.object(studio.Studio, "require_access", count):
            t = process_time()
            for line in LINES * 4:
                r.now += timedelta(minutes=1)
                reads.append(0)
                start = perf_counter()
                answer = r.say(*line)
                wall.append(round((perf_counter() - start) * 1000, 2))
                assert "压力验证" not in answer
            cpu = round((process_time() - t) * 1000 / len(wall), 2)
            reads.append(0)
            s = book(r)
            reads.append(0)
            view = s.view("")
            reads.append(0)
            room = s.room()
        assert r.calls == len(wall)
        assert len(s.items) == (studio.LIMIT if options["full"] else 0)
        assert not s.unverified and all(len(i["text"]) == 60_000 for i in s.items)
        pages = sum(map(len, s.reading.notes.values()))
        assert pages == sum(len(s.reading.book(i)) for i in s.items)
        # 内存单独测一次，不拖慢前面的计时。只统计 Python 追踪到的临时分配。
        tracemalloc.start()
        observed = book(r).room()
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        assert observed == room
        result = dict(
            encoder=semantic.VERSION if encoder else None,
            encoderWarmupMs=warmup,
            books=len(s.items),
            pages=pages,
            chatMs=wall,
            cpuMsPerTurn=cpu,
            roomPythonPeak=peak,
            auth=dict(maxPerChat=max(reads[:-3]), open=reads[-3], view=reads[-2], room=reads[-1]),
            bytes=dict(stored=len(s.snapshot.encode()), compact=wire(compact_view(view)), room=wire(room)),
        )
        (root / "result.json").write_text(json.dumps(result), encoding="utf-8")


def aggregate(runs):
    elapsed = sorted(t for run in runs for t in run["chatMs"])
    rest = sorted(t for run in runs for t in run["chatMs"][1:])
    return dict(
        turns=len(elapsed),
        medianMs=round(median(elapsed), 2),
        p95Ms=elapsed[ceil(0.95 * len(elapsed)) - 1],
        firstMs=[r["chatMs"][0] for r in runs],
        laterMedianMs=round(median(rest), 2),
        laterP95Ms=rest[ceil(0.95 * len(rest)) - 1],
        laterMaxMs=rest[-1],
        cpuMsPerTurn=round(median(r["cpuMsPerTurn"] for r in runs), 2),
        roomPythonPeak=round(median(r["roomPythonPeak"] for r in runs)),
        runs=runs,
    )


def compare():
    import long_studio as legacy

    source = {"ten": ROOT / "base", "eleven": Path(__file__).resolve().parents[1]}
    if not (source["ten"] / "giftia" / "studio.py").is_file():
        raise SystemExit(f"先将 {COMMIT} 原程序导出至 {source['ten']}")
    base = ROOT / "studio"
    base.mkdir(parents=True, exist_ok=True)
    report = dict(
        synthetic=True,
        externalCalls=0,
        previousCommit=COMMIT,
        projectedReadMarks=True,
        order=[["ten", "eleven"], ["eleven", "ten"]],
    )
    with TemporaryDirectory(dir=base, prefix="capacity-") as tmp, patch.object(legacy, "LEGACY", WORKER):
        temp = Path(tmp)
        audit = str(Path(__file__).resolve())
        empty, full = temp / "empty.db", temp / "full.db"
        with patch.object(legacy, "PREVIOUS", source["ten"]):
            legacy.previous(temp, "build", audit=audit, build=str(full), empty=str(empty))
        for name, db in (("empty", empty), ("full", full)):
            runs = {k: [] for k in source}
            for pair in report["order"]:
                for version in pair:
                    with TemporaryDirectory(dir=temp) as copy, patch.object(legacy, "PREVIOUS", source[version]):
                        folder = Path(copy)
                        copyfile(db, folder / "dialogue.db")
                        legacy.previous(folder, "run", audit=audit, full=db == full)
                        sample = json.loads((folder / "result.json").read_text(encoding="utf-8"))
                        print(
                            name,
                            version,
                            "median",
                            round(median(sample["chatMs"]), 2),
                            "CPU",
                            sample["cpuMsPerTurn"],
                            sample["auth"],
                            flush=True,
                        )
                        runs[version].append(sample)
            report[name] = {k: aggregate(v) for k, v in runs.items()}
            assert len({s["pages"] for group in runs.values() for s in group}) == 1
            assert len({s["encoder"] for group in runs.values() for s in group}) == 1
    for version in source:
        assert all(
            r["auth"] == report["empty"][version]["runs"][0]["auth"]
            for group in ("full", "empty")
            for r in report[group][version]["runs"]
        )
    return report


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    cli.add_argument("--repeat", action="store_true", help="另建两份同规格快照复测一次，保留第一次数据")
    args = cli.parse_args()
    data = compare()
    if args.repeat:
        data["repeat"] = compare()
    print(json.dumps(data, ensure_ascii=False))
    if args.write:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
