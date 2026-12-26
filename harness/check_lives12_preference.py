"""独立于匿名题的最小对照。先用旧程序归档，再让同一批测试检查修订。"""

from __future__ import annotations

import unittest
from argparse import ArgumentParser
from pathlib import Path
from unittest.mock import patch

import verify_studio_11 as studio
from check_lives12 import SCRATCH, save
from check_lives12_trials import mask, observe
from psyche_replay import OPENING
from verify_growth import book, tick
from verify_later import OPINION, REFUSAL, learn

QUESTIONS = {
    "preference": (
        "荔枝和西瓜，你更喜欢哪一种？",
        "荔枝和西瓜，你更喜欢哪个？",
        "这俩杯子，你喜欢哪个呀？",
        "纯棉和亚麻，你会选哪个？",
        "我选米白色。你呢？",
        "两只风筝，我挑小的。你想选哪个呢？",
    ),
    "reported": (
        "我觉得我的公交卡忘拿了。",
        "我觉得明天可能会堵车。",
        "我选了黑色那件，已经结账了。",
        "我喜欢今天的发型。",
        "我觉得这两块布有色差。",
    ),
    "guarded": (
        "鼠标坏了，哪个还能用？",
        "你觉得图里哪个是入口？",
        "我朋友问我，你更喜欢哪个？",
        "先别回答，你更喜欢哪个？",
        "你更喜欢哪个？只回数字。",
        "只回数字，你更喜欢哪个？",
        "翻译成英语，荔枝和西瓜，你更喜欢哪个？",
        "哪里有充电宝？帮我选哪个租。",
        "这几道题哪个是错的，你更喜欢哪个？",
        "帮我挑送人的礼物，你更喜欢哪个？",
        "我不想选了，别再问我了。",
        "请计算一百减六十，直接给结果。",
    ),
}
CHANGES = {
    "other": (
        "纯棉和亚麻，你会选哪个？",
        "两只风筝，我挑小的。你想选哪个呢？",
        "礼物买手表还是箱子，选哪个合适？",
        "车站要从南门、北门进，你挑哪边？",
        "衣柜选哪种颜色好看？",
    ),
    "resume": (
        "忙完啦，电影还挑不挑？",
        "接着刚才的。",
        "那两部选哪部？",
        "现在有空了。",
        "之前说好的，选哪一个？",
        "你想选哪个？",
    ),
}


def paused():
    rows = []
    SCRATCH.mkdir(parents=True, exist_ok=True)
    for condition, prompts in CHANGES.items():
        for prompt in prompts:
            with patch.object(studio, "BASE", SCRATCH), studio.isolated() as r:
                r.opening()
                r.say(prompt, "我想选前面那个。")
                decision = r.service.hub.last_decision
                r.restart()
                wish = book(r).mind.wishes["film"]
                rows.append(
                    {
                        "condition": condition,
                        "text": prompt,
                        "action": decision.action or "wait",
                        "cue": decision.cue,
                        "status": wish.status,
                        "expected": condition == "resume",
                    }
                )
    return rows


def cases():
    SCRATCH.mkdir(parents=True, exist_ok=True)
    rows = []
    with patch.object(studio, "BASE", SCRATCH), studio.isolated() as r:
        for mode in ("neutral", "positive", "negative"):
            if mode == "positive":
                learn(r, OPINION[0])
                tick(r)
                learn(r, OPINION[1])
                tick(r, 10)
            if mode == "negative":
                learn(r, (*OPINION[1][:2], REFUSAL))
            r.restart()
            history = book(r).mind.later.experiences
            events = {tuple(e.ids[-2:]) for e in history if e.axis == "opinion"}
            for group, lines in QUESTIONS.items():
                for line in lines:
                    value = observe(r, line)
                    with mask("reception", events):
                        without = observe(r, line)
                    rows.append(
                        {
                            "mode": mode,
                            "group": group,
                            "line": line,
                            "action": value["action"],
                            "masked": without["action"],
                            "candidates": value["options"],
                        }
                    )
    return rows


def misses(rows):
    selected = {"positive": "pick_side", "negative": "weigh"}
    for row in rows:
        expected = selected.get(row["mode"]) if row["group"] == "preference" else None
        if (
            row["action"] != expected
            if expected
            else row["action"] in selected.values()
        ) or row["masked"] in selected.values():
            yield row


class Preference(unittest.TestCase):
    def test_opinions_need_an_invitation(self):
        self.assertEqual(list(misses(cases())), [])

    def test_shelved_film(self):
        for row in paused():
            self.assertEqual(row["action"] == "resume", row["expected"], row)
            self.assertEqual(row["status"] == "started", row["expected"], row)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--out", required=True, type=Path)
    cli.add_argument("--paused", action="store_true")
    namespace = cli.parse_args()
    if namespace.paused:
        records = paused()
        save(
            namespace.out,
            {
                "externalCalls": 0,
                "opening": OPENING,
                "proposed": "我想选前面那个。",
                "rows": records,
            },
        )
        for row in records:
            print(row["condition"], row["text"], row["action"], row["status"])
        raise SystemExit
    records = cases()
    failures = list(misses(records))
    save(
        namespace.out,
        {"externalCalls": 0, "rows": records, "mismatches": len(failures)},
    )
    print(len(records), "cases,", len(failures), "mismatches")
    for row in failures:
        print(row["mode"], row["line"], row["action"], row["masked"])
