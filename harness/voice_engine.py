"""汐音的中文朗读子进程。仅处理已授权分句，每段检查通过才回传。"""
from contextlib import closing
from io import BytesIO
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
import wave

PACK = "model"
VERSION = "xiyin-nano-zh-ort-1.28.0-r3"
CANDIDATE = "xiyin-nano-zh-ort-1.28.0-r4"
PREVIEW = "你回来了呀。我有件小事，想说给你听。"
IDLE_SECONDS = 90
MODELS = ("prefill.onnx", "decode_step.onnx", "local_fixed_sampled_frame.onnx", "q.data", "wave.onnx",
          "moss_audio_tokenizer_decode_shared.data", "check.onnx", "tokens.txt", "pinyin.json",
          "tokenizer.model", "template.json", "xiyin.json")


FIXED = frozenset(("晚安", "好呀", "好", "我在", "嗯", "我在呢", "晚安呀", "早安", "谢谢", "我也是",
                   "怎么啦？", "没关系", "对不起", "那就明天见", "我听着呢", "欢迎回来", "嗯？", "好啦",
                   "你说", "知道啦", "早呀", "想你了", "没事", "好吧", "我愿意", "再见", "我知道了",
                   "嗯嗯", "好哦", "晚安，做个好梦", "汐音"))


def short_name(text):
    key = text.rstrip("。！")
    return sha256(key.encode()).hexdigest()[:24] + ".wav" if key in FIXED else None


class Unclear(Exception):
    """本次生成未通过校对，不把未验证的声音发给客户端。"""


def infer(session, **feeds):
    return dict(zip((output.name for output in session.get_outputs()), session.run(None, feeds), strict=True))


def finish(pcm, expression, np, *, linked=False, more=False, continuation=False):
    """保留气口、压缩过长的静默、轻柔起落。保留原始音高。"""
    if len(pcm) < 4800 or not np.isfinite(pcm).all():
        raise Unclear()
    width = 480  # 10 ms at 48 kHz
    frames = pcm[:len(pcm) // width * width].reshape(-1, width)
    level = np.sqrt(np.mean(frames * frames, axis=1))
    reference = float(np.quantile(level, .88))
    if reference < .003:
        raise Unclear()
    voiced = np.flatnonzero(level > max(.00085, reference * .026))
    if len(voiced) < 6:
        raise Unclear()
    # 只在足够安静的区间中间切去静默，保留首尾辅音和轻声。
    limit = {"quiet": 40, "shy": 37, "tender": 38, "thoughtful": 36, "bright": 24, "curious": 26}.get(expression, 31)
    start = max(0, (voiced[0] - (3 if linked and continuation else 5)) * width)
    stop = min(len(pcm), (voiced[-1] + (5 if linked and more else 7)) * width)
    chunks = []
    for idx in np.flatnonzero(np.diff(voiced) > limit + 5):
        a = (voiced[idx] + limit // 2 + 1) * width
        b = (voiced[idx + 1] - limit // 2) * width
        piece = pcm[start:a].copy()
        piece[-width:] *= np.linspace(1., 0., width)
        chunks.append(piece)
        start = b
    chunks.append(pcm[start:stop].copy())
    for chunk in chunks:
        chunk[:width] *= np.linspace(0., 1., width)
    x = np.concatenate(chunks)
    x[-2 * width:] *= np.linspace(1., 0., 2 * width)
    if linked:
        # 先在有声片段里估计典型音量，不让整句因中间犹豫或大段停顿突然放大。
        # 平滑调节过强音节，保留句内轻重和辅音。不拉伸、不移调，也不拿上一句话的声音续写。
        width = 480
        blocks = x[:len(x) // width * width].reshape(-1, width)
        rms = np.sqrt((blocks * blocks).mean(axis=1) + 1e-10)
        active = rms[rms > max(.00085, reference * .065)]
        if not len(active):
            raise Unclear()
        typical = float(np.quantile(active, .78))
        target = {"quiet": .094, "tender": .101, "shy": .100, "bright": .114, "firm": .109}.get(expression, .105)
        gain = min(2.25, target / typical)
        window = np.hanning(19)
        smooth = np.convolve(np.pad(rms, (9, 9), "edge"), window / window.sum(), mode="valid")
        coeff = gain * np.maximum(1., smooth / (typical * 1.32)) ** -.42
        x *= np.interp(np.arange(len(x)), (np.arange(len(coeff)) + .5) * width, coeff)
        # 仅软限幅波峰，首字和尾部的过渡跟随实际语流位置。
        peak = np.abs(x)
        over = peak > .72
        x[over] = np.sign(x[over]) * (.72 + .225 * np.tanh((peak[over] - .72) / .225))
        count = min(len(x)//3, 3600 if continuation else 6624)
        x[:count] *= np.linspace(.93 if continuation else .74, 1., count)
        tail = min(len(x)//4, 6240)
        x[-tail:] *= np.linspace(1., .93 if more else .82, tail)
        return np.pad(x, (480 if continuation else 1200, 672 if more else 1968))
    # 每段采用同一响度基准，保留句内轻重。避免安静段被放大或爆音。
    target = {"quiet": .095, "tender": .108, "shy": .104, "bright": .125}.get(expression, .116)
    x *= min(2.4, target / reference, .935 / max(.001, float(np.abs(x).max())))
    # 轻收首字的音量，给媒体播放器留一点尾音，避免短回复像硬切。
    count = min(len(x), 5760)
    x[:count] *= np.linspace(.76, 1., count)
    return np.pad(x, (1680, 2160))


# 沿用同一基础音色，只改变参考中的语势。固定随机序列便于重现校对结果。
PROFILES = {
    "shy": ("steady", "shy", 1225), "bright": ("steady", "bright", 1225),
    "thoughtful": ("steady", "thoughtful", 2345), "tender": ("tender", "steady", 1225),
    "firm": ("steady", "firm", 2807), "curious": ("curious", "steady", 2807),
    "calm": ("steady", "calm", 1225), "quiet": ("soft", "quiet", 2807),
}


class Voice:
    """MOSS-TTS-Nano。前缀、逐帧生成及短块解码共用一套只读模型。"""
    def __init__(self, base):
        import numpy as np
        import onnxruntime as ort
        import sentencepiece
        from voice_guard import Check, downsample

        self.np = np
        self.downsample = downsample
        self.tokens = sentencepiece.SentencePieceProcessor(model_file=str(base / "tokenizer.model"))
        self.styles = json.loads((base / "xiyin.json").read_bytes())
        # 用同一个声音的两段短参考限定音色。只拼接固定参考码，绝不延续上一条聊天的音频。
        self.styles["musing"] = self.styles["soft"] + self.styles["steady"]
        for mood, (left, right, _) in PROFILES.items():
            if left in self.styles and right in self.styles:
                self.styles["mood_" + mood] = self.styles[left] + self.styles[right]
        spec = json.loads((base / "template.json").read_bytes())
        self.intro = self.rows(spec["user_prompt_prefix_token_ids"] + [6])
        self.bridge = [7] + spec["user_prompt_after_reference_token_ids"]
        self.end = spec["assistant_prompt_prefix_token_ids"] + [6]

        def session(path):
            options = ort.SessionOptions()
            options.intra_op_num_threads = options.inter_op_num_threads = 1
            options.enable_cpu_mem_arena = options.enable_mem_pattern = False
            options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_DISABLE_ALL
            options.add_session_config_entry("session.intra_op.allow_spinning", "0")
            if path.name == "check.onnx":
                options.add_session_config_entry("session.disable_prepacking", "1")
            return ort.InferenceSession(str(path), sess_options=options, providers=["CPUExecutionProvider"])

        self.check = Check(base, session, np)
        self.start = session(base / "prefill.onnx")
        self.next = session(base / "decode_step.onnx")
        self.sample = session(base / "local_fixed_sampled_frame.onnx")
        self.decoder = session(base / "wave.onnx")

    @staticmethod
    def rows(ids):
        return [[token] + [1024] * 16 for token in ids]

    def frames(self, text, style, seed):
        np = self.np
        reference = [[8] + row for row in self.styles[style]]
        ids = self.intro + reference + self.rows(self.bridge + self.tokens.encode(text) + self.end)
        state = infer(self.start, input_ids=np.asarray([ids], dtype=np.int32),
                      attention_mask=np.ones((1, len(ids)), dtype=np.int32))
        rng = np.random.default_rng(seed)
        seen = np.zeros((1, 16, 1024), dtype=np.int32)
        frames = []
        count = len(re.findall(r"[\u3400-\u9fffA-Za-z]", text))
        for _ in range(min(124, count * 5 + 19)):
            u = np.minimum(rng.random(17).astype(np.float32), .99999994)
            result = infer(self.sample, global_hidden=state["global_hidden"].reshape(1, -1, 768)[:, -1, :],
                           repetition_seen_mask=seen, assistant_random_u=u[:1], audio_random_u=u[None, 1:])
            if not result["should_continue"].flat[0]:
                if len(frames) < max(3, count):
                    raise Unclear()
                return frames
            codes = result["frame_token_ids"].reshape(16)
            seen[0, np.arange(16), codes] = 1
            past = {name.replace("present_", "past_"): tensor for name, tensor in state.items()
                    if name.startswith("present_")}
            state = infer(self.next, input_ids=np.asarray([[[9] + codes.tolist()]], dtype=np.int32),
                          past_valid_lengths=np.asarray([len(ids) + len(frames)], dtype=np.int32), **past)
            frames.append(codes)
        raise Unclear()  # 到预算时还没自然收尾，绝不把截断的半句话播出去。

    def decode(self, frames):
        np = self.np
        state = {}
        for item in self.decoder.get_inputs()[2:]:
            state[item.name] = np.full(item.shape, -1 if "positions" in item.name else 0,
                                       np.float32 if item.type == "tensor(float)" else np.int32)
        # 注意力状态只在同一段里延续。每次最多解 1.44 秒，避免长句瞬时占满内存。
        blocks = []
        for i in range(0, len(frames), 18):
            block = frames[i:i + 18]
            out = infer(self.decoder, audio_codes=np.asarray([block], dtype=np.int32),
                        audio_code_lengths=np.asarray([len(block)], dtype=np.int32), **state)
            blocks.append(out["audio"][0, :, :int(out["audio_lengths"].flat[0])].mean(axis=0))
            state = {name.replace("_out_", "_"): v for name, v in out.items() if "_out_" in name}
        return np.concatenate(blocks)

    def say(self, text, expression, *, linked=False, more=False, continuation=False):
        # 一整条回复各段沿用同一个主参考和采样设置。校对不通过时，另取同一音色的短参考。
        mood = expression if expression in PROFILES else "calm"
        primary = ("mood_" + mood, PROFILES[mood][2])
        if primary[0] not in self.styles:
            raise Unclear()
        text = text.replace("…", "，").strip(" ，")
        if not text or len(text) > 26:
            raise Unclear()
        if text[-1] not in "。！？；：":
            text += "，" if linked and more else "。"
        # 混排时用连读较自然的短参考，保留英文名前后的中文连接词。
        variants = (("soft", 1234), ("steady", 1225)) if re.search("[A-Za-z]", text) else (
            primary, ("musing", 2807))
        if linked and not re.search("[A-Za-z]", text):
            variants = (primary, (primary[0], 2807 if primary[1] != 2807 else 1225), ("musing", 2807))
            if "汐音" in text:
                variants = (("steady", 1225), primary, ("musing", 2807))
        for key, seed in variants:
            try:
                pcm = finish(self.decode(self.frames(text, key, seed)), expression, self.np,
                             linked=linked, more=more, continuation=continuation)
                if self.check.accepts(text, pcm, **({"strict": True} if linked else {})):
                    return self.downsample(pcm, 2, self.np)
            except Unclear:
                continue
        raise Unclear()


def load(root):
    sys.path.insert(0, str(root / "python"))
    return Voice(root / PACK)


def render(engine, text, expression="calm", **options):
    return encode(engine.say(text, expression, **options), engine.np)


def encode(samples, np):
    pcm = np.clip(samples * 32767, -32767, 32767).astype("<i2")
    out = BytesIO()
    with wave.open(out, "wb") as wav:
        wav.setparams((1, 2, 24000, 0, "NONE", "NONE"))
        wav.writeframes(pcm.tobytes())
    return out.getvalue()


def main():
    if sys.platform == "linux":
        import resource
        import signal
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_AS, (1152 * 1024**2, 1152 * 1024**2))
        os.nice(8)
    # -I -S 下只导入随服务安装的校对器和校验过的运行包。
    sys.path.insert(0, str(Path(__file__).resolve().parent))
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
            try:
                data = render(engine, request["text"], request["expression"], linked=bool(request.get("linked")),
                              more=bool(request.get("more")), continuation=bool(request.get("continuation")))
            except Unclear:
                data = b"skip"
            output.write(len(data).to_bytes(4, "big"))
            output.write(data)
            output.flush()
            del data, request, line


if __name__ == "__main__":
    main()
