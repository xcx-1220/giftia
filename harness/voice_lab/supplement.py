"""Render replacements offline for blocked auditions only. Leave both original audits untouched."""
import argparse
import json
from hashlib import sha256
from pathlib import Path

from study import Voice, Unclear, encode, np, read_wav, measure
from voice_engine import finish


def record(model, folder, output, linked):
    rows = json.loads((folder / 'audit.json').read_text(encoding='utf8'))
    assert len(rows) == 32
    output.mkdir(exist_ok=True, parents=True)
    engine = Voice(model)
    weights = sha256((model / 'q.data').read_bytes()).hexdigest()
    for i, row in enumerate(rows):
        if row['ok']:
            continue
        assert len(row['parts']) == 1 and row['weights'] == weights
        wav = output / f'{i:02}.wav'
        line = row['line']
        if wav.exists():
            measure(read_wav(wav))
            continue
        logs = []
        takes = (('steady', 1225), ('soft', 1234), ('mood_'+row['mood'], 1234),
                          ('mood_calm', 2807), ('steady', 2807), ('soft', 1225),
                          ('mood_tender', 1234), ('mood_thoughtful', 2807),
                          ('mood_'+row['mood'], 1225), ('mood_'+row['mood'], 1729), ('steady', 1729),
                          ('soft', 1729), ('mood_quiet', 1225), ('musing', 1729))
        for key, seed in takes:
            try:
                sound = finish(engine.decode(engine.frames(line, key, seed)), row['mood'], np, linked=linked)
                # Pad silence for the offline recognizer's right context. Never alter playback.
                scan = np.pad(sound, (0, 19200))
                heard = engine.check.transcribe(scan)
                ok = engine.check.accepts(line, scan, strict=True)
                logs.append(dict(key=key, seed=seed, heard=heard, ok=ok))
                if ok:
                    wav.write_bytes(encode(engine.downsample(sound, 2, np), np))
                    break
            except Unclear:
                logs.append(dict(key=key, seed=seed, ok=False))
        if not wav.exists() and '，' in line:
            for key, seed in takes:
                try:
                    a, b = line.split('，', 1)
                    clips = [finish(engine.decode(engine.frames(t, key, seed)), row['mood'], np, linked=linked)
                             for t in (a+'，', b)]
                    sound = np.concatenate([clips[0], np.zeros(9600, np.float32), clips[1]])
                    heard = engine.check.transcribe(sound)
                    ok = engine.check.accepts(line, sound, strict=True)
                    logs.append(dict(key=key, seed=seed, split=True, heard=heard, ok=ok))
                    if ok:
                        wav.write_bytes(encode(engine.downsample(sound, 2, np), np))
                        break
                except Unclear:
                    logs.append(dict(key=key, seed=seed, split=True, ok=False))
        print(folder.name, i, logs, flush=True)
        wav.with_suffix('.json').write_text(json.dumps(dict(weights=weights, line=line, takes=logs),
                                                      ensure_ascii=False, indent=1), encoding='utf8')
        if not wav.exists():
            raise Unclear(f'No usable supplementary take for {folder.name} #{i}')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ('v3', 'v4', 'blind', 'output'):
        cli.add_argument(arg, type=Path)
    args = cli.parse_args()
    for name, path in [('baseline', args.v3), ('combined', args.v4)]:
        record(path, args.blind / name, args.output / name, name == 'combined')
