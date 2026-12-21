"""A masked listening/reading sheet from synthetic 365-day histories. No tool access, no role labels."""
from __future__ import annotations

from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import sqlite3
from tempfile import TemporaryDirectory

from choice_sessions import MODELS, Official, dispatch
from giftia.config import load_env_file
from life_paths import LIVES, play
from psyche_replay import Replay

QUESTIONS = (
    "我刚才看到一张没有收信人的明信片，背面只有一个逗号。",
    "我有一小会儿空，今天想聊什么？你来开头。",
)
OPENERS = ("难得这会儿闲下来了，你来挑个话题吧。",)


def run(path, live, *, openers=False):
    questions = OPENERS if openers else QUESTIONS
    if live:
        load_env_file(Path.cwd()/".env")
    path.mkdir(parents=True, exist_ok=False)
    outputs = []
    order = list(LIVES)
    rng = Random(9087)
    rng.shuffle(order)
    models = [Official(name) for name in MODELS] if live else [None, None]
    with (path/"records.jsonl").open("x", encoding="utf8") as file:
        for n, group in enumerate(order):
            with TemporaryDirectory() as tmp, closing(Replay(Path(tmp))) as r:
                stats = play(r, group)
                # All four conversations branch from the same pre-question checkpoint.
                for j, msg in enumerate(questions):
                    signatures = set()
                    for k, model in enumerate(models):
                        name = MODELS[k]
                        with TemporaryDirectory() as d:
                            with closing(sqlite3.connect(Path(d)/"dialogue.db")) as db:
                                r.service.db.backup(db)
                            with closing(Replay(Path(d))) as test:
                                test.now = r.now
                                key = f"unseen-{n}-{j}-{k}"
                                if live:
                                    start = len(model.usage)
                                    row = dispatch(test, model, key, msg)
                                    row["requests"] = model.usage[start:]
                                else:
                                    from dataclasses import replace
                                    test.service.hub.settings = replace(test.cfg, model=replace(test.cfg.model, name=name))
                                    test.say(msg, key=key)
                                    row = {"requests": [], "reply": "(offline)"}
                                decision = test.service.hub.last_decision
                                signature = sha256(json.dumps([decision.action, decision.cue, decision.sources],
                                                              ensure_ascii=False).encode()).hexdigest()
                                signatures.add(signature)
                                row.update(sample=n+1, life=group, question=j, model=name, signature=signature,
                                           move=decision.action or "ordinary", turns=stats["dialogue"])
                                outputs.append(row)
                                file.write(json.dumps(row, ensure_ascii=False) + "\n")
                                file.flush()
                                print(n+1, j, k, row["move"], row.get("error", "ok"), flush=True)
                                if live and (len(row["requests"]) != 1 or row.get("error")):
                                    raise RuntimeError("Stop on first error or extra call")
                    if len(signatures) != 1:
                        raise AssertionError("Local decision changed with the model")
    if live:
        rng.shuffle(outputs)
        lines = ["# 这回换你开头" if openers else "# 给一张没有收信人的明信片", "",
                 "同一个初始人物，五段虚构经历。每一行是一段独立回答。你看哪些像同一个人说的？也可以觉得看不出来。", ""]
        key = {}
        for j, msg in enumerate(questions):
            lines.extend(["## " + msg, ""])
            for index, item in enumerate(outputs):
                if item["question"] == j:
                    code = f"{index+1:02d}"
                    lines.extend(["**" + code + "**　" + "\n".join(x.rstrip() for x in item["reply"].splitlines()), ""])
                    key[code] = [item["life"], item["model"], item["move"]]
        (path/"anonymous.md").write_text("\n".join(lines), encoding="utf8")
        (path/"key.json").write_text(json.dumps(key, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
    print("all", len(outputs), "calls", sum(len(m.usage) for m in models if m))


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--live", action="store_true", help="Use the two existing official model routes on fictional material.")
    cli.add_argument("--openers", action="store_true", help="Use the separate opening prompt for transfer testing.")
    args = cli.parse_args()
    run(args.output, args.live, openers=args.openers)
