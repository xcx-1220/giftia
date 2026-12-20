"""Build an offline, loudness-matched listening test with sealed version labels."""
import argparse
import base64
import json
import random
from hashlib import sha256
from pathlib import Path

from study import read_wav, measure, encode, np
from listening import trials, BANK


def pair_order(seed):
    # Each half contains one short and one linked item from all eight scenes.
    rand = random.Random(seed)
    batches = [[], []]
    for index in range(8):
        for offset in (0, 2):
            ids = [4*index + offset + i for i in range(2)]
            rand.shuffle(ids)
            for batch, i in zip(batches, ids):
                batch.append(i)
    for batch in batches:
        rand.shuffle(batch)
        swaps = set()
        for linked in (False, True):
            ids = [i for i in batch if (i % 4 >= 2) == linked]
            swaps.update(rand.sample(ids, 4))
        for i in batch:
            yield i, int(i in swaps)


def make_pair(blind, extra, logs, i, flip, line, mood):
    clips, replacements, active = [], [], []
    for v in ('baseline', 'combined'):
        record = logs[v][i]
        assert record['line'] == line and record['mood'] == mood
        use = blind if record['ok'] else extra
        file = use / v / f'{i:02}.wav'
        if not record['ok']:
            audit = json.loads(file.with_suffix('.json').read_text(encoding='utf8'))
            assert audit['line'] == line and audit['weights'] == record['weights'] and audit['takes'][-1]['ok']
        samples = read_wav(file)
        param = measure(samples)
        assert param['peak'] > 0 and param['rms'] > 0
        clips.append(samples)
        replacements.append(not record['ok'])
        active.append(param['rms'])
    target = min(.087, *[.90 * rms / np.max(abs(wav)) for wav, rms in zip(clips, active)])
    normalized = [wav * np.float32(target / rms) for wav, rms in zip(clips, active)]
    rms = [measure(w)['rms'] for w in normalized]
    assert abs(20*np.log10(rms[0]/rms[1])) < .12
    data = ['data:audio/wav;base64,' + base64.b64encode(encode(w, np)).decode() for w in normalized]
    return dict(id=i+1, scene=BANK[i//4][0], long=i%4 >= 2, line=line, audio=data[::-1] if flip else data,
                candidate=1-flip, makeup=replacements)


def build(blind, extra, output, seed=72049):
    logs = {v: json.loads((blind/v/'audit.json').read_text(encoding='utf8')) for v in ('baseline', 'combined')}
    assert all(len(rows)==32 for rows in logs.values())
    bank = trials()
    pairs = [make_pair(blind, extra, logs, i, flip, bank[i][1], bank[i][0]) for i, flip in pair_order(seed)]
    payload = json.dumps(pairs, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    code = sha256(payload.encode()).hexdigest()[:16]
    template = Path(__file__).with_name('listen_offline.html').read_text(encoding='utf8')
    output.parent.mkdir(exist_ok=True, parents=True)
    output.write_text(template.replace('___CODE___', code).replace('___BANK___', payload), encoding='utf8')
    print('trial', code, 'pairs', len(pairs), 'supplementary takes', sum(sum(p['makeup']) for p in pairs),
          'bytes', output.stat().st_size)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ('blind', 'extra', 'output'):
        cli.add_argument(arg, type=Path)
    build(**vars(cli.parse_args()))
