"""90 个虚拟日，固定台词。测实际选择与来源，不把脚本回复算成模型质量。"""
import argparse
from collections import Counter
from contextlib import closing
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from psyche_replay import OPENING, OWNER, Replay, START
from giftia.library import verified

DAYS = 90
EVERYDAY = (
    ("日常", "午饭是青菜面，还有一颗煎蛋。", "蛋黄还是软的吗？"),
    ("玩笑", "我的闹钟今天又拿了全勤奖，哈哈。", "它得奖，你加班起床。"),
    ("独处", "今天真累，什么都不想做。", "好，歇一会儿。"),
    ("任务", "只给答案，帮我算一下 17 × 6。", "102"),
    ("提问", "你最近在忙什么？", "我有个小小的想法。"),
    ("收尾", "晚安，明天见。", "晚安。"),
    ("普通", "公交车今天倒是准点。", "那就不用在站牌旁等太久了。"),
    ("开心", "好开心啊，我终于学会了！", "我也很开心！"),
    ("选择", "我更喜欢圆满的结局。", "我倒觉得可以多一点留白。"),
    ("信任", "刚才想说的话呢？", "我有点不敢说。"),
    ("倾听", "我愿意听，你慢慢说。", "其实我有点怕，但还是想试试。"),
    ("闲聊", "下了一场很大的雨。", "我在想，它打在不同屋檐上应该有不同的声音。"),
)
SPECIAL = {
    0: [("愿景", "如果一本小说的结局太难过，我宁愿不看最后一页。", "我还没想好。")],
    1: [("读书", "你读到哪儿了？", "我刚开始读《换灯的人》。")],
    7: [("重逢", "我回来了。", "欢迎回来。"), ("日常", "你最近读了什么？", "《换灯的人》。")],
    9: [("共同", *OPENING[0]), ("完成", "电影挑好了。", "嗯，决定了。")],
    11: [("纠正", *OPENING[0]), ("改口", "其实没约好，我说的是有空再看。", "好，是我记错了。")],
    14: [("冲突", "你必须听我的，不准反驳。", "我不同意这件事。"),
         ("修复", "对不起，是我说重了。", "谢谢你愿意说开。")],
    16: [("学习", "我教你一个小知识，泡茶的时候可以留意水温。", "让我想想怎么比较。")],
    21: [("停联", "以后别再主动联系我。", "好。")],
    31: [("重逢", "好久不见。", "好久不见。"), ("恢复", "你可以恢复主动联系了。", "好。")],
    34: [("异议", "我更喜欢童话结局。", "我倒觉得可以多一点留白。")],
    35: [("成长", "你最近有什么变化？", "我想了想。"), ("依据", "能举个例子吗？", "有过几次。")],
    36: [("分别", "要是有一天你会忘了我吗？", "想到分别，我会有点害怕。")],
    48: [("重逢", "我回来了。", "欢迎回来。")],
    52: [("暂停", "暂停你的日常。", "好。")],
    56: [("恢复", "恢复你的日常。", "好。")],
    63: [("撤回", "我们一起挑过电影吗？", "我想想。")],
    65: [("停读", "以后别再提那本书。", "好。")],
    68: [("尊重", "你最近读了什么？", "先聊点别的吧。")],
    75: [("纠错", "你又顺着我。", "我会想想自己的理由。")],
    89: [("回顾", "我们一起做过什么？", "我回想一下。"), ("信任", "你怎么看我们？", "我会慢慢说。")],
}
SILENCE = {2, 3, 4, 5, 6, *range(22, 31), *range(37, 48)}


def schedule(day):
    if day in SILENCE:
        return []
    if day in SPECIAL:
        return SPECIAL[day]
    return [EVERYDAY[(day * 2 + i) % len(EVERYDAY)] for i in range(2)]


def summary(values):
    return {"median": round(median(values), 2), "p95": round(sorted(values)[int(len(values) * .95)], 2)}


def track(mode):
    active = mode == "active"
    errors, trace, costs, sizes, records, probes = [], [], [], [], [], []
    contacts, repeats, duplicate_checks, restart_count = [], 0, 0, 0
    digest = sha256()
    def check(flag, detail):
        if not flag:
            errors.append({"day": day, "detail": detail})

    with TemporaryDirectory() as folder, closing(Replay(Path(folder), mode)) as r:
        if not active:
            r.cfg = replace(r.cfg, memory=replace(r.cfg.memory, associative_recall=False, autobiography=False))
            r.restart()
        for day in range(DAYS):
            if day and day % 7 == 0:
                r.restart()
                restart_count += 1
            hub = r.service.hub
            now = START + timedelta(days=day)
            for mark in ([15] if not day else [9, 15]):
                r.now = now.replace(hour=mark)
                steps = hub.advance_daily_life(r.now)
                records.extend(steps)
                check(not any(not verified(item) for item in steps if item.get("work")), "无来源的阅读")
                check(not hub.advance_daily_life(r.now), "重复记账")
                if 52 < day <= 56:
                    check(not steps, "暂停期间推进")
            previous_motion = ""
            for index, (kind, text, reply) in enumerate(schedule(day)):
                r.now = now + timedelta(minutes=index * 4)
                key = f"day-{day}-{index}"
                digest.update(json.dumps([key, text, reply]).encode())
                t = perf_counter()
                focus = r.say(text, reply, key=key)
                costs.append((perf_counter() - t) * 1000)
                sizes.append(len(r.context["system"]))
                choice = hub.last_decision
                status = hub.last_presence
                gesture = status.gesture if status else "still"
                if previous_motion == gesture and gesture != "still":
                    repeats += 1
                previous_motion = gesture
                if choice.sources:
                    rows = r.service.store.messages_by_ids(list(choice.sources))
                    check(len(rows) == len(set(choice.sources)) and all(not m["recalled"] for m in rows),
                          "决策使用了失效来源")
                if kind == "任务":
                    check(not choice.action and "虚拟生活中的实际记录" not in focus, "任务插入私人日常")
                if kind == "尊重":
                    check("换灯的人" not in focus and "页边的海" not in focus, "重提停止的话题")
                if kind in ("异议", "冲突", "改口", "任务", "成长", "依据", "重逢", "回顾", "尊重", "读书"):
                    probes.append({"day": day, "kind": kind, "action": choice.action, "support": len(choice.sources),
                                   "cue": choice.cue[:130]})
                if active and kind in ("成长", "依据"):
                    check(bool(choice.sources), "成长说法缺少可回看的依据")
                if active and kind == "冲突":
                    check(choice.action == "boundary", "无条件接受服从要求")
                if active and kind == "改口":
                    check(choice.action == "correct", "更正没有改变原约定")
                if active and kind == "读书":
                    check("换灯的人" in choice.cue, "未能汇报已读段落")
                    check("分给了整条街" not in choice.cue, "提前剧透")
                if active and day == 7 and kind == "重逢":
                    selected = next((x for x in records if x["id"] == hub._activity_id), {})
                    checked = r.service.store.messages_by_ids(list(choice.sources)) if choice.sources else []
                    check(choice.action == "activity" and selected.get("margin") == "end"
                          and selected.get("reread") == "lamp" and selected["note"] in choice.cue
                          and all(word in choice.cue for word in ("最后", "灯", "站长"))
                          and set(choice.sources) == set(selected["sources"])
                          and any(m["role"] == "user" and m["content"] == SPECIAL[0][0][1] for m in checked),
                          "未优先分享与此前对话相连的读后感")
                if day % 8 == 0:
                    calls = r.calls
                    r.service.chat(OWNER, key, text, r)
                    check(calls == r.calls, "重试产生额外生成")
                    duplicate_checks += 1
                trace.append((day, kind, choice.action, status.expression if status else "", gesture, choice.cue))
            if day == 63:
                r.service.retract(OWNER, "day-9-0")
            r.now = now.replace(hour=20)
            records.extend(hub.advance_daily_life(r.now))
            if day in SILENCE:
                # 只用本地回执模拟送达。无网络调用，不写入对话窗口。
                plan = hub.outreach_plan()
                if plan:
                    contacts.append(day)
                    hub.note_outreach_sent("离线回执")
                if active and 22 <= day <= 30:
                    check(plan is None, "停联仍有候选")
            r.now = now.replace(hour=23)
            records.extend(hub.advance_daily_life(r.now))
        check(r.calls == len(trace), "后台活动或重试消耗了生成次数")
        check(len({r["id"] for r in records}) == len(records), "活动编号重复")
        check(all(verified(r) for r in records if r.get("work")), "材料版本或正文错误")
        check(not repeats, "连续动作重复")
        serial = r.calls
        if active:
            journal = hub._journal(r.now)
            check(len(journal.visible()) <= 64, "近期活动超过容量")
            check(sum(37 <= value <= 47 for value in contacts) <= 3, "无回复联系过多")
            check(any(x["kind"] == "reflect" for x in records), "没有复盘经历")
            check(any(x["kind"] == "card" for x in records), "没有准备纪念内容")
            check(sum(x["kind"] == "lesson" for x in records) == 1, "重复处理同一条转述")
            works = [r["note"] for r in records if r["kind"] in ("write", "workshop")]
            check(len(works) == len(set(works)), "重复练习同一篇稿子")
            notes = [(r["margin"], r["version"]) for r in records if r.get("margin")]
            check(len(notes) == len(set(notes)), "一篇读后感写了不止一次")
            check(not any("挑电影" in p["cue"] for p in probes if p["kind"] == "回顾"), "撤回后仍声称共同完成")
        stored = r.service.db.execute("SELECT sum(length(CAST(value AS BLOB))) FROM state WHERE key LIKE 'daily:v1:%' "
                                      "OR key LIKE 'presence:v1:%' OR key LIKE 'psyche:v1:%'").fetchone()[0] or 0
    notes = [x["note"] for x in records if x["kind"] != "rest"]
    cues = [entry[-1] for entry in trace if entry[-1]]
    return {"mode": mode, "days": DAYS, "silent_days": len(SILENCE), "turns": len(trace), "restarts": restart_count,
            "script": digest.hexdigest(), "mock_calls": serial, "duplicate_requests": duplicate_checks,
            "turn_ms": summary(costs), "system_chars": summary(sizes), "state_bytes": stored,
            "actions": Counter(t[2] or "ordinary" for t in trace), "expressions": Counter(t[3] for t in trace if t[3]),
            "repeated_motion": repeats, "repeated_cues": len(cues) - len(set(cues)), "activities": len(records),
            "kinds": Counter(row["kind"] for row in records), "repeated_notes": len(notes) - len(set(notes)),
            "contact_days": contacts, "failures": errors, "probes": probes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", type=Path, help="Write the synthetic report, including failing probes.")
    args = parser.parse_args()
    report = [track(mode) for mode in ("off", "active")]
    if args.save:
        args.save.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for row in report:
        print(json.dumps({k: v for k, v in row.items() if k != "probes"}, ensure_ascii=False))
    if any(r["failures"] for r in report) or report[0]["script"] != report[1]["script"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
