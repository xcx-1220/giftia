"""日常生活和主动联系的合成回放。不会调用网络或发送消息。"""
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from psyche_replay import OWNER, Replay, START
from role_service import GenerationFailed
from giftia.library import LIBRARY, verified
from giftia.outreach import OutreachPlan
from giftia.routine import rhythm


class Daily(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.r = Replay(Path(temp.name))
        self.addCleanup(self.r.close)
        self.r.say("如果一本小说的结局太难过，我宁愿不看最后一页。")

    @property
    def hub(self):
        return self.r.service.hub

    def journal(self):
        return self.hub._journal(self.r.now)

    def tick(self, *, days=0, hours=0):
        self.r.now += timedelta(days=days, hours=hours)
        return self.hub.advance_daily_life(self.r.now)

    def test_progress(self):
        self.assertFalse(self.tick())
        self.assertIn("还没有", self.r.say("你最近读了什么？"))
        stages = self.tick(hours=2)
        self.assertEqual(stages[0]["page"], 1)
        self.assertTrue(verified(stages[0]))
        self.assertFalse(verified(dict(stages[0], page=5)))
        self.assertFalse(self.tick())
        self.r.restart()
        focus = self.r.say("你读到哪儿了？", "我在读《换灯的人》。")
        self.assertIn("第1段", focus)
        self.assertNotIn("送了出去", focus)
        self.assertFalse(self.journal().can_share(self.journal().visible()[0]))
        self.hub.note_reply_delivery("")
        self.assertTrue(self.journal().can_share(self.journal().visible()[0]))
        self.assertLessEqual(len(self.tick(days=40)), 4)

    def test_independent_work_and_reflection(self):
        records = []
        for day in range(12):
            records.extend(self.tick(days=1))
        self.assertEqual(self.r.calls, 1)
        self.assertTrue({"read", "practice", "reflect", "rest", "card", "write", "workshop"} <= {r["kind"] for r in records})
        self.assertTrue(all(verified(r) for r in records if r.get("work")))
        self.assertEqual([r["page"] for r in records if r.get("work") == "lamp"], list(range(1, 6)))
        self.assertGreater(next(r["id"] for r in records if r["kind"] == "reflect"),
                           next(r["id"] for r in records if r.get("work") == "lamp" and r["page"] == 5))
        self.assertEqual([r["step"] for r in records if r["kind"] == "write"][:3], [1, 2, 3])
        self.assertTrue(any(r["kind"] == "reflect" and "不想看到结尾" in r["note"] for r in self.journal().visible()))
        self.r.service.retract(OWNER, "1")
        self.assertFalse(any(r["kind"] == "reflect" for r in self.journal().visible()))
        self.assertTrue(any(r.get("work") == "lamp" for r in self.journal().visible()))

    def test_lesson(self):
        self.r.say("我教你一个小知识，泡茶的时候可以留意水温。")
        items = self.tick(hours=2)
        card = next(x for x in items if x["kind"] == "lesson")
        self.assertIn("茶桌", card["note"])
        self.assertTrue(card["sources"])
        self.r.service.retract(OWNER, "2")
        self.assertFalse(self.journal().visible())

    def test_pause_resume_and_stop(self):
        self.r.say("先别读这本书了。")
        self.assertFalse(any(r["topic"] == "book" for r in self.tick(days=1)))
        self.r.say("可以继续读这本书了。")
        self.assertTrue(any(r["topic"] == "book" for r in self.tick(days=1)))
        self.r.say("以后别再提那本书。")
        self.assertNotIn("换灯的人", self.r.say("你最近读了什么？"))
        self.r.say("暂停你的日常。")
        self.assertFalse(self.tick(days=2))
        self.r.say("恢复你的日常。")
        self.assertTrue(self.tick(days=1))

    def test_delivery_and_limits(self):
        for _ in range(6):
            self.tick(days=1)
        standard = OutreachPlan("missing_you", "", "")
        def plan():
            return self.journal().outreach(standard, self.r.cfg, self.hub._owner_mind(self.r.now))
        choice = plan()
        self.assertEqual(choice.reason, "activity")
        self.assertEqual(plan().activity_id, choice.activity_id)
        self.hub.last_outreach_plan = choice
        self.hub.note_outreach_sent("我写了一张小卡片。")
        self.assertEqual(self.journal().data["unanswered"], 1)
        self.assertFalse(plan())
        self.tick(days=1)
        self.journal().delivered(standard)
        self.tick(days=2)
        self.assertFalse(plan())
        self.tick(days=2)
        self.journal().delivered(standard)
        self.tick(days=8)
        self.assertFalse(plan())
        self.r.say("回来了。")
        self.assertEqual(self.journal().data["unanswered"], 0)
        self.r.say("以后不要再主动联系我。")
        self.r.restart()
        self.tick(days=4)
        self.assertIsNone(self.hub.outreach_plan(force=True))
        self.r.say("你可以恢复主动联系了。")
        self.assertEqual(self.journal().rules()["contact"], "allow")

    def test_isolation_and_failed_turn(self):
        self.r.now += timedelta(hours=2)
        with self.assertRaises(GenerationFailed):
            self.r.say("你最近读了什么？", "")
        self.assertFalse(self.journal().visible())
        self.tick()
        self.r.say("你最近读了什么？", who="guest")
        self.assertNotIn("换灯的人", self.r.context["system"])
        self.r.service.bind("new")
        self.r.say("你最近读了什么？", who="new")
        self.assertNotIn("换灯的人", self.r.context["system"])
        self.assertFalse(self.journal().visible())

    def test_control_switch_and_rhythm(self):
        self.assertGreater(rhythm(START).energy, rhythm(START.replace(hour=1)).energy)
        self.r.cfg = replace(self.r.cfg, persona=replace(self.r.cfg.persona, daily_life=False))
        self.r.restart()
        self.assertFalse(self.tick(days=1))
        self.assertIsNone(self.journal())

    def test_response_changes_voluntary_choice(self):
        self.tick(hours=2)
        self.r.say("你读到哪儿了？", "我在读《换灯的人》。")
        self.r.say("有意思，我还想听。")
        self.assertGreater(self.journal().reactions()["book"], .9)
        self.r.service.retract(OWNER, "3")
        self.assertFalse(self.journal().reactions())
        self.r.say("你读到哪儿了？", "我在读《换灯的人》。")
        self.r.say("这个有点腻。")
        self.r.restart()
        self.tick(days=2)
        journal = self.journal()
        fresh = next(r for r in reversed(journal.visible()) if r["kind"] == "read")
        self.assertFalse(journal.can_share(fresh))
        self.assertIn("换灯的人", self.r.say("你读到哪儿了？"))
        self.tick(days=14)
        self.assertFalse(self.journal().reactions())

    def test_reading_changes_and_next_plan(self):
        self.tick(hours=2)
        self.assertIn("不要猜", self.r.say("《换灯的人》第四段讲什么？"))
        self.assertIn("第2段", self.r.say("你接下来想做什么？"))
        for _ in range(42):
            self.tick(days=1)
        self.r.restart()
        answer = self.r.say("你看完《换灯的人》以后改主意了吗？")
        self.assertIn("把门锁上了", answer)
        self.assertIn("最后", answer)
        self.r.say("以后别再提那本书。")
        self.assertNotIn("一只装在", self.r.say("《换灯的人》结尾怎么样？"))

    def test_clue_survives_restart_but_not_retraction(self):
        for _ in range(32):
            self.tick(days=1)
            clues = [r for r in self.journal().visible() if r.get("step") == 3 and r.get("answer")]
            if clues:
                break
        self.assertTrue(clues)
        clue = clues[-1]
        self.assertEqual("".join(line[0] for line in clue["note"].splitlines()), clue["answer"])
        self.assertIn(clue["note"], self.r.say("出个字谜。", clue["note"]))
        self.r.restart()
        self.assertIn("开头", self.r.say("给个提示。", "注意每行的开头。"))
        self.assertIn("猜中了", self.r.say("我猜" + clue["answer"]))
        self.assertNotIn("猜中了", self.r.say(clue["answer"]))
        for _ in range(32):
            self.tick(days=1)
            fresh = [r for r in self.journal().visible() if r.get("answer") and r.get("step") == 3
                     and r["id"] > clue["id"]]
            if fresh:
                break
        self.assertTrue(fresh)
        self.r.say("出个字谜。", fresh[-1]["note"])
        self.r.service.retract(OWNER, str(self.r.serial))
        self.assertNotIn("猜中了", self.r.say(fresh[-1]["answer"]))

    def test_activity_affects_have_causes(self):
        self.tick(hours=2)
        self.assertIn("换灯的人", self.r.say("你心情怎么样？"))
        self.r.say("我被冤枉了，好难过。")
        self.assertNotIn("换灯的人", self.r.say("你心情怎么样？"))


if __name__ == "__main__":
    unittest.main()
