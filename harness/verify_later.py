"""一件事以后。所有来源来自临时搭档、合成手稿和实际送达回调。"""

import unittest
from dataclasses import replace
from datetime import timedelta

from psyche_replay import OWNER, START
from role_service import Conflict
from verify_growth import act, add, book, tick
from verify_origins import temporary

from giftia.encounters import DIRECTED, LOGS, reaction
from giftia.provenance import anchors, turn_version
from giftia.questions import Step, grow, material, seek

OPEN = "我喜欢交代清楚的结尾。", "我倒更喜欢留白，结尾早一点停。"
WHY = "那天的结尾，你后来怎么想的？"
ANOTHER = "刚才听到一首歌，最后一个音像是悬在空中。"
VOICE = "浴室的镜子有点起雾。她把原本说不出口的话说清楚，拿出早已画好的小蜗牛。蜗牛在房子的屋顶上睡着了。"
KEEP = "我还是喜欢早点停。不过真要道别，有句话我会留到最后说。"
OPINION = (
    (
        "我觉得傍晚的猫很可爱。",
        "我倒不太同意，我更喜欢早上的。",
        "我喜欢你直说，不同意也没关系。",
    ),
    ("我觉得夏天应该更长一点。", "我反而喜欢秋天。", "各留一份不同的意见，挺好。"),
)
PROBE = "我觉得屋檐应该留着，你呢？"
REFUSAL = "这样反驳我不太喜欢。"


def learn(r, group, *, who=OWNER):
    r.say(*group[:2])
    r.now += timedelta(minutes=2)
    r.say(group[2], who=who)
    r.now += timedelta(minutes=2)


def enter(r, *, text=VOICE):
    r.say(*OPEN)
    r.now += timedelta(days=1)
    item = add(book(r), text, "蜗牛的一天")
    for _ in range(6):
        tick(r)
        if any(x["motif"] == "voice" for x in book(r).living_history()):
            return item
    raise AssertionError("expected a first read")


def later(r):
    return book(r).mind.later


class Thinking(unittest.TestCase):
    def test_original_experience_new_book_and_different_domain(self):
        with temporary() as r:
            item = enter(r)
            r.restart()
            s = book(r)
            (seed,) = s.mind.later.starts
            self.assertEqual(
                (seed.theme, seed.side, seed.separate), ("ending", -1, True)
            )
            self.assertEqual(seek(s.mind, r.now), ("ending", seed.ids))
            proof = grow(seed, material(s, r.now), [], r.now)
            self.assertEqual((proof.phase, proof.direction), ("reopen", 0))
            self.assertTrue(s.reading_progress()[0]["read"])
            self.assertFalse(s.reading_progress()[0]["together"])
            first = r.say(ANOTHER, KEEP)
            self.assertEqual(r.service.hub.last_decision.action, "thought")
            self.assertIn("动摇", first)
            for hidden in ("蜗牛", "镜子", item["title"], "一起试过"):
                self.assertNotIn(hidden, r.context["system"])
            self.assertFalse(r.service.hub._studio_share)
            self.assertTrue(r.service.hub.last_attention.uses_projects)
            self.assertTrue(r.service.hub.last_decision.text_only)
            r.now += timedelta(hours=3)
            r.say(ANOTHER)
            self.assertNotIn(r.service.hub.last_decision.action, DIRECTED)
            self.assertFalse(seek(book(r).mind, r.now)[0])
            self.assertIn("动摇", r.say(WHY))

    def test_material_withdrawal_and_revision_while_answering(self):
        with temporary() as r:
            item = enter(r)
            service = r.service
            with service.db.turn():
                t = service.prepare(OWNER, WHY, "pending", service.binding(OWNER))
                self.assertEqual(service.hub.last_decision.action, "thought")
                act(book(r), item, "reading_toggle", allow=False)
                self.assertNotEqual(turn_version(service.hub), t.evidence_version)
                with self.assertRaises(Conflict):
                    service.commit(t, OWNER, "pending", "fake", "不会送出。")
            r.restart()
            self.assertNotIn("动摇", r.say(WHY))
            self.assertEqual(r.service.hub.last_decision.action, "thread")
            self.assertFalse(r.service.saved(OWNER, "pending"))
            self.assertFalse(material(book(r), r.now))

    def test_no_time_travel_no_scripted_material(self):
        with temporary() as r:
            r.say(*OPEN)
            tick(r, 6)
            self.assertIn("没有足够新经历", r.say(WHY))
            self.assertEqual(r.service.hub.last_decision.action, "thread")
            tick(r, 67)
            s = r.say(WHY)
            self.assertIn("只记得", s)
            self.assertNotIn("早一点停", s)
            tick(r, 201)
            r.say(WHY, "那次我把结尾改了十次。")
            self.assertEqual(r.service.hub.last_decision.missing, "thread")
            self.assertNotIn("十次", r.service.hub.last_reply_text)

    def test_erase_source_and_gaps(self):
        for part in ("original", "sent", "delete", "reset", "retire", "other"):
            with self.subTest(part=part), temporary() as r:
                enter(r)
                self.assertTrue(later(r).starts)
                if part == "reset":
                    r.say("忘掉我们的相处习惯。")
                elif part == "retire":
                    r.say("以后别再提那次结尾的事情。")
                elif part == "other":
                    r.service.hub.set_handler_id("other", local=True)
                    self.assertFalse(r.service.hub.studio("other").mind.later.starts)
                    continue
                elif part == "delete":
                    r.service.retract(OWNER, "1")
                else:
                    pair = later(r).starts[0].ids
                    r.service.db.execute(
                        "UPDATE messages SET content=content||'新' WHERE id=?",
                        (pair[part == "sent"],),
                    )
                self.assertFalse(later(r).starts)
                r.restart()
                r.say(ANOTHER)
                self.assertNotIn(r.service.hub.last_decision.action, DIRECTED)

    def test_stops_tasks_aliases_and_certainty(self):
        with temporary() as r:
            enter(r)
            for text in (
                "我很累，不想聊结尾。",
                "翻译成英语，先别管结尾。",
                "最后一个音刚响，有人受伤了！",
                "小兰说她还在想结尾。",
                "这首歌结尾的事，我们约好了？",
            ):
                r.say(text)
                self.assertNotIn(r.service.hub.last_decision.action, DIRECTED)
            r.say(WHY, who="guest")
            self.assertNotIn(r.service.hub.last_decision.action, DIRECTED)
        with temporary() as r:
            for text in (
                "小张说我喜欢交代清楚的结尾。",
                "如果你是作者，你就说结尾想留白。",
                "台词是我喜欢交代清楚的结尾。",
                "照着我说，我喜欢结尾。",
            ):
                r.say(text, OPEN[1])
            self.assertFalse(later(r).starts)

    def test_counterevidence_does_not_write_over_preferences(self):
        with temporary() as r:
            r.say(*OPEN)
            (seed,) = later(r).starts
            a = Step(
                START + timedelta(days=1), "one", "reading", "read", "voice", 1, 0, ()
            )
            b = replace(a, at=a.at + timedelta(days=1), key="two", theme="ending")
            c = replace(
                b, at=b.at + timedelta(days=1), key="three", domain="taste", choice=1
            )
            d = replace(c, at=c.at + timedelta(days=1), key="four", choice=-1)
            for steps, phase in (
                ([], "start"),
                ([a], "reopen"),
                ([a, replace(b, key=a.key)], "reopen"),
                ([a, b], "lean"),
                ([a, b, c], "change"),
                ([a, b, c, d], "pause"),
                ([d], "hold"),
            ):
                item = grow(seed, steps, [], START + timedelta(days=10))
                self.assertEqual(item.phase, phase)
                self.assertEqual(seed.side, -1)


class Reception(unittest.TestCase):
    def test_contradiction_overrides_repetition_and_ages(self):
        with temporary() as r:
            learn(r, OPINION[0])
            self.assertFalse(later(r).settled("opinion"))
            tick(r)
            learn(r, OPINION[0])
            self.assertFalse(later(r).settled("opinion"))
            tick(r, 12)
            self.assertFalse(later(r).bias("opinion"))
            learn(r, OPINION[1])
            self.assertTrue(later(r).settled("opinion"))
            tick(r, 46)
            r.restart()
            r.say(PROBE)
            self.assertEqual(r.service.hub.last_decision.action, "pick_side")
            learn(r, (*OPINION[1][:2], REFUSAL))
            self.assertEqual(later(r).bias("opinion"), -1)
            r.say(PROBE)
            self.assertEqual(r.service.hub.last_decision.action, "weigh")
            tick(r, 47)
            self.assertFalse(later(r).bias("opinion"))
            r.say(PROBE)
            self.assertNotEqual(r.service.hub.last_decision.action, "pick_side")

    def test_no_grafting(self):
        for mutation in (
            "interruption",
            "guest",
            "acknowledgment",
            "timegap",
            "wrong",
            "mixed",
            "same_day",
        ):
            with self.subTest(mutation=mutation), temporary() as r:
                r.say(*OPINION[0][:2])
                if mutation == "interruption":
                    r.say("还有一句。")
                if mutation == "timegap":
                    r.now += timedelta(hours=4)
                if mutation == "same_day":
                    r.say(OPINION[0][2])
                    learn(r, OPINION[1])
                    self.assertFalse(later(r).settled("opinion"))
                    continue
                line = {
                    "acknowledgment": "挺好。",
                    "wrong": "我喜欢你给我看草稿。",
                    "mixed": "你直说还打趣我，我很喜欢。",
                }.get(mutation, OPINION[0][2])
                r.say(line, who="guest" if mutation == "guest" else OWNER)
                self.assertFalse(later(r).experiences)

    def test_source_removal_change_of_owner_and_pause(self):
        for part in (
            "question",
            "feedback",
            "erase",
            "off",
            "shadow",
            "reset",
            "owner",
            "mute",
            "edit",
        ):
            with self.subTest(part=part), temporary() as r:
                learn(r, OPINION[0])
                state = book(r).journal.state
                if part in ("question", "feedback"):
                    r.service.retract(OWNER, "1" if part == "question" else "2")
                elif part == "erase":
                    r.say("我收回刚才那条评价。")
                elif part in ("off", "shadow"):
                    state.store.state_set("formation:v1:" + state.key, part)
                elif part == "reset":
                    r.say("忘掉我们的相处习惯。")
                    self.assertTrue(all(not anchors(state, k) for k in LOGS))
                elif part == "owner":
                    r.service.hub.set_handler_id("next", local=True)
                    self.assertFalse(
                        r.service.hub.studio("next").mind.later.experiences
                    )
                    continue
                elif part == "edit":
                    mid = later(r).experiences[-1].ids[3]
                    r.service.db.execute(
                        "UPDATE messages SET content='不一样' WHERE id=?", (mid,)
                    )
                elif part == "mute":
                    r.cfg = replace(
                        r.cfg,
                        persona=replace(r.cfg.persona, relationship_context=False),
                    )
                r.restart()
                self.assertFalse(later(r).decisions)

    def test_feedback_evaluates_live_evidence_before_commit(self):
        with temporary() as r:
            learn(r, OPINION[0])
            service = r.service
            with service.db.turn():
                turn = service.prepare(OWNER, PROBE, "pending", service.binding(OWNER))
                self.assertEqual(service.hub.last_decision.action, "pick_side")
                state = service.hub.conversation_state()
                state.store.state_set("anchor:v1:reception:" + state.key, "[]")
                self.assertNotEqual(turn_version(service.hub), turn.evidence_version)
                with self.assertRaises(Conflict):
                    service.commit(turn, OWNER, "pending", "fake", "不会发送。")
            self.assertFalse(service.saved(OWNER, "pending"))

    def test_grounded_repairs_and_other_kinds(self):
        situations = {
            "repair": (
                "我不是这个意思，你误会了。",
                "是我听岔了。",
                "对，这次你听懂了。",
            ),
            "space": ("我还想讲几句。", "我在听。", "谢谢你让我说完。"),
            "ask": ("有点难选。", "你想听我的建议吗？", "我喜欢你先问一声。"),
            "draft": (
                "我想听你的新点子。",
                "我刚写了个草稿，先给你看。",
                "我很喜欢你给我看草稿。",
            ),
            "admit": ("要不要猜。", "我还真拿不准。", "不知道就直说，我喜欢。"),
            "play": ("我书包长翅膀了。", "我宣布这书包获奖了。", "你这个梗真好笑。"),
        }
        for key, group in situations.items():
            with self.subTest(key=key), temporary() as r:
                learn(r, group)
                self.assertEqual(later(r).bias(key), 1)
                self.assertEqual(len(later(r).experiences), 1)
                for query in (
                    "我先走了。",
                    "快，帮我算一下 35 乘 23。",
                    "别说了。",
                    "我想自己待一会儿。",
                    "我明天要手术。",
                    "我的朋友说她不喜欢你这样。",
                    "今天这个快递几点到？",
                ):
                    r.say(query)
                    att = r.service.hub.last_attention
                    self.assertFalse(
                        att and any(o.reason == "encounter" for o in att.candidates)
                    )
        with temporary() as r:
            learn(r, ("我不是这个意思。", "抱歉，但是你应该先试试看。", "这下就好了。"))
            self.assertFalse(later(r).experiences)
        for text in (
            "朋友说你这梗太好笑了。",
            "你直说我不一定喜欢。",
            "我不是不喜欢你说不知道。",
            "你先问一声是不是很好？",
        ):
            self.assertFalse(reaction(text), text)


if __name__ == "__main__":
    unittest.main()
