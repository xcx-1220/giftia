"""心理与关系的确定性验收。合成身份、固定时钟、无网络。"""
from contextlib import closing
from datetime import timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from psyche_replay import BRANCHES, OPENING, OWNER, START, Replay, samples
from role_service import GenerationFailed
from giftia.appraisal import expressed, perceive
from giftia.brain import Giftia
from giftia.psyche import Event, Mind
from giftia.store import Store


class State(unittest.TestCase):
    def test_five_paths(self):
        for action, text in BRANCHES.items():
            with self.subTest(action), TemporaryDirectory() as d, closing(Replay(Path(d))) as r:
                r.opening()
                focus = r.say(text)
                choice = r.service.hub.last_decision
                self.assertEqual(choice.action, action)
                self.assertIn(choice.cue, focus)
                self.assertEqual(len(choice.sources), 4)
                self.assertEqual(r.calls, 3)
                r.restart()
                r.say("嗯。")
                w = r.service.hub.psyche_at(r.now).wishes["film"]
                self.assertEqual(w.status, {"resume": "started", "correct": "tentative",
                                "dismiss": "dismissed"}.get(action, "elapsed"))
                if action == "correct":
                    self.assertIsNone(w.due)
                    self.assertFalse(w.confirmed)
                if action == "dismiss":
                    self.assertNotIn("挑电影", r.say("你来挑个话题。"))

    def test_shadow(self):
        baseline = json.loads(Path(__file__).with_name("psyche_baseline.json").read_text(encoding="utf-8-sig"))
        self.assertEqual(samples("off"), baseline)
        self.assertEqual(samples("shadow"), baseline)
        with TemporaryDirectory() as d, closing(Replay(Path(d), "shadow")) as r:
            r.opening()
            r.say(BRANCHES["resume"])
            self.assertEqual(r.service.hub.last_decision.action, "resume")

    def test_mixed_decay_and_relief(self):
        mind = Mind()
        mind.apply(Event(START, (1, 2), perceive("我考上了，离家有点难过。", START), expressed("我也很高兴。")))
        self.assertTrue({"愉悦", "担心"} <= mind.feelings_at(START).keys())
        self.assertLess(mind.feelings_at(START + timedelta(hours=5))["愉悦"], mind.feelings_at(START)["愉悦"])
        mind.apply(Event(START, (3, 4), perceive("现在好多了。", START), expressed("我也放心了。")))
        self.assertNotIn("担心", mind.feelings_at(START))
        self.assertIn("安心", mind.feelings_at(START))
        self.assertFalse(mind.feelings_at(START + timedelta(days=3)))

    def test_no_false_agreement(self):
        for line, answer in (("如果我们今晚一起挑电影呢？", "好。"), ("她说我们明晚一起挑电影。", "好。"),
                             ("改天有空我们一起挑电影吧", "好。"), ("我们一起看电影吧", "我不想看。"),
                             ("帮我翻译“今晚一起挑电影”。", "好。"), ("我们今晚一起看电影。", "嗯。")):
            mind = Mind()
            mind.apply(Event(START, (1, 2), perceive(line, START), expressed(answer)))
            self.assertFalse(any(w.confirmed for w in mind.wishes.values()), line)

    def test_motives_require_first_person(self):
        self.assertFalse(expressed("你想自己完成，我不想自己来。").needs)
        self.assertIn("independence", expressed("我想自己完成这一步。").needs)
        self.assertIn("嫉妒", expressed("我有点吃醋。").stated)
        self.assertNotIn("嫉妒", expressed("我没有吃醋。").stated)


class Dialogue(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.r = Replay(Path(self.tmp.name))
        self.addCleanup(self.r.close)
        self.say = self.r.say

    @property
    def hub(self):
        return self.r.service.hub

    def mind(self):
        return self.hub.psyche_at(self.r.now)

    def test_agreed_and_completed(self):
        self.say(*OPENING[0])
        self.assertEqual(self.mind().wishes["film"].due, START.replace(hour=20))
        self.r.now += timedelta(hours=8)
        self.assertIn("失落", self.mind().feelings_at(self.r.now))
        self.assertIn("落空", self.say("你有什么想说的？"))
        self.say("电影已经挑好了。")
        self.assertEqual(self.mind().wishes["film"].status, "completed")
        self.assertEqual(self.mind().confidence("共同经历"), 1)
        self.r.restart()
        self.assertIn("收尾", self.say("电影我们约好了什么？"))

    def test_tentative_never_elapsed(self):
        self.say("改天有空我们一起挑电影吧。", "好呀。")
        self.r.now += timedelta(days=1)
        self.assertIn("尚未确定", self.say("还记得我们说好的电影吗？"))
        self.assertNotIn("失落", self.mind().feelings_at(self.r.now))

    def test_missed_time_does_not_damage_trust(self):
        self.say("你觉得呢？", "我有点不敢说。")
        self.say("我愿意听。", "我其实有点怕。")
        self.say(*OPENING[0])
        self.r.now += timedelta(days=2)
        self.assertEqual(self.mind().confidence("信任"), 1)
        self.assertNotIn("失落", self.mind().feelings_at(self.r.now))
        self.assertIn("20:00", self.say("还记得我们约好的电影吗？"))
        self.r.now += timedelta(days=15)
        self.assertFalse(self.mind().wishes["film"].active)

    def test_pending_own_idea(self):
        self.say("今天过得怎样？", "我想跟你分享一个发现。")
        self.say("今天心里很难过。")
        self.assertTrue(self.mind().wishes["share"].paused)
        self.say("现在好多了。")
        self.assertIn("还没展开", self.say("你有什么想说的？", "我发现夜里的风声很像一封信。"))
        self.assertEqual(self.mind().wishes["share"].status, "expressed")
        self.assertNotIn("还没展开", self.say("你有什么想说的？"))

    def test_motive_choice(self):
        self.say("需要帮忙吗？", "我想自己完成这一步。")
        self.assertIn("自己试一回", self.say("你自己想做什么？"))
        self.r.now += timedelta(days=5)
        self.assertNotIn("自己试一回", self.say("你自己想做什么？"))

    def test_accept_then_retract(self):
        self.say("你来挑", "要不要一起给这部小说起个书名？")
        self.assertEqual(self.mind().wishes["book"].status, "offered")
        self.assertIn("接着做", self.say("好呀"))
        self.assertEqual(self.mind().wishes["book"].status, "agreed")
        self.r.service.retract(OWNER, "1")
        self.assertFalse(self.mind().wishes)
        self.assertIsNone(self.mind().confidence("熟悉"))

    def test_relationship_is_not_the_old_bond(self):
        for count in range(3):
            self.say("你想说什么？", "我有点不敢说。")
            self.say("我愿意听。", "我觉得结局可以再改。")
            if count < 2:
                self.assertEqual(self.mind().confidence("信任"), 1)
            if count == 1:
                self.r.now += timedelta(days=1)
        self.assertEqual(self.mind().confidence("信任"), 2)
        self.assertIn("开门见山", self.say("你怎么看？"))
        self.assertIn("耐心听", self.say("你觉得自己有什么变化？"))
        self.say("我不同意。我更喜欢另一种。")
        self.assertEqual(self.mind().confidence("信任"), 2)
        self.say("你只能同意我。")
        self.assertFalse(self.mind().learned("open"))
        self.assertTrue(self.mind().pending_repair)
        self.say("对不起，我说重了。")
        self.assertIsNone(self.mind().pending_repair)
        self.assertEqual(self.mind().confidence("修复"), 1)

    def test_observation_and_counterexample(self):
        for i in range(2):
            self.say("我更喜欢第一个。你呢？", "我更喜欢第二个。")
            self.r.now += timedelta(days=1)
        self.assertIn("分歧", self.say("你自己有什么变化？"))
        self.assertEqual(len(self.hub.last_decision.sources), 4)
        self.say("你还是在顺着我。")
        self.assertIn("还没有足够", self.say("你觉得自己有什么变化？"))

    def test_forget_and_partial_delivery(self):
        self.say(*OPENING[0])
        self.assertTrue(self.mind().wishes["film"].own)
        self.hub.note_reply_delivery("好。")
        self.assertFalse(self.mind().wishes["film"].own)
        rows = self.hub.context_history()
        mid = self.hub.store.add_memory(instance_no=1, created_ts=rows[0]["ts"], happened_ts=rows[0]["ts"],
                                        summary="挑电影", source_session=rows[0]["session_id"])
        self.hub.store.annotate_memory(mid, "event", rows)
        self.hub.store.forget_memory(mid)
        self.assertFalse(self.mind().wishes)

    def test_failed_delivery_or_request(self):
        with self.assertRaises(GenerationFailed):
            self.say(OPENING[0][0], "", key="once")
        self.assertFalse(self.mind().wishes)
        self.say(*OPENING[0], key="once")
        self.say(*OPENING[0], key="once")
        self.assertEqual(self.r.calls, 2)
        self.assertEqual(len(self.mind().wishes["film"].sources), 2)
        self.hub.note_reply_delivery("")
        self.assertFalse(self.mind().wishes)

    def test_guest_task_and_rebind(self):
        self.say(*OPENING[0])
        self.say("你想说什么？", who="guest")
        self.assertFalse(self.hub.last_decision.action)
        self.assertFalse(self.mind().wishes)
        self.assertNotIn("挑电影", self.r.context["system"])
        self.say("帮我算一下 12 + 45")
        self.assertFalse(self.hub.last_decision.action)
        self.r.service.bind("second")
        self.say("你想说什么？", who="second")
        self.assertFalse(self.mind().wishes)

    def test_local_core(self):
        store = Store(Path(self.tmp.name) / "local.db")
        self.addCleanup(store.close)
        core = Giftia(self.r.cfg, store=store)
        core.set_handler_id(OWNER, local=True)
        core.clock.now = lambda: self.r.now
        core._begin_turn(OPENING[0][0], OWNER, allow_name_model=False)
        core._record_turn_input(OPENING[0][0], self.r.now)
        core._record_turn_reply(OPENING[0][1], self.r.now)
        core._begin_turn(BRANCHES["resume"], OWNER, allow_name_model=False)
        self.assertIn("继续挑电影", core._prepare(BRANCHES["resume"])[0][0]["content"])
        core._begin_turn(BRANCHES["resume"], OWNER, "group", group_id="g", allow_name_model=False)
        self.assertFalse(core.psyche_at(self.r.now).wishes)


if __name__ == "__main__":
    unittest.main()
