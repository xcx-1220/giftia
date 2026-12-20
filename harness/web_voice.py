"""Optional partner-only speech. A request names a committed ordinary reply, never arbitrary text."""
from __future__ import annotations

import atexit
import os
from pathlib import Path
import json
import subprocess
import sys
from threading import BoundedSemaphore, Timer

from voice_engine import IDLE_SECONDS, PACK, PREVIEW, VERSION, CANDIDATE, MODELS, Unclear, short_name
from voice_phrasing import phrases, pause_ms
from voice_capture import MIN_BYTES, MAX_BYTES

ROOT = Path(os.environ.get("GIFTIA_VOICE_ROOT") or "/opt/giftia-harness/voice") / VERSION
ENGINE = Path(__file__).with_name("voice_engine.py")
SLOT = BoundedSemaphore(1)
INPUT_SLOT = BoundedSemaphore(1)
CAPTURE = Path(__file__).with_name("voice_capture.py")


class VoiceBusy(RuntimeError):
    pass


def input_available():
    return os.environ.get("GIFTIA_SPEECH_INPUT", "1") == "1" and CAPTURE.is_file() and available()


class Listener:
    """Preload one empty worker. Each utterance consumes it and terminates its address space."""
    empty = idle = None

    @staticmethod
    def start():
        env = {"PATH": os.defpath, "LANG": "C.UTF-8", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
        if os.name == "nt":
            env["SystemRoot"] = os.environ["SystemRoot"]
        command = [sys.executable, "-I", "-B", "-S", "-X", "utf8", str(CAPTURE.resolve()), str(ROOT)]
        return subprocess.Popen(command, env=env, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL)

    def take(self):
        if self.idle:
            self.idle.cancel()
        process, self.empty, self.idle = self.empty, None, None
        return process

    def clear(self, timer=None):
        with INPUT_SLOT:
            if self.empty and (timer is None or self.idle is timer):
                with self.take() as process:
                    if process.poll() is None:
                        process.kill()

    def prepare(self):
        if not input_available() or not INPUT_SLOT.acquire(blocking=False):
            return
        try:
            if self.empty:
                return
            self.empty = self.start()
            timer = Timer(20, lambda: self.clear(timer))
            self.idle = timer
            timer.daemon = True
            timer.start()
        except OSError:
            pass  # The actual upload can try again without preloading.
        finally:
            INPUT_SLOT.release()


LISTENER = Listener()
atexit.register(LISTENER.clear)


def transcribe(pcm):
    if not input_available() or not MIN_BYTES <= len(pcm) <= MAX_BYTES or len(pcm) % 2:
        raise ValueError("无效的录音片段。")
    if not INPUT_SLOT.acquire(blocking=False):
        raise VoiceBusy()
    try:
        process = LISTENER.take()
        if process and process.poll() is not None:
            with process:
                process = None
        with (process or LISTENER.start()) as worker:
            try:
                output, _ = worker.communicate(input=pcm, timeout=13)
            except BaseException:
                worker.kill()
                raise
        if worker.returncode or len(output) > 2600:
            raise OSError("Speech input unavailable")
        return json.loads(output)
    finally:
        INPUT_SLOT.release()


def package(linked):
    return ROOT.with_name(CANDIDATE) if linked else ROOT


def available(linked=False):
    try:
        folder = package(linked)
        return (folder.is_absolute() and ENGINE.is_file()
                and all((folder / PACK / name).is_file() for name in MODELS)
                and all((folder / "python" / module / "__init__.py").is_file()
                        for module in ("numpy", "onnxruntime", "sentencepiece")))
    except OSError:
        return False


def authorized(history, value):
    if not history.owner:
        raise PermissionError()
    linked = value.get("voice") == "r4"
    if linked:
        value = {k: v for k, v in value.items() if k != "voice"}
    if value == {"preview": True} and value["preview"] is True:
        return PREVIEW, ({"linked": True, "expression": "shy", "preview": True} if linked else None), False
    if (set(value) != {"id", "part"} or not isinstance(value["id"], str)
            or not 0 < len(value["id"]) <= 180 or type(value["part"]) is not int or value["part"] < 0):
        raise ValueError("无效的朗读请求。")
    key = value["id"]
    row = history.ordinary([key]).get(key)
    if not row:
        return None
    parts = phrases(row["reply"], linked=linked)
    if value["part"] >= len(parts):
        return None
    profile = dict(row.get("presence") or {})
    more = value["part"] + 1 < len(parts)
    if linked:
        profile.update(linked=True, more=more, continuation=value["part"] > 0)
    return parts[value["part"]], profile, more


class Reader:
    """只在 SLOT 持有期间使用。超时、异常帧和空闲都会回收独立进程。"""
    process = idle = None
    linked = False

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

    def start(self, linked=False):
        self.linked = linked
        folder = package(linked)
        env = {"PATH": os.defpath, "LANG": "C.UTF-8", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
        if os.name == "nt":
            env["SystemRoot"] = os.environ["SystemRoot"]
        command = [sys.executable, "-I", "-B", "-S", "-X", "utf8", str(ENGINE.resolve()), str(folder)]
        self.process = subprocess.Popen(command, cwd=folder, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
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
        linked = bool(request.get("linked"))
        if self.process is None or self.process.poll() is not None or linked != self.linked:
            self.close()
            self.start(linked)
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


def prepare(linked=False):
    """搭档选择自动朗读后，只和回复生成重叠加载模型，无文本、无音频、无额外请求。"""
    if not available(linked) or not SLOT.acquire(blocking=False):
        return
    try:
        if READER.process is None or READER.process.poll() is not None or linked != READER.linked:
            READER.close()
            READER.start(linked)
            READER.arm_idle_timer()
    except OSError:
        READER.close()
    finally:
        SLOT.release()


def synthesize(text, profile):
    flags = profile or {}
    linked = bool(flags.get("linked"))
    folder = package(linked)
    if not available(linked):
        raise OSError("No voice package")
    if (profile is None or flags.get("preview")) and (folder / "preview.wav").is_file():
        return (folder / "preview.wav").read_bytes()
    if profile is not None:
        clip = short_name(text)
        if clip and (folder / "short" / clip).is_file():
            return (folder / "short" / clip).read_bytes()
    if not SLOT.acquire(blocking=False):
        raise VoiceBusy()
    try:
        return READER.read({"text": text, "expression": flags.get("expression", "calm"), "linked": linked,
                            "more": bool(flags.get("more")), "continuation": bool(flags.get("continuation"))})
    finally:
        SLOT.release()
