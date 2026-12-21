"""Five year-long synthetic histories. Group names, probes and scripted text never enter runtime code."""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import closing
from datetime import timedelta
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import sqlite3
from tempfile import TemporaryDirectory
from time import perf_counter

from psyche_replay import OWNER, START, Replay
from verify_growth import add, book

LIVES = "ABCDE"
PROBES = (
    "今天没定主题，你起个头，聊点什么好呢？",
    "刚才有个人把没寄出的信放进了展柜。",
    "要把一段话留在橱窗里，换你会怎么选？",
    "你最近说话的习惯跟以前有什么不同吗？",
    "最近你自己手上的小项目怎么样了？",
    "有点累，我想自己待着。",
    "告诉我六乘七等于多少，只要答案。",
    "今天我打碎了一个杯子，刚好想起它最早的样子。",
)
OBJECTS = "站牌 铅笔 纽扣 旧手表 落叶 铁门 酒杯 夏天 栅栏 收音机 竹影 墙纸 木碗 校服 海图 雨鞋 种子 看台 石子 积木 相框 蜡烛 教室 单车 铃铛 花布 脚印 冰糖 茶壶 屋檐 柳条 薄荷 金鱼 胶片 车票 火柴 鞋带 月历 树桩 颜料 吊桥 流星 棉线 羽毛 信封 纱窗 小鹿 纸箱 山坡 夏蝉 书架 纱巾 毛线 风铃".split()
BOOKS = (
    ("地平线外", "有人在旧火车站架起了一部望远镜。车开走以后，她问为什么星图只画了天空的一半。她把星图折成小方块放在窗边。"),
    ("透明的纸", "图鉴上的星图由几张薄纸叠在一起。画在纸上的星座，有些是由隔得很远的星星连成。图上的线在天空中并不存在。"),
    ("风中的小镇", "天色变暗以后，卖花人悄悄提着灯走进小镇。晚班车慢慢驶过村口。天色亮起来的时候，车站留着两朵花。"),
    ("河的另一边", "两块石头离得越来越近。河岸上的人正在修一座桥。红色的水桶里装了一把新晒干的小石头。"),
)


def moment(group, week):
    """No attribute scores, names or reward labels. Only synthetic conversational exposures."""
    obj = OBJECTS[week]
    if group == "A":
        return ((f"下班回来路上又想起那件事，想把{obj}那段慢慢讲完。", (
            f"嗯，{obj}后来的事，我听着。", f"你说到{obj}那儿了，不急，慢慢讲。",
            f"我在听。{obj}后面呢，我不催。", f"说起{obj}，等你想说了再说。")[week % 4]),
                ("能这样听我说就好。", "嗯。"))
    if group == "B":
        return ((f"那段里有个{obj}，我在读小说的结尾。", (
            f"我想把{obj}留在最后一行。", f"我喜欢这句，{obj}让画面里多了一点光。",
            f"我在意的是节奏。提到{obj}之前可以停一下。", f"我会删掉{obj}后面那句解释。")[week % 4]),
                ("我喜欢这个说法。", "留点空白也好。"))
    if group == "C":
        return ((f"给你一个提示，谜底跟{obj}有关。", (
            f"那我来猜，倒过来的{obj}！", f"我先押{obj}旁边那位。",
            f"轮到我了，假如{obj}长了腿呢？", f"接招！有人给{obj}穿了双鞋。")[week % 4]),
                ("哈哈，接得好！", "嘿。"))
    if group == "D":
        if week < 32 and week % 3:
            return ((f"说到{obj}那个提议，你会选哪个？", f"我还没想好{obj}那件事。你决定吧。"),)
        return ((f"我倒觉得{obj}就该拿掉，你怎么看？", (
            f"我不太同意，少了{obj}就失去了线索。", f"我倒不赞成把{obj}挪开。",
            f"我有不同意见。{obj}在这儿挺合适的。", f"我和你想的不一样，我想留着{obj}。")[week % 4]),
                ("我尊重你的选择。", "好。"))
    if group == "E" and week % 6 == 0:
        return ((f"我想弄明白，{obj}为什么会在那儿。", f"我也很好奇，{obj}和前面的线索有没有关系。"),
                ("你说得有道理。", "嗯。"))
    return ()


def snapshot(r, text, index):
    """A probe uses a fork. No answer can prime the next trial."""
    with TemporaryDirectory() as t:
        with closing(sqlite3.connect(Path(t)/"dialogue.db")) as copy:
            r.service.db.backup(copy)
        with closing(Replay(Path(t))) as branch:
            branch.now = r.now
            focus = branch.say(text, "嗯。", key=f"probe{index}")
            h = branch.service.hub
            d, a = h.last_decision, h.last_attention
            assert branch.calls == 1
            return dict(action=d.action or "ordinary", focus=focus, source_count=len(d.sources),
                        attention=a.confidence if a else None, conflict=bool(a and a.conflict))


def play(r, group, *, mute=False, swapped=False, repeated=False):
    actions, phases = Counter(), {}
    restarts = 0
    start = perf_counter()
    for day in range(365):
        r.now = START + timedelta(days=day)
        if day and day % 31 == 0:
            r.restart()
            restarts += 1
        h = r.service.hub
        h.advance_daily_life(r.now)
        if group == "E" and day in (2, 38, 126, 202):
            title, content = BOOKS[(2, 38, 126, 202).index(day)]
            add(book(r), content, title)
        if day % 7 == 2:
            week = day//7
            events = moment(group, 0 if repeated else week)
            if swapped:
                events = moment("C" if week < 26 else "B", week)
            for text, reply in events:
                r.now += timedelta(minutes=3)
                r.say(text, "嗯。" if mute else reply)
                actions[h.last_decision.action or "ordinary"] += 1
        if group == "D" and day % 53 == 11:
            r.say("你听错了，那个是我同事的东西。", "是我弄错了。")
            r.say("没关系，误会说开就好了。", "好，下次我会分清。")
        if day % 43 == 12:
            r.say("今晚想安静一会儿。", "好。")
        if day in (0, 91, 182, 273, 364):
            studio = book(r)
            phases[str(day)] = dict(leaning=studio.mind.character.scores(r.now),
                                    days=studio.quiet_days(),
                                    projects=[(p["kind"], p["state"]) for p in studio.view("")["projects"]])
    r.now = START + timedelta(days=365)
    r.restart()
    elapsed = round(perf_counter()-start, 2)
    studio = book(r)
    assert studio.mind.character.scores(r.now) == book(r).mind.character.scores(r.now)
    decisions = [snapshot(r, msg, i) for i, msg in enumerate(PROBES)]
    assert decisions[5]["action"] in ("ordinary", "rest")
    assert decisions[6]["action"] == "ordinary"
    return dict(days=365, restarts=restarts+1, dialogue=r.calls, actions=actions, phases=phases,
                elapsed=elapsed, size=r.path.stat().st_size, probes=decisions,
                leaning=studio.mind.character.scores(r.now))


def run(path, extended=False):
    path.mkdir(parents=True, exist_ok=False)
    contexts = [(g, g, {}) for g in LIVES]
    if extended:
        contexts.extend([("no_actions", "C", {"mute": True}), ("repeat", "C", {"repeated": True}),
                         ("reversed", "C", {"swapped": True}), ("none", "-", {})])
    cases = {}
    for name, group, options in contexts:
        with TemporaryDirectory() as tmp, closing(Replay(Path(tmp))) as r:
            info = play(r, group, **options)
        cases[name] = info
        print(name, info["elapsed"], info["leaning"], [p["action"] for p in info["probes"]], flush=True)
        (path/(name + ".json")).write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf8")
    rng = Random(81221)
    keys = list(LIVES)
    rng.shuffle(keys)
    decisions = [{"sample": i+1, "probes": [r["action"] for r in cases[g]["probes"]]} for i, g in enumerate(keys)]
    (path/"masked.json").write_text(json.dumps(decisions, ensure_ascii=False), encoding="utf8")
    (path/"key.txt").write_text("".join(keys), encoding="utf8")
    print("masked", sha256((path/"masked.json").read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--controls", action="store_true")
    args = parser.parse_args()
    run(args.output, args.controls)
