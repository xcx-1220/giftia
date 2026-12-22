"""Pair synthetic input with actual ASR, approved script answers, local synthesis and Edge playback.

This is a disposable loopback fixture. It only accepts the built-in synthetic turns in order.
No sign-in, user text, microphone, system playback or access to recorded sessions is involved.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from argparse import ArgumentParser
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from secrets import token_hex
from statistics import median
from threading import Thread
from time import perf_counter, sleep
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent / "voice_lab"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from exchange_session import samples, script, service

from giftia.presence import Presence

VIEW = "synthetic-voice-rehearsal"


CUTS = ("opening", "middle", "join")
DIALOGUE = ("thoughtful", "你要搬家了呀。我还想问问窗台上那盆薄荷，换个地方还能不能长得这么好。")
CORRECTED = ("calm", "是你室友要搬家。我刚才听成你了。")


def cues(interruptions):
    if not interruptions:
        return script()
    source = Path(__file__).resolve().parent / "voice_sources" / "prompt_ninth.txt"
    prompts = [s for s in source.read_text("utf8").splitlines() if s and not s.startswith("[")]
    return [(p, *answer) for p, answer in zip(prompts, (DIALOGUE, CORRECTED), strict=True)] * len(CUTS)


def load_inputs(work, interruptions=False):
    import numpy as np
    from scipy.signal import resample_poly

    for prompt, mood, reply in cues(interruptions):
        path = work / "incoming" / (sha256(prompt.encode()).hexdigest()[:20] + ".npy")
        wave = np.load(path, allow_pickle=False)
        if wave.ndim != 1 or len(wave) > 360000 or not np.isfinite(wave).all():
            raise ValueError("Expected a short synthetic input")
        raw = np.clip(resample_poly(wave, 2, 3) * 32767, -32767, 32767).astype("<i2").tobytes()
        # A digital estimate of the last audible source sample, not a microphone event.
        activity = np.flatnonzero(np.abs(np.frombuffer(raw, "<i2").astype(np.int32)) >= 132)
        if not activity.size:
            raise ValueError("Silent input")
        yield prompt, mood, reply, raw, (int(activity[-1]) + 1) / 16


class Trial:
    def __init__(self, voice, work, interruptions=False):
        self.voice = voice
        self.interruptions = interruptions
        self.inputs = list(load_inputs(work, interruptions))
        self.rows = []
        self.started = perf_counter()
        self.current = None
        self.passage = SimpleNamespace(
            owner=True,
            ordinary=lambda ids: {self.current["id"]: self.current} if self.current else {},
        )
        self.prefix = "/" + token_hex(16) + "/"

    def now(self):
        return round((perf_counter() - self.started) * 1000, 2)

    def next(self, value):
        i = len(self.rows)
        if i >= len(self.inputs) or value != {"index": i}:
            raise ValueError("Unexpected trial step")
        prompt, mood, reply, raw, active_ms = self.inputs[i]
        turn = {"turn": i + 1, "parts": [], "input": prompt, "reply": reply}
        if self.interruptions and i % 2 == 0:
            turn["cut"] = CUTS[i // 2]
        elif not self.interruptions and i == 6:
            turn["cut"] = "fixed"
        self.rows.append(turn)
        if i == 0:
            service.prepare(self.voice)
        service.LISTENER.prepare()
        turn["inputStartMs"] = self.now()
        sleep(len(raw) / 32000)
        turn["inputEndMs"] = self.now()
        turn["lastInputSignalMs"] = round(turn["inputStartMs"] + active_ms, 2)
        result = service.transcribe(raw)
        turn.update(asrDoneMs=self.now(), asr=result["text"])
        turn["confirmed"] = not result["uncertain"] and result["text"] == re.sub(r"\W+", "", prompt)
        if not turn["confirmed"]:
            raise ValueError("Synthetic input needs correction")
        self.current = {
            "id": f"script-{i}",
            "kind": "turn",
            "status": "ready",
            "text": prompt,
            "reply": reply,
            "presence": Presence(mood, "still", "normal").public(),
            "citations": [],
        }
        turn["scriptSelectedMs"] = self.now()
        return self.current

    def speech(self, value):
        if not self.current or value.get("voice") != self.voice:
            raise ValueError("Unexpected voice")
        turn = self.rows[-1]
        if "stop" in value:
            if not turn.get("cut") or "stop" in turn:
                raise ValueError("Unexpected stop")
            started = self.now()
            key = service.playback_key(VIEW, value["stop"], self.voice)
            active = service.READER.active == key
            service.interrupt(self.passage, value, view=VIEW)
            stop = turn["stop"] = {"receivedMs": started, "sentMs": self.now(), "active": active}
            try:
                service.authorized(self.passage, {"voice": self.voice, "id": self.current["id"], "part": 1,
                                                  "playback": value["stop"]}, view=VIEW)
            except service.VoiceInterrupted:
                stop["refusedLateRead"] = True
                return 200, b"{}", {}
            raise ValueError("A cancelled read was revived")
        if value.get("id") != self.current["id"] or "playback" not in value:
            raise ValueError("The player did not request the current scripted reply")
        original = service.authorized(self.passage, value, view=VIEW)
        if not original:
            raise ValueError("Unexpected part")
        text, profile, more = original
        args = {key: profile[key] for key in ("fifth", "sixth", "seventh", "eighth", "ninth", "expression")
                if key in profile}
        name = service.short_name(text, **args)
        fixed = bool(name and (service.package(self.voice) / "short" / name).is_file())
        part = {"n": value["part"], "text": text, "fixed": fixed, "synthesisStartMs": self.now()}
        turn["parts"].append(part)
        try:
            data = service.synthesize(text, profile)
        except service.VoiceInterrupted:
            part["discardedMs"] = self.now()
            return 409, b"{}", {}
        except service.Unclear:
            part["blockedMs"] = self.now()
            return 422, b"{}", {}
        except service.VoiceBusy:
            part["busyMs"] = self.now()
            return 429, b"{}", {}
        if original != service.authorized(self.passage, value, view=VIEW):
            raise ValueError("The scripted reply was replaced")
        delay = service.pause_ms(text, profile) if more else 0
        part.update(readyMs=self.now(), audioMs=len(samples(data)) / 48, pauseMs=delay)
        return (
            200,
            data,
            {
                "Content-Type": "audio/wav",
                "X-Voice-More": "1" if more else "0",
                "X-Voice-Pause-Ms": str(delay),
            },
        )


class Loopback(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        trial = self.server.trial
        headers = {}
        try:
            count = int(self.headers.get("Content-Length", 0))
            if not self.path.startswith(trial.prefix) or not 0 < count <= 1024:
                raise ValueError("Unexpected local route")
            value = json.loads(self.rfile.read(count))
            if not isinstance(value, dict):
                raise TypeError("Invalid message")
            path = self.path[len(trial.prefix) :]
            if path == "clock" and not value:
                code, payload = 200, json.dumps({"ms": trial.now()}).encode()
            elif path == "next":
                code, payload = 200, json.dumps(trial.next(value), ensure_ascii=False).encode()
            elif path == "voice":
                code, payload, headers = trial.speech(value)
            else:
                raise ValueError("Unexpected operation")
        except (KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
            print("Rehearsal error:", type(error).__name__, str(error)[:150], file=sys.stderr)
            code, payload = 400, b"{}"
        try:
            self.send_response(code)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            headers.setdefault("Content-Type", "application/json")
            for key, value in headers.items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(payload)
        except ConnectionError:
            pass  # The cancelled browser request has already been closed.


def combine(trial, events):
    offsets = events["clocks"]
    sync = min(offsets, key=lambda row: row["span"])
    if sync["span"] > 60 or len(trial.rows) != len(trial.inputs) or events["permission"]:
        raise ValueError("Clock synchronisation or fixture failure")
    readings, starts = [], []
    for turn, played in zip(trial.rows, events["rows"], strict=True):
        if turn["turn"] != played["turn"]:
            raise ValueError("Unexpected playback order")
        for key, value in played.items():
            if key == "turn":
                continue
            if key == "segments":
                value = [{k: round(v + sync["shift"], 2) if k in ("start", "first", "last", "end") else v
                          for k, v in segment.items()} for segment in value]
            if key.endswith("Ms"):
                value = round(value + sync["shift"], 2)
            turn[key] = value
        expected = [p for p in turn["parts"] if "readyMs" in p]
        if (len(expected) != turn["played"] and not turn.get("cut")) or not expected:
            raise ValueError("Missing a synthesized segment")
        if turn["firstSignalMs"] < expected[0]["readyMs"] - sync["span"]:
            raise ValueError("Signal detected out of sequence")
        readings.append(round(turn["firstSignalMs"] - turn["inputEndMs"], 2))
        starts.append(round(turn["firstSignalMs"] - turn["playingMs"], 2))
    stops = []
    for i, row in enumerate(trial.rows):
        if not row.get("cut"):
            continue
        if not row["stop"]["refusedLateRead"] or row["played"] != 1:
            raise ValueError("Bad interruption")
        if row["cut"] == "join" and ("endedMs" not in row or row["stopClickMs"] < row["endedMs"]):
            raise ValueError("Stop was not in a segment gap")
        if row["cut"] != "join" and row["lastSignalMs"] < row["stopClickMs"] - 170:
            raise ValueError("Stop was not during speech")
        stops.append({
            "cut": row["cut"],
            "stopToPausedMs": round(row["pauseMs"] - row["stopClickMs"], 2),
            "lastSignalAfterStopMs": round(max(0.0, row["lastSignalMs"] - row["stopClickMs"]), 2),
            "stopToNextSignalMs": round(trial.rows[i+1]["firstSignalMs"] - row["stopClickMs"], 2),
        })
    if [s["cut"] for s in stops] != (list(CUTS) if trial.interruptions else ["fixed"]):
        raise ValueError("Missed an interruption")
    return {
        "voice": trial.voice,
        "source": "synthetic input, scripted response, loopback UI, unmonitored Web Audio stream",
        "clockRttMs": sync["span"],
        "signalThreshold": events["threshold"],
        "microphoneCalls": events["permission"],
        "turns": trial.rows,
        "inputEndToFirstSignalMs": readings,
        "medianInputEndToFirstSignalMs": median(readings),
        "medianPlayingToFirstSignalMs": median(starts),
        "interruptions": stops,
        **({} if trial.interruptions else {k: v for k, v in stops[0].items() if k != "cut"}),
    }


def run(work, voice, output, interruptions=False):
    if output.exists() or not service.available(voice) or not service.input_available():
        raise ValueError("Use a new destination and installed voices")
    trial = Trial(voice, work, interruptions)
    driver = Path(__file__).with_name("verify_voice8_live.js")
    with ThreadingHTTPServer(("127.0.0.1", 0), Loopback) as server:
        server.trial = trial
        bridge = f"http://127.0.0.1:{server.server_port}{trial.prefix}"
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            result = subprocess.run(
                ["node", str(driver), voice, bridge, "interruptions" if interruptions else "conversation"],
                timeout=470,  # All nine turns including playback. The service keeps its per-request deadline.
                stdout=subprocess.PIPE,
                encoding="utf8",
                check=True,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            report = combine(trial, json.loads(result.stdout))
            with output.open("x", encoding="utf8", newline="\n") as stream:
                json.dump(report, stream, indent=1, ensure_ascii=False, allow_nan=False)
                stream.write("\n")
            print(json.dumps({k: v for k, v in report.items() if k != "turns"}))
        finally:
            server.shutdown()
            worker.join()
            service.LISTENER.clear()
            service.READER.close()


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path)
    cli.add_argument("voice", choices=("r7", "r8", "r9"))
    cli.add_argument("output", type=Path)
    cli.add_argument("--interruptions", action="store_true")
    run(**vars(cli.parse_args()))
