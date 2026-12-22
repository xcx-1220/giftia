"""Prepare R7–R9 acoustic targets offline. Only accepts the teacher signal from the annotated script."""
import codecs

import numpy as np

from voice_engine import opening_gain
from voice_guard import CHARS, features, matches


def anchors(check, pcm, text):
    """Approximate a centre for each Chinese character using the local recognizer's 40 ms CTC grid.

    The deployed byte vocabulary can split one syllable across several outputs. Match the first
    byte's tick, not the final continuation byte. Reject ambiguous lengths instead of guessing a
    location when, for example, 儿 was elided.
    """
    f = features(pcm, np)
    scores, length = check.model.run(None, {"x": f[None, :, :], "x_lens": np.array([len(f)], np.int64)})
    ids = scores[0, :int(length[0])].argmax(axis=-1)
    starts = np.flatnonzero((ids != np.r_[-1, ids[:-1]]) & (ids != 0))
    decoder = codecs.getincrementaldecoder("utf8")(errors="ignore")
    ticks, chars = [], []
    for i in starts:
        for byte in check.tokens[ids[i]]:
            if not decoder.getstate()[0]:
                first = i
            ch = decoder.decode(bytes([byte]))
            if ch and CHARS.fullmatch(ch):
                ticks.append(first)
                chars.append(ch)
    if (len(chars) != len(CHARS.findall(text)) or not matches(text, "".join(chars), check.readings, complete=True)):
        return None
    return np.asarray(ticks) * .04


def target(check, pcm, text, span, mood):
    """Give marked syllables a small smooth lift, preserving pitch and silence on both sides."""
    ticks = anchors(check, pcm, text)
    if ticks is None:
        return None
    width = 480
    rms = np.sqrt(np.mean(pcm[:len(pcm) // width * width].reshape(-1, width) ** 2, axis=1))
    voiced = np.flatnonzero(rms > max(.001, np.quantile(rms, .88) * .03))
    if len(voiced) < 8:
        return None
    # The streaming recognizer emits slightly before the sound. Calibrate a bounded offset from
    # this line's actual activity, leaving about 100 ms around the first and last vowel centres.
    start, end = voiced[0] * .01, (voiced[-1]+1) * .01
    shift = np.clip(((start - ticks[0]) + (end - ticks[-1])) * .5, .16, .32)
    grid = (np.arange(len(rms)) + .5) * .01
    distance = np.abs(grid[:, None] - (ticks[slice(*span)] + shift)).min(axis=1)
    lift = np.exp(-.5 * (distance / .109) ** 2)
    lift *= np.clip(rms / max(.001, np.median(rms[voiced]) * .27), 0, 1)
    kernel = np.hanning(11)
    lift = np.convolve(lift, kernel / kernel.sum(), mode="same")
    if np.max(lift) < .24:
        return None
    soft = mood in ("tender", "quiet", "shy")
    gain = 10 ** ((1.65 if soft else 2.1) * lift / 20)
    pcm = pcm[:len(rms)*width].copy()
    pcm *= np.interp(np.arange(len(pcm)) / width, np.arange(len(gain))+.5, gain)
    pcm *= min(1., .96 / np.max(np.abs(pcm)))
    # Kokoro can leave half-second gaps around commas. Remove only the quiet middle of long gaps,
    # without shifting the annotation relative to the audio. Keep real consonants and soft tails.
    keep = np.zeros(len(rms), bool)
    keep[max(0, voiced[0]-10):voiced[-1]+17] = True
    for gap in np.flatnonzero(np.diff(voiced) > 28):
        half = 10 if soft or mood == "thoughtful" else 8
        a, b = voiced[gap]+1+half, voiced[gap+1]-half
        pcm[(a-1)*width:a*width] *= np.linspace(1., 0., width)
        pcm[b*width:(b+1)*width] *= np.linspace(0., 1., width)
        keep[a:b] = False
    return pcm.reshape(-1, width)[keep].ravel(), lift[keep]


def alignment(lift, frames):
    """Average eight 10 ms blocks into each MOSS target frame."""
    if frames != len(lift) // 8:
        raise ValueError("Unexpected codec sample rate")
    return lift[:frames*8].reshape(frames, 8).mean(axis=1).astype(np.float32)


def pickups(pcm, lift, mood):
    """R8 learns to resume after a pause, without masking the onset consonant or marked stress.

    Use the same 10 ms grid as target(). Lower only loud vowel entrances. Training pays extra
    attention to both the approach to a break and the first 200 ms of the return, even if the
    audio is already quiet. No resampling or cross-utterance conditioning is involved.
    """
    levels = np.sqrt(np.mean(pcm.reshape(-1, 480)**2, axis=1))
    active = np.flatnonzero(levels > max(.001, np.quantile(levels, .88) * .033))
    if len(active) < 8 or len(levels) != len(lift):
        return None
    threshold = max(.001, np.quantile(levels[active], .64))
    after = np.r_[0, np.flatnonzero(np.diff(active) >= 12) + 1]
    frames = np.arange(len(levels))
    emphasis = np.zeros_like(levels)
    attack = np.zeros_like(levels)
    for position in after:
        i = active[position]
        # An initial /sh/ or /x/ is often much quieter than its vowel. Avoid pushing it down.
        rise = np.exp(-.5 * ((frames-i-7) / 8.)**2)
        attack = np.maximum(attack, rise)
        if position:
            release = np.exp(-.5 * ((frames-active[position-1]+4) / 6.)**2)
            emphasis = np.maximum(emphasis, release*.75)
    emphasis = np.maximum(emphasis, attack)
    mild = mood in ("quiet", "shy", "tender", "thoughtful")
    gain = attack * np.clip(levels / threshold - .42, 0., 1.) * (1. - .68 * lift)
    shape = np.hanning(13)
    reduction = (2.25 if mild else 1.55) * np.convolve(gain, shape / shape.sum(), "same")
    pcm = pcm.copy()
    pcm *= np.interp(np.arange(len(pcm)) / 480, frames + .5, 10 ** (-reduction / 20))
    return pcm, emphasis


def intake(pcm, lift, mood):
    """R9 keeps the early consonant, especially in a soft response to another speaker.

    Compare only active 10 ms bins in the first 110 ms with a nearby vowel. Gate both
    below the activity floor and at vowel level. A short, smooth gain never exceeds
    2.5 dB and is not a change to pitch, timing or global loudness.
    """
    adjusted = pickups(pcm, lift, mood)
    if adjusted is None:
        return None
    pcm, emphasis = adjusted
    levels = np.sqrt(np.mean(pcm.reshape(-1, 480)**2, axis=1))
    result = opening_gain(levels, mood, np)
    if result is None:
        return None
    gains, curve = result
    pcm *= np.interp(np.arange(len(pcm)) / 480, np.arange(len(levels)) + .5, gains)
    pcm *= min(1., .96 / np.max(np.abs(pcm)))
    return pcm, np.maximum(emphasis, curve)
