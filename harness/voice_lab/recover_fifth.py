"""Supplement only blocked offline listening rows and retain the unsuccessful production reads."""
from argparse import ArgumentParser
from hashlib import file_digest
from pathlib import Path
import json

from intonation import CANDIDATE, FIFTH, Voice, Unclear, Presence, np, pause_ms, encode, phrases
from listening_fifth import trials
from voice_engine import finish, SIXTH, SEVENTH, EIGHTH, short_name, soften_onset, isolated_sound
from voice_phrasing import spoken_mood
from study import read_wav


def retry(engine, text, mood, more, continuation, fifth, log, *, sixth=False, seventh=False, eighth=False):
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
            for seed in (1234, 1729, 3107, 8521, 5423, 2257) if sixth else (1234, 1729, 3107, 8521):
                entry = dict(text=text, prompt=prompt, key=key, seed=seed, ok=False)
                log.append(entry)
                try:
                    frames = engine.frames(prompt, key, seed)
                    sound = finish(engine.decode(frames, chunk=8 if seventh else 12 if sixth else 18), mood, np,
                                   linked=True, fifth=fifth, sixth=sixth, seventh=seventh, more=more, continuation=continuation,
                                   text=text, eighth=eighth)
                    if sixth:
                        soften_onset(sound, engine.check.readings.get(text[0], ()), np)
                    if eighth and isolated_sound(sound, text, np):
                        continue
                    scan = np.pad(sound, (0, 4800))
                    entry["heard"] = engine.check.transcribe(scan)
                    if engine.check.accepts(text, scan, strict=True, anchored=True, complete=sixth, lexical=seventh):
                        entry["ok"] = True
                        return engine.downsample(sound, 2, np)
                except Unclear:
                    continue
    raise Unclear("No verified supplemental take")


def recover(root, blind, extra, candidate, *, sixth_pair=False, seventh_pair=False, eighth_pair=False):
    name = "combined" if candidate else "baseline"
    eighth = candidate and eighth_pair
    seventh = eighth_pair or (candidate and seventh_pair)
    sixth = eighth_pair or seventh_pair or (candidate and sixth_pair)
    fifth = candidate or sixth_pair or seventh_pair or eighth_pair
    model = root / (EIGHTH if eighth else SEVENTH if seventh else SIXTH if sixth else FIFTH if fifth else CANDIDATE) / "model"
    if eighth_pair:
        from listening_eighth import trials as scripts
    elif seventh_pair:
        from listening_seventh import trials as scripts
    elif sixth_pair:
        from listening_sixth import trials as scripts
    else:
        scripts = trials
    rows = json.loads((blind / name / "audit.json").read_bytes())
    with (model / "q.data").open("rb") as f:
        weights = file_digest(f, "sha256").hexdigest()
    output = extra / name
    output.mkdir(exist_ok=True, parents=True)
    engine = None
    for index, (row, (mood, line)) in enumerate(zip(rows, scripts(), strict=True)):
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
        profile.update(linked=True, fifth=fifth, sixth=sixth, seventh=seventh, eighth=eighth)
        segments = phrases(line, linked=True, fifth=fifth, sixth=sixth, seventh=seventh, eighth=eighth, expression=mood)
        if segments != row["parts"]:
            raise ValueError("Use the same segmentation as the sealed trial")
        takes, pieces = [], []
        try:
            for j, text in enumerate(segments):
                more = j+1 < len(segments)
                style = spoken_mood(segments, j, mood) if eighth else mood
                profile["expression"] = style
                try:
                    clip = short_name(text, fifth=fifth, sixth=sixth, seventh=seventh, eighth=eighth, expression=style)
                    if clip and (model.parent / "short" / clip).is_file():
                        part = read_wav(model.parent / "short" / clip)
                    else:
                        part = engine.say(text, style, linked=True, fifth=fifth, sixth=sixth, seventh=seventh, eighth=eighth,
                                          more=more, continuation=bool(j))
                except Unclear:
                    part = retry(engine, text, style, more, bool(j), fifth, takes, sixth=sixth, seventh=seventh, eighth=eighth)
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
    pair = cli.add_mutually_exclusive_group()
    pair.add_argument("--sixth", action="store_true", help="Use the separate R5/R6 blind set")
    pair.add_argument("--seventh", action="store_true", help="Use the separate R6/R7 blind set")
    pair.add_argument("--eighth", action="store_true", help="Use the separate R7/R8 blind set")
    args = cli.parse_args()
    for candidate in (False, True):
        recover(args.root, args.blind, args.extra, candidate, sixth_pair=args.sixth, seventh_pair=args.seventh,
                eighth_pair=args.eighth)
