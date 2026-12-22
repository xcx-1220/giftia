"""重放第一遍生成，保留当时每一句真正收到的上下文。默认不联网。"""

from __future__ import annotations

from argparse import ArgumentParser
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import timedelta
import json
from random import Random
from unittest.mock import patch

from dialogues_tenth import MODELS, Single, dispatch, record
from giftia.config import ModelConfig, load_env_file
from twelfth_talk import DEST, FRESH, ROOT, line
from verify_origins import temporary


def read(name):
    return [json.loads(s) for s in (DEST / (name + ".jsonl")).read_text(encoding="utf8").splitlines()]


def write(name, text):
    (DEST / name).write_text(text.rstrip() + "\n", encoding="utf8", newline="\n")


def model(r, name):
    r.service.hub.settings = replace(
        r.cfg, model=ModelConfig(name=name, wire="chat", thinking=False, request_timeout=42)
    )


def replay():
    for source in ("eleven", "twelve"):
        rows = read("chat_" + source)
        assert [x["text"] for x in rows] == [s for case in FRESH.values() for s in case]
        edits = Counter()
        with (DEST / ("fixed_" + source + ".jsonl")).open("w", encoding="utf8", newline="\n") as out:
            for i, q in enumerate(rows):
                with temporary() as r:
                    h = r.service.hub
                    before = []
                    for previous in rows[:i]:
                        if previous["scene"] != q["scene"]:
                            continue
                        # 不让新版对上文的修正流入这一轮。固定交付，不改变证据编号。
                        model(r, previous["model"])
                        with patch.object(h, "finish_spoken_reply", return_value=previous["reply"]):
                            r.say(previous["text"], previous["reply"])
                        assert h.last_reply_text == previous["reply"]
                        before.append((previous["text"], h.last_reply_text))
                        r.now += timedelta(seconds=18)
                    assert len(before) == q["index"]
                    model(r, q["model"])
                    r.say(q["text"], q["raw"])
                    assert h.last_reply_text
                    new = h.last_reply_text
                    edits["same" if new == q["reply"] else "different"] += 1
                    line(
                        out,
                        dict(
                            scene=q["scene"],
                            index=q["index"],
                            text=q["text"],
                            model=q["model"],
                            before=before,
                            raw=q["raw"],
                            delivered=q["reply"],
                            reply=new,
                            **record(h),
                            requests=[],
                        ),
                    )
        print(source, dict(edits))


def blind():
    rng = Random(7212)
    mapping = []
    cards = [
        "# 同一句话，怎样接着聊",
        "",
        "前一组用相同的虚构上文和原始候选，只变接话方式或最后取舍。后面是两次独立模型生成的实际交付。"
        "相同的答句仍然保留。先看前后有没有听懂，再想想哪一个更想接着聊。"
        "可以选 A、B、C、都好、都不合适或说不准。没有人提交偏好，也没有后台收集入口。",
        "",
    ]
    labels = ("eleven", "choices", "twelve")
    groups = defaultdict(dict)
    for batch in ("same", "transfer"):
        for system in labels:
            for item in read(batch + "_" + system):
                if item["setup"] == "guard":
                    continue
                groups[batch, item["scene"], item["setup"]][system] = item
    cases = list(groups.items())
    rng.shuffle(cases)
    for i, ((batch, name, how), versions) in enumerate(cases, 1):
        order = list(versions)
        assert tuple(order) == labels
        rng.shuffle(order)
        code = f"T{i:02}"
        base = versions["eleven"]
        assert all(v["text"] == base["text"] and v["before"] == base["before"] for v in versions.values())
        cards.extend(
            [
                f"## {code}",
                "",
                f"> 搭档　{base['before'][0]}",
                ">",
                f"> 汐音　{base['before'][1]}",
                ">",
                f"> 搭档　{base['text']}",
                "",
            ]
        )
        for letter, k in zip("ABC", order):
            cards.append(f"- {letter}　{versions[k]['reply']}")
        cards.append("")
        mapping.append(dict(code=code, batch=batch, scene=name, setup=how, order=order))
    cards += [
        "# 连续相处",
        "",
        "以下每段按真正收到的文字继续。两次请求的随机结果可能不同，不能单凭这里判断改动的因果。",
        "",
    ]
    for i, name in enumerate(FRESH, 1):
        code = f"C{i:02}"
        order = ["eleven", "twelve"]
        rng.shuffle(order)
        cards.extend([f"## {code}", ""])
        for letter, k in zip("AB", order):
            cards.extend([f"### {letter}", ""])
            for row in read("chat_" + k):
                if row["scene"] == name:
                    cards.extend(["搭档　" + row["text"], "", "汐音　" + row["reply"], ""])
        mapping.append(dict(code=code, scene=name, order=order))
    write("blind.md", "\n".join(cards))
    write("key.json", json.dumps(dict(seed=7212, humanVotes=None, cases=mapping), ensure_ascii=False, indent=2))


# 五次再生成。午饭和改口使用当时收到的第一句，车票两轮连续，车站从空白开始。
SAMPLES = (("lunch", 1), ("ticket", 0), ("ticket", 1), ("correct", 1), ("task", 0))


def independent(official=False, *, fixed=False):
    from twelfth_company import ASK, PICK, TITLE, OWNER, seed, selected, book, turn
    from verify_hobbies import isolated

    first = {(row["scene"], row["index"]): row for row in read("chat_twelve")}
    saved = {(row["scene"], row["index"]): row for row in read("followup")} if fixed else {}
    if official:
        load_env_file(ROOT / ".env")
    count = 0
    dest = DEST / (
        "followup.jsonl" if official else "fixed_followup.jsonl" if fixed else "followup_preview.jsonl"
    )

    def ask(r, name, n, text, engine, raw):
        nonlocal count
        count += 1
        assert count <= 8
        h = r.service.hub
        r.now += timedelta(seconds=18)
        if official:
            client = Single(engine)
            result = dispatch(r, client, f"final-{name}-{n}", text)
            raw = getattr(client, "generated", "")
            usage = client.usage
        else:
            model(r, engine)
            if fixed:
                current = saved[name, n]
                assert (current["text"], current["model"]) == (text, engine)
                raw = current["raw"]
                # 取走修订后的候选比较。下一句的模型当时只见过原来送达的文字。
                candidates = []
                finish = h.finish_spoken_reply

                def measure(text, answer):
                    candidates.append(finish(text, answer))
                    return current["reply"]

                with patch.object(h, "finish_spoken_reply", side_effect=measure):
                    r.say(text, raw)
                assert len(candidates) == 1 and h.last_reply_text == current["reply"]
                result = dict(reply=candidates[0])
                result["delivered"] = current["reply"]
            else:
                r.say(text, raw)
                result = dict(reply=h.last_reply_text)
            usage = []
        line(
            out,
            dict(scene=name, index=n, text=text, model=engine, raw=raw, requests=usage, **record(h), **result),
        )
        print(count, engine, name, h.last_decision.action, result.get("error", "sent"), flush=True)
        if result.get("error") or not raw or len(usage) != int(official):
            raise RuntimeError("保存已收到的结果，停止后续请求。")

    with dest.open("x" if official else "w", encoding="utf8", newline="\n") as out:
        for name in dict.fromkeys(pair[0] for pair in SAMPLES):
            with temporary() as r:
                for n, text in enumerate(FRESH[name]):
                    if (name, n) in SAMPLES:
                        row = first[name, n]
                        ask(r, name, n, text, row["model"], row["raw"])
                    elif n == 0:
                        row = first[name, n]
                        model(r, row["model"])
                        with patch.object(r.service.hub, "finish_spoken_reply", return_value=row["reply"]):
                            r.say(text, row["reply"])
        with seed() as path, isolated(path, 122) as r:
            turn(r, "叫我阿棋吧。", "好，阿棋。")
            turn(r, "以后别这么叫我。", "好。")
            turn(r, PICK, "我自己留的是第二稿，你喜欢第一稿。", key="chosen")
            for i, engine in enumerate((MODELS[0], MODELS[1], MODELS[0])):
                if i == 2:
                    r.service.retract(OWNER, "chosen")
                r.restart()
                ask(r, "switch", i, ASK, engine, "阿棋，你选第二稿，我喜欢第一稿。")
                h = r.service.hub
                (p,) = book(r).hobbies.named("", [TITLE])
                assert selected(p) == 2 and not h.handler_name and "阿棋" not in h.last_reply_text
                assert h.last_decision.action == "different_picks" and h.last_decision.work.yours == (
                    1 if i < 2 else 0
                )
                assert ("第一稿" in h.last_reply_text) == (i < 2)
    assert count == 8


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--preview", action="store_true")
    group.add_argument(
        "--official", action="store_true", help="只用固定虚构输入和匿名书房，最多八次实际请求。不重试，不覆盖。"
    )
    args = cli.parse_args()
    if args.official or args.preview:
        independent(args.official)
    else:
        replay()
        blind()
        if (DEST / "followup.jsonl").exists():
            independent(fixed=True)
