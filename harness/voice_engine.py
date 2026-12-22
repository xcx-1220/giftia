"""汐音的中文朗读子进程。仅处理已授权分句，每段检查通过才回传。"""
from contextlib import closing
from io import BytesIO
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
from time import monotonic
import wave

PACK = "model"
VERSION = "xiyin-nano-zh-ort-1.28.0-r3"
CANDIDATE = "xiyin-nano-zh-ort-1.28.0-r4"
FIFTH = "xiyin-nano-zh-ort-1.28.0-r5"
SIXTH = "xiyin-nano-zh-ort-1.28.0-r6"
SEVENTH = "xiyin-nano-zh-ort-1.28.0-r7"
EIGHTH = "xiyin-nano-zh-ort-1.28.0-r8"
NINTH = "xiyin-nano-zh-ort-1.28.0-r9"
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

# These are public, pre-checked whole utterances, never a reply generator or a cache of user messages.
ANSWERS = frozenset(("我在这里", "我听着呀", "别急", "慢慢来", "好啊", "是吗？", "然后呢？", "真的吗？",
                     "知道了", "明白", "我懂", "我知道", "让我想一下", "等会儿", "抱歉", "好的",
                     "好呢", "嗯，好", "没事的", "我也想你", "我也一样", "早安呀", "晚安啦", "回来了呀",
                     "你回来啦", "当然", "先停一下", "好，停", "睡吧", "辛苦了", "我听到了", "对呀",
                     "我也觉得", "说来听听", "你继续", "在呢", "行", "没问题", "怎么了？", "谢谢你",
                     "先不说了", "我明白", "别担心", "确实", "原来如此", "不行", "好久不见", "我也喜欢"))
SOFT_ANSWERS = frozenset(("我在", "我在呢", "嗯", "好", "好呀", "嗯嗯", "我听着", "我在听", "没关系", "晚安",
                          "知道啦", "好的", "在呢", "没事的", "慢慢来", "辛苦了"))
CHEERFUL = frozenset(("你回来啦", "太好了", "欢迎回来", "早安", "早呀", "欢迎回家", "早安呀", "对呀", "好久不见"))
REPLIES = frozenset(("等等", "等我一下", "稍等", "我说错了", "我说反了", "我记错了", "让我重说", "我再想想",
                     "我听见了", "我在听呢", "我在呀", "没关系呀", "不急", "没事啦", "好呀好呀", "嗯，好呀",
                     "我来了", "来了", "我回来啦", "在呀", "可以", "这样啊", "原来是这样", "明白啦",
                     "嗯哼", "我也想", "为什么？", "怎么啦", "是这样吗？", "你呢？", "后来呢？", "想听吗？",
                     "慢慢说", "真的呀", "来啦", "我想听", "好久不见呀", "再见啦", "嗯嗯？", "你说呢？"))
GENTLE = frozenset(("我在呀", "我在听呢", "我听见了", "在呀", "不急", "没关系呀", "没事啦", "好啦",
                    "谢谢", "谢谢你", "我也是", "我也想你", "我明白了", "慢慢说", "说吧", "你慢慢说"))
LIVELY = frozenset(("好", "好呀", "好啊", "好啦", "好哦", "我也是", "真的呀", "可以呀",
                    "来啦", "我来了", "明白啦", "谢谢你"))

# 同一句短答由当前已交付的表情选读。只用事先校读的整句，不剪切、拼接或学习聊天内容。
EXCHANGE = {
    "我知道啦": ("calm", "shy", "thoughtful", "bright", "quiet", "firm", "tender", "curious"),
    "我明白了": ("calm", "thoughtful", "firm", "quiet"),
    "我听着呢": ("calm", "quiet", "tender", "curious"),
    "好呀": ("calm", "shy", "bright", "quiet", "tender"),
    "嗯，好": ("calm", "shy", "thoughtful", "quiet"),
    "等一下": ("calm", "shy", "thoughtful", "firm"),
    "我在呢": ("calm", "shy", "tender", "quiet"),
    "谢谢你": ("calm", "shy", "bright", "tender"),
    "说吧": ("calm", "curious", "quiet"),
    "我听错了": ("thoughtful",),
    "是我弄错了": ("thoughtful",),
    "好，你说": ("calm",),
    "你先说": ("tender",),
    "我不念了": ("quiet",),
    "那我先停下": ("calm",),
}

# 第九版固定短答只用独立、校读过的整句。与后句连读时优先重新合成完整语流。
INTAKE = {
    **EXCHANGE,
    "嗯": ("calm", "shy", "thoughtful", "bright", "quiet", "firm", "tender", "curious"),
    "我想想": ("calm", "thoughtful", "quiet", "shy"),
    "你说": ("calm", "thoughtful", "quiet", "tender", "curious"),
    "先停一下": ("calm", "firm", "quiet"),
    "好，你说": ("calm", "tender", "thoughtful", "quiet"),
    "我听错了": ("thoughtful", "shy", "calm"),
    "是我弄错了": ("thoughtful", "shy", "calm"),
    "我先停下": ("calm", "quiet"),
    "我不念了": ("quiet", "calm"),
    "你先说": ("calm", "tender", "thoughtful", "quiet"),
    "对不起": ("calm", "thoughtful", "tender", "shy"),
    "晚安": ("calm", "quiet", "shy", "tender"),
}

# 「汐音」固定短答的前五帧，来源见 voice_sources/fifth_short.json。只在句首同名时
# 引导第一个字，余下声音连同第二个字由模型逐帧生成，整个片段仍须校读。
NAME_LEAD = (
    (482, 194, 670, 241, 909, 406, 417, 626, 171, 334, 923, 273, 870, 689, 272, 49),
    (850, 1000, 936, 285, 392, 394, 868, 779, 423, 293, 361, 302, 854, 823, 303, 89),
    (86, 598, 338, 1014, 87, 888, 923, 959, 705, 792, 1017, 520, 156, 207, 912, 156),
    (456, 90, 795, 656, 444, 155, 997, 1019, 466, 508, 717, 861, 655, 455, 605, 916),
    (541, 608, 891, 698, 867, 192, 776, 1003, 215, 442, 343, 95, 178, 308, 766, 599),
)


def short_name(text, *, fifth=False, sixth=False, seventh=False, eighth=False, ninth=False, expression=None):
    key = text.rstrip("。！")
    eighth = eighth or ninth
    seventh = seventh or eighth
    sixth = sixth or seventh
    contextual = INTAKE if ninth else EXCHANGE
    if eighth and key in contextual:
        # 不把未知表情的含义强加给短语。其余表情交给同一版动态合成。
        mood = expression or "calm"
        if mood not in contextual[key]:
            return None
        return sha256(f"turn:{mood}:{key}".encode()).hexdigest()[:24] + ".wav"
    if sixth and key in CHEERFUL and expression in ("quiet", "tender", "shy"):
        return None  # 夜里说「你回来啦」也要保留当下的语气，不能直接套用兴奋的招呼。
    if seventh and key in LIVELY and expression == "bright":
        key = "bright:" + key
    elif (sixth and key in SOFT_ANSWERS or seventh and key in GENTLE) and expression in ("quiet", "tender", "shy"):
        key = "soft:" + key
    elif not (key in FIXED or ((fifth or sixth) and key in FIRST_WORDS) or (sixth and key in ANSWERS)
              or (seventh and key in REPLIES)):
        return None
    return sha256(key.encode()).hexdigest()[:24] + ".wav"


class Unclear(Exception):
    """本次生成未通过校对，不把未验证的声音发给客户端。"""


class VoiceInterrupted(Exception):
    """当前朗读已被主动停止，不再重试，也不返回片段。"""


def check_stop(cancel):
    if cancel is not None and cancel.is_set():
        raise VoiceInterrupted()


def spelling_break(text):
    """介绍名字时，把「声音的音」里单独解释的那个字念清楚。只增加一个气口。"""
    if len(text) >= 26:
        return text
    def separate(match):
        phrase, single = match.groups()
        return phrase + "的，" + single if single in phrase else match[0]
    return re.sub(r"([一-鿿]{2})的([一-鿿])(?=[。，、！？；：]|$)", separate, text, count=1)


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

# 起音用更长的过渡，保留好奇时的问句尾音。中间分句不按结尾句收声。
SOFTER = {
    "calm":       (.103, .65, 151, .78, 164),
    "bright":     (.111, .77, 114, .88, 119),
    "curious":    (.106, .72, 130, .94, 107),
    "shy":        (.097, .53, 197, .71, 199),
    "thoughtful": (.100, .61, 173, .76, 204),
    "tender":     (.098, .58, 185, .73, 201),
    "firm":       (.107, .78, 120, .86, 122),
    "quiet":      (.090, .52, 212, .69, 234),
}


def contour(x, rms, reference, expression, np, *, more, continuation, sixth=False, seventh=False,
            eighth=False, ninth=False, text=""):
    """对齐相邻句的有声音量，给字头和收尾留余地。输入和输出都是 48 kHz。"""
    active = rms[rms > max(.00085, reference * .085)]
    if not len(active):
        raise Unclear()
    sixth = sixth or seventh
    shapes = SOFTER if sixth else CONTOUR
    target, first, attack, last, release = shapes.get(expression, shapes["calm"])
    typical = float(np.quantile(active, .78))
    window = np.hanning(23)
    smooth = np.convolve(np.pad(rms, (11, 11), "edge"), window / window.sum(), mode="valid")
    # R7 适当保留重音与弱读之间的差别，只有明显大于常规音量时才逐渐限制。
    coeff = np.maximum(1., smooth / (typical * 1.28)) ** (-.32 if seventh else -.48)
    x *= np.interp(np.arange(len(x)), (np.arange(len(coeff)) + .5) * 480, coeff)
    # 只用有声音节确定标尺，避免换气多的片段突然变响。
    adjusted = x[:len(rms)*480].reshape(-1, 480)[rms > max(.00085, reference * .085)]
    x *= min(2.2, target / max(.001, float(np.sqrt(np.mean(adjusted**2)))))
    # 起落从实际语音附近计算。余弦曲线两端的斜率均为零。
    speech = np.flatnonzero(rms > max(.00085, reference * .035))
    start = max(0, (speech[0]-1)*480)
    stop = min(len(x), (speech[-1]+2)*480)
    if seventh:
        # 一句里的问号、改口和未完气口分别收尾。避免把问句尾字、数字和名字淡没。
        line = text.rstrip("’”」』）》】 ")
        if line.endswith("？"):
            last, release = max(last, .95), min(release, 92)
        elif re.search(r"(?:[一二两三四五六七八九十百千万零]|汐音|[分秒点页年号元])[^\w]*$", line):
            last, release = max(last, .88), min(release, 128)
        if len(line.strip("。！？")) <= 4:
            attack, release = min(attack, 123), min(release, 135)
        if more:
            last = max(last, .94)
        # 开头若强于全句，用额外一小段过渡放轻。只减很响的起音，保留原有气音与弱起。
        local = float(np.sqrt(np.mean(x[start:min(start+3840, stop)]**2)))
        first = min(first, target * .83 / max(local, .001))
    n = min((stop-start)//3, attack * (28 if continuation else 48))
    m = min((stop-start)//3, release * (28 if more else 48))
    if n and m:
        if continuation:
            first = max(first, .73 if seventh else .81 if sixth else .91)
        if more:
            last = max(last, .89 if sixth else .91)
        x[:start] *= first
        x[start:start+n] *= first + (1-first) * (.5 - .5*np.cos(np.linspace(0., np.pi, n)))
        x[stop-m:stop] *= last + (1-last) * (.5 + .5*np.cos(np.linspace(0., np.pi, m)))
        x[stop:] *= last
    if sixth:
        # 短应里字头和尾音所占比例更高。再校一次有声刻度，避免短应后突然跳大声。
        active = x[:len(rms)*480].reshape(-1, 480)[rms > max(.00085, reference * .085)]
        x *= min(1.09, target / max(.001, float(np.sqrt(np.mean(active**2)))))
    if eighth:
        ease_pickups(x, rms, reference, expression, target, np)
    if ninth:
        restore_onsets(x, expression, np)
    peak = np.abs(x)
    over = peak > .70
    x[over] = np.sign(x[over]) * (.70 + .225 * np.tanh((peak[over] - .70) / .225))
    return np.pad(x, (336 if continuation else 960, 480 if more else 1824))


def ease_pickups(x, rms, reference, expression, target, np):
    """在句内停顿后重新起音时收一点突出的元音。不抬高弱音，不移动音节和声调。"""
    speech = np.flatnonzero(rms > max(.00085, reference * .033))
    if len(speech) < 8:
        return
    starts = speech[np.r_[0, np.flatnonzero(np.diff(speech) >= 12) + 1]]
    soft = expression in ("quiet", "shy", "tender", "thoughtful")
    edge = target * (1.04 if soft else 1.14)
    width = 480
    # 只看 40 毫秒以后的元音。平滑抑制最多 2.2 dB，保留问话前的气音和送气辅音。
    for i in starts:
        a, b = (i + 4) * width, min(len(x), (i + 17) * width)
        if b <= a:
            continue
        energy = float(np.sqrt(np.mean(x[a:b]**2)))
        if energy <= edge:
            continue
        left, right = i * width, min(len(x), (i + 23) * width)
        amount = min(.22, 1. - edge / energy)
        x[left:right] *= 1. - amount * np.hanning(23 * width)[:right-left]


def opening_gain(levels, mood, np):
    """在起音或换气后的前 110 毫秒里保护弱辅音。声学训练与推理共用同一增益曲线。"""
    floor = max(.001, np.quantile(levels, .88) * .033)
    active = np.flatnonzero(levels > floor)
    if len(active) < 8:
        return None
    opening = np.zeros_like(levels)
    for i in active[np.r_[0, np.flatnonzero(np.diff(active) >= 12) + 1]]:
        window = levels[i:i+20]
        peak = np.max(window)
        if peak < 8 * floor:
            continue
        edges = window[:11]
        weight = np.clip((edges / floor - 1) * .8, 0., 1.) * np.clip(1.2 - 2.2 * edges / peak, 0., 1.)
        opening[i:i+len(edges)] = weight * np.hanning(23)[11:11+len(edges)]
    kernel = np.hanning(7)
    curve = np.convolve(opening, kernel / kernel.sum(), mode="same")
    boost = 2.5 if mood in ("tender", "quiet", "shy") else 1.6
    return 10 ** (boost * curve / 20), curve


def restore_onsets(x, expression, np):
    """只对已校准响度的音频补偿起音，保留原始音长、音高与字尾。"""
    levels = np.sqrt(np.mean(x[:len(x)//480*480].reshape(-1, 480)**2, axis=1))
    result = opening_gain(levels, expression, np)
    if result is not None:
        gains, _ = result
        x *= np.interp(np.arange(len(x)) / 480, np.arange(len(levels)) + .5, gains)


def isolated_sound(pcm, text, np):
    """很短的整句没有气口却多出一段声音，可能是校读器漏掉的尾音或咂嘴声。重试，不剪字。"""
    if not re.fullmatch(r"[一-鿿]{1,6}[。！？]?", text):
        return False
    blocks = pcm[:len(pcm)//480*480].reshape(-1, 480)
    if not len(blocks):
        return False
    rms = np.sqrt(np.mean(blocks**2, axis=1))
    speech = np.flatnonzero(rms > max(.0009, float(np.quantile(rms, .9)) * .032))
    return bool(np.any(np.diff(speech) >= 20))


def short_pause(pcm, text, np):
    """只收短一个位于两整段语音之间的停顿。孤立的脉冲、短尾音仍交给原校读器拒绝。"""
    if not re.fullmatch(r"[一-鿿]{4,6}[。！？]?", text):
        return pcm
    width = 480
    blocks = pcm[:len(pcm)//width*width].reshape(-1, width)
    if len(blocks) < 90:
        return pcm
    rms = np.sqrt(np.mean(blocks**2, axis=1))
    speech = np.flatnonzero(rms > max(.0009, float(np.quantile(rms, .9)) * .032))
    gaps = np.flatnonzero(np.diff(speech) >= 20)
    if len(gaps) != 1:
        return pcm
    gap = gaps[0]
    if gap + 1 < 32 or len(speech) - gap - 1 < 32 or speech[gap+1] - speech[gap] > 33:
        return pcm
    # 每侧保留 80 毫秒缓冲区。只裁安静的中部，送出的最终波形仍需通过完整校读。
    a, b = (speech[gap] + 9) * width, (speech[gap+1] - 8) * width
    result = np.concatenate((pcm[:a], pcm[b:]))
    result[a-width:a] *= np.linspace(1., 0., width)
    result[a:a+width] *= np.linspace(0., 1., width)
    return result


def short_openings(mood, readings):
    """在独立短句上选出的前三次读法。第二个值是预置的静音帧数。"""
    if mood == "quiet" and any(p.startswith("m") for p in readings):
        # 轻鼻音前留两帧静音，避免字头听成「我」或整个漏掉。
        return ((2807, 2), (1225, 0), (1729, 1))
    if mood == "tender" and any(p.startswith("l") for p in readings):
        return ((2807, 0), (1225, 0), (1729, 1))
    if mood in ("quiet", "tender", "shy"):
        return ((1225, 0), (2807, 0), (1729, 1))
    return ((1729, 1), (2807, 0), (8521, 0))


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


def phrase_gaps(text, expression, voiced, np, *, seventh=False):
    """只在长静默与原文内部标点逐一对应时细分气口，按 10 毫秒返回可保留的帧数。"""
    marks = re.findall("[。！？；：，、…]", text.strip("。！？；：，、… "))
    gaps = np.flatnonzero(np.diff(voiced) > 12)
    if seventh and marks and len(gaps):
        return align_pauses(text, expression, gaps, len(voiced))
    if not marks or len(marks) != len(gaps):
        return {}
    slow = expression in ("quiet", "shy", "tender", "thoughtful")
    limits = {}
    for idx, mark in zip(gaps, marks):
        if mark in "，、":
            limits[idx] = 17 if slow else 14
        elif mark in "；：":
            limits[idx] = 23 if slow else 20
        elif mark in "。！？":
            limits[idx] = 31 if slow else 26
    return limits


def align_pauses(text, expression, gaps, count):
    """按有声时长和字数的相对位置匹配气口。多出或少读一个停顿时不牵连其他标点。"""
    slow = expression in ("quiet", "shy", "tender", "thoughtful")
    units = [0]
    for char in text:
        units.append(units[-1] + int(char.isalnum()))
    if not units[-1]:
        return {}
    limits = {}
    for i, char in enumerate(text):
        if char not in "。！？；：，、…" or not 0 < units[i] < units[-1]:
            continue
        expected = units[i] / units[-1]
        nearby = sorted((abs((g+1) / count - expected), g) for g in gaps)
        # 两处气口都很接近时宁可留长一些。每处静默至多改一次。
        error, index = nearby[0]
        if error > .16 or index in limits or len(nearby) > 1 and nearby[1][0] - error < .05:
            continue
        if char == "…":
            continue
        if char in "，、":
            repair = (text[:i].endswith(("等等", "不对", "等一下", "说错了", "我是说", "我想想"))
                      or text[i+1:].startswith(("不对", "我是说", "应该是", "等一下", "等等")))
            limit = 18 if repair else 10 if char == "、" else 12
        elif char in "；：":
            limit = 19
        else:
            limit = 24
        limits[index] = limit + (3 if slow else 0)
    return limits


def finish(pcm, expression, np, *, linked=False, more=False, continuation=False, fifth=False, sixth=False,
           seventh=False, eighth=False, ninth=False, text=""):
    """保留气口、压缩过长的静默、轻柔起落。保留原始音高。"""
    eighth = eighth or ninth
    seventh = seventh or eighth
    sixth = sixth or seventh
    fifth = fifth or sixth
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
    caps = phrase_gaps(text, expression, voiced, np, seventh=seventh) if sixth and text else {}
    for idx in np.flatnonzero(np.diff(voiced) > 12):
        pause = min(limit, caps.get(idx, limit))
        if voiced[idx+1] - voiced[idx] <= pause + 5:
            continue
        a = (voiced[idx] + pause // 2 + 1) * width
        b = (voiced[idx + 1] - pause // 2) * width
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
            return contour(x, rms, reference, expression, np, more=more, continuation=continuation,
                           sixth=sixth, seventh=seventh, eighth=eighth, ninth=ninth, text=text)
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
    overlap = False
    calibrated_openings = True

    def __init__(self, base):
        import numpy as np
        import onnxruntime as ort
        import sentencepiece
        from voice_guard import Check, downsample

        self.np = np
        self.overlap = (os.environ.get("GIFTIA_VOICE_SERIAL") != "1" and
                        (len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1) > 1)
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

    def frames(self, text, style, seed, *, lead=(), cancel=None, emit=None, chunk=12):
        check_stop(cancel)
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
            check_stop(cancel)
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
            if emit is not None and len(frames) % chunk == 0:
                emit(frames[-chunk:])
        raise Unclear()  # 到预算时还没自然收尾，绝不把截断的半句话播出去。

    def initial_wave(self):
        np = self.np
        state = {}
        for item in self.decoder.get_inputs()[2:]:
            state[item.name] = np.full(item.shape, -1 if "positions" in item.name else 0,
                                       np.float32 if item.type == "tensor(float)" else np.int32)
        return state

    def wave_block(self, block, state):
        np = self.np
        out = infer(self.decoder, audio_codes=np.asarray([block], dtype=np.int32),
                    audio_code_lengths=np.asarray([len(block)], dtype=np.int32), **state)
        sound = out["audio"][0, :, :int(out["audio_lengths"].flat[0])].mean(axis=0)
        return sound, {name.replace("_out_", "_"): v for name, v in out.items() if "_out_" in name}

    def decode(self, frames, *, cancel=None, chunk=18):
        state = self.initial_wave()
        # 注意力状态只在同一段里延续。每次最多解 1.44 秒，避免长句瞬时占满内存。
        blocks = []
        for i in range(0, len(frames), chunk):
            check_stop(cancel)
            sound, state = self.wave_block(frames[i:i + chunk], state)
            blocks.append(sound)
        return self.np.concatenate(blocks)

    def overlap_decode(self, text, key, seed, lead, cancel, *, chunk=12):
        """每攒够一块就开始解码，同时继续合成。整段校读通过前没有声音出进程。"""
        from concurrent.futures import ThreadPoolExecutor

        blocks = []
        state = self.initial_wave()
        future = None

        def advance(block):
            nonlocal future, state
            if future:
                sound, state = future.result()
                blocks.append(sound)
            check_stop(cancel)
            if block:
                future = executor.submit(self.wave_block, block, state)

        with ThreadPoolExecutor(max_workers=1) as executor:
            frames = self.frames(text, key, seed, lead=lead, cancel=cancel, emit=advance, chunk=chunk)
            tail = len(frames) % chunk
            if tail:
                advance(frames[-tail:])
            advance(None)
        return self.np.concatenate(blocks)

    def say(self, text, expression, *, linked=False, more=False, continuation=False, fifth=False, sixth=False,
            seventh=False, eighth=False, ninth=False, cancel=None):
        start = monotonic()
        eighth = eighth or ninth
        seventh = seventh or eighth
        try:
            pcm = self._take(text, expression, linked=linked, more=more, continuation=continuation, fifth=fifth,
                             sixth=sixth, seventh=seventh, eighth=eighth, ninth=ninth, cancel=cancel)
        except Unclear:
            # 只允许一次有界重分。原文未改，每半句和合并的最终波形都须再次通过完整校读。
            if not seventh or not 11 <= len(text) <= 26 or re.search("[A-Za-z]", text) or monotonic()-start > 8:
                raise
            boundaries = [i+1 for i, mark in enumerate(text) if mark in "，；：。！？"
                          and len(re.findall("[一-鿿]", text[:i])) >= 4 and len(re.findall("[一-鿿]", text[i+1:])) >= 4]
            if not boundaries:
                raise
            from voice_phrasing import pause_ms
            cut = min(boundaries, key=lambda i: abs(2*i - len(text)) - 3 * (text[i-1] in "。！？"))
            a, b = text[:cut], text[cut:].strip()
            left = self._take(a, expression, more=True, continuation=continuation, seventh=True, cancel=cancel,
                              single=True, eighth=eighth, ninth=ninth)
            check_stop(cancel)
            right = self._take(b, expression, more=more, continuation=True, seventh=True, cancel=cancel, single=True,
                               eighth=eighth, ninth=ninth)
            wait = pause_ms(a, {"seventh": True, "eighth": eighth, "ninth": ninth, "expression": expression})
            pcm = self.np.concatenate((left, self.np.zeros(wait * 48, self.np.float32), right))
            check_stop(cancel)
            if len(pcm) > 480000 or not self.check.accepts(text, self.np.pad(pcm, (0, 4800)),
                                                          complete=True, lexical=True):
                raise Unclear()
        check_stop(cancel)
        return self.downsample(pcm, 2, self.np)

    def _take(self, text, expression, *, linked=False, more=False, continuation=False, fifth=False, sixth=False,
              seventh=False, eighth=False, ninth=False, cancel=None, single=False):
        # 一整条回复各段沿用同一个主参考和采样设置。校对不通过时，另取同一音色的短参考。
        sixth = sixth or seventh
        fifth = fifth or sixth
        linked = linked or fifth
        mood = expression if expression in PROFILES else "calm"
        primary = ("mood_" + mood, PROFILES[mood][2])
        if primary[0] not in self.styles:
            raise Unclear()
        punctuation = text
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
                if sixth and mood == "shy":
                    variants = (primary, alternate, (primary[0], 3107))
            elif sixth and "汐音" in text:
                # 句中没有固定的名字引导。仍用同一种语气、同一段原文，另选读准率较高的采样序列。
                variants = ((primary[0], 8521), alternate, (primary[0], 3107))
            elif sixth and mood == "quiet":
                variants = ((primary[0], 3107), primary, alternate)
            if seventh and self.calibrated_openings:
                # 校读前保留原字。开发对照发现，句中的名字、改口和「咦」不宜共用一种起音。
                if text.startswith("咦"):
                    order = (1225, 3107, 8521) if eighth and mood == "bright" else (8521, 1729, 2345)
                    variants = tuple((primary[0], seed) for seed in order)
                elif not len(lead):
                    if "汐音" in text or mood == "firm":
                        variants = (variants[1], variants[0], variants[2])
                    elif mood == "bright" and continuation:
                        # 短答后的快速起音单独做过辅音试读，避免重复首句的兴奋重音。
                        variants = tuple((primary[0], seed) for seed in (3107, 8521, 1234))
                    elif not mixed and mood in ("calm", "bright", "tender"):
                        # 将全零 PCM 输入编码器也得到这同一个静音帧，不含前一段的任何声音。
                        lead = self.np.asarray(NAME_LEAD[:1], dtype=self.np.int32)
        elif linked:
            variants = (primary, (primary[0], 2807 if primary[1] != 2807 else 1225), ("musing", 2807))
            if "汐音" in text:
                variants = (("steady", 1225), primary, ("musing", 2807))
        else:
            variants = (primary, ("musing", 2807))
        options = {"cancel": cancel} if cancel is not None else {}
        chunk = 8 if seventh else 12 if sixth else 18
        recovery = seventh and self.calibrated_openings and not mixed and not single
        openings = ()
        if recovery:
            started = monotonic()
            if ninth:
                # 逐字解释名字、读序数和姓名叠字时用专门试过的采样顺序。
                # 不改写名字或数目，也不增加重试次数，最终波形始终校对原文。
                if spelling_break(text) != text:
                    variants = ((primary[0], 8521), variants[1], (primary[0], 2807))
                elif re.match(r"([一-鿿])\1", text):
                    variants = ((primary[0], 2807), variants[1], (primary[0], 3107))
                    lead = ()
                elif re.search(r"第[一二两三四五六七八九十百千万零]", text):
                    variants = (variants[0], (primary[0], 8521), variants[2])
                elif "汐音" not in text and re.fullmatch(r"[一-鿿]{2,6}[。！？]?", text):
                    openings = short_openings(mood, self.check.readings.get(text[0], ()))
                    variants = tuple((primary[0], seed) for seed, _ in openings)
            if openings and mood in ("quiet", "shy", "tender"):
                variants += (("steady", 2807),)
            else:
                variants += ((primary[0], 5423) if mood == "firm" else ("steady", 1225),)
            if ninth and continuation and len(text) >= 14 and mood in ("quiet", "shy", "tender"):
                # 轻声长句连续两次校读不过，先试同一声音的稳定参考，避免慢机在第四次前耗尽预算。
                variants = (*variants[:2], variants[3], variants[2])
        for attempt, (key, seed) in enumerate(variants[:1] if single else variants):
            try:
                check_stop(cancel)
                prompt = text
                if recovery and attempt == 1 and not openings:
                    prompt = spelling_break(text)
                    if prompt != text:
                        seed = 3107 if ninth else 1729
                    elif eighth and len(text) < 26 and re.match(r"([一-鿿])\1", text):
                        # 叠字开头容易被听成单字。只在首次失败后给原文增加一点起音余量。
                        prompt, seed = "…" + text, 1729
                    elif eighth and mood == "tender" and any(
                            p.startswith("l") for p in self.check.readings.get(text[0], ())):
                        # 轻声参考的 l 起音容易丢失。换同一参考的采样顺序，保留原文和校读条件。
                        seed = 2807
                if recovery and attempt == 3:
                    if monotonic() - started > 7:
                        break
                    # 仍读原字，换回同一音色的稳定短参考。跨句或送气辅音起头时留出起音余量。
                    aspirated = any(p.startswith(("p", "t", "k", "c", "q"))
                                    for p in self.check.readings.get(text[0], ()))
                    if not openings and len(text) < 26 and (aspirated or continuation and re.search("[。！？].", text)):
                        prompt = "…" + text
                if openings:
                    pad = openings[attempt][1] if attempt < len(openings) else 0
                    lead = self.np.asarray(NAME_LEAD[:1] * pad, dtype=self.np.int32) if pad else ()
                elif attempt and len(lead) == 1:
                    lead = ()  # 重试恢复无预置静音的采样条件。
                if sixth and self.overlap:
                    wave = self.overlap_decode(prompt, key, seed, lead, cancel, chunk=chunk)
                else:
                    frames = self.frames(prompt, key, seed, lead=lead, **options)
                    wave = self.decode(frames, chunk=chunk, **options)
                # 调短逗号有时会让紧邻的字听不清。先试还原原来的气口，再决定是否要整段重读。
                previous = None
                for marks in ((punctuation, "") if sixth and not mixed and re.search("[，、；：。！？].", punctuation)
                              else (punctuation,)):
                    check_stop(cancel)
                    pcm = finish(wave, expression, self.np, linked=linked, more=more,
                                 continuation=continuation, fifth=fifth, sixth=sixth, seventh=seventh,
                                 eighth=eighth, ninth=ninth, text=marks)
                    if len(pcm) == previous:
                        break
                    previous = len(pcm)
                    if fifth and not mixed and len(lead) <= 1:
                        soften_onset(pcm, self.check.readings.get(text[0], ()), self.np)
                    if ninth and not mixed:
                        pcm = short_pause(pcm, punctuation, self.np)
                    # 中文校对器在句尾需要右侧上下文，补的静音不进播放、不计入混排时长。
                    scan = self.np.pad(pcm, (0, 4800)) if fifth and not mixed else pcm
                    checks = {"strict": True, "anchored": True} if fifth else {"strict": True} if linked else {}
                    if sixth:
                        checks["complete"] = True
                    if seventh:
                        checks["lexical"] = True
                    check_stop(cancel)
                    if self.check.accepts(text, scan, **checks):
                        if eighth and isolated_sound(pcm, punctuation, self.np):
                            continue
                        check_stop(cancel)
                        return pcm
            except Unclear:
                continue
        check_stop(cancel)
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


def incoming():
    """单进程串行朗读。由独立线程收取同一管道中的停止信号，不传入会话标识。"""
    from queue import Queue
    from threading import Event, Thread

    pending = Queue(maxsize=1)

    def listen():
        active, cancel = None, None
        try:
            # 原始管道避免退出时后台线程占有 sys.stdin 的缓冲区锁。
            with os.fdopen(os.dup(0), "rb", buffering=0) as pipe:
                while True:
                    line = pipe.readline(2048)
                    if not line or not line.endswith(b"\n"):
                        return
                    job = json.loads(line)
                    if "stop" in job:
                        if cancel and active == job["stop"]:
                            cancel.set()
                    else:
                        active = job.get("ticket")
                        cancel = Event() if active else None
                        pending.put((job, cancel))
                    del line, job
        finally:
            pending.put(None)

    Thread(target=listen, daemon=True).start()
    return pending.get


def ordinary():
    line = sys.stdin.buffer.readline(2048)
    return (json.loads(line), None) if line else None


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
        root = Path(sys.argv[1]).resolve(strict=True)
        # Windows 加载本机依赖时会检查文件描述符，先读管道可能阻塞动态库初始化。
        engine = load(root)
        take = incoming() if root.name in (SIXTH, SEVENTH, EIGHTH, NINTH) else ordinary
        while True:
            if sys.platform == "linux":
                signal.alarm(IDLE_SECONDS)
            task = take()
            if not task:
                return
            if sys.platform == "linux":
                signal.alarm(21)
            request, cancel = task
            try:
                data = render(engine, request["text"], request["expression"], linked=bool(request.get("linked")),
                              more=bool(request.get("more")), continuation=bool(request.get("continuation")),
                              fifth=bool(request.get("fifth")), sixth=bool(request.get("sixth")),
                              seventh=bool(request.get("seventh")), eighth=root.name == EIGHTH,
                              ninth=root.name == NINTH, cancel=cancel)
            except Unclear:
                data = b"skip"
            except VoiceInterrupted:
                data = b"stop"
            output.write(len(data).to_bytes(4, "big"))
            output.write(data)
            output.flush()
            del data, request, task, cancel


if __name__ == "__main__":
    main()
