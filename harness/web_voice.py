"""Optional partner-only speech. A request names a committed ordinary reply, never arbitrary text."""
from __future__ import annotations

import atexit
import os
from pathlib import Path
import json
import subprocess
import sys
from threading import BoundedSemaphore, Timer

from voice_engine import IDLE_SECONDS, PACK, PREVIEW, VERSION, CANDIDATE, FIFTH, MODELS, Unclear, short_name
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


def version(requested):
    # Older callers pass a boolean. Never interpret a header value as a filesystem path.
    if requested is False or requested in ("1", "r3"):
        return "r3"
    if requested is True or requested == "r4":
        return "r4"
    if requested == "r5":
        return "r5"
    raise ValueError("未知声线。")


def package(linked):
    return {"r3": ROOT, "r4": ROOT.with_name(CANDIDATE), "r5": ROOT.with_name(FIFTH)}[version(linked)]


def available(linked=False):
    try:
        folder = package(linked)
        return (folder.is_absolute() and ENGINE.is_file()
                and all((folder / PACK / name).is_file() for name in MODELS)
                and all((folder / "python" / module / "__init__.py").is_file()
                        for module in ("numpy", "onnxruntime", "sentencepiece")))
    except (OSError, ValueError):
        return False


def authorized(history, value):
    if not history.owner:
        raise PermissionError()
    if not isinstance(value, dict):
        raise ValueError("无效的朗读请求。")
    linked = value.get("voice") in ("r4", "r5")
    fifth = value.get("voice") == "r5"
    if linked:
        value = {k: v for k, v in value.items() if k != "voice"}
    if value == {"preview": True} and value["preview"] is True:
        flags = {"linked": True, "expression": "shy", "preview": True} if linked else None
        if fifth:
            flags["fifth"] = True
        return PREVIEW, flags, False
    if (set(value) != {"id", "part"} or not isinstance(value["id"], str)
            or not 0 < len(value["id"]) <= 180 or type(value["part"]) is not int or value["part"] < 0):
        raise ValueError("无效的朗读请求。")
    key = value["id"]
    row = history.ordinary([key]).get(key)
    if not row:
        return None
    parts = phrases(row["reply"], linked=linked, fifth=fifth)
    if value["part"] >= len(parts):
        return None
    # Only display parameters are stored in history. A stale value must not select another reader or a preview.
    profile = {k: v for k, v in (row.get("presence") or {}).items()
               if k in ("expression", "gesture", "pitch", "rate", "pauseMs")}
    more = value["part"] + 1 < len(parts)
    if linked:
        profile.update(linked=True, more=more, continuation=value["part"] > 0)
    if fifth:
        profile["fifth"] = True
    return parts[value["part"]], profile, more


class Reader:
    """只在 SLOT 持有期间使用。超时、异常帧和空闲都会回收独立进程。"""
    process = idle = None
    voice = "r3"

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
        self.voice = version(linked)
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
        selected = "r5" if request.get("fifth") else version(bool(request.get("linked")))
        if self.process is None or self.process.poll() is not None or selected != self.voice:
            self.close()
            self.start(selected)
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
    """搭档选择自动朗读后，在录音或生成回复的同时加载模型。无需接收文本或音频。"""
    if not available(linked) or not SLOT.acquire(blocking=False):
        return
    try:
        if READER.process is None or READER.process.poll() is not None or version(linked) != READER.voice:
            READER.close()
            READER.start(linked)
            READER.arm_idle_timer()
    except OSError:
        READER.close()
    finally:
        SLOT.release()


def synthesize(text, profile):
    flags = profile or {}
    fifth = bool(flags.get("fifth"))
    linked = fifth or bool(flags.get("linked"))
    selected = "r5" if fifth else linked
    folder = package(selected)
    if not available(selected):
        raise OSError("No voice package")
    if (profile is None or flags.get("preview")) and (folder / "preview.wav").is_file():
        return (folder / "preview.wav").read_bytes()
    if profile is not None:
        clip = short_name(text, fifth=fifth)
        if clip and (folder / "short" / clip).is_file():
            if fifth and flags.get("more"):
                prepare("r5")
            return (folder / "short" / clip).read_bytes()
    if not SLOT.acquire(blocking=False):
        raise VoiceBusy()
    try:
        return READER.read({"text": text, "expression": flags.get("expression", "calm"), "linked": linked, "fifth": fifth,
                            "more": bool(flags.get("more")), "continuation": bool(flags.get("continuation"))})
    finally:
        SLOT.release()
