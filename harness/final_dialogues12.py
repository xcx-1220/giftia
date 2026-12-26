"""十二阶段补测。仅 --live 和 --live-confirm 联网，每轮最多一个请求。只用虚构台本，不启用工具。"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import timedelta
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import sys
from unittest.mock import patch

from twelfth_talk import DEST, FRESH, ROOT, line

DATA = DEST / "completion/chat"
INDEPENDENT = "ad394c8849a73dc1197a50dd1cd2c8a5faf4211d1d216e0c51894d233d70f721"
SEALED = "2965f7d942fee46c048ec85863cb68e715194c95b76ba99d7a7fde06ef0d6ae6"
# 原题按原顺序与模型重抽，另有 9 条此前没有送给过这两个模型的输入。
NOVEL = {
    "oar": ("码头上有把长桨靠着一把小桨。", "其实小的那把是个饭勺。"),
    "invite": ("剪纸班开课了，我没报名。", "是我表姐想去，我还没想好。"),
    "cuckoo": ("先别猜，我分两条讲。", "阁楼里那口钟到整点只响了半声。", "另外半声让外面一只鸟给接上了。"),
    "pavilion": ("我刚从展览馆回来。", "替我写一行失物招领，东门服务台有一把灰伞，周六中午前认领。只给正文。"),
}
CASES = {**FRESH, **NOVEL}
MAX_CALLS = 24
CONFIRM = ("ticket", "correct", "oar", "invite")


def read(path):
    return [json.loads(row) for row in path.read_text("utf8").splitlines()]


def save(path, result):
    with path.open("x", encoding="utf8", newline="\n") as out:
        out.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")


def independent(name):
    source = DATA / (name + ".jsonl")
    if sha256(source.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != {"independent": INDEPENDENT, "sealed": SEALED}[name]:
        raise ValueError("The held-out stories changed")
    rows = read(source)
    if len(rows) != len({r["id"] for r in rows}) or len(rows) != 24:
        raise ValueError("Expected 24 independent stories")
    return rows


def load(program):
    home = program.resolve()
    sys.path.insert(0, str(home))
    from giftia import brain
    if Path(brain.__file__).resolve().parent != home / "giftia":
        raise RuntimeError("Wrong code loaded")
    from dialogues_tenth import record
    from verify_origins import temporary
    return temporary, record


def offline(program, path, sealed=False):
    """同一用户上文、同一原始候选。每一选择都从独立会话开始。"""
    temporary, record = load(program)
    from ordinary_unseen import STORIES
    from giftia.ordinary import keep_prefix
    from giftia.rapport import SPLIT
    tasks = [dict(zip("id prev answer text head keep extra".split(), row.split("|"), strict=True))
             for row in STORIES.splitlines()]
    counts = Counter()
    groups = (("sealed", independent("sealed")),) if sealed else (("development", tasks), ("new", independent("independent")))
    with path.open("x", encoding="utf8", newline="\n") as out:
        for group, batch in groups:
            for s in batch:
                triple = s["prev"], s["answer"], s["text"]
                for way in ("keep", "extra"):
                    raw = s["head"] + s[way]
                    expected = raw if way == "keep" else s["head"]
                    local = keep_prefix(triple, SPLIT.split(raw))
                    with temporary() as r:
                        h = r.service.hub
                        with patch.object(h, "finish_spoken_reply", return_value=s["answer"]):
                            r.say(*triple[:2])
                        assert h.last_reply_text == s["answer"]
                        r.now += timedelta(seconds=15)
                        r.say(s["text"], raw)
                        result = h.last_reply_text
                        counts[group, way] += result == expected
                        line(out, dict(group=group, id=s["id"], way=way, raw=raw, expected=expected,
                                       isolated=local, reply=result, **record(h)))
    print("exact", dict(counts))


def official(path, live, confirm=False):
    """前 21 轮是完整的小对话，最后三轮共用一份书房，撤回后再问一次。"""
    temporary, record = load(ROOT)
    from compare_twelfth import model
    from dialogues_tenth import MODELS, Single, dispatch
    from giftia.config import load_env_file
    from twelfth_company import ASK, PICK, TITLE, OWNER, seed, selected, book, turn
    from verify_hobbies import isolated
    if live:
        load_env_file(ROOT / ".env")
    count = 0

    def single(r, out, name, i, text, engine):
        nonlocal count
        count += 1
        if count > (8 if confirm else MAX_CALLS):
            raise ValueError("Too many trials")
        h = r.service.hub
        raw = "原来这么巧。"
        if live:
            client = Single(engine)
            result = dispatch(r, client, f"check12-{name}-{i}", text)
            raw = getattr(client, "generated", "")
            usage = client.usage
        else:
            model(r, engine)
            r.say(text, raw)
            result = {"reply": h.last_reply_text}
            usage = []
        meta = record(h) if not result.get("error") else {}
        line(out, dict(scene=name, index=i, model=engine, text=text, raw=raw,
                       requests=usage, **meta, **result))
        print(count, name, result.get("error", "ok"), len(usage), flush=True)
        if result.get("error") or (live and len(usage) != 1) or not raw:
            raise RuntimeError("Preserve the failed sample and stop")

    with path.open("x", encoding="utf8", newline="\n") as out:
        for i, (scene, turns) in enumerate(CASES.items()):
            if confirm and scene not in CONFIRM:
                continue
            with temporary() as r:
                for j, text in enumerate(turns):
                    single(r, out, scene, j, text, MODELS[(i+j) % 2])
                    r.now += timedelta(seconds=18)
        if confirm:
            assert count == 8
            return
        with seed() as saved, isolated(saved, 122) as r:
            turn(r, "叫我阿棋吧。", "好，阿棋。")
            turn(r, "以后别这么叫我。", "好。")
            turn(r, PICK, "我自己留的是第二稿，你喜欢第一稿。", key="chosen")
            for j, engine in enumerate((MODELS[0], MODELS[1], MODELS[0])):
                if j == 2:
                    r.service.retract(OWNER, "chosen")
                r.restart()
                r.now += timedelta(seconds=18)
                single(r, out, "switch", j, ASK, engine)
                h = r.service.hub
                (p,) = book(r).hobbies.named("", [TITLE])
                assert selected(p) == 2 and not h.handler_name and "阿棋" not in h.last_reply_text
                assert h.last_decision.action == "different_picks" and h.last_decision.work.yours == (1 if j < 2 else 0)
                assert ("第一稿" in h.last_reply_text) == (j < 2)
    assert count == MAX_CALLS


def replay(program, samples, target):
    """只比较交付层。固定每个场景当时真正收到的上文，不能理解成重新调用同一个模型。"""
    temporary, record = load(program)
    from compare_twelfth import model
    from twelfth_company import ASK, PICK, OWNER, seed, turn
    from verify_hobbies import isolated
    rows = read(samples)
    with target.open("x", encoding="utf8", newline="\n") as out:
        def evaluate(r, q):
            h = r.service.hub
            model(r, q["model"])
            result = []
            finish = h.finish_spoken_reply

            def paired(text, candidate):
                result.append(finish(text, candidate))
                return q["reply"]

            with patch.object(h, "finish_spoken_reply", side_effect=paired):
                r.say(q["text"], q["raw"])
            assert h.last_reply_text == q["reply"] and len(result) == 1
            line(out, dict(scene=q["scene"], index=q["index"], delivered=q["reply"],
                           reply=result[0], **record(h)))

        confirm = len(rows) == 8
        for scene, turns in CASES.items():
            if confirm and scene not in CONFIRM:
                continue
            with temporary() as r:
                for j, text in enumerate(turns):
                    q = rows.pop(0)
                    assert (q["scene"], q["index"], q["text"]) == (scene, j, text)
                    evaluate(r, q)
                    r.now += timedelta(seconds=18)
        if confirm:
            assert not rows
            return
        with seed() as saved, isolated(saved, 122) as r:
            turn(r, "叫我阿棋吧。", "好，阿棋。")
            turn(r, "以后别这么叫我。", "好。")
            turn(r, PICK, "我自己留的是第二稿，你喜欢第一稿。", key="chosen")
            for j in range(3):
                if j == 2:
                    r.service.retract(OWNER, "chosen")
                r.restart()
                r.now += timedelta(seconds=18)
                row = rows.pop(0)
                assert row["text"] == ASK and row["index"] == j
                evaluate(r, row)
        assert not rows


def cards(samples, folder):
    """仅用真实返回的虚构故事做匿名比较，区别于固定候选的机械评分。"""
    fresh = read(samples)
    if len(fresh) != MAX_CALLS or any(len(r["requests"]) != 1 for r in fresh):
        raise ValueError("Expected all 24 logged requests")
    early = read(DEST / "chat_twelve.jsonl")
    for a, b in zip(early, fresh[:12], strict=True):
        assert all(a[k] == b[k] for k in ("scene", "text", "model", "index"))
    rng = Random(129931)
    panel = []
    for name in FRESH:
        panel.append(("same_script", name, {
            "first": [r["reply"] for r in early if r["scene"] == name],
            "new": [r["reply"] for r in fresh if r["scene"] == name],
        }))
    for name in NOVEL:
        panel.append(("raw_and_delivered", name, {
            k: [r[k] for r in fresh if r["scene"] == name] for k in ("raw", "reply")
        }))
    rng.shuffle(panel)
    key = []
    blind = ["# 第十二阶段补充试读", "",
             "每张卡是同一段虚构对话的两种回复。请先看有没有听错人、漏掉任务、没等说完、强加感受或杜撰事实。"
             "再考虑是否愿意接着说。可选 A、B、都可以、都不合适或说不准。相同答句保留。", ""]
    for i, (group, name, alternatives) in enumerate(panel, 1):
        sort = list(alternatives)
        rng.shuffle(sort)
        code = f"D{i:02}"
        key.append(dict(code=code, group=group, scene=name, order=sort, equal=alternatives[sort[0]] == alternatives[sort[1]]))
        blind.extend([f"## {code}", ""])
        for side, k in zip("AB", sort, strict=True):
            blind.extend([f"### {side}", ""])
            for q, a in zip(CASES[name], alternatives[k], strict=True):
                blind.extend(["搭档　" + q, "", "汐音　" + a, ""])
    with (folder / "cards.md").open("x", encoding="utf8", newline="\n") as f:
        f.write("\n".join(s.rstrip() for s in "\n".join(blind).splitlines()).strip() + "\n")
    save(folder / "key.json", key)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--live", action="store_true", help="24 次有上限的真实请求，只发源码中的虚构故事")
    group.add_argument("--live-confirm", action="store_true", help="仅四个复核故事，共 8 次真实请求")
    group.add_argument("--preview", action="store_true", help="用固定回复核对脚本，不调用模型")
    group.add_argument("--sealed", action="store_true", help="只运行第二批独立题")
    group.add_argument("--replay", type=Path, help="同一输入和当时的前文，替换交付程序")
    group.add_argument("--cards", type=Path, help="对完整的本轮记录制作试读卡")
    cli.add_argument("--program", type=Path, default=ROOT, help="离线对照版源码位置")
    cli.add_argument("out", type=Path, help="新文件，--cards 使用目录。不会替换已有结果")
    args = cli.parse_args()
    if args.live or args.live_confirm or args.preview:
        if args.program != ROOT:
            cli.error("采集只用当前版本")
        official(args.out, args.live or args.live_confirm, args.live_confirm)
    elif args.cards:
        cards(args.cards, args.out)
    elif args.replay:
        replay(args.program, args.replay, args.out)
    else:
        offline(args.program, args.out, args.sealed)


if __name__ == "__main__":
    main()
