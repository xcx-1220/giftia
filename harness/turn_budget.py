"""Compare local latency on two trusted checkouts. Only a fresh replay, no network or real data."""
import argparse
from contextlib import closing
from datetime import timedelta
import json
import math
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

LINES = (
    ("我刚刚出门买了些橙子。", "有挑到甜的吗？"),
    ("车来了，先不说啦。", "路上小心。"),
    ("回来了，今天路上挺顺的。", "嗯，回来就好。"),
    ("我煎了个鸡蛋，蛋黄正好。", "那我想蘸点面包。"),
    ("窗台上的绿萝抽新芽了。", "最尖那片颜色会浅一点吧。"),
    ("吃完饭出去走了一圈。", "我也想吹吹风。"),
)


def describe(times):
    return {"n": len(times), "medianMs": round(median(times), 2),
            "p95Ms": round(sorted(times)[math.ceil(len(times)*.95)-1], 2)}


def measure(root, history, turns):
    sys.path[:0] = [str(root), str(root/"harness")]
    from psyche_replay import Replay, OWNER
    from giftia.psyche_history import remember_turn
    from giftia import brain
    assert Path(brain.__file__).resolve().is_relative_to(root)

    class Clocked(Replay):
        def turn(self, session, text, **options):
            answer = super().turn(session, text, **options)
            self.first = perf_counter_ns()
            return answer

    with TemporaryDirectory() as d, closing(Clocked(Path(d))) as r:
        r.say("早啊。", "早。")
        hub = r.service.hub
        state = hub.conversation_state("private", "")
        with r.service.db.turn():
            for i in range(history):
                r.now += timedelta(minutes=17)
                stamp = r.now.isoformat()
                text, answer = LINES[i % len(LINES)]
                session = f"i{hub.instance_no}-m-budget"
                a = hub.store.add_message(session, hub.instance_no, "user", text, stamp, speaker_id=OWNER)
                b = hub.store.add_message(session, hub.instance_no, "assistant", answer, stamp)
                remember_turn(state, a, b)
        r.restart()
        r.calls = 0
        elapsed, first = [], []
        for i in range(turns+1):
            r.now += timedelta(minutes=3)
            start = perf_counter_ns()
            r.say(*LINES[i % len(LINES)])
            elapsed.append((perf_counter_ns()-start)/1e6)
            first.append((r.first-start)/1e6)
        assert r.calls == turns+1
        print(json.dumps({"history": history, "calls": r.calls, "afterRestartMs": round(first[0], 2),
                          "first": describe(first[1:]), "throughCommit": describe(elapsed[1:]),
                          "samplesMs": [round(x, 2) for x in first[1:]]}))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--checkout", type=Path, default=Path(__file__).resolve().parents[1])
    cli.add_argument("--history", default=240, type=int)
    cli.add_argument("--turns", default=60, type=int)
    args = cli.parse_args()
    measure(args.checkout.resolve(strict=True), args.history, args.turns)
