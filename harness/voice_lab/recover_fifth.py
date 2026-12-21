"""Supplement only blocked offline listening rows and retain the unsuccessful production reads."""
from argparse import ArgumentParser
from hashlib import file_digest
from pathlib import Path
import json

from intonation import CANDIDATE, FIFTH, Voice, Unclear, Presence, np, pause_ms, encode, phrases
from listening_fifth import trials
from voice_engine import finish


def retry(engine, text, mood, more, continuation, fifth, log):
    """Try the approved speaker with other seeds. The original spelling is always used for the guard."""
    spoken = text.replace("…", "，").strip(" ，")
    if spoken[-1] not in "。！？；：":
        spoken += "，" if more else "。"
    variants = [spoken]
    if "汐音" in spoken:
        # Phonetic prompting for the rare character, only for supplemental recordings.
        variants.append(spoken.replace("汐音", "西音"))
    for prompt in variants:
        for key in ("mood_" + mood, "steady", "soft", "musing", "mood_calm"):
            for seed in (1234, 1729, 3107, 8521):
                entry = dict(text=text, prompt=prompt, key=key, seed=seed, ok=False)
                log.append(entry)
                try:
                    frames = engine.frames(prompt, key, seed)
                    sound = finish(engine.decode(frames), mood, np, linked=True, fifth=fifth,
                                   more=more, continuation=continuation)
                    scan = np.pad(sound, (0, 4800))
                    entry["heard"] = engine.check.transcribe(scan)
                    if engine.check.accepts(text, scan, strict=True, anchored=True):
                        entry["ok"] = True
                        return engine.downsample(sound, 2, np)
                except Unclear:
                    continue
    raise Unclear("No verified supplemental take")


def recover(root, blind, extra, fifth):
    name = "combined" if fifth else "baseline"
    model = root / (FIFTH if fifth else CANDIDATE) / "model"
    rows = json.loads((blind / name / "audit.json").read_bytes())
    with (model / "q.data").open("rb") as f:
        weights = file_digest(f, "sha256").hexdigest()
    output = extra / name
    output.mkdir(exist_ok=True, parents=True)
    engine = None
    for index, (row, (mood, line)) in enumerate(zip(rows, trials(), strict=True)):
        if row["ok"]:
            continue
        if (row["weights"], row["line"], row["mood"]) != (weights, line, mood):
            raise ValueError("Script or release mismatch")
        if engine is None:
            engine = Voice(model)
        path = output / f"{index:02}.wav"
        if path.exists():
            continue
        profile = Presence(mood, "still", "normal").public()
        profile.update(linked=True, fifth=fifth)
        segments = phrases(line, linked=True, fifth=fifth)
        if segments != row["parts"]:
            raise ValueError("Use the same segmentation as the sealed trial")
        takes, pieces = [], []
        try:
            for j, text in enumerate(segments):
                more = j+1 < len(segments)
                try:
                    part = engine.say(text, mood, linked=True, fifth=fifth, more=more, continuation=bool(j))
                except Unclear:
                    part = retry(engine, text, mood, more, bool(j), fifth, takes)
                pieces.append(part)
                if more:
                    pieces.append(np.zeros(24*pause_ms(text, profile), dtype=np.float32))
            if not takes or not takes[-1]["ok"]:
                raise ValueError("Incomplete supplementary take")
            path.write_bytes(encode(np.concatenate(pieces), np))
        finally:
            path.with_suffix(".json").write_text(json.dumps(dict(weights=weights, line=line, takes=takes),
                                                          ensure_ascii=False, indent=1), encoding="utf8")
            print(name, index, "attempts", len(takes), "complete", path.exists(), flush=True)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    for arg in ("root", "blind", "extra"):
        cli.add_argument(arg, type=Path)
    args = cli.parse_args()
    for fifth in (False, True):
        recover(args.root, args.blind, args.extra, fifth)
