"""Measure a fresh isolated voice runtime. Fixed original lines only, no network, recordings or accounts."""
import json
from pathlib import Path
from statistics import median
from time import monotonic

import web_voice as voice
from voice_engine import short_name, Unclear

CASES = (
    ("shy", "嗯，我是汐音。你想先听哪一段？"),
    ("tender", "好，那我就在这儿，陪你安静一会儿。"),
    ("thoughtful", "我想了好久，还是想把那个故事看完。"),
    ("calm", voice.PREVIEW),
    ("calm", "明天早上八点零五分，我再和你一起看。"),
    ("bright", "等一下，居然被你发现啦！"),
    ("firm", "我不想现在做决定，可以再等我一下吗？"),
    ("firm", "这次我不同意。我想自己试一试。"),
    ("quiet", "晚安。"), ("calm", "嗯。"), ("tender", "那就明天见。"),
    ("curious", "你说，那封信最后寄出去了吗？"),
    ("curious", "你说要试试 DeepSeek 的 AI 语音，对吗？"),
    ("calm", "我刚刚在看一个 PDF 文件。"),
    ("calm", "明天是2026年12月20日。"),
    ("calm", "我要慢慢想一想，不急着回答你。"),
)


def run():
    if not voice.available():
        raise SystemExit("请指定已解压到 GIFTIA_VOICE_ROOT 下的 Linux 语音运行包。")
    elapsed, missed = [], []
    peak = 0
    start = monotonic()
    voice.prepare()
    print("启动请求", round(monotonic() - start, 3))
    try:
        for index, (expression, line) in enumerate(CASES):
            text, = voice.phrases(line)
            fixed = bool(short_name(text))
            start = monotonic()
            try:
                data = voice.synthesize(text, {"expression": expression})
                if data[:4] != b"RIFF" or int.from_bytes(data[24:28], "little") != 24000:
                    raise ValueError("音频格式异常")
            except Unclear:
                missed.append(index)
                continue
            cost = monotonic() - start
            if index and not fixed:
                elapsed.append(cost)
            if voice.READER.process:
                status = Path("/proc", str(voice.READER.process.pid), "status")
                if status.is_file():
                    peak = max(peak, *(int(row.split()[1]) for row in status.read_text().splitlines()
                                       if row.startswith("VmHWM:")))
            print(index, "固定" if fixed else expression, round(cost, 3), round((len(data) - 44) / 48000, 3), flush=True)
    finally:
        voice.READER.close()
    print(json.dumps({"cases": len(CASES), "missed": missed, "peak_mib": round(peak / 1024, 1),
                      "warm_median_s": round(median(elapsed), 3) if elapsed else None}))
    if missed:
        raise SystemExit(1)


if __name__ == "__main__":
    run()
