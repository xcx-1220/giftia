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
FIFTH = "xiyin-nano-zh-ort-1.28.0-r5"
PREVIEW = "你回来了呀。我有件小事，想说给你听。"
IDLE_SECONDS = 90
MODELS = ("prefill.onnx", "decode_step.onnx", "local_fixed_sampled_frame.onnx", "q.data", "wave.onnx",
          "moss_audio_tokenizer_decode_shared.data", "check.onnx", "tokens.txt", "pinyin.json",
          "tokenizer.model", "template.json", "xiyin.json")


FIXED = frozenset(("晚安", "好呀", "好", "我在", "嗯", "我在呢", "晚安呀", "早安", "谢谢", "我也是",
                   "怎么啦？", "没关系", "对不起", "那就明天见", "我听着呢", "欢迎回来", "嗯？", "好啦",
                   "你说", "知道啦", "早呀", "想你了", "没事", "好吧", "我愿意", "再见", "我知道了",
                   "嗯嗯", "好哦", "晚安，做个好梦", "汐音"))


# Additional, entirely synthetic public interjections. No dialogue-derived cache.
FIRST_WORDS = frozenset(("我听着", "等一下", "我想想", "让我想想", "说吧", "我在听", "我懂了", "是呀",
                         "我明白了", "你慢慢说", "不着急", "太好了", "可以呀", "当然可以", "辛苦啦", "欢迎回家"))

# 「汐音」固定短答的前五帧，来源见 voice_sources/fifth_short.json。只在句首同名时
# 引导第一个字，余下声音连同第二个字由模型逐帧生成，整个片段仍须校读。
NAME_LEAD = (
    (482, 194, 670, 241, 909, 406, 417, 626, 171, 334, 923, 273, 870, 689, 272, 49),
    (850, 1000, 936, 285, 392, 394, 868, 779, 423, 293, 361, 302, 854, 823, 303, 89),
    (86, 598, 338, 1014, 87, 888, 923, 959, 705, 792, 1017, 520, 156, 207, 912, 156),
    (456, 90, 795, 656, 444, 155, 997, 1019, 466, 508, 717, 861, 655, 455, 605, 916),
    (541, 608, 891, 698, 867, 192, 776, 1003, 215, 442, 343, 95, 178, 308, 766, 599),
)


def short_name(text, *, fifth=False):
    key = text.rstrip("。！")
    if key in FIXED or (fifth and key in FIRST_WORDS):
        return sha256(key.encode()).hexdigest()[:24] + ".wav"
    return None


class Unclear(Exception):
    """本次生成未通过校对，不把未验证的声音发给客户端。"""


def infer(session, **feeds):
    return dict(zip((output.name for output in session.get_outputs()), session.run(None, feeds), strict=True))


# 有声段目标、首音相对音量和过渡毫秒、尾音相对音量和过渡毫秒。
# 调节重心不移动基频，避免普通话声调和角色音高一起漂移。
CONTOUR = {
    "calm":       (.103, .81, 104, .83, 148),
    "bright":     (.113, .88,  72, .91, 105),
    "curious":    (.107, .83,  87, .93, 104),
    "shy":        (.098, .67, 164, .77, 174),
    "thoughtful": (.101, .76, 142, .79, 192),
    "tender":     (.099, .74, 152, .75, 186),
    "firm":       (.108, .90,  80, .88, 110),
    "quiet":      (.093, .71, 160, .73, 217),
}


def contour(x, rms, reference, expression, np, *, more, continuation):
    """对齐相邻句的有声音量，给字头和收尾留余地。输入和输出都是 48 kHz。"""
    active = rms[rms > max(.00085, reference * .085)]
    if not len(active):
        raise Unclear()
    target, first, attack, last, release = CONTOUR.get(expression, CONTOUR["calm"])
    typical = float(np.quantile(active, .78))
    window = np.hanning(23)
    smooth = np.convolve(np.pad(rms, (11, 11), "edge"), window / window.sum(), mode="valid")
    coeff = np.maximum(1., smooth / (typical * 1.28)) ** -.48
    x *= np.interp(np.arange(len(x)), (np.arange(len(coeff)) + .5) * 480, coeff)
    # 只用有声音节确定标尺，避免换气多的片段突然变响。
    adjusted = x[:len(rms)*480].reshape(-1, 480)[rms > max(.00085, reference * .085)]
    x *= min(2.2, target / max(.001, float(np.sqrt(np.mean(adjusted**2)))))
    # 起落从实际语音附近计算。余弦曲线两端的斜率均为零。
    speech = np.flatnonzero(rms > max(.00085, reference * .035))
    start = max(0, (speech[0]-1)*480)
    stop = min(len(x), (speech[-1]+2)*480)
    n = min((stop-start)//3, attack * (28 if continuation else 48))
    m = min((stop-start)//3, release * (28 if more else 48))
    if n and m:
        if continuation:
            first = max(first, .91)
        if more:
            last = max(last, .91)
        x[:start] *= first
        x[start:start+n] *= first + (1-first) * (.5 - .5*np.cos(np.linspace(0., np.pi, n)))
        x[stop-m:stop] *= last + (1-last) * (.5 + .5*np.cos(np.linspace(0., np.pi, m)))
        x[stop:] *= last
    peak = np.abs(x)
    over = peak > .70
    x[over] = np.sign(x[over]) * (.70 + .225 * np.tanh((peak[over] - .70) / .225))
    return np.pad(x, (336 if continuation else 960, 480 if more else 1824))


def soften_onset(pcm, readings, np):
    """压低元音前孤立的短脉冲，不改时长。保留塞音、擦音以及多音字可能需要的辅音。"""
    if not readings or not all(sound[:1] in "aeiouwy" for sound in readings):
        return
    width = 240  # 5 ms
    blocks = pcm[:min(len(pcm)//width, 70)*width].reshape(-1, width)
    if len(blocks) < 40:
        return
    rms = np.sqrt(np.mean(blocks**2, axis=1))
    threshold = max(.022, float(np.quantile(rms, .88)) * .24)
    loud = np.flatnonzero(rms >= threshold)
    gaps = np.flatnonzero(np.diff(loud) > 12)
    if len(loud) < 10 or not len(gaps):
        return
    end, onset = loud[gaps[0]:gaps[0]+2]
    # 仅在前一脉冲最多 25 ms、安静 60～185 ms、后面有持续语音时处理。
    if (end - loud[0] > 4 or onset - end > 38 or onset+10 >= len(rms)
            or np.count_nonzero(rms[onset:onset+12] > threshold) < 8
            or np.max(rms[loud[0]:end+1]) < .036):
        return
    a, b = (end+1)*width, (onset-1)*width
    pcm[:a] *= .03
    pcm[a:b] *= .515 - .485*np.cos(np.linspace(0., np.pi, b-a))


def finish(pcm, expression, np, *, linked=False, more=False, continuation=False, fifth=False):
    """保留气口、压缩过长的静默、轻柔起落。保留原始音高。"""
    linked = linked or fifth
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
        if fifth:
            return contour(x, rms, reference, expression, np, more=more, continuation=continuation)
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

    def frames(self, text, style, seed, *, lead=()):
        np = self.np
        reference = [[8] + row for row in self.styles[style]]
        ids = self.intro + reference + self.rows(self.bridge + self.tokens.encode(text) + self.end)
        # 可选的引导只能取自固定的合成名字，绝不把上一段声音接在这里。
        prefix = len(ids)
        ids.extend([[9] + row.tolist() for row in lead])
        state = infer(self.start, input_ids=np.asarray([ids], dtype=np.int32),
                      attention_mask=np.ones((1, len(ids)), dtype=np.int32))
        rng = np.random.default_rng(seed)
        seen = np.zeros((1, 16, 1024), dtype=np.int32)
        frames = list(lead)
        for codes in frames:
            seen[0, np.arange(16), codes] = 1
        count = len(re.findall(r"[\u3400-\u9fffA-Za-z]", text))
        for _ in range(min(124, count * 5 + 19) - len(lead)):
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
                          past_valid_lengths=np.asarray([prefix + len(frames)], dtype=np.int32), **past)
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

    def say(self, text, expression, *, linked=False, more=False, continuation=False, fifth=False):
        # 一整条回复各段沿用同一个主参考和采样设置。校对不通过时，另取同一音色的短参考。
        linked = linked or fifth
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
        mixed = bool(re.search("[A-Za-z]", text))
        lead = ()
        if mixed:
            variants = (("soft", 1234), ("steady", 1225))
        elif fifth:
            # 重试仍用当前情绪的同一对参考，尽量不让下一句话听起来像突然换了人。
            alternate = (primary[0], 1729)
            pair = (alternate, primary) if mood == "bright" or "汐音" in text else (primary, alternate)
            variants = (*pair, (primary[0], 1234 if mood == "bright" else 3107))
            if text.startswith("汐音"):
                lead = self.np.asarray(NAME_LEAD, dtype=self.np.int32)
        elif linked:
            variants = (primary, (primary[0], 2807 if primary[1] != 2807 else 1225), ("musing", 2807))
            if "汐音" in text:
                variants = (("steady", 1225), primary, ("musing", 2807))
        else:
            variants = (primary, ("musing", 2807))
        for key, seed in variants:
            try:
                pcm = finish(self.decode(self.frames(text, key, seed, lead=lead)), expression, self.np,
                             linked=linked, more=more, continuation=continuation, fifth=fifth)
                if fifth and not mixed and not len(lead):
                    soften_onset(pcm, self.check.readings.get(text[0], ()), self.np)
                # 中文校对器在句尾需要右侧上下文，补的静音不进播放、不计入混排时长。
                scan = self.np.pad(pcm, (0, 4800)) if fifth and not mixed else pcm
                checks = {"strict": True, "anchored": True} if fifth else {"strict": True} if linked else {}
                if self.check.accepts(text, scan, **checks):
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
                              more=bool(request.get("more")), continuation=bool(request.get("continuation")),
                              fifth=bool(request.get("fifth")))
            except Unclear:
                data = b"skip"
            output.write(len(data).to_bytes(4, "big"))
            output.write(data)
            output.flush()
            del data, request, line


if __name__ == "__main__":
    main()
