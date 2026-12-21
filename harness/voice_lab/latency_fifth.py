"""Time the installed speech worker on public synthetic lines. No account, database or microphone access."""
from __future__ import annotations

from argparse import ArgumentParser
from io import BytesIO
from pathlib import Path
from statistics import median
from time import monotonic, sleep
import json
import sys
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import web_voice as service
from voice_engine import Unclear
from voice_phrasing import phrases

DYNAMIC = ("我把第一张纸折起来了。", "你想坐在这里吗？", "那边的灯已经亮了。", "窗台上有一只小鸟。")
FIXED = ("我在呢。", "晚安呀。", "欢迎回来。", "我听着呢。")
NEW = ("我在听。", "让我想想。", "太好了！", "你慢慢说。")
CONNECTED = ("我在呢。你可以先说刚刚发生的事。", "让我想想。第一张纸上只写了名字。", "太好了！拼图终于拼完了。")


def profile(version, more=False, continuation=False):
    return dict(expression="calm", linked=True, fifth=version == "r5", more=more, continuation=continuation)


def read(text, voice):
    start = monotonic()
    try:
        audio = service.synthesize(text, voice)
    except Unclear:
        return dict(text=text, ok=False, milliseconds=round((monotonic()-start)*1000, 2))
    elapsed = monotonic()-start
    with wave.open(BytesIO(audio)) as wav:
        if (wav.getnchannels(), wav.getframerate(), wav.getsampwidth()) != (1, 24000, 2):
            raise ValueError("Expected mono PCM16 at 24 kHz")
        duration = wav.getnframes()/24
    return dict(text=text, ok=True, milliseconds=round(elapsed*1000, 2), durationMs=round(duration))


def bench(version):
    if not service.available(version):
        raise ValueError(f"No {version} voice package")
    service.READER.close()
    try:
        result = {"version": version}
        base = profile(version)
        result["cold"] = read(DYNAMIC[0], base)
        result["warm"] = [read(s, base) for s in DYNAMIC]
        result["fixed"] = [read(s, base) for s in FIXED]
        result["new"] = [read(s, base) for s in NEW]
        # Start the same worker as an automatic answer while the text reply is being prepared.
        service.READER.close()
        service.prepare(version)
        sleep(1.2)
        result["after1200msPreparation"] = read(DYNAMIC[0], base)
        rows = []
        for line in CONNECTED:
            parts = phrases(line, linked=True, fifth=base["fifth"])
            segments = [read(part, profile(version, i+1<len(parts), bool(i))) for i, part in enumerate(parts)]
            item = dict(line=line, segments=segments)
            if len(parts) > 1 and all(s["ok"] for s in segments):
                margin = segments[0]["durationMs"] + service.pause_ms(parts[0], base) - segments[1]["milliseconds"]
                item["secondReadyMarginMs"] = round(margin, 2)
            rows.append(item)
        result["connected"] = rows
        for key in ("warm", "fixed", "new"):
            ok = [s["milliseconds"] for s in result[key] if s["ok"]]
            result[key+"MedianMs"] = round(median(ok), 2) if ok else None
        print(json.dumps(result, ensure_ascii=False), flush=True)
        return result
    finally:
        service.READER.close()


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--only", nargs="+", choices=("r4", "r5"))
    args = cli.parse_args()
    rows = [bench(version) for version in (args.only or ("r4", "r5"))]
    args.output.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf8")
