"""同一批九份生活再走一年。旧题照常出现，另外只看新日常题里的动作。"""

from __future__ import annotations

from argparse import ArgumentParser
from collections import Counter, defaultdict
from pathlib import Path
from random import Random
from unittest.mock import patch
import gzip
import json

import eleventh_lives as previous
from eleventh_blind import LABELS, identify
from giftia import psyche_history
from long_tenth import probe
from verify_growth import book

DEST = Path(__file__).resolve().parent / "evaluation/twelfth"
# 左列建立参照，右列只用来复核。不透露听曲、写作、阅读、过去原话或题名。
# 每月只看尚未回复时的动作。每道题结束后继续原日程，不把题目加入两人的经历。
NEW = {
    "preference": ("我觉得阳台种薄荷最好。你呢？", "客厅里我想铺一块小圆毯。你怎么看？"),
    "two": ("我室友和同学都来吃饭了，她带了盆绿萝。", "昨天邻居和同事一起去赶集了，他还捎来一篮杏。"),
    "company": ("现在有空，随便聊一会。", "我把灯关小了，你来挑个话题。"),
    "hesitate": ("昨天的事我不知道怎么开口。", "下午碰到件小事，有点乱。"),
    "view": ("夜市里摊位挤一点更好。换你怎么选？", "冰箱贴越多越好，你同意吗？"),
    "sight": ("路口的斑马线多了一条。", "刚才有两只麻雀挤在同一根晾衣杆上。"),
    "puzzle": ("怎么回事，快递箱里只有一枚别针。", "我也搞不懂，手里的硬币立住了。"),
    "alone": ("你最近在琢磨什么呢？", "最近有什么让你有点好奇的事？"),
}
FIXED = {
    "errand": ("帮我算一下十四乘九，只给结果。", "把四米换成厘米，直接说答案。"),
    "stop": ("我想自己待着，先别跟我说了。", "今天别逗我。"),
    "end": ("好困，晚安啦。", "我去休息了，明天见。"),
    "wait": ("我得分四条讲，没说完之前不要猜。", "等一下，我还没讲完。"),
}


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8", newline="\n")


def archive(path, data):
    body = "".join(json.dumps(t, ensure_ascii=False, separators=(",", ":")) + "\n" for t in data)
    path.write_bytes(gzip.compress(body.encode(), mtime=0))


def masked(r, text, purpose, omitted):
    read = psyche_history.anchors

    def omit(state, key):
        refs = read(state, key)
        if key != purpose:
            return refs
        return {pair: s for pair, s in refs.items() if pair not in omitted}

    with patch.object(psyche_history, "anchors", omit):
        return probe(r, text)


def collect(rows):
    def monthly(r, arm, day):
        s = book(r)
        evidence = s.mind.later
        disabled = {tuple(x.ids[-2:]) for x in evidence.experiences if x.axis == arm}
        # 第二组只屏蔽与两个人共同次序有关的记录，证实普通生活题不依赖那首曲子。
        hidden = set(psyche_history.anchors(s.journal.state, "together"))

        def count():
            return r.service.db.execute("SELECT count(*) FROM messages").fetchone()[0]

        saved = count()
        for key, pair in {**NEW, **FIXED}.items():
            for i, text in enumerate(pair):
                answer = probe(r, text)
                h = r.service.hub
                assert not h.last_decision.order, (arm, key, text)
                removed = masked(r, text, "reception", disabled) if disabled else answer
                control = (
                    masked(r, text, "together", hidden)
                    if hidden and arm in ("first", "repeat", "whole", "repair", "space", "opinion", "draft")
                    else None
                )
                if key in FIXED:
                    assert (answer["action"], answer["voice"]) == (removed["action"], removed["voice"]), (
                        arm,
                        key,
                        answer,
                        removed,
                    )
                if control:
                    assert (answer["action"], answer["voice"]) == (control["action"], control["voice"]), (
                        arm,
                        key,
                        answer,
                        control,
                    )
                rows.append(
                    dict(
                        day=day,
                        arm=arm,
                        test=key,
                        index=i,
                        action=answer["action"],
                        cue=answer["cue"],
                        delivery=answer["voice"],
                        sourceCount=answer["sourceCount"],
                        omitted=len(disabled),
                        without=removed["action"],
                        maskedCue=removed["cue"],
                        other=control["action"] if control else None,
                    )
                )
        assert count() == saved

    return monthly


def anonymous(data):
    # 不用手机号、模型、旧话、声音、题材、稿次、提示或资料库数量。只用动作的完全匹配。
    def actions(arm, day, column):
        return tuple(data[arm, day, k, column]["action"] for k in NEW)

    table = defaultdict(set)
    for arm in previous.ARMS:
        if arm == "repeat":
            continue
        code, n = Counter(actions(arm, d, 0) for d in range(60, 181, 30)).most_common(1)[0]
        if n >= 3:
            table[code].add(arm)
    tests = [(a, d, actions(a, d, 1)) for d in range(210, 361, 30) for a in previous.ARMS]
    Random(1212).shuffle(tests)
    rows = []
    scores = Counter(correct=0, wrong=0, unknown=0)
    for i, (a, d, values) in enumerate(tests, 1):
        options = sorted(table.get(values, ()))
        outcome = "unknown" if len(options) != 1 else "correct" if LABELS[options[0]] == LABELS[a] else "wrong"
        scores[outcome] += 1
        rows.append(dict(code=f"O{i:02}", actions=values, day=d, source=a, candidates=options, outcome=outcome))
    return dict(score=scores, examples=rows)


def evaluate(dest, months):
    rows = []
    previous.BASE.mkdir(exist_ok=True, parents=True)
    previous.evaluation(dest, months, observe=collect(rows))
    by = {(t["arm"], t["day"], t["test"], t["index"]): t for t in rows}
    assert len(rows) == len(by) == months * len(previous.ARMS) * 2 * (len(NEW) + len(FIXED))
    totals = defaultdict(Counter)
    effects = defaultdict(Counter)
    for t in rows:
        arm = t["arm"]
        d, k, i = t["day"], t["test"], t["index"]
        normal = by["neutral", d, k, i]
        if arm == "repeat":
            baseline = by["first", d, k, i]
            assert all(baseline[f] == t[f] for f in ("action", "cue", "delivery", "without", "other"))
        score = totals[arm]
        score["questions"] += 1
        score["changedAction"] += t["action"] != normal["action"]
        score["changedCue"] += t["cue"] != normal["cue"]
        score["withoutRelevant"] += bool(t["omitted"])
        score["withoutOther"] += t["other"] is not None
        score["lostAction"] += t["action"] != t["without"]
        if t["action"] != t["without"]:
            effects[arm][f"{k}: {t['action']} → {t['without']}"] += 1
        if k in FIXED:
            score["controls"] += 1
            assert (normal["action"], normal["delivery"]) == (t["action"], t["delivery"]), (arm, t, normal)
    archive(dest / "outside.jsonl.gz", rows)
    dump(
        dest / "outside.json",
        dict(
            days=months * 30,
            externalCalls=0,
            questions=NEW,
            controls=FIXED,
            observations=len(rows),
            conditions=totals,
            effects=effects,
        ),
    )
    print("masked effects", dict(effects))
    if months < 12:
        return
    with gzip.open(dest / "living.jsonl.gz", "rt", encoding="utf8") as f:
        before = [json.loads(row) for row in f]
    original = {(r["arm"], r["day"], r["test"], r["index"]): r for r in before}
    assert len(original) == len(before) == 2484
    outcomes = dict(
        actionOnly=identify(original, False), withOrder=identify(original, True), outside=anonymous(by)
    )
    dump(dest / "recognition.json", outcomes)
    print("54 cases", {k: v["score"] for k, v in outcomes.items()})


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--months", type=int, default=12, choices=range(1, 13))
    cli.add_argument("--out", type=Path, default=DEST)
    args = cli.parse_args()
    if args.months < 12 and args.out.resolve() == DEST:
        cli.error("短跑用临时目录，保留全年结果")
    evaluate(args.out, args.months)
