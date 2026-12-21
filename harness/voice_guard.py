"""本机中文校读。授权的语音输入在独立进程调用 listen，不进入合成器和训练。"""
from __future__ import annotations

import json
import re


# 识别器常忽略轻声和儿化。语气词可以轻读，否定、数目不能靠总体相似度跳过。
SOFT = frozenset("嗯唔啊啦呀噢哦嘛诶呐哎哈哇喔哟咯哪儿了")
CRITICAL = frozenset("不没未勿别莫无非零一二两三四五六七八九十百千万亿点")
CHARS = re.compile(r"[\u3400-\u9fff]")
# 词表里的多音字按字母排列，并不意味着首项是这句话的读法。仅对无歧义的常用词限定读音。
WORD_SOUNDS = {
    "重新": ("chong", "xin"), "重来": ("chong", "lai"), "重复": ("chong", "fu"),
    "重庆": ("chong", "qing"), "重要": ("zhong", "yao"), "重量": ("zhong", "liang"),
    "银行": ("yin", "hang"), "行长": ("hang", "zhang"), "行李": ("xing", "li"),
    "音乐": ("yin", "yue"), "乐器": ("yue", "qi"), "快乐": ("kuai", "le"),
    "长安": ("chang", "an"), "长江": ("chang", "jiang"), "长大": ("zhang", "da"),
    "没有": ("mei", "you"), "没事": ("mei", "shi"), "别急": ("bie", "ji"),
    "厦门": ("xia", "men"), "声调": ("sheng", "diao"), "调低": ("tiao", "di"),
    "调高": ("tiao", "gao"), "还书": ("huan", "shu"), "还在": ("hai", "zai"),
    "数字": ("shu", "zi"), "数了": ("shu", "le"), "汐音": ("xi", "yin"),
}


def matches(expected, heard, readings, *, strict=False, anchored=False, complete=False, lexical=False):
    """按读音作有权编辑距离。只给短语气词和少量识别噪声留余地。"""
    source = CHARS.findall(expected)
    actual = CHARS.findall(heard)
    if not source:
        return False
    if not actual:
        return len(source) <= 2 and all(c in SOFT for c in source)
    if len(actual) > len(source) + 2 or len(actual) > 40:
        return False

    strict = strict or complete
    anchored = anchored or complete
    protected = CRITICAL | frozenset("汐音分秒页年号元块停拒") if strict else CRITICAL
    resolved = {}
    if lexical:
        for i, char in enumerate(CHARS.finditer(expected)):
            # 「汐音，乐意吗」的音和乐隔着标点，不能拼成「音乐」。
            pair = WORD_SOUNDS.get(expected[char.start():char.start()+2])
            if pair:
                resolved.update({i: pair[0], i+1: pair[1]})
    # 第五版另查首尾实字。即使中间十多个字全部匹配，也不能把「猜错了」念成「开错了」。
    substantive = [i for i, c in enumerate(source) if c not in SOFT] if anchored else []
    edges = {substantive[0], substantive[-1]} if substantive else set()

    def omission(c):
        if c in protected:
            return 12.
        return .12 if c in SOFT else 1.

    def substitute(i, a, b, edge):
        target = readings.get(b, ())
        if strict and a in protected:
            target = target[:1]
        sounds = (resolved[i],) if i in resolved else readings.get(a, ())
        if a == b or any(p in target for p in sounds):
            return 0.
        if edge or a in protected or b in protected or (complete and (a not in SOFT or b not in SOFT)):
            return 12.
        return .15 if a in SOFT and b in SOFT else 1.

    costs = [0.]
    for b in actual:
        costs.append(costs[-1] + 2 * omission(b))
    for i, a in enumerate(source):
        edge = i in edges or (complete and a not in SOFT)
        new = [costs[0] + (12. if edge else omission(a))]
        for j, b in enumerate(actual):
            # 多出来的实词和开头、结尾的漏字比句中同音识别误差更值得怀疑。
            drop = 12. if edge else omission(a) * (2 if i in (0, len(source) - 1) else 1)
            new.append(min(costs[j] + substitute(i, a, b, edge), costs[j + 1] + drop, new[-1] + 2 * omission(b)))
        costs = new
    return costs[-1] <= max(.48, min(1.55, len(source) * .095))


def features(pcm, np):
    """48 kHz 单声道 → 16 kHz、25 ms 窗、10 ms 帧移、80 维对数梅尔滤波器组。"""
    return log_mel(downsample(pcm, 3, np), np)


def log_mel(x, np):
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(x, (120, 200), mode="symmetric"), 400)[::160]
    frames = frames - np.mean(frames, axis=1, keepdims=True)
    frames[:, 1:] -= .97 * frames[:, :-1]
    frames[:, 0] *= .03
    window = np.hanning(400).astype(np.float32) ** .85
    spectrum = np.abs(np.fft.rfft(frames * window, n=512, axis=-1)) ** 2
    bounds = np.linspace(np.log1p(20 / 700), np.log1p(7600 / 700), 82)
    freq = np.log1p(np.arange(257) * (16000 / 512 / 700))
    offsets = (freq[:, None] - bounds[1:-1]) / (bounds[1] - bounds[0])
    filters = np.maximum(0, 1 - np.abs(offsets)).astype(np.float32)
    return np.log(np.maximum(spectrum @ filters, np.finfo(np.float32).eps)).astype(np.float32)


def downsample(pcm, factor, np):
    kernel = np.sinc((np.arange(49) - 24) * (.954 / factor)) * np.hamming(49)
    return np.convolve(pcm, np.float32(kernel / kernel.sum()), mode="same")[::factor]


class Check:
    def __init__(self, root, session, np):
        self.np = np
        self.model = session(root / "check.onnx")
        self.readings = json.loads((root / "pinyin.json").read_bytes())
        # 本版 Icefall 中文字节词表中出现的非 ASCII 字节区间。
        table = {}
        for byte, code, count in ((127, 288, 18), (145, 308, 11), (156, 321, 8), (164, 330, 53), (217, 384, 39)):
            for i in range(count):
                table[chr(code + i)] = byte + i
        self.tokens = []
        for row in (root / "tokens.txt").read_text(encoding="utf8").splitlines():
            unit, index = row.split()
            if int(index) != len(self.tokens):
                raise ValueError("听写词表编号异常")
            self.tokens.append(bytes(table[c] for c in unit if c in table))

    def transcribe(self, pcm):
        return self.decode(features(pcm, self.np))[0]

    def listen(self, pcm16):
        return self.decode(log_mel(pcm16, self.np), draft=True)

    def decode(self, f, *, draft=False):
        np = self.np
        probs, length = self.model.run(None, {"x": f[None, :, :], "x_lens": np.asarray([len(f)], dtype=np.int64)})
        z = probs[0, :int(length[0])]
        indices = z.argmax(axis=-1)
        keep = (indices != np.concatenate(([-1], indices[:-1]))) & (indices != 0)
        distinct = indices[keep]
        if not len(distinct):
            return "", 0.
        logits = z[keep]
        confidence = float(np.mean(1. / np.exp(logits - logits.max(axis=1, keepdims=True)).sum(axis=1)))
        if draft and (distinct < 3).any():
            confidence = 0.
        return b"".join(self.tokens[i] for i in distinct).decode("utf8", errors="replace" if draft else "ignore"), confidence

    def accepts(self, text, pcm, *, strict=False, anchored=False, complete=False, lexical=False):
        heard = self.transcribe(pcm)
        if not heard and len(pcm) > 48000 * 1.15 and not re.search("[A-Za-z]", text):
            return False
        letters = re.findall(r"[A-Za-z]", text)
        if letters:
            # 中文听写不能核实英文拼写。核对中文部分，同时检查是否给英文留了发音时长。
            duration = len(pcm) / 48000
            count = len(CHARS.findall(text))
            if duration < .105 * count + .045 * len(letters) or duration > 1 + .5 * count + .36 * len(letters):
                return False
            if not count:
                return not heard
        return matches(text, heard, self.readings, strict=strict, anchored=anchored, complete=complete,
                       lexical=lexical)
