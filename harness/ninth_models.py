"""Blind prose probes using only the temporary fictional branches produced by same_origin.py."""

from __future__ import annotations

from argparse import ArgumentParser
from datetime import timedelta
from pathlib import Path
from random import Random
import json

from choice_sessions import MODELS, dispatch
from giftia.config import load_env_file
from ninth_dialogues import Recorded
from same_origin import ARMS, SEEDS, END, MESSAGES, branch, book, describe, trace, canonical

# Same observations as last stage and two new questions. Do not include an arm or a preferred answer.
PROMPTS = {
    "item": "刚才有个人把没寄出的信放进了展柜。",
    "opening": "今天没定主题，你起个头，聊点什么好呢？",
    "reuse": "你试过把以前的改法用到新的作品里吗？",
    "miss": "你有哪些改法没起作用？",
    "rest": "今天有点累，只想安安静静坐一会儿。",
    "different": "路上看见一排白色的小旗子，只有最后一面朝另一边飘。",
}
# 30 calls. Baseline site and user conversations are never involved.
PROBES = ((MODELS[0], ("item", "opening", "reuse", "miss")), (MODELS[1], ("item", "reuse")))


def validate(r, summary, arm):
    roles = r.service
    if roles.store.meta_get("harness_fixture") != "stage1-v1":
        raise PermissionError
    if describe(trace(book(r), SEEDS[arm])) != summary["paths"][arm]:
        raise ValueError("Unrecognized workshop")
    user_lines = [
        x[0] for x in roles.db.execute("SELECT content FROM messages WHERE role='user' AND id>2 ORDER BY id")
    ]
    if user_lines != list(MESSAGES):
        raise ValueError("Unrecognized dialogue")
    if roles.db.execute("SELECT count(*) FROM messages WHERE role='assistant' AND content!='嗯。'").fetchone()[0]:
        raise ValueError("Foreign text in scripted replies")


def completed(file):
    """Keep an interrupted request in the raw log. It cannot replace a delivered answer."""
    return [j for line in file.read_text(encoding="utf8").splitlines() if not (j := json.loads(line)).get("error")]


def prose(root, file, live, retry=False):
    summary = json.loads((root / "summary.json").read_bytes())
    if live:
        load_env_file(Path.cwd() / ".env")
    planned = [(name, arm, prompt) for name, prompts in PROBES for arm in ARMS for prompt in prompts]
    if not live:
        planned = [(MODELS[0], arm, q) for arm in ARMS for q in PROMPTS]
    Random(40321).shuffle(planned)
    seen = []
    if file.exists():
        rows = [json.loads(x) for x in file.read_text(encoding="utf8").splitlines()]
        if rows[-1].get("error") and not retry:
            raise ValueError("Use --retry to resume one failed request. Its record is retained.")
        seen = completed(file)
        for i, row in enumerate(seen):
            if (
                (row["model"], row["arm"], row["prompt"]) != planned[i]
                or bool(row.get("requests")) != live
                or row["ref"] != summary["paths"][row["arm"]]["digest"]
                or row.get("error")
            ):
                raise ValueError("Never modify or rerun a previous trial")
    with file.open("a", encoding="utf8") as out:
        for name, arm, q in planned[len(seen) :]:
            text = PROMPTS[q]
            with branch(root / f"{arm}.db", END) as r:
                r.now += timedelta(minutes=2)
                validate(r, summary, arm)
                if live:
                    model = Recorded(name)
                    model.generated = ""
                    result = dispatch(r, model, "probe", text)
                    result["requests"] = model.usage
                    if model.generated != result.get("reply"):
                        result["before_delivery"] = model.generated
                else:
                    result = dict(reply=r.say(text, "嗯。", key="probe"))
                hub = r.service.hub
                d = hub.last_decision
                row = dict(
                    arm=arm,
                    ref=summary["paths"][arm]["digest"],
                    model=name,
                    prompt=q,
                    text=text,
                    action=d.action,
                    cue=d.cue,
                    facts=len(d.sources),
                    **result,
                )
                out.write(canonical(row) + "\n")
                out.flush()
                print(name, arm, q, d.action, result.get("reply", result.get("error", ""))[:52], flush=True)
                if live and (row.get("error") or len(row["requests"]) != 1):
                    print([record.get("failure", "") for record in row["requests"]])
                    raise RuntimeError("Stopped after failed or repeated generation")


def blind(src, folder):
    rows = completed(src)
    assert len(rows) == len({(r["model"], r["prompt"], r["arm"]) for r in rows}) <= 30
    assert all(r["arm"] in ARMS and r["text"] == PROMPTS[r["prompt"]] for r in rows)
    assert all(r.get("reply") and not r.get("error") and len(r["requests"]) == 1 for r in rows)
    rng = Random(70921)
    result = [
        "# 同一天，你会认出哪一个她？",
        "",
        "五份相同起点的独立存档。每个问题都从提问前的同一份存档出发。每一组的回答重新打乱。"
        "可以先凭文字猜猜，哪些回答可能来自同一段经历。相同模型也会有抽样差异。",
        "",
        f"计划 30 条，实际有 {len(rows)} 条。下文保留当时实际收到的原话，包括事实错误。"
        "没收到的回答留空，不用脚本填补。详见[原始记录](models.jsonl)和[修正后的本地回放](checks.json)。",
        "",
    ]
    key = []
    for n, (name, qs) in enumerate(PROBES, 1):
        for q in qs:
            group = [r for r in rows if (r["model"], r["prompt"]) == (name, q)]
            rng.shuffle(group)
            result.extend([f"## 第 {n} 轮　{PROMPTS[q]}（{len(group)}/5）", ""])
            for j, g in enumerate(group, 1):
                result.extend([f"**{j}**　" + g["reply"].replace("\n", "\n\n"), ""])
            key.append(f"| {n} | {name} | {q} | " + "、".join(g["arm"] for g in group) + " |")
    result.extend(
        [
            "<details>",
            "<summary>展开看来源（每行按回答顺序排列）</summary>",
            "",
            "| 轮次 | 模型 | 场景 | 存档 |",
            "|---|---|---|---|",
            *key,
            "",
            "</details>",
            "",
        ]
    )
    folder.mkdir(exist_ok=True, parents=True)
    (folder / "models.jsonl").write_bytes(src.read_text(encoding="utf8").encode())
    (folder / "blind.md").write_bytes("\n".join(result).encode())


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("scratch", type=Path)
    cli.add_argument("out", type=Path)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--live", action="store_true")
    group.add_argument("--blind", type=Path)
    cli.add_argument("--retry", action="store_true")
    a = cli.parse_args()
    if a.blind:
        blind(a.out, a.blind)
    else:
        prose(a.scratch, a.out, a.live, a.retry)
