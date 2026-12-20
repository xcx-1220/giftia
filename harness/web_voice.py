"""Optional partner-only speech. A request names a committed ordinary reply, never arbitrary text."""
from __future__ import annotations

import atexit
import os
from pathlib import Path
import json
import re
import subprocess
import sys
from threading import BoundedSemaphore, Timer

from voice_engine import IDLE_SECONDS, PACK, PREVIEW, VERSION

ROOT = Path(os.environ.get("GIFTIA_VOICE_ROOT") or "/opt/giftia-harness/voice") / VERSION
ENGINE = Path(__file__).with_name("voice_engine.py")
SLOT = BoundedSemaphore(1)


class VoiceBusy(RuntimeError):
    pass


def available():
    try:
        return (ROOT.is_absolute() and (ROOT / PACK / "model.onnx").is_file()
                and (ROOT / PACK / "lexicon.txt").is_file() and (ROOT / "python/sherpa_onnx/__init__.py").is_file()
                and ENGINE.is_file())
    except OSError:
        return False


def phrases(text):
    # 只影响朗读副本，原文、引用和消息编号不变。
    text = re.sub(r"\[(?:p|m)\.\d+\]|https?://\S+|[<#*_>\x60~]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    pieces = []
    while text:
        # 第一小句尽早开口，随后在播放时预取一段。
        limit = 16 if not pieces else 24
        stop = min(limit, len(text))
        if len(text) > limit:
            stops = [m.end() for m in re.finditer(r"[。！？；，、,.!?…]\s*", text[:limit]) if m.end() >= 6]
            if stops:
                stop = stops[-1]
        phrase = text[:stop].strip()
        text = text[stop:].lstrip()
        if re.search(r"[\u3400-\u9fffA-Za-z0-9]", phrase):
            pieces.append(phrase)
    return pieces


def authorized(history, value):
    if not history.owner:
        raise PermissionError()
    if value == {"preview": True} and value["preview"] is True:
        return PREVIEW, None, False
    if (set(value) != {"id", "part"} or not isinstance(value["id"], str)
            or not 0 < len(value["id"]) <= 180 or type(value["part"]) is not int or value["part"] < 0):
        raise ValueError("无效的朗读请求。")
    key = value["id"]
    row = history.ordinary([key]).get(key)
    if not row:
        return None
    parts = phrases(row["reply"])
    if value["part"] >= len(parts):
        return None
    return parts[value["part"]], row.get("presence", {}), value["part"] + 1 < len(parts)


class Reader:
    """只在 SLOT 持有期间使用。超时、异常帧和空闲都会回收独立进程。"""
    process = idle = None

    def close(self):
        if self.idle:
            self.idle.cancel()
            self.idle = None
        if self.process:
            process, self.process = self.process, None
            with process:
                if process.poll() is None:
                    process.kill()

    def expire(self, timer):
        with SLOT:
            if self.idle is timer:
                self.close()

    def start(self):
        env = {"PATH": os.defpath, "LANG": "C.UTF-8", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
        if os.name == "nt":
            env["SystemRoot"] = os.environ["SystemRoot"]
        command = [sys.executable, "-I", "-B", "-S", "-X", "utf8", str(ENGINE.resolve()), str(ROOT)]
        self.process = subprocess.Popen(command, cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL)

    def read(self, request):
        if self.idle:
            self.idle.cancel()
            self.idle = None
        if self.process is None or self.process.poll() is not None:
            self.close()
            self.start()
        process = self.process
        watchdog = Timer(23, process.kill)
        watchdog.daemon = True
        watchdog.start()
        try:
            process.stdin.write(json.dumps(request).encode() + b"\n")
            process.stdin.flush()
            size = int.from_bytes(process.stdout.read(4), "big")
            if not 100 < size < 3_000_000:
                raise OSError("Voice synthesis unavailable")
            data = process.stdout.read(size)
            if len(data) != size or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
                raise OSError("Incomplete audio")
        except OSError:
            self.close()
            raise
        finally:
            watchdog.cancel()
        timer = Timer(IDLE_SECONDS - 2, lambda: self.expire(timer))
        timer.daemon = True
        self.idle = timer
        timer.start()
        return data


READER = Reader()
atexit.register(READER.close)


def synthesize(text, profile):
    if not available():
        raise OSError("No voice package")
    if profile is None and (ROOT / "preview.wav").is_file():
        return (ROOT / "preview.wav").read_bytes()
    if not SLOT.acquire(blocking=False):
        raise VoiceBusy()
    try:
        style = profile or {}
        return READER.read({"text": text, "rate": max(.72, min(.96, style.get("rate", 1.) * .82)),
                            "pitch": max(1.055, min(1.15, style.get("pitch", 1.) * 1.108))})
    finally:
        SLOT.release()
