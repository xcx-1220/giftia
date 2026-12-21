"""复现初轮的漏答和过度改写。--fresh 才用官方接口，另写十二条，一次切回两种模型各自的状态。"""

from __future__ import annotations

import json
from argparse import ArgumentParser
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

from dialogues_eleventh import (
    DEST,
    MODELS,
    Single,
    context,
    dispatch,
    record,
    temporary,
)
from verify_eleventh import learn_music
from verify_growth import book

from giftia.config import ModelConfig, load_env_file


def replay():
    raw = [json.loads(line) for line in (DEST / "official.jsonl").read_text(encoding="utf-8").splitlines()]
    rows = []
    for i, item in enumerate(raw):
        # Each preceding reply is exactly the old delivery, unaffected by subsequent changes.
        case, model = item["scene"], item["model"]
        with temporary() as r:
            context(r, case)
            h = r.service.hub
            h.settings = replace(
                r.cfg, model=ModelConfig(name=model, wire="chat", thinking=False, request_timeout=42)
            )
            for earlier in raw[i - item["index"] : i]:
                assert (case, model) == (earlier["scene"], earlier["model"])
                r.say(earlier["text"], earlier["reply"])
                r.now += timedelta(seconds=24)
            r.say(item["text"], item["raw"])
            assert h.last_reply_id
            row = dict(
                source=i + 1,
                scene=case,
                index=item["index"],
                model=model,
                previous=item["reply"],
                replay=h.last_reply_text,
                requests=0,
                **record(h),
            )
            if row["replay"] != row["previous"]:
                print(i + 1, row["edit"], row["replay"])
            rows.append(row)
    assert len(raw) == len(rows) == 32
    (DEST / "reviewed.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf8", newline="\n"
    )
    if (DEST / "transfer.jsonl").exists():
        replay_transfer()


def replay_transfer():
    """原始试验逐句保持不变。重放只替换最后一句，保留提供给模型的既有历史。"""
    source = [json.loads(line) for line in (DEST / "transfer.jsonl").read_text(encoding="utf8").splitlines()]
    output = []
    for i, item in enumerate(source):
        with temporary() as r:
            case, model = item["scene"], item["model"]
            if case in ("first", "whole"):
                seed = 1 if case == "first" else -1
                learn_music(r, seed, second="浮桥")
                r.now += timedelta(hours=3)
                for previous in source[i - item["index"] : i]:
                    assert previous["scene"] == case
                    r.say(previous["text"], previous["reply"])
                    r.now += timedelta(minutes=2)
            else:
                r.say("听说剧团要在天台排一场戏。", "你还挺想参加的吧。")
                r.now += timedelta(minutes=1)
            h = r.service.hub
            h.settings = replace(
                r.cfg, model=ModelConfig(name=model, wire="chat", thinking=False, request_timeout=42)
            )
            r.say(item["text"], item["raw"])
            assert h.last_reply_id
            if case in ("first", "whole"):
                assert h.last_decision.order == ("music", -seed if item["index"] == 1 else seed)
                assert book(r).mind.later.customs["music"].side == seed
            row = dict(
                source=i + 1,
                scene=case,
                model=model,
                previous=item["reply"],
                replay=h.last_reply_text,
                requests=0,
                **record(h),
            )
            output.append(row)
            if row["replay"] != row["previous"]:
                print("transfer", i + 1, row["edit"], row["replay"])
    assert len(output) == 12
    (DEST / "reviewed_transfer.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in output), encoding="utf8", newline="\n"
    )


def fresh():
    load_env_file(Path.cwd() / ".env")
    count = 0
    with (DEST / "transfer.jsonl").open("x", encoding="utf8", newline="\n") as out:
        for label, seed in (("first", 1), ("whole", -1)):
            with temporary() as r:
                learn_music(r, seed, second="浮桥")
                r.now += timedelta(hours=3)
                for i, line in enumerate(
                    ("雾笛那首旋律怎么听？", "新曲子今天倒过来吧。", "再换一首，换成山里的曲子，还是照旧吧。")
                ):
                    model = MODELS[(i + int(seed < 0)) % 2]
                    before = book(r).mind.later.customs["music"]
                    client = Single(model)
                    count += 1
                    row = dispatch(r, client, f"{label}-{i}", line)
                    if row.get("error") or len(client.usage) != 1 or not getattr(client, "generated", ""):
                        raise RuntimeError("Synthetic call failed. Stopping before the next.")
                    after = book(r).mind.later.customs["music"]
                    row.update(
                        record(r.service.hub),
                        model=model,
                        before=before.side,
                        after=after.side,
                        scene=label,
                        text=line,
                        index=i,
                        raw=client.generated,
                        requests=client.usage,
                    )
                    print(model, line, row["action"], row["reply"], flush=True)
                    out.write(json.dumps(row, ensure_ascii=False) + "\n")
                    out.flush()
                    assert before.side == after.side == seed
                    r.now += timedelta(minutes=2)
        for name, text in (
            ("negative", "说真的，我不太想参加。"),
            ("person", "我刚才开玩笑的，其实是我室友想参加。"),
            ("agreement", "逗你的，我确实挺想参加。"),
        ):
            for model in MODELS:
                with temporary() as r:
                    r.say("听说剧团要在天台排一场戏。", "你还挺想参加的吧。")
                    r.now += timedelta(minutes=1)
                    client = Single(model)
                    count += 1
                    assert count <= 12
                    row = dispatch(r, client, name, text)
                    if row.get("error") or len(client.usage) != 1 or not getattr(client, "generated", ""):
                        raise RuntimeError("Synthetic call failed. Stopping before the next.")
                    row.update(
                        record(r.service.hub),
                        model=model,
                        scene=name,
                        text=text,
                        raw=client.generated,
                        requests=client.usage,
                    )
                    print(model, text, row["tone"], row["reply"], flush=True)
                    out.write(json.dumps(row, ensure_ascii=False) + "\n")
                    out.flush()
        assert count == 12


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--fresh", action="store_true")
    if p.parse_args().fresh:
        fresh()
    else:
        replay()
