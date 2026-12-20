"""Time a synthetic HTTP conversation while a previous reply is being synthesized locally."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from math import ceil
import os
from pathlib import Path
from statistics import median
import sys
from threading import Event
from time import monotonic, sleep
from urllib.request import Request
from uuid import uuid4

SENTENCES = (
    ("我在折一只纸船。", "窗边的纸船还在呢。"),
    ("我翻到那一页了。", "我把那一页折起来了。"),
)


def describe(rows):
    times = sorted(i["replyMs"] for i in rows)
    result = {"count": len(times), "medianMs": round(median(times), 2),
              "p95Ms": times[ceil(len(times)*.95)-1], "maxMs": times[-1]}
    if "marginMs" in rows[0]:
        result["beforeAudio"] = sum(r["marginMs"] > 0 for r in rows)
    return result


def run(args):
    # The comparison tree supplies the gateway, the character code and the synthetic model alike.
    root = args.checkout.resolve(strict=True)
    sources = [str(root / "harness"), str(root)]
    sys.path[:0] = sources
    os.environ["PYTHONPATH"] = os.pathsep.join(sources + [os.environ.get("PYTHONPATH", "")])
    from stage1 import HOST, Lab, SOURCE
    from verify import OPENER
    from verify_stage4 import OWNER, WebCheck, load_tokens, setup
    from voice_engine import short_name
    assert SOURCE == root / "harness" and not any(short_name(t) for _, t in SENTENCES)
    lab = Lab(Path(__file__).resolve().parent / ".stage1" / "overlap" / uuid4().hex[:10],
              args.gateway_port, args.model_port)
    setup(lab)
    web = WebCheck(lab)
    with web.serve(), ThreadPoolExecutor(max_workers=1) as executor:
        state = web.state()
        assert state["voiceEnabled"] and (not args.r4 or state["voiceCandidate"])
        view = state["conversation"]
        headers = {"Authorization": "Bearer " + load_tokens(lab.root)[OWNER],
                   "X-Conversation": view, "Content-Type": "application/json"}
        base = f"http://{HOST}:{lab.gateway_port}/api/web"

        def speak(previous, r4, started):
            payload = {"id": previous, "part": 0}
            if r4:
                payload["voice"] = "r4"
            request = Request(base + "/voice", json.dumps(payload).encode(), headers)
            start = monotonic()
            started.set()
            with OPENER.open(request, timeout=35) as response:
                data = response.read()
                end = monotonic()
                assert response.headers.get_content_type() == "audio/wav"
                assert data[:4] == b"RIFF" and data[8:12] == b"WAVE" and len(data) > 44
            return start, end

        def chat(index, text, reply):
            key = f"letter-{index}"
            payload = {"requestId": key, "text": text, "attachmentId": None}
            request = Request(base + "/turns", json.dumps(payload).encode(), headers)
            refresh = Request(base + "/state", headers={**headers, "X-Wait-Reply": key})
            start = monotonic()
            with OPENER.open(request, timeout=15) as response:
                assert response.status == 202
                response.read()
            accepted = monotonic()
            while monotonic() - start < 30:
                with OPENER.open(refresh, timeout=15) as response:
                    items = json.load(response)["items"]
                row = next((i for i in items if i["id"] == key), None)
                if row and row["status"] == "ready":
                    end = monotonic()
                    assert row["reply"] == reply
                    return start, accepted, end
                assert not row or row["status"] in ("queued", "running", "committing")
                sleep(.025)
            raise TimeoutError(key)

        records = []
        phases = ["first"] + ["plain"] * args.rounds + ["r3-first"] + ["r3"] * args.rounds
        if args.r4:
            phases += ["r4-first"] + ["r4"] * args.rounds
        for i, name in enumerate(phases):
            text, reply = SENTENCES[i % len(SENTENCES)]
            web.plan(text, {"text": reply})
            talking = name.startswith("r")
            if talking:
                started = Event()
                speech = executor.submit(speak, f"letter-{i-1}", name.startswith("r4"), started)
                assert started.wait(5)
                sleep(.2)
            start, accepted, end = chat(i, text, reply)
            row = {"turn": i+1, "phase": name, "acceptedMs": round(1000*(accepted-start), 2),
                   "replyMs": round(1000*(end-start), 2)}
            if talking:
                before, after = speech.result()
                row.update(audioMs=round(1000*(after-before), 2), marginMs=round(1000*(after-end), 2))
                # Enqueue must work during synthesis. Keep slow replies (including a periodic
                # Harness process replacement) in the distribution, even when the audio wins.
                assert before < start < accepted < after, row
            records.append(row)
            print(json.dumps(row), flush=True)
        assert len(web.requests()) == len(records)
        assert [i["id"] for i in web.state()["items"]] == [f"letter-{n}" for n in range(len(records))]
        summary = {p: describe([r for r in records if r["phase"] == p]) for p in dict.fromkeys(phases)}
        report = {"requests": len(records), "summary": summary, "measurements": records}
        (lab.root / "overlap.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        for name in ("r3-first", "r4-first"):
            if name in summary:
                assert summary[name]["beforeAudio"] == 1, summary
        print("PASS", lab.root.name, json.dumps(summary))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--checkout", type=Path, default=Path(__file__).resolve().parents[1])
    cli.add_argument("--rounds", type=int, choices=range(1, 39), default=20)
    cli.add_argument("--r4", action="store_true", help="Also try the optional fourth voice")
    cli.add_argument("--gateway-port", type=int, default=19176)
    cli.add_argument("--model-port", type=int, default=19177)
    run(cli.parse_args())
