"""Measure a fresh isolated voice runtime. Fixed original lines only, no network, recordings or accounts."""
import argparse
from io import BytesIO
import json
from pathlib import Path
from statistics import median
from time import monotonic
import wave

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


# 多段试音在隔离服务器按真实分句合成。这里按 1 倍速串联，网页还会使用选定语速和语气。
LISTEN = (
    ("hesitation", "shy", 265, "我刚刚想了一下，还是有点不好意思说。你要是愿意听的话，我就讲给你听。"),
    ("celebrate", "bright", 130, "呀，真的成功啦！你今天居然一口气把它弹完了。特别是最后那一段，我都替你开心。"),
    ("playful", "curious", 150, "诶，等一下。你刚才是不是偷偷笑了？我可全都听见啦。"),
    ("quiet", "quiet", 320, "今天辛苦啦。剩下的事情，可以等你睡醒再说。晚安，做个好梦。"),
    ("rest", "tender", 235, "不想说也没关系的。你今天已经做了很多事情，先在我这儿歇一歇吧。"),
    ("draft", "thoughtful", 260, "后来我把那段结尾改了三遍。怎么写都不太对，也许留在这里刚好。"),
    ("shy", "shy", 265, CASES[0][1]),
    ("tender", "tender", 235, CASES[1][1]),
)


def listen(folder):
    folder.mkdir(parents=True, exist_ok=False)
    try:
        for name, expression, pause, line in LISTEN:
            profile = {"expression": expression, "pauseMs": pause}
            gap, parts = 0, []
            for phrase in voice.phrases(line):
                data = voice.synthesize(phrase, profile)
                with wave.open(BytesIO(data)) as clip:
                    if (clip.getframerate(), clip.getsampwidth(), clip.getnchannels()) != (24000, 2, 1):
                        raise ValueError("音频格式异常")
                    parts.append(bytes(gap * 48) + clip.readframes(clip.getnframes()))
                gap = voice.pause_ms(phrase, profile)
            with wave.open(str(folder / f"xiyin-{name}.wav"), "wb") as wav:
                wav.setparams((1, 2, 24000, 0, "NONE", "NONE"))
                wav.writeframes(b"".join(parts))
            print(name, len(parts), flush=True)
    finally:
        voice.READER.close()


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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=Path, help="合成八段试听到新建目录，不运行计时。")
    opts = parser.parse_args()
    if opts.samples:
        listen(opts.samples)
    else:
        run()
