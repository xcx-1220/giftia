"""录制与回放分开。默认只重放上一版的合成对话。实测需要显式 --official，最多十六次。"""

from __future__ import annotations

import json
import re
from argparse import ArgumentParser
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from random import Random

from choice_sessions import MODELS, dispatch
from ninth_dialogues import Recorded
from verify_growth import tick
from verify_later import ANOTHER, OPINION, enter, learn
from verify_origins import temporary

from giftia.config import load_env_file

HERE = Path(__file__).resolve().parent
OLD = HERE / "evaluation/ninth"
ARCHIVES = ("eight", "pilot", "express", "eight-check")
TRACES = {
    "echo": (
        ("汐音？", "嗯，我在。"),
        ("没事，叫你一声。", "那我再应一声。"),
        "汐音——",
    ),
    "change": (
        ("练了两个月鼓，这回还是没选上。", "两个月啊，怪可惜的。"),
        ("多好啊，以后连早起都省了。", "你倒像是松了口气。"),
        "开玩笑的，其实还挺想去。",
    ),
    "listen": (
        ("我跟你说个事，先等我说完哈。", "嗯。"),
        "那天我在快递柜前面翻了半天口袋，然后",
    ),
    "story": (
        ("今天教室外多了个旁听生。", "谁呀？"),
        ("一只狸花猫。", "还听得懂吗？"),
        "它现在已经当上班长了。",
    ),
    "literal": (
        ("我想给社团回条消息。", "说什么？"),
        "帮我把「今晚临时有事，我不去啦」写稳重一点，只给一句。",
    ),
    "different": ("我觉得音乐盒的旧漆剥落了就该重新刷，你呢？",),
    "later": (ANOTHER,),
    "without": (ANOTHER,),
}


def record(h):
    sh = h.last_shift
    att = h.last_attention
    return {
        "shift": sh.kind if sh else "",
        "tone": getattr(sh, "tone", ""),
        "action": h.last_decision.action,
        "beat": h.last_beat.kind if h.last_beat else "",
        "edit": getattr(h, "last_revision", ""),
        "sources": len(h.last_decision.sources),
        "candidates": len(att.candidates) if att else 0,
    }


def compact(text):
    return re.sub(r"\s", "", text)


def offline():
    result = []
    for file in ARCHIVES:
        lines = [
            json.loads(q)
            for q in (OLD / (file + ".jsonl")).read_text(encoding="utf8").splitlines()
        ]
        scenes = tuple(dict.fromkeys(x["scene"] for x in lines))
        for scene in scenes:
            items = [r for r in lines if r["scene"] == scene]
            records = [
                {
                    "archive": file,
                    "scene": scene,
                    "index": row["index"],
                    "text": row["text"],
                    "earlier": row["reply"],
                    "raw": row.get("before_delivery", row["reply"]),
                }
                for row in items
            ]
            for key in ("off", "on"):
                with temporary() as r:
                    hub = r.service.hub
                    hub.settings = replace(
                        hub.settings,
                        persona=replace(
                            hub.settings.persona, spoken_preferences=key == "on"
                        ),
                    )
                    for x in records:
                        r.say(x["text"], x["raw"])
                        assert hub.last_reply_id
                        final = hub.last_reply_text
                        x[key] = dict(**record(hub), reply=final)
            result += records
    return result


def setup_case(r, name):
    if name in ("later", "without"):
        book = enter(r)
        if name == "without":
            from verify_growth import act
            from verify_growth import book as get

            act(get(r), book, "reading_toggle", allow=False)
        r.restart()
    elif name == "different":
        learn(r, OPINION[0])
        tick(r, 3)
        learn(r, OPINION[1])
        tick(r, 10)
        r.restart()
    for a, b in TRACES[name][:-1]:
        r.say(a, b)
        r.now += timedelta(minutes=1)


class Single(Recorded):
    def _post(self, payload):
        if self.usage or payload.get("model") not in MODELS:
            raise RuntimeError("One request per unprivileged synthetic case")
        if (
            payload.get("tools")
            or len(json.dumps(payload["messages"], ensure_ascii=False)) > 9500
        ):
            raise RuntimeError("Keep the trial small and read-only")
        return super()._post(payload)


def trial(path, live):
    if live:
        load_env_file(Path.cwd() / ".env")
    names = list(TRACES)
    Random(9435).shuffle(names)
    matrix = [
        (name, m)
        for i, name in enumerate(names)
        for m in (MODELS if i % 2 == 0 else MODELS[::-1])
    ]
    assert len(matrix) == 16
    with path.open("x", encoding="utf8", newline="\n") as f:
        for name, model in matrix:
            t = TRACES[name][-1]
            with temporary() as r:
                setup_case(r, name)
                if live:
                    client = Single(model)
                    row = dispatch(r, client, "tenth-" + name, t)
                    row.update(
                        raw=getattr(client, "generated", ""), requests=client.usage
                    )
                else:
                    prompt = r.say(t)
                    row = {"planned": model, "cue": prompt[-380:], "requests": []}
                h = r.service.hub
                row.update(record(h), scene=name, model=model, text=t)
                print(
                    name,
                    model,
                    row["action"],
                    row["shift"],
                    row["tone"],
                    row.get("reply", row.get("error", "")),
                )
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                f.flush()
                if live and (
                    row.get("error") or len(client.usage) != 1 or not row.get("raw")
                ):
                    print("Stopped. No further requests.")
                    return


def replay_generation(path, out):
    """固定首次生成的原句，重放服务层。不能近似新提示会引起的生成变化。"""
    from giftia.config import ModelConfig

    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf8").splitlines()
        if line.strip()
    ]
    assert path.resolve() != out.resolve()
    results = []
    for index, row in enumerate(rows, 1):
        if row.get("error") or not row.get("raw"):
            continue
        name = row["scene"]
        assert TRACES[name][-1] == row["text"] and row["model"] in MODELS
        with temporary() as r:
            setup_case(r, name)
            h = r.service.hub
            h.settings = replace(
                r.cfg,
                model=ModelConfig(
                    name=row["model"], wire="chat", thinking=False, request_timeout=42
                ),
            )
            calls = r.calls
            r.say(row["text"], row["raw"], key="tenth-" + name)
            assert r.calls == calls + 1 and h.last_reply_id
            results.append(
                {
                    "sourceLine": index,
                    "scene": name,
                    "text": row["text"],
                    "model": row["model"],
                    "previous": row["reply"],
                    "reply": h.last_reply_text,
                    **record(h),
                    "newRequests": 0,
                }
            )
    out.write_text(
        "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in results),
        encoding="utf8",
        newline="\n",
    )
    print(len(results), "saved outputs, no external requests")
    for row in results:
        if row["previous"] != row["reply"]:
            print(row["sourceLine"], row["edit"], row["reply"])


def blind(path, out):
    rows = [
        json.loads(r) for r in path.read_text(encoding="utf8").splitlines() if r.strip()
    ]
    trials = [r for r in rows if r.get("reply")]
    Random(7503).shuffle(trials)
    body = [
        "# 你会想接着聊哪一句？",
        "",
        (
            "相同的合成对话，顺序已打乱。前面几句由人写好，只看最后的回复。"
            "先挑一句你愿意接着聊的，再找一句想略过的。可以自己保留，不需要上传。"
        ),
        "",
    ]
    if trials and "newRequests" in trials[0]:
        body += [
            "最后一句来自首次模型原话在新版程序里的离线回放。同一条原话只处理一次，重复出现也照录。",
            "",
        ]
    else:
        body += ["最后一句为首次实测时的交付结果，含程序当时对措辞的处理。", ""]

    def hide(text):
        return text.replace("汐音", "（叫她的名字）")

    for i, r in enumerate(trials, 1):
        body += [f"### {i:02d}", ""]
        for a, b in TRACES[r["scene"]][:-1]:
            body += [f"> 你　{hide(a)}", "", f"> 她　{hide(b)}", ""]
        body += ["> 你　" + hide(r["text"]), "", hide(r["reply"]), ""]
    body += [
        "## 对应的行号",
        "",
        f"数字对应同目录 [{path.name}]({path.name})，自第一行算起。",
        "",
    ]
    body += ["、".join(str(rows.index(r) + 1) for r in trials), ""]
    out.write_text("\n".join(body), encoding="utf8", newline="\n")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    g = cli.add_mutually_exclusive_group()
    g.add_argument("--preview", action="store_true")
    g.add_argument("--official", action="store_true")
    g.add_argument("--blind", type=Path)
    g.add_argument("--replay", type=Path)
    cli.add_argument("out", type=Path)
    args = cli.parse_args()
    if args.blind:
        blind(args.blind, args.out)
    elif args.replay:
        replay_generation(args.replay, args.out)
    elif args.preview or args.official:
        trial(args.out, args.official)
    else:
        items = offline()
        body = "".join(
            json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
            for row in items
        )
        args.out.write_text(body, encoding="utf8", newline="\n")
        print(
            len(items),
            sha256(body.encode()).hexdigest(),
            sum(compact(r["off"]["reply"]) != compact(r["on"]["reply"]) for r in items),
        )
