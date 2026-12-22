"""Measure installed R5–R9 readers, including actual interruption. Only synthetic public prompts."""
from __future__ import annotations

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from statistics import median
from time import perf_counter, sleep
from types import SimpleNamespace
from uuid import uuid4
import json
import os
import sys
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import web_voice as service
from voice_engine import PREVIEW

DYNAMIC = ("我把第一张纸折起来了。", "你想坐在这里吗？", "那边的灯已经亮了。", "窗台上有一只小鸟。")
NEW = ("没事的。", "我在这里。", "真的吗？", "让我想一下。", "慢慢来。", "我也想你。", "辛苦了。", "谢谢你。")
REPAIRS = ("等等。", "让我重说。", "我记错了。", "等我一下。", "我在听呢。", "我再想想。", "你呢？", "后来呢？")
CANCEL = "天边的云一点点散开了，桥上还有几个人在等车。"


def flags(version):
    return dict(linked=True, fifth=True, sixth=version in ("r6", "r7", "r8", "r9"), seventh=version in ("r7", "r8", "r9"),
                eighth=version in ("r8", "r9"), ninth=version == "r9", expression="calm")


def read(text, profile):
    start = perf_counter()
    try:
        audio = service.synthesize(text, profile)
    except service.Unclear:
        return dict(text=text, ok=False, milliseconds=round((perf_counter()-start)*1000, 2))
    elapsed = perf_counter() - start
    with wave.open(BytesIO(audio)) as wav:
        if (wav.getnchannels(), wav.getframerate(), wav.getsampwidth()) != (1, 24000, 2):
            raise ValueError("Expected mono PCM16 at 24 kHz")
        duration = wav.getnframes() / 24
    return dict(text=text, ok=True, milliseconds=round(elapsed*1000, 2), durationMs=round(duration),
                digest=sha256(audio).hexdigest()[:16])


def memory():
    if os.name == "nt":
        import ctypes
        from ctypes.wintypes import DWORD, HANDLE
        class Counters(ctypes.Structure):
            _fields_ = [("cb", DWORD), ("faults", DWORD), ("peak", ctypes.c_size_t), ("rss", ctypes.c_size_t),
                        ("pools", ctypes.c_size_t * 4), ("private", ctypes.c_size_t), ("high", ctypes.c_size_t)]
        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        h = HANDLE(int(service.READER.process._handle))
        if not ctypes.windll.psapi.GetProcessMemoryInfo(h, ctypes.byref(counters), counters.cb):
            raise ctypes.WinError()
        return {"peakWorkingSetMiB": round(counters.peak/1024**2, 1),
                "workingSetMiB": round(counters.rss/1024**2, 1), "peakCommitMiB": round(counters.high/1024**2, 1)}
    if not sys.platform.startswith("linux"):
        return {}
    info = {}
    proc = Path("/proc") / str(service.READER.process.pid)
    for file in (proc / "status", Path("/proc/meminfo")):
        for line in file.read_text().splitlines():
            key, value = line.split(":", 1)
            if key in ("VmPeak", "VmHWM", "MemAvailable"):
                info[key+"MiB"] = round(int(value.split()[0])/1024, 1)
    return info


def interrupt(delay, version="r6"):
    # Only this installed reader can see the generated playback key. No account or stored conversation is used.
    worker = service.READER.process
    owner, view, token = SimpleNamespace(owner=True), "synthetic", uuid4().hex
    key = service.playback_key(view, token, version)
    with ThreadPoolExecutor(max_workers=1) as executor:
        active = executor.submit(read, CANCEL, dict(flags(version), playback=key))
        deadline = perf_counter() + 2
        while service.READER.active != key and perf_counter() < deadline:
            if active.done():
                raise ValueError("The long utterance exited before cancellation")
            sleep(.002)
        if service.READER.active != key:
            raise RuntimeError("Worker did not start")
        sleep(delay)
        if active.done():
            raise ValueError("The long utterance had already ended")
        start = perf_counter()
        service.interrupt(owner, {"voice": version, "stop": token}, view=view)
        try:
            active.result(timeout=5)
            raise ValueError("Unexpected audio after stop")
        except service.VoiceInterrupted:
            elapsed = perf_counter() - start
        if service.READER.process is not worker or worker.poll() is not None:
            raise ValueError("Worker restarted after stop")
    successor = service.playback_key(view, uuid4().hex, version)
    next_read = read(DYNAMIC[1], dict(flags(version), playback=successor))
    if not next_read["ok"] or worker is not service.READER.process:
        raise ValueError("Interrupted worker did not handle a new task")
    return dict(delayMs=round(delay*1000), stopMs=round(elapsed*1000, 2), workerReused=True, next=next_read)


def bench(version, *, smoke=False, seventh_pair=False):
    if not service.available(version):
        raise ValueError(f"Missing {version} voice")
    service.READER.close()
    profile = flags(version)
    result = dict(version=version)
    try:
        result["cold"] = read(DYNAMIC[0], profile)
        if not result["cold"]["ok"]:
            raise ValueError("First utterance unclear")
        if version in ("r6", "r7", "r8", "r9"):
            result["stops"] = [interrupt(delay, version) for delay in ((.18,) if smoke else (.05, .18, .45, .85))]
            result.update(memory())
        if not smoke:
            result["warm"] = [read(text, profile) for text in DYNAMIC]
            result["short"] = [read(text, profile) for text in (REPAIRS if seventh_pair else NEW)]
            for key in ("warm", "short"):
                good = [r["milliseconds"] for r in result[key] if r["ok"]]
                result[key+"MedianMs"] = round(median(good), 2) if good else None
            service.READER.close()
            service.prepare(version)
            sleep(1.2)
            result["after1200msPreparation"] = read(DYNAMIC[0], profile)
        service.READER.close()
        preview = read(PREVIEW, dict(profile, expression="shy", preview=True))
        result["preview"] = preview
        if not smoke:
            # No speakers are touched. The pause represents playing the returned WAV at normal speed.
            sleep(preview["durationMs"] / 1000)
            result["afterPreview"] = read(DYNAMIC[0], profile)
        print(json.dumps(result, ensure_ascii=False), flush=True)
        return result
    finally:
        service.READER.close()


def handoff(version="r6"):
    """Cancel during model startup, immediately request another line in the same synthetic view."""
    service.READER.close()
    view, token = "synthetic", uuid4().hex
    key = service.playback_key(view, token, version)
    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            old = executor.submit(read, CANCEL, dict(flags(version), playback=key))
            deadline = perf_counter()+2
            while service.READER.active != key and perf_counter() < deadline:
                sleep(.002)
            if service.READER.active != key:
                raise RuntimeError("No first task")
            worker = service.READER.process
            sleep(.15)
            start = perf_counter()
            service.interrupt(SimpleNamespace(owner=True), {"voice": version, "stop": token}, view=view)
            signal = perf_counter()-start
            new_key = service.playback_key(view, uuid4().hex, version)
            for retries, wait in enumerate((0, .1, .25, .5, .9)):
                sleep(wait)
                try:
                    result = read(DYNAMIC[1], dict(flags(version), playback=new_key))
                    break
                except service.VoiceBusy:
                    pass
            else:
                raise ValueError("Second task remained busy for every retry")
            elapsed = perf_counter()-start
            try:
                old.result(timeout=3)
                raise ValueError("Cancelled cold request returned speech")
            except service.VoiceInterrupted:
                pass
            if not result["ok"] or service.READER.process is not worker:
                raise ValueError("Replacement failed")
            row = dict(delayMs=150, signalMs=round(signal*1000, 2), workerReused=True, busyRetries=retries,
                       waitForNextMs=round(elapsed*1000, 2), next=result)
            print(json.dumps(row, ensure_ascii=False), flush=True)
            return row
    finally:
        service.READER.close()


def switching(seventh=False, eighth=False, ninth=False):
    """Use the same preview and committed synthetic reply when visiting every installed release."""
    rows = []
    history = SimpleNamespace(owner=True, ordinary=lambda ids: {"sample": {"reply": DYNAMIC[0]}})
    service.READER.close()
    try:
        end = 9 if ninth else 8 if eighth else 7 if seventh else 6
        versions = [*(f"r{v}" for v in range(3, end+1)), "r3"]
        for version in versions:
            previous = service.READER.process
            options = {} if version == "r3" else {"voice": version}
            preview = service.authorized(history, dict(options, preview=True))
            line = service.authorized(history, dict(options, id="sample", part=0))
            row = dict(version=version, prebuilt=(service.package(version) / "preview.wav").is_file(),
                       preview=read(*preview[:2]), dynamic=read(*line[:2]))
            row["previousExited"] = previous is None or previous.poll() is not None
            if (not row["previousExited"] or service.READER.voice != version
                    or not row["preview"]["ok"] or not row["dynamic"]["ok"]):
                raise ValueError(f"Reader switch failed: {row}")
            print(json.dumps(row, ensure_ascii=False), flush=True)
            rows.append(row)
    finally:
        service.READER.close()
    if rows[0]["dynamic"]["digest"] != rows[-1]["dynamic"]["digest"]:
        raise ValueError("R3 changed while switching")
    return rows


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path, nargs="?")
    release = cli.add_mutually_exclusive_group()
    release.add_argument("--seventh", action="store_true", help="Compare R6/R7, or use R7 for a single-version test")
    release.add_argument("--eighth", action="store_true", help="Compare R7/R8, or use R8 for a single-version test")
    release.add_argument("--ninth", action="store_true", help="Compare R8/R9, or use R9 for a single-version test")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--smoke", action="store_true", help="One interruption plus a subsequent short dynamic line")
    mode.add_argument("--serial", action="store_true", help="Disable overlapping acoustic and waveform inference")
    mode.add_argument("--switch", action="store_true", help="Use installed previews and dynamic speech from R3 onward")
    mode.add_argument("--handoff", action="store_true", help="Immediately replace a cold utterance in progress")
    args = cli.parse_args()
    if args.serial:
        os.environ["GIFTIA_VOICE_SERIAL"] = "1"
    pair = (("r8", "r9") if args.ninth else ("r7", "r8") if args.eighth else
            ("r6", "r7") if args.seventh else ("r5", "r6"))
    releases = (pair[1],) if args.smoke or args.serial else pair
    if args.handoff:
        results = handoff(pair[1])
    elif args.switch:
        results = switching(args.seventh, args.eighth, args.ninth)
    else:
        results = [bench(v, smoke=args.smoke, seventh_pair=args.seventh or args.eighth or args.ninth) for v in releases]
    if args.output:
        args.output.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf8")
