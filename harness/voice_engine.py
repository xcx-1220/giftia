"""本机 CPU 朗读。子进程只读标准输入的已授权分句，空闲后释放模型。"""
from array import array
from contextlib import closing
from io import BytesIO
import json
import os
from pathlib import Path
import re
import sys
import wave

PACK = "vits-melo-tts-zh_en"
VERSION = "melo-zh-1.0-sherpa-2.0.4-r1"
PREVIEW = "你回来了呀。我有件小事，想说给你听。"
IDLE_SECONDS = 45


def load(root):
    sys.path.insert(0, str(root / "python"))
    import sherpa_onnx as s
    base = root / PACK
    options = s.OfflineTtsVitsModelConfig(
        model=str(base / "model.onnx"), tokens=str(base / "tokens.txt"),
        lexicon=str(base / "lexicon.txt"), noise_scale=.53, noise_scale_w=.56,
    )
    config = s.OfflineTtsConfig(
        model=s.OfflineTtsModelConfig(vits=options, num_threads=1, provider="cpu"),
        rule_fsts=",".join(str(base / f"{rule}.fst") for rule in ("phone", "date", "number")),
        max_num_sentences=1, silence_scale=.32,
    )
    if not config.validate():
        raise ValueError("语音材料不完整")
    return s.OfflineTts(config)


def render(engine, text, *, rate=.8, pitch=1.108):
    if not text or len(text) > 30 or not .70 <= rate <= 1.05 or not 1.02 <= pitch <= 1.16:
        raise ValueError("语音参数超出允许范围")
    spoken = re.sub("嗯+", "恩", text).replace("……", "，")
    result = engine.generate(spoken, sid=0, speed=rate * 1.06 / pitch)
    samples = result.samples
    if not 100 < len(samples) <= result.sample_rate * 30:
        raise ValueError("语音长度异常")
    pcm = array("h", (max(-32767, min(32767, round(s * 30000))) for s in samples))
    if sys.byteorder != "little":
        pcm.byteswap()
    out = BytesIO()
    with wave.open(out, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(round(result.sample_rate * pitch))
        wav.writeframes(pcm.tobytes())
    return out.getvalue()


def main():
    if sys.platform == "linux":
        import resource
        import signal
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_AS, (1152 * 1024**2, 1152 * 1024**2))
        os.nice(8)
    # 独立的长度帧防止诊断输出混入音频。没有网络服务端口、临时音频或对话日志。
    with closing(os.fdopen(os.dup(1), "wb")) as output:
        os.dup2(2, 1)
        engine = load(Path(sys.argv[1]).resolve(strict=True))
        while True:
            if sys.platform == "linux":
                signal.alarm(IDLE_SECONDS)
            line = sys.stdin.buffer.readline(2048)
            if not line:
                return
            if sys.platform == "linux":
                signal.alarm(21)
            request = json.loads(line)
            data = render(engine, request["text"], rate=request["rate"], pitch=request["pitch"])
            output.write(len(data).to_bytes(4, "big"))
            output.write(data)
            output.flush()
            del data, request, line


if __name__ == "__main__":
    main()
