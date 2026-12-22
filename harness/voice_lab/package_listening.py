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


def make_pair(blind, extra, logs, i, flip, line, mood, scenes=BANK):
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
    return dict(id=i+1, scene=scenes[i//4][0], long=i%4 >= 2, line=line, audio=data[::-1] if flip else data,
                candidate=1-flip, makeup=replacements)


def build(blind, extra, output, seed=None, *, fifth=False, sixth=False, seventh=False, eighth=False, ninth=False):
    logs = {v: json.loads((blind/v/'audit.json').read_text(encoding='utf8')) for v in ('baseline', 'combined')}
    assert all(len(rows)==32 for rows in logs.values())
    if fifth or sixth or seventh or eighth or ninth:
        if ninth:
            from listening_eighth import BANK as scenes, trials as scripts
            from distribute_sixth import R9
            START, TARGET = R9.START, R9.TARGET
        elif eighth:
            from listening_eighth import BANK as scenes, trials as scripts
            from distribute_sixth import R8
            START, TARGET = R8.START, R8.TARGET
        elif seventh:
            from listening_seventh import BANK as scenes, trials as scripts
            from distribute_sixth import R7
            START, TARGET = R7.START, R7.TARGET
        elif sixth:
            from listening_sixth import BANK as scenes, trials as scripts
            from distribute_sixth import START, TARGET
        else:
            from listening_fifth import BANK as scenes, trials as scripts
            from distribute_fifth import START, TARGET
        for rows, signature in zip(logs.values(), (START, TARGET), strict=True):
            if not all(row["weights"] == signature for row in rows):
                raise ValueError("Unexpected voice release")
    else:
        scenes, scripts = BANK, trials
    bank = scripts()
    if seed is None:
        seed = 120427 if ninth else 112409 if eighth else 102407 if seventh else 92389 if sixth else 82179 if fifth else 72049
    pairs = [make_pair(blind, extra, logs, i, flip, bank[i][1], bank[i][0], scenes) for i, flip in pair_order(seed)]
    if eighth or ninth:
        from listening_eighth import CONTEXT
        for row in pairs:
            if row["line"] == "我知道啦。":
                row["context"] = CONTEXT[(row["id"]-1)//4]
    payload = json.dumps(pairs, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    code = sha256(payload.encode()).hexdigest()[:16]
    template = Path(__file__).with_name('listen_offline.html').read_text(encoding='utf8')
    titles = (["第八版", "晚汐", "第九版", "轻汀"] if ninth else ["第七版", "浅夏", "第八版", "晚汐"] if eighth else ["第六版", "轻澜", "第七版", "浅夏"] if seventh else
              ["第五版", "汐语", "第六版", "轻澜"] if sixth else ["第四版", "涟漪", "第五版", "汐语"]
              if fifth else ["第三版", "潮声", "第四版", "涟漪"])
    count = sum(sum(p["makeup"]) for p in pairs)
    note = (f"有 {count} 条原始录音没通过自动校对，离线补录后保留在这里，揭晓时会逐一标出。" if count
            else "本组全部使用常规生成后通过自动校对的音频，没有另行补录。")
    if sixth or seventh or eighth or ninth:
        note += "保留每次生成的语速和计划停顿。离线播放不包含网络、服务器等待和手机端的语速微调。"
    if eighth or ninth:
        note += "六种语境里的「我知道啦」使用相同文字，可以比较她收尾时的分寸。"
    phase = "12" if ninth else "11" if eighth else "10" if seventh else "09" if sixth else "08" if fifth else "07"
    template = (template.replace("___PHASE___", phase).replace("___NOTE___", note)
                .replace("___TITLES___", json.dumps(titles, ensure_ascii=False)))
    output.parent.mkdir(exist_ok=True, parents=True)
    output.write_text(template.replace('___CODE___', code).replace('___BANK___', payload), encoding='utf8')
    print('trial', code, 'pairs', len(pairs), 'supplementary takes', count,
          'bytes', output.stat().st_size)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ('blind', 'extra', 'output'):
        cli.add_argument(arg, type=Path)
    release = cli.add_mutually_exclusive_group()
    release.add_argument("--fifth", action="store_true", help="Compare R4 and R5 with the independent R5 script")
    release.add_argument("--sixth", action="store_true", help="Compare R5 and R6 with the independent R6 script")
    release.add_argument("--seventh", action="store_true", help="Compare R6 and R7 with the independent R7 script")
    release.add_argument("--eighth", action="store_true", help="Compare R7 and R8 using the R8 listening script")
    release.add_argument("--ninth", action="store_true", help="Compare R8 and R9 on the same 32 scripts")
    build(**vars(cli.parse_args()))
