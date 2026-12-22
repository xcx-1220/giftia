"""Optional partner-only speech. A request names a committed ordinary reply, never arbitrary text."""
from __future__ import annotations

import atexit
import os
from pathlib import Path
import json
import re
import subprocess
import sys
from threading import BoundedSemaphore, Lock, Timer
from time import monotonic

from voice_engine import (IDLE_SECONDS, PACK, PREVIEW, VERSION, CANDIDATE, FIFTH, SIXTH, SEVENTH, EIGHTH, NINTH, MODELS, Unclear,
                          VoiceInterrupted, short_name)
from voice_phrasing import phrases, pause_ms as pause_ms, spoken_mood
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


# Each new reader inherits all capabilities of its predecessor. The public protocol keeps
# its original selectors, while the worker receives only capabilities from this table.
RELEASES = (("r4", CANDIDATE, "linked"), ("r5", FIFTH, "fifth"), ("r6", SIXTH, "sixth"),
            ("r7", SEVENTH, "seventh"), ("r8", EIGHTH, "eighth"), ("r9", NINTH, "ninth"))
FOLDERS = {code: folder for code, folder, _ in RELEASES}
STOPPABLE = tuple(code for code, _, _ in RELEASES[2:])


def features(voice):
    flags = {}
    for code, _, key in RELEASES:
        flags[key] = True
        if code == voice:
            return flags
    return {}


def selection(flags):
    return next((code for code, _, key in reversed(RELEASES) if flags.get(key)), "r3")


def version(requested):
    # Older callers pass a boolean. Never interpret a header value as a filesystem path.
    if requested is False or requested in ("1", "r3"):
        return "r3"
    if requested is True or requested == "r4":
        return "r4"
    if isinstance(requested, str) and requested in FOLDERS:
        return requested
    raise ValueError("未知声线。")


def package(linked):
    code = version(linked)
    return ROOT if code == "r3" else ROOT.with_name(FOLDERS[code])


def available(linked=False):
    try:
        folder = package(linked)
        return (folder.is_absolute() and ENGINE.is_file()
                and all((folder / PACK / name).is_file() for name in MODELS)
                and all((folder / "python" / module / "__init__.py").is_file()
                        for module in ("numpy", "onnxruntime", "sentencepiece")))
    except (OSError, ValueError):
        return False


def playback_key(view, token, voice="r6"):
    if (not isinstance(view, str) or not view or not isinstance(token, str)
            or not re.fullmatch("[0-9a-f]{32}", token) or voice not in STOPPABLE):
        raise ValueError("无效的朗读标记。")
    # R6 的两元键保持兼容。同一视图切换声线时，旧的迟到停止请求不应取消新声线。
    return (view, token) if voice == "r6" else (view, token, voice)


def interrupt(history, value, *, view):
    if not history.owner:
        raise PermissionError()
    if not isinstance(value, dict) or set(value) != {"voice", "stop"} or value["voice"] not in STOPPABLE:
        raise ValueError("无效的停止请求。")
    READER.stop(playback_key(view, value["stop"], value["voice"]))


def authorized(history, value, *, view=None):
    if not history.owner:
        raise PermissionError()
    if not isinstance(value, dict):
        raise ValueError("无效的朗读请求。")
    voice = value.get("voice")
    options = features(voice)
    if options:
        value = {k: v for k, v in value.items() if k != "voice"}
    if value == {"preview": True} and value["preview"] is True:
        flags = dict(options, expression="shy", preview=True) if options else None
        return PREVIEW, flags, False
    playback = None
    if voice in STOPPABLE and "playback" in value:
        playback = playback_key(view, value.pop("playback"), voice)
    if (set(value) != {"id", "part"} or not isinstance(value["id"], str)
            or not 0 < len(value["id"]) <= 180 or type(value["part"]) is not int or value["part"] < 0):
        raise ValueError("无效的朗读请求。")
    key = value["id"]
    if playback:
        READER.check(playback)
    row = history.ordinary([key]).get(key)
    # 每次取分句和合成后复核都要看当前边界，旧回复里的称呼也可能已经停用。
    if not row or (hasattr(history, "can_voice") and not history.can_voice(row["reply"], row.get("messageId"))):
        return None
    presence = row.get("presence") or {}
    parts = phrases(row["reply"], **options, expression=presence.get("expression"))
    if value["part"] >= len(parts):
        return None
    # Only display parameters are stored in history. A stale value must not select another reader or a preview.
    profile = {k: v for k, v in presence.items()
               if k in ("expression", "gesture", "pitch", "rate", "pauseMs")}
    more = value["part"] + 1 < len(parts)
    if options:
        profile.update(options, more=more, continuation=value["part"] > 0)
    if playback:
        profile["playback"] = playback
    if options.get("eighth"):
        profile["expression"] = spoken_mood(parts, value["part"], profile.get("expression", "calm"))
    return parts[value["part"]], profile, more


class Reader:
    """SLOT 串行合成。停止信号走独立的小锁，不能等合成结束才能停。"""
    process = idle = None
    voice = "r3"

    def __init__(self):
        self.control = Lock()
        self.replacement = BoundedSemaphore(1)
        self.stopped = {}
        self.active = None
        self.serial = 0

    def check(self, key):
        # 只记很短时间的播放标记，防止已取消的预取分段稍晚到达。这里不接触文本或音频。
        if key is not None:
            with self.control:
                if self.stopped.get(key, 0) > monotonic():
                    raise VoiceInterrupted()

    def stop(self, key):
        with self.control:
            now = monotonic()
            if self.stopped.get(key, 0) > now:
                return
            self.stopped = {k: expiry for k, expiry in self.stopped.items() if expiry > now}
            if len(self.stopped) >= 64:
                del self.stopped[next(iter(self.stopped))]
            self.stopped[key] = now + 30
            if self.active == key and self.process:
                try:
                    self.process.stdin.write(json.dumps({"stop": self.serial}).encode() + b"\n")
                    self.process.stdin.flush()
                except (OSError, ValueError):
                    pass  # A dead worker will also be reaped by read().

    def take_after_stop(self, playback):
        """冷启动时替换朗读。只允许同一视图的一个新任务短暂等候已经取消的旧任务。"""
        if not playback:
            return False
        with self.control:
            if (not self.active or self.active[0] != playback[0]
                    or self.stopped.get(self.active, 0) <= monotonic()):
                return False
        if not self.replacement.acquire(blocking=False):
            return False
        try:
            for _ in range(45):
                self.check(playback)
                if SLOT.acquire(timeout=.1):
                    return True
            return False
        finally:
            self.replacement.release()

    def close(self):
        with self.control:
            self.active = None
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
        if self.voice in STOPPABLE:
            env["MALLOC_ARENA_MAX"] = "1"
            if os.environ.get("GIFTIA_VOICE_SERIAL") == "1":
                env["GIFTIA_VOICE_SERIAL"] = "1"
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

    def read(self, request, *, playback=None):
        if self.idle:
            self.idle.cancel()
            self.idle = None
        selected = selection(request)
        sixth = selected in STOPPABLE
        if self.process is None or self.process.poll() is not None or selected != self.voice:
            self.close()
            self.start(selected)
        process = self.process
        watchdog = Timer(23, process.kill)
        watchdog.daemon = True
        watchdog.start()
        try:
            with self.control:
                if playback and self.stopped.get(playback, 0) > monotonic():
                    self.arm_idle_timer()
                    raise VoiceInterrupted()
                if sixth and playback:
                    self.serial += 1
                    self.active = playback
                    request = dict(request, ticket=self.serial)
                process.stdin.write(json.dumps(request).encode() + b"\n")
                process.stdin.flush()
            size = int.from_bytes(process.stdout.read(4), "big")
            if size != 4 and not 100 < size < 500_000:
                raise OSError("Voice synthesis unavailable")
            data = process.stdout.read(size)
            if len(data) != size or (data not in (b"skip", b"stop") and (data[:4] != b"RIFF" or data[8:12] != b"WAVE")):
                raise OSError("Incomplete audio")
        except OSError:
            self.close()
            raise
        finally:
            watchdog.cancel()
            with self.control:
                self.active = None
        self.arm_idle_timer()
        self.check(playback)
        if data == b"stop":
            raise VoiceInterrupted()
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
    selected = selection(flags)
    options = features(selected)
    sixth = selected in STOPPABLE
    playback = flags.get("playback") if sixth else None
    READER.check(playback)
    folder = package(selected)
    if not available(selected):
        raise OSError("No voice package")
    if (profile is None or flags.get("preview")) and (folder / "preview.wav").is_file():
        if sixth:
            prepare(selected)
        return (folder / "preview.wav").read_bytes()
    if profile is not None:
        clip = short_name(text, **{k: v for k, v in options.items() if k != "linked"},
                          expression=flags.get("expression"))
        if clip and (folder / "short" / clip).is_file():
            if options.get("fifth") and flags.get("more"):
                prepare(selected)
            data = (folder / "short" / clip).read_bytes()
            READER.check(playback)
            return data
    if not SLOT.acquire(blocking=False) and not READER.take_after_stop(playback):
        raise VoiceBusy()
    try:
        job = dict(options, text=text, expression=flags.get("expression", "calm"),
                   more=bool(flags.get("more")), continuation=bool(flags.get("continuation")))
        return READER.read(job, playback=playback) if sixth else READER.read(job)
    finally:
        SLOT.release()
