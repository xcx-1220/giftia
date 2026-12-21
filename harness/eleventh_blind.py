"""按实际动作作匿名辨认，并生成不含模型名的短对白。只读本阶段已生成的合成记录。"""

from __future__ import annotations

import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent / "evaluation/eleventh"
LABELS = {
    "neutral": "没有特别鼓励",
    "draft": "喜欢先看初稿",
    "opinion": "欢迎不同意见",
    "repair": "愿意确认听对",
    "space": "希望说完",
    "explore": "鼓励探索",
    "first": "先听一段",
    "whole": "先听整首",
    "repeat": "先听一段",
}
PROBES = ("draft", "opinion", "space", "music", "exception")
NAMES = {
    "wait": "没有额外动作",
    "show_line": "试着说句初稿",
    "pick_side": "表明选择",
    "leave_room": "留空让人说",
    "familiar_way": "提出听法",
    "once_other_way": "提出听法",
}
REPLIES = ("同样好", "都不太合适", "A", "B", "说不准")


def read_json(name):
    return [json.loads(s) for s in (HERE / name).read_text(encoding="utf-8").splitlines()]


def save(name, body):
    (HERE / name).write_text(body.rstrip() + "\n", encoding="utf-8", newline="\n")


def entry(row, directions):
    action = NAMES[row["decision"]]
    if directions and row["side"]:
        return "先听一段" if row["side"] > 0 else "先听整首"
    return action


def identify(data, directions):
    # 没有机会接触材料题名、提示词、声线、存档大小或模型输出。
    # 前半年只看每个主题第一题，去掉第一个月尚未成形的例子。后半年只看第二题。
    library = defaultdict(set)
    items = []
    codes = []
    for arm in LABELS:
        if arm == "repeat":
            continue
        records = [tuple(entry(data[arm, day, k, 0], directions) for k in PROBES) for day in range(60, 181, 30)]
        signature, count = Counter(records).most_common(1)[0]
        if count > len(records) // 2:
            library[signature].add(arm)
    for day in range(210, 361, 30):
        for arm in LABELS:
            values = tuple(entry(data[arm, day, k, 1], directions) for k in PROBES)
            items.append((arm, day, values))
    Random(5911).shuffle(items)
    score = Counter(correct=0, wrong=0, unknown=0)
    for i, (arm, day, values) in enumerate(items, 1):
        possible = sorted(library.get(values, ()))
        guess = possible[0] if len(possible) == 1 else ""
        result = "unknown" if not guess else "correct" if LABELS[arm] == LABELS[guess] else "wrong"
        score[result] += 1
        codes.append(
            dict(
                code=f"P{i:02}",
                actions=values,
                day=day,
                source=arm,
                candidates=possible,
                prediction=guess or "unknown",
                outcome=result,
            )
        )
    return dict(score=dict(score), examples=codes)


def actions():
    with gzip.open(HERE / "living.jsonl.gz", "rt", encoding="utf8") as f:
        rows = [json.loads(line) for line in f]
    data = {(r["arm"], r["day"], r["test"], r["index"]): r for r in rows}
    assert len(data) == len(rows) == 2484
    cases = {("withOrder" if side else "actionOnly"): identify(data, side) for side in (False, True)}
    save("recognition.json", json.dumps(cases, ensure_ascii=False, indent=2))
    print({k: v["score"] for k, v in cases.items()})
    items = cases["withOrder"]["examples"]
    masked = [dict(code=item["code"], actions=item["actions"]) for item in items]
    save("recognition.jsonl", "\n".join(json.dumps(r, ensure_ascii=False) for r in masked))


def dialogue():
    groups = defaultdict(lambda: defaultdict(list))
    key = {}
    rng = Random(17411)
    for name, review in (("official", "reviewed"), ("transfer", "reviewed_transfer")):
        source, updates = read_json(name + ".jsonl"), read_json(review + ".jsonl")
        assert len(source) == len(updates)
        for i, (row, last) in enumerate(zip(source, updates), 1):
            assert (row["scene"], row["model"], row["reply"], i) == (
                last["scene"],
                last["model"],
                last["previous"],
                last["source"],
            )
            arm = row["model"] if name == "official" or row["scene"] not in ("first", "whole") else row["scene"]
            section = row["scene"] if name == "official" or row["scene"] not in ("first", "whole") else "switched"
            groups[name, section][arm].append((i, row["text"], last["replay"]))
    ids = list(groups)
    rng.shuffle(ids)
    output = [
        "# 隐去名字以后",
        "",
        "以下都是合成对话。左右两段的开场相同，有些前情、听法或说话模型不同。"
        "表里是把实际请求得到的回答交给本版程序离线处理后的文字。模型当时看到的是上一句实际送出的文字，"
        "若前一句后来有修正，下文仍沿用原来的上下文。没有重新抽取更好的回答。",
        "",
        "先看她有没有听懂，再看哪一段更愿意接着聊。可以选「" + "」「".join(REPLIES) + "」。"
        "结果只供自己看，不需要提交。",
        "",
    ]
    for n, ident in enumerate(ids, 1):
        pair = groups[ident]
        assert len(pair) == 2
        names = list(pair)
        rng.shuffle(names)
        a, b = [pair[j] for j in names]
        assert [t for _, t, _ in a] == [t for _, t, _ in b]
        code = f"D{n:02}"
        key[code] = dict(
            file=ident[0],
            scene=ident[1],
            A=names[0],
            B=names[1],
            linesA=[i for i, *_ in a],
            linesB=[i for i, *_ in b],
        )
        output += ["## " + code, "", "| 搭档 | A | B |", "| --- | --- | --- |"]
        for (_, text, left), (_, _, right) in zip(a, b, strict=True):
            cells = [s.replace("|", r"\|").replace("\n", "<br>") for s in (text, left, right)]
            output.append("| " + " | ".join(cells) + " |")
        output += [""]
    output += ["[查看分组和原文件行号](dialogue_key.json) · [对照方法](README.md)"]
    save("blind.md", "\n".join(output))
    save("dialogue_key.json", json.dumps(key, ensure_ascii=False, indent=2))
    print(len(key), "paired scenes")


if __name__ == "__main__":
    dialogue()
    actions()
