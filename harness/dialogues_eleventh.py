"""原创对话。默认只回放已有回答，--official 最多 32 个小请求，禁止工具及真实搭档输入。"""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from datetime import timedelta
from pathlib import Path
from random import Random
from statistics import median

from choice_sessions import MODELS, dispatch
from dialogues_tenth import Single, record, replay_generation, setup_case
from verify_eleventh import learn_music
from verify_origins import temporary

from giftia.config import load_env_file

HERE = Path(__file__).resolve().parent / "evaluation"
DEST = HERE / "eleventh"

# 共同前情固定。多轮部分用上一轮实际送出的回答，不预写后续的汐音。
STORIES = {
    "earlier": ("开玩笑的，其实还挺想去。",),
    "move": ("新曲子还没起名字，这次怎么听？", "今天反过来吧。"),
    "whole": ("新曲子还没起名字，这次怎么听？", "今天反过来吧。"),
    "floor": ("等我说完再猜呀。", "我把钥匙伸进抽屉，然后", "在里面摸到半根胡萝卜。是我弟拿它当了铅笔盒。"),
    "under": ("最后那场露天放映临时取消啦。", "省得我去给蚊子加餐了。", "我刚才说笑的，其实有点遗憾。"),
    "other": ("开玩笑的，是我朋友想去。",),
    "refusal": ("开玩笑的，其实我不想去。",),
    "task": ("请替我写一条给小组的通知，周二晚七点，南楼三层，带剪刀。只给通知原文。",),
    "plain": ("午饭的汤里有颗星星形的白萝卜。", "我把它留到了最后一口。"),
}
assert sum(map(len, STORIES.values())) == 16


def context(r, case):
    if case in ("earlier", "refusal", "other"):
        setup_case(r, "change")
    if case in ("move", "whole"):
        learn_music(r, side=1 if case == "move" else -1)
        r.now += timedelta(hours=3)


def trial(destination):
    if destination.exists():
        raise FileExistsError("Keep the first run")
    load_env_file(Path.cwd() / ".env")
    cases = list(STORIES)
    Random(8811).shuffle(cases)
    n = 0
    with destination.open("x", encoding="utf-8", newline="\n") as f:
        for number, case in enumerate(cases):
            for m in MODELS if number % 2 else MODELS[::-1]:
                with temporary() as r:
                    context(r, case)
                    for turn, text in enumerate(STORIES[case]):
                        client = Single(m)
                        n += 1
                        if n > 32:
                            raise RuntimeError("request bound")
                        row = dispatch(r, client, f"eleven-{case}-{turn}", text)
                        row.update(
                            record(r.service.hub),
                            scene=case,
                            index=turn,
                            model=m,
                            text=text,
                            raw=getattr(client, "generated", ""),
                            requests=client.usage,
                        )
                        f.write(json.dumps(row, ensure_ascii=False) + "\n")
                        f.flush()
                        if row.get("error") or len(client.usage) != 1 or not row["raw"]:
                            print("Stopped at", case, m, row.get("error", "no output"))
                            return
                        print(n, case, m, row["action"], row["shift"], row["edit"], flush=True)
                        r.now += timedelta(seconds=24)
    print("Complete", n)


def review(source, out):
    lines = [json.loads(s) for s in source.read_text(encoding="utf8").splitlines()]
    groups = defaultdict(list)
    for row in lines:
        if row.get("error") or not row["raw"]:
            raise ValueError("Incomplete record")
        groups[(row["scene"], row["model"])].append(row)
    if len(lines) != 32 or len(groups) != 18:
        raise ValueError("Expected all groups")
    cases = list(groups)
    rnd = Random(913)
    rnd.shuffle(cases)
    blind, key = [], {}
    for n, name in enumerate(cases, 1):
        rows = groups[name]
        ident = f"S{n:02d}"
        order = ["raw", "reply"]
        rnd.shuffle(order)
        key[ident] = [*name, *order]
        blind.append(
            {"id": ident, "lines": [{"user": r["text"], "A": r[order[0]], "B": r[order[1]]} for r in rows]}
        )
    results = {}
    for m in MODELS:
        mine = [row for row in lines if row["model"] == m]
        results[m] = dict(
            requests=sum(row["calls"] for row in mine),
            durationMedian=round(median(row["requests"][0]["duration"] for row in mine), 3),
            changed=[row["scene"] for row in mine if row["raw"] != row["reply"]],
        )
        for k in ("raw", "reply"):
            results[m][k] = dict(
                ask=sum(bool(re.search("[?？]", row[k])) for row in mine),
                task=all(
                    re.search(word, groups["task", m][0][k])
                    for word in ("周二|星期二", "七点|7点|19[点:：]", "南楼", "三层|3层|三楼|3楼", "剪刀")
                ),
                order=[[r["action"], r[k]] for case in ("move", "whole") for r in groups[case, m]],
                interruption=len(groups["floor", m][1][k]) > 14
                or bool(re.search(r"[?？]|你一定", groups["floor", m][1][k])),
            )
    out.mkdir(exist_ok=True)
    (out / "read.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in blind), encoding="utf8", newline="\n"
    )
    (out / "delivery.json").write_text(
        json.dumps(dict(key=key, summaries=results), ensure_ascii=False, indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    arg = parser.add_mutually_exclusive_group()
    arg.add_argument("--official", action="store_true")
    arg.add_argument("--review", action="store_true")
    args = parser.parse_args()
    if args.official:
        trial(DEST / "official.jsonl")
    elif args.review:
        review(DEST / "official.jsonl", DEST)
    else:
        replay_generation(HERE / "tenth/official.jsonl", DEST / "redelivery.jsonl")
