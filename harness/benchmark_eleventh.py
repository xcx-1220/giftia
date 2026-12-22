"""把第十阶段和现在各放入独立进程。只测合成私聊的本地开销，不读服务存档，不调用模型。"""

from __future__ import annotations

import json
import math
import os
import platform
import subprocess
import sys
from argparse import ArgumentParser
from contextlib import closing
from datetime import timedelta
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

QUERIES = (
    "下雨啦，窗缝里冒了一棵草。",
    "雾里那首新曲子怎么听？",
    "我还没说完。",
    "其实，我不太想参加。",
    "周日早上八点带画笔来，写一份通知。",
    "你最近对自己有什么新发现？",
    "想听你说说你自己的看法。",
    "有点困，今天就到这儿。",
)


def milliseconds(values):
    ordered = sorted(values)
    return dict(
        n=len(values),
        median=round(median(ordered), 3),
        p95=round(ordered[math.ceil(len(values) * 0.95) - 1], 3),
        max=round(ordered[-1], 3),
    )


def worker(root):
    import psutil

    sys.path[:0] = [str(root), str(root / "harness")]
    from psyche_replay import OWNER, Replay
    from verify_growth import add, book

    import giftia.brain

    assert Path(giftia.brain.__file__).resolve().is_relative_to(root)
    process = psutil.Process()
    with TemporaryDirectory() as tmp, closing(Replay(Path(tmp))) as r:

        def deliver(text, answer="嗯。"):
            start = perf_counter()
            r.say(text, answer)
            return (perf_counter() - start) * 1000

        cold = deliver("我在这里。")
        book(r).set_decision_seed(123)
        add(book(r))
        for i, thing in enumerate(("蜻蜓", "风铃", "水杯", "落叶", "橘子", "秋千", "木桥", "跳绳")):
            r.now += timedelta(days=1)
            deliver("这首" + thing + "的曲子怎么听？", "我想先听四小节。")
            r.now += timedelta(minutes=2)
            deliver("就这么听，我喜欢先听四小节。")
            r.now += timedelta(minutes=1)
            deliver("你有没有什么想写的？", "有一个开头，先给你看草稿。")
            r.now += timedelta(minutes=4)
            deliver("我很喜欢你刚才写的那一句。")
        r.restart()
        start_calls = r.calls
        attempts, turns = [], []
        hub = r.service.hub
        for _ in range(12):
            for text in QUERIES:
                start = perf_counter()
                hub._begin_turn(text, OWNER, "c2c", is_handler=True, allow_name_model=False)
                hub._prepare(text, mark=False, private_chat_only=True)
                attempts.append((perf_counter() - start) * 1000)
        assert r.calls == start_calls
        for _ in range(4):
            for text in QUERIES:
                r.now += timedelta(minutes=2)
                turns.append(deliver(text))
        assert r.calls == start_calls + len(turns)
        info = process.memory_info()
        db = r.service.db.execute(
            "SELECT page_count*page_size FROM pragma_page_count(),pragma_page_size()"
        ).fetchone()[0]
        return dict(
            firstMs=round(cold, 2),
            prepareMs=milliseconds(attempts),
            deliveryMs=milliseconds(turns),
            peakWorkingSetBytes=getattr(info, "peak_wset", None),
            endResidentBytes=info.rss,
            dataBytes=db,
            rounds=r.calls,
        )


def compare(first, out, *, twelfth=False):
    current = Path(__file__).resolve().parents[1]
    if (
        current == first
        or (first / "giftia/together.py").exists() != twelfth
        or (first / "giftia/ordinary.py").exists()
        or not (first / "harness/psyche_replay.py").is_file()
    ):
        raise ValueError("需要独立的上一阶段源代码目录")
    runs = []
    before,after=("eleventh","twelfth") if twelfth else ("tenth","eleventh")
    for tag, root in ((before, first), (after, current), (after, current), (before, first)):
        env = dict(
            os.environ,
            PYTHONPATH=os.pathsep.join([str(root), str(root / "harness")]),
            PYTHONUTF8="1",
            PYTHONDONTWRITEBYTECODE="1",
        )
        raw = subprocess.check_output(
            [sys.executable, "-B", str(Path(__file__).resolve()), "--worker", str(root)], env=env, cwd=root
        )
        record = dict(stage=tag, **json.loads(raw.decode("utf-8").strip().splitlines()[-1]))
        runs.append(record)
        print(record, flush=True)
    data = dict(
        old="b196b6253b48" if twelfth else "58d80e52a1a0",
        platform=platform.system(),
        python=platform.python_version(),
        externalCalls=0,
        synthetic=True,
        queries=QUERIES,
        runs=runs,
    )
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--worker", type=Path)
    p.add_argument("--base", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--twelfth", action="store_true", help="用第十一阶段作为基线")
    args = p.parse_args()
    if args.worker:
        print(json.dumps(worker(args.worker.resolve())))
    elif args.base:
        name="twelfth" if args.twelfth else "eleventh"
        compare(args.base.resolve(), args.out or Path(__file__).parent / "evaluation" / name / "local.json",
                twelfth=args.twelfth)
    else:
        p.error("请传入 --base 上一阶段源代码目录")
