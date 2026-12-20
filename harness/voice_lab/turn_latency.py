"""Measure the two local voice legs on Linux with packaged speech, no chat or real microphones."""
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import threading
import time
import wave


def available_mib():
    text = Path("/proc/meminfo").read_text()
    return int(re.search(r"MemAvailable:\s+(\d+)", text).group(1)) // 1024


def probe(voice, *, overlap=False):
    # Synthetic input is always from the released voice, even for the new candidate.
    with wave.open(BytesIO(voice.synthesize(voice.PREVIEW, None))) as stream:
        assert stream.getsampwidth() == 2 and stream.getnchannels() == 1
        assert stream.getframerate() == 24000 and sys.byteorder == "little"
        from array import array
        samples = array("h", stream.readframes(stream.getnframes()))
        pcm = array("h", (sample for i in range(0, len(samples)-2, 3)
                          for sample in ((2*samples[i]+samples[i+1])//3,
                                         (samples[i+1]+2*samples[i+2])//3))).tobytes()

    stop = threading.Event()
    low = [available_mib()]

    def monitor():
        while not stop.wait(.05):
            low[0] = min(low[0], available_mib())

    watch = threading.Thread(target=monitor, daemon=True)
    watch.start()
    print(json.dumps({"beforeMiB": low[0], "durationMs": len(pcm)//32}), flush=True)
    try:
        for linked in (False, True):
            for state, text in (("cold", "我把那一页折起来了。"), ("warm", "窗边的纸船还在呢。"),
                                ("warm", "你先挑一张明信片吧。"), ("fixed", "我在呢。")):
                if available_mib() < 540:
                    raise MemoryError("Stop before competing with chat")
                if overlap and state == "cold":
                    voice.LISTENER.prepare()
                    voice.prepare(linked)
                    time.sleep(len(pcm)/32000)
                elif state != "cold" and hasattr(voice, "LISTENER"):
                    voice.LISTENER.prepare()
                    time.sleep(len(pcm)/32000)
                started = time.perf_counter()
                response = voice.transcribe(pcm)
                synth = time.perf_counter()
                try:
                    result = voice.synthesize(text, {"linked": linked, "expression": "calm"})
                except voice.Unclear:
                    result = b""
                ended = time.perf_counter()
                print(json.dumps(dict(linked=linked, state=state, asrMs=round((synth-started)*1000),
                                      inputMatched=response["text"] == re.sub(r"\W", "", voice.PREVIEW),
                                      uncertain=response["uncertain"], ttsMs=round((ended-synth)*1000),
                                      bytes=len(result), availableMiB=available_mib())), flush=True)
            voice.READER.close()
    finally:
        stop.set()
        watch.join()
        voice.READER.close()
        print(json.dumps({"lowestAvailableMiB": low[0]}), flush=True)


if __name__ == "__main__":
    from argparse import ArgumentParser
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--overlap", action="store_true", help="Start both readers alongside the first utterance")
    args = cli.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import web_voice
    probe(web_voice, overlap=args.overlap)
