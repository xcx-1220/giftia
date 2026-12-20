"""Optional partner-only speech. A request names a committed ordinary reply, never arbitrary text."""
from __future__ import annotations

import atexit
import os
from pathlib import Path
import json
import subprocess
import sys
from threading import BoundedSemaphore, Timer

from voice_engine import IDLE_SECONDS, PACK, PREVIEW, VERSION, MODELS, Unclear, short_name
from voice_phrasing import phrases, pause_ms

ROOT = Path(os.environ.get("GIFTIA_VOICE_ROOT") or "/opt/giftia-harness/voice") / VERSION
ENGINE = Path(__file__).with_name("voice_engine.py")
SLOT = BoundedSemaphore(1)


class VoiceBusy(RuntimeError):
    pass


def available():
    try:
        return (ROOT.is_absolute() and ENGINE.is_file()
                and all((ROOT / PACK / name).is_file() for name in MODELS)
                and all((ROOT / "python" / module / "__init__.py").is_file()
                        for module in ("numpy", "onnxruntime", "sentencepiece")))
    except OSError:
        return False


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

    def arm_idle_timer(self):
        timer = Timer(IDLE_SECONDS - 2, lambda: self.expire(timer))
        timer.daemon = True
        self.idle = timer
        timer.start()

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
            if size != 4 and not 100 < size < 500_000:
                raise OSError("Voice synthesis unavailable")
            data = process.stdout.read(size)
            if len(data) != size or (data != b"skip" and (data[:4] != b"RIFF" or data[8:12] != b"WAVE")):
                raise OSError("Incomplete audio")
        except OSError:
            self.close()
            raise
        finally:
            watchdog.cancel()
        self.arm_idle_timer()
        if data == b"skip":
            raise Unclear()
        return data


READER = Reader()
atexit.register(READER.close)


def prepare():
    """搭档选择自动朗读后，只和回复生成重叠加载模型，无文本、无音频、无额外请求。"""
    if not available() or not SLOT.acquire(blocking=False):
        return
    try:
        if READER.process is None or READER.process.poll() is not None:
            READER.close()
            READER.start()
            READER.arm_idle_timer()
    except OSError:
        READER.close()
    finally:
        SLOT.release()


def synthesize(text, profile):
    if not available():
        raise OSError("No voice package")
    if profile is None and (ROOT / "preview.wav").is_file():
        return (ROOT / "preview.wav").read_bytes()
    if profile is not None:
        clip = short_name(text)
        if clip and (ROOT / "short" / clip).is_file():
            return (ROOT / "short" / clip).read_bytes()
    if not SLOT.acquire(blocking=False):
        raise VoiceBusy()
    try:
        return READER.read({"text": text, "expression": (profile or {}).get("expression", "calm")})
    finally:
        SLOT.release()
