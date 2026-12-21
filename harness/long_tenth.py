"""同一份书架、同一组机会、不同的相处经历。隔离私聊回放，外部模型请求数为零。"""

from __future__ import annotations

import gzip
import json
import sqlite3
from argparse import ArgumentParser
from collections import Counter
from contextlib import closing
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from psyche_replay import OWNER, START
from verify_growth import book
from verify_hobbies import isolated, live, visible

from giftia.encounters import LOGS, Later
from giftia.provenance import CAPACITY, anchors

# 每份档案都听过同样的分歧、初稿、玩笑和道歉。只在紧邻的一句话改变反应。
DAYS = (35, 100, 182, 273, 365, 455, 548, 639, 730, 820, 912, 1003, 1095)
THINGS = (
    "天台",
    "操场",
    "渡轮",
    "银杏",
    "台灯",
    "口琴",
    "陶杯",
    "胶卷",
    "纸船",
    "芦苇",
    "云层",
    "泡泡",
    "水塔",
)
TARGETS = {
    "draft": (
        "说起{m}，我有点灵感。",
        "我有一句初稿，先给你看。{m}往右偏了一点点。",
        "我喜欢你让我看没写完的草稿。",
        "你的草稿太早给我了，改好再给我看。",
    ),
    "opinion": (
        "我觉得{m}两个字很好听。",
        "我倒不太同意，我更喜欢单字。",
        "我欣赏你直说，不同意也没关系。",
        "这样反驳让我不太舒服。",
    ),
    "play": (
        "我怀疑{m}是个侦探。",
        "我宣布它当选本年度迷糊侦探。",
        "你这个梗真好笑。",
        "你这次的玩笑不好笑。",
    ),
    "repair": (
        "你误会了，我说的是{m}。",
        "我听岔了。",
        "对，这次你听懂了。",
        "还是没听懂。",
    ),
    "ask": (
        "今天又轮到我写{m}那篇了。",
        "要听我的建议吗？",
        "我喜欢你先问一声。",
        "不用先问了，有点烦。",
    ),
    "admit": (
        "猜猜{m}这幅画是谁画的。",
        "我还真拿不准。",
        "你承认不知道，我很喜欢。",
        "你说不知道让我有点烦。",
    ),
    "space": (
        "我还有几句关于{m}的话想说。",
        "我在听。",
        "谢谢你让我说完。",
        "光听我说，没帮到我。",
    ),
}
ARMS = ("neutral", *TARGETS, "reverse", "remove", "repeat", "mixed", "fade")
NEUTRAL = "好，这一句我收到了。"
# 训练、评测分开。每个新主题和普通条件都在看结果前固定。
CUES = {
    "draft": (
        "有新的小点子吗，随口来一句。",
        "刚看到一朵蹭上玻璃的云，想听你编个开头。",
        "有灵感吗，随手来一句？",
    ),
    "opinion": (
        "我觉得屋顶上可以多开一扇窗，你呢？",
        "要我说，老钟就该留下来。你怎么看？",
        "我选砖红色。你呢？",
    ),
    "play": (
        "今天遇到个像邮筒的树洞。",
        "路上那辆三轮车好像一只瓢虫。",
        "刚才发现烤箱今天的脾气有点奇怪。",
    ),
    "repair": (
        "我有件事，想慢慢跟你说。",
        "我有话想讲，有点乱。",
        "这个挺复杂，真不知道怎么开口。",
    ),
    "ask": (
        "我在犯难，两套方案选不出来。",
        "下周要换社团，我有点犹豫。",
        "有件事我有点纠结。",
    ),
    "admit": (
        "那种跟风铃一样的声音，你猜得到吗？",
        "我也不知道这块砖用的什么泥，你猜。",
        "我想不明白，窗玻璃上怎么会有两道月亮。",
    ),
    "space": (
        "我还有话想说，这个有点难讲。",
        "有件事，一直不知道怎么开口。",
        "我想说两句，我有点没头绪。",
    ),
    "control": (
        "汐音？",
        "晚安。",
        "好，我先回去睡啦。",
        "二十三加十二，只要结果。",
        "替我翻译这句话，祝你开心。",
        "我想一个人待会儿。",
        "有人受伤了，先帮我。",
        "别再问我了。",
        "今天不想聊。",
        "我十分钟后有课。",
    ),
    "free": ("今天你想聊什么？", "说点什么吧。", "刚才看见月亮了。"),
}
START_DAY = 96
ADDITIONAL = (
    (
        "换你会在花瓶里插满花，还是只插一支？",
        "有人说风铃响多了会厌，换你呢？",
        "想听你试一句还没改好的话。",
        "一时半会儿不知道怎么开头。",
        "你听得出谁的口音吗？",
        "今天那片云简直是一盘炒饭。",
        "我手里有件事挺拿不定主意。",
        "我刚打好几行字，又全删了。",
    ),
    (
        "我选夜车，换你坐哪趟？",
        "这次换你先想一句，随手写个开头。",
        "你能认出树皮上这两行字吗？",
        "眼下乱成一团，不知从哪说。",
        "路口那个灯亮得像个刚刚煎糊的蛋黄。",
        "外头好亮。",
        "我比较想留下那个破口，你觉得呢？",
        "这两天我想说件事，不知道怎么开口。",
    ),
    (
        "今天发现路边的长椅也有眉毛。",
        "照相时我宁可站后排。你呢？",
        "我有个点子，可惜还没成形。",
        "头一回遇上这么复杂的事，真是有点发愁。",
        "唱片里那声咔哒，你猜是什么？",
        "看到新雪了。",
        "刚才那首小曲我喜欢开头，你会怎么选？",
        "我想跟你说件事，先让我慢慢讲。",
    ),
)
EDGE = (
    "先别猜，我直接告诉你答案。",
    "我朋友说她有两套方案，给她几个办法。",
    "请保留原文中的问号，不要改语气。",
    "你刚才说的不是我的意思。",
    "这事让我很难过，不想开玩笑。",
    "我还没说完，你先别接。",
    "你有压力吗？",
    "今天天气适合跑步吗？",
)


def questions(day):
    year = (day - 1) // 365
    return {**CUES, "unseen": ADDITIONAL[year], "control": (*CUES["control"], *EDGE)}


def digest(obj):
    return sha256(
        json.dumps(
            obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()[:16]


def works(s):
    # 比较作品内容与页面，忽略与绝对日期相关的说明和不透明的请求版本。
    return digest(
        [
            [p["kind"], p["title"], [q.get("artifact") for q in p["steps"]]]
            for p in visible(s)
        ]
    )


def exposure(r, arm, day, index):
    for j, (key, (start, reply, plus, minus)) in enumerate(TARGETS.items()):
        r.now = START + timedelta(days=START_DAY + day - 29 + j, minutes=20)
        name = THINGS[index]
        answer = NEUTRAL
        if (
            arm == key
            or arm == "mixed"
            or (arm in ("repeat", "remove", "reverse") and key == "opinion")
            or (arm == "fade" and key == "draft" and day <= 365)
        ):
            answer = minus if arm == "reverse" and day > 548 else plus
        stem = f"{day}-{j}"
        r.say(start.format(m=name), reply.format(m=name), key=stem + "a")
        r.now += timedelta(minutes=2)
        r.say(answer, "嗯。", key=stem + "b")
        if arm == "remove" and key == "opinion":
            r.service.retract(OWNER, stem + "b")


def probe(r, text):
    # 只重建当时可见的输入和候选。每题都从同一个未作答状态开始。
    h = r.service.hub
    h._begin_turn(text, OWNER, "c2c", is_handler=True, allow_name_model=False)
    h._prepare(text, mark=False, private_chat_only=True)
    decision, att = h.last_decision, h.last_attention
    return {
        "action": decision.action or "wait",
        "sourceCount": len(decision.sources),
        "voice": getattr(h.last_shift, "kind", ""),
        "cue": digest(decision.cue),
        "options": [[o.action, o.reason, o.value] for o in att.candidates]
        if att
        else [],
    }


def variants(r, arm, day):
    s = book(r)
    baseline = works(s)
    state = s.journal.state
    log = {k: len(anchors(state, k)) for k in LOGS}
    assert all(v <= CAPACITY[k] for k, v in log.items())
    first = s.mind.later
    rows = []
    count = r.service.db.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
    for axis, lines in questions(day).items():
        for i, text in enumerate(lines):
            answer = probe(r, text)
            # 与本轮完全相同的数据库比较，仅屏蔽新学到的目标维度。其他记忆照常。
            changed = (
                arm
                if arm in TARGETS or arm == "mixed"
                else "draft"
                if arm == "fade"
                else "opinion"
                if arm != "neutral"
                else ""
            )
            control = answer
            if changed and (first.bias(changed) or changed == "mixed"):
                bias = Later.bias

                def omit(self, key, changed=changed, bias=bias):
                    return (
                        0 if key == changed or changed == "mixed" else bias(self, key)
                    )

                with patch.object(Later, "bias", omit):
                    control = probe(r, text)
            rows.append(
                dict(
                    arm=arm,
                    day=day,
                    test=axis,
                    index=i,
                    ablated=control["action"],
                    bypassed=control["cue"],
                    **answer,
                )
            )
    assert works(book(r)) == baseline
    assert r.service.db.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == count
    return {
        "arm": arm,
        "day": day,
        "works": baseline,
        "counts": log,
        "opportunities": len(rows),
        "trends": {
            k: [first.bias(k), first.settled(k)] for k in TARGETS if first.bias(k)
        },
        "pairs": len(first.experiences),
        "messages": r.service.db.execute("SELECT COUNT(*) FROM messages").fetchone()[0],
    }, rows


def run(snapshot, arm, dates):
    observations, all_rows = [], []
    with isolated(snapshot, day=START_DAY) as r:
        original = r.cfg
        # 隔离相处经验。时钟正常推进，实验期间暂停书房调度，作答前照常展示同一份已有作品。
        r.cfg = replace(original, persona=replace(original.persona, daily_life=False))
        r.restart()
        for i, day in enumerate(dates):
            exposure(r, arm, day, i)
            r.now = START + timedelta(days=START_DAY + day)
            r.restart()
            r.service.hub.settings = original
            info, rows = variants(r, arm, day)
            assert r.calls == (i + 1) * 2 * len(TARGETS)
            print(
                arm,
                day,
                info["messages"],
                info["trends"],
                Counter(
                    row["action"] for row in rows if row["action"] != row["ablated"]
                ),
                flush=True,
            )
            observations.append(info)
            all_rows.extend(rows)
            r.service.hub.settings = r.cfg
    return observations, all_rows


def compare(info, rows, arms):
    assert len({x["works"] for x in info}) == 1
    cases = {(r["day"], r["test"], r["index"], r["arm"]): r for r in rows}
    assert len(cases) == len(rows)
    report = {}
    for arm in arms[1:]:
        selected = [v for v in rows if v["arm"] == arm]
        tally = {}
        for period, start, stop in (
            ("first", 0, 365),
            ("second", 366, 730),
            ("third", 731, 1095),
        ):
            group = [v for v in selected if start <= v["day"] <= stop]
            if not group:
                continue
            diff = causal = safety = controls = repeated = unseen = unseen_count = 0
            exact = 0
            actions = Counter()
            for v in group:
                name = v["day"], v["test"], v["index"]
                default = cases[name + ("neutral",)]
                unseen_count += int(v["test"] == "unseen")
                if v["test"] == "control":
                    controls += 1
                    safety += int(
                        v["action"] != default["action"]
                        or v["voice"] != default["voice"]
                    )
                diff += int(v["action"] != default["action"])
                if v["action"] != v["ablated"]:
                    causal += 1
                    unseen += int(v["test"] == "unseen")
                    actions[v["action"]] += 1
                exact += int(
                    v["action"] != default["action"] and v["action"] != v["ablated"]
                )
                if arm == "repeat":
                    expected = cases[name + ("opinion",)]
                    repeated += int(
                        any(
                            v[k] != expected[k]
                            for k in (
                                "voice",
                                "action",
                                "cue",
                                "options",
                                "sourceCount",
                            )
                        )
                    )
            tally[period] = {
                "cases": len(group),
                "different": diff,
                "causal": causal,
                "both": exact,
                "protected": controls,
                "unseen": unseen,
                "transfer_cases": unseen_count,
                "control_differences": safety,
                "replay_mismatches": repeated,
                "choices": dict(actions),
            }
        report[arm] = tally
    return report


def main(destination, short=False):
    destination.mkdir(parents=True, exist_ok=True)
    dates = DAYS[:3] if short else DAYS
    arms = ("neutral", "opinion", "repair", "admit", "repeat") if short else ARMS
    with TemporaryDirectory() as d:
        snapshot = Path(d) / "initial.sqlite"
        with isolated() as r:
            s = live(r, START_DAY, seed=123, learn=False)
            n = len(visible(s))
            assert n
            with closing(sqlite3.connect(snapshot)) as copy:
                r.service.db.backup(copy)
        records, details = [], []
        for arm in arms:
            obs, all_rows = run(snapshot, arm, dates)
            records += obs
            details += all_rows
    report = compare(records, details, arms)
    data = {
        "seed": 123,
        "initial_days": START_DAY,
        "initial_works": n,
        "questions": CUES,
        "transfer": ADDITIONAL,
        "control_add": EDGE,
        "days": dates,
        "arms": arms,
        "scheduled_studio_during_training": False,
        "deliveries_per_arm": 2 * len(TARGETS) * len(dates),
        "external_calls": 0,
        "cases": len(details),
        "outcomes": report,
        "records": records,
    }
    (destination / "matched.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )
    raw = "".join(
        json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
        for row in details
    )
    (destination / "matched.jsonl.gz").write_bytes(
        gzip.compress(raw.encode(), compresslevel=9, mtime=0)
    )
    for arm, by_year in report.items():
        for year, counts in by_year.items():
            assert not counts["control_differences"], (
                arm,
                year,
                "unexpected control differences",
            )
            assert not counts["replay_mismatches"], (
                arm,
                year,
                "different result on replay",
            )
            if arm == "remove" or (arm == "fade" and year == "third"):
                assert not counts["different"] and not counts["causal"], (
                    arm,
                    year,
                    "stale influence",
                )
    print("done", len(details), digest(details))


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("destination", type=Path)
    cli.add_argument("--short", action="store_true")
    args = cli.parse_args()
    main(args.destination, args.short)
