"""Delayed corrections and autobiographical workshop reviews, on synthetic isolated identities."""

from dataclasses import replace
from datetime import timedelta
import json
import unittest

from giftia import afterwards as past
from giftia.biography import review
from giftia.provenance import turn_version
from role_service import Conflict
from psyche_replay import OWNER
from verify_growth import book
from verify_eighth import archive
from verify_origins import temporary
from verify_hobbies import live

START = "我今天比赛又没过，真的挺烦。"
ADVICE = "你可以先找前辈问问。"
BONUS = "那家新店开了。"
BAD = "你刚才给的建议让我更烦了。"
GOOD = "你刚才听我说完，我好受多了。"
LOW = "我今天没赶上车，有些失落。"
US = "我们俩有什么默契？"
MISTAKE = "你以前总在哪里没接好？"
FORGET = "我收回刚才那条评价。"
BETTER = "你有没有发现自己哪件事比以前做得好了？"
FAIL = "你有哪些改法没起作用？"
RETURN = "你有没有放下后又捡起来的事？"


def after(r):
    return book(r).mind.after


def learn(r, positive=False, gap=1, n=1):
    r.say(LOW if positive else START, "我在听。" if positive else ADVICE)
    for i in range(n):
        r.now += timedelta(minutes=gap)
        r.say(BONUS if not i else "桌边那盏灯亮起来了。", "是啊。")
    r.now += timedelta(minutes=gap)
    return r.say(GOOD if positive else BAD, "嗯。" if positive else "抱歉，我太急了。")


class Delayed(unittest.TestCase):
    def test_which_action(self):
        with temporary() as r:
            self.assertIn("主意", learn(r, n=3))
            self.assertEqual(r.service.hub.last_decision.action, "heard_later")
            r.restart()
            (record,) = after(r).lessons
            self.assertEqual(
                (record.action, record.scene, record.sign, record.heard, record.distance),
                ("advice", "low", -1, True, 4),
            )
            self.assertEqual(len(record.sources), 10)
            state = book(r).journal.state
            raw = state.store.state_get(past.PREFIX + state.key)
            self.assertNotIn(ADVICE, raw)
            self.assertNotIn("advice", raw)
            self.assertNotIn("比赛", json.dumps(json.loads(raw), ensure_ascii=False))
            r.now += timedelta(days=1)
            self.assertIn("先别列", r.say(LOW))
            self.assertNotIn("先别列", r.say("有什么解决办法吗？"))
            self.assertNotEqual(r.service.hub.last_decision.action, "known_pause")
            for msg in (
                "先别说，想静一会。",
                "这会儿我需要建议，给我几个办法。",
                "给我算一下，5+3等于几？",
                "我受伤了，现在很烦。",
                "今天挺顺利。",
            ):
                r.say(msg)
                self.assertNotEqual(r.service.hub.last_decision.action, "known_pause")

    def test_days_evidence_decay_and_last_counterexample(self):
        with temporary() as r:
            learn(r)
            r.now += timedelta(days=3)
            learn(r, True)
            r.restart()
            self.assertIn("早先", r.say(US))
            self.assertEqual(r.service.hub.last_decision.action, "remember_change")
            self.assertIn("主意", r.say(MISTAKE))
            r.now += timedelta(days=52)
            self.assertIn("轮廓", r.say(MISTAKE))
            self.assertNotIn("先别列", r.say(LOW))
            r.now += timedelta(days=241)
            self.assertFalse(after(r).lessons)
            self.assertNotIn("主意", r.say(MISTAKE))

    def test_repeated_and_contrary(self):
        with temporary() as r:
            learn(r, True)
            learn(r, True)
            self.assertIsNone(after(r).next_time(LOW, r.now))
            r.now += timedelta(days=1)
            learn(r, True)
            self.assertEqual(after(r).next_time(LOW, r.now).action, "known_pause")
            r.now += timedelta(days=1)
            r.say(START, "我在听。")
            r.say(BONUS)
            r.say("你刚才先听我说完让我有点烦。")
            self.assertIsNone(after(r).next_time(LOW, r.now))
            self.assertNotIn("几次明确肯定", r.say(US))

    def test_confusable_and_gaps(self):
        for scenario in ["two", "clock", "five", "unlogged", "clarify"]:
            with self.subTest(scenario=scenario), temporary() as r:
                r.say(START, ADVICE)
                if scenario == "two":
                    r.say(BONUS, "你可以去看看。")
                elif scenario == "five":
                    for _ in range(4):
                        r.say(BONUS)
                elif scenario == "clock":
                    r.now += timedelta(minutes=41)
                elif scenario == "unlogged":
                    h = r.service.hub
                    h.store.add_message(
                        f"i{h.instance_no}-m-skipped",
                        h.instance_no,
                        "user",
                        LOW,
                        r.now.isoformat(),
                        speaker_id=OWNER,
                    )
                elif scenario == "clarify":
                    r.say("刚刚我打错了，是昨天。")
                r.say(BAD)
                self.assertFalse(after(r).lessons)
                self.assertNotEqual(r.service.hub.last_decision.action, "heard_later")

    def test_quote_and_negation_rejected(self):
        for text in (
            "朋友说你刚才给的建议让我更烦了。",
            "翻译一下" + BAD,
            "你刚才给的建议让我更烦了吗？",
            "我没觉得你刚才的建议有用。",
            "你刚才给的建议和玩笑让我更烦了。",
            "要是你刚才的建议有用就好了。",
            "你刚才给的建议真的很有用，不过我不喜欢。",
            "他刚才提的建议没用。",
            "你刚才没有给的建议我真的喜欢。",
            "你刚才给的建议有用又没用。",
            "你刚才给的建议帮到我了吗",
        ):
            self.assertIsNone(past.feedback(text), text)
        self.assertEqual(past.feedback("你刚才没追问我，我很喜欢。"), ("wait", 1))

    def test_specific_actions_and_silence(self):
        cases = (
            ("我今天没抢到票，真烦。", "我宣布，票根犯规。", "你刚才的玩笑不合时宜。", "play"),
            (LOW, "你为什么会错过呢？", "你刚才追问让我有压力。", "ask"),
            (LOW, "我猜你没睡好。", "你刚才猜我心思让我有点烦。", "guess"),
            ("你觉得哪个更好？", "我选第一个。", "我喜欢你刚才自己选。", "own"),
            ("你觉得哪个更好？", "你决定吧。", "你刚才让我决定让我有点烦。", "defer"),
            ("你写得好棒。", "谢谢。", "我喜欢你刚才大方道谢。", "receive"),
            ("你真可爱。", "哪有。", "你刚才不肯接受夸奖让我有点烦。", "deflect"),
        )
        for text, reply, response, code in cases:
            with self.subTest(code=code), temporary() as r:
                r.say(text, reply)
                r.say(BONUS)
                r.say(response)
                self.assertEqual([p.action for p in after(r).lessons], [code])
        with temporary() as r:
            r.say(LOW, "我听着。")
            r.now += timedelta(days=50)
            self.assertFalse(after(r).lessons)
            self.assertFalse(after(r).recent)

    def test_repeat_does_not_farm_and_long_window(self):
        with temporary() as r:
            learn(r)
            r.say(BAD)
            self.assertEqual(len(after(r).lessons), 1)
            archive(r, 1026)
            r.restart()
            self.assertIn("主意", r.say(MISTAKE))
            r.service.cut_history("private", "")
            self.assertFalse(after(r).lessons)

    def test_edit_retract_breaks_entire_meaning(self):
        for index in (0, 1, 2, 4, 5):
            with self.subTest(index=index), temporary() as r:
                learn(r)
                (record,) = after(r).lessons
                r.service.db.execute(
                    "UPDATE messages SET content=content||'。' WHERE id=?", (record.sources[index],)
                )
                self.assertFalse(after(r).lessons)
        with temporary() as r:
            learn(r)
            r.service.retract(OWNER, "2")
            r.restart()
            self.assertFalse(after(r).lessons)

    def test_off_reset_binding_and_visitors(self):
        with temporary() as r:
            r.say(START, ADVICE)
            r.say(BAD, who="guest")
            self.assertIsNone(r.service.hub.last_attention)
            self.assertFalse(after(r).lessons)
            r.say(BAD)
            self.assertEqual(len(after(r).lessons), 1)
            self.assertNotIn("抢先给主意", r.say(MISTAKE, who="guest"))
            state = book(r).journal.state
            state.store.state_set("formation:v1:" + state.key, "off")
            self.assertFalse(after(r).lessons)
            learn(r)
            state.store.state_set("formation:v1:" + state.key, "active")
            self.assertEqual(len(after(r).lessons), 1)
            r.say("忘掉我们的相处习惯。")
            self.assertFalse(after(r).lessons)
            learn(r)
            r.service.hub.set_handler_id("other", local=True)
            self.assertFalse(r.service.hub.studio("other").mind.after.lessons)
        with temporary() as r:
            r.cfg = replace(r.cfg, persona=replace(r.cfg.persona, relationship_context=False))
            r.restart()
            learn(r)
            self.assertFalse(after(r).lessons)

    def test_withdraw_and_version_check(self):
        with temporary() as r:
            learn(r)
            r.now += timedelta(days=1)
            learn(r, True)
            self.assertEqual(len(after(r).lessons), 2)
            r.say(FORGET)
            self.assertEqual(r.service.hub.last_decision.action, "forget_review")
            r.restart()
            self.assertEqual([l.action for l in after(r).lessons], ["advice"])
            service = r.service
            with service.db.turn():
                turn = service.prepare(OWNER, MISTAKE, "pending", service.binding(OWNER))
                state = service.hub.conversation_state()
                state.store.state_set(past.PREFIX + state.key, "{}")
                self.assertNotEqual(turn_version(service.hub), turn.evidence_version)
                with self.assertRaises(Conflict):
                    service.commit(turn, OWNER, "pending", "fake", "不会送达。")
            self.assertFalse(service.saved(OWNER, "pending"))

    def test_unsupported_questions_and_no_facts(self):
        with temporary() as r:
            self.assertIn("没有能核对", r.say(BETTER))
            learn(r)
            for text in (
                "你觉得小林最近有没有进步？",
                "你觉得我自己哪件事比以前做得好了？",
                "你觉得我的爱好有什么进步？",
                "我和姐姐有什么默契？",
                "翻译你以前总在哪里没接好？",
                "昨天你哪项兴趣有进步？",
                "怎么学编织？",
                "他看你的作品有了哪些进步？",
            ):
                s = book(r)
                self.assertIsNone(review(s.mind, text, r.now, s), text)
            self.assertNotIn("主意", r.say(MISTAKE, who="someone-else"))


class Practice(unittest.TestCase):
    def test_no_story_created_by_writer_or_markers(self):
        from giftia.recall_checks import no_invention

        for text in (
            "以前我总爱替你安排下一步，后来改掉了。",
            "记不清了，但我以前试了三次。",
            "是做曲子的那个晚上吧？[m.2]",
        ):
            with self.subTest(text=text), temporary() as r:
                r.say(FAIL, text, key="madeup")
                self.assertFalse(r.context["tools"])
                reply_id = r.service.saved(OWNER, "madeup")["reply_id"]
                delivered = r.service.store.messages_by_ids([reply_id])[0]["content"]
                self.assertNotEqual(text, delivered)
                self.assertEqual(delivered, no_invention("practice", text))
                self.assertFalse(after(r).lessons)
        self.assertEqual(no_invention("change", "这件我真记不清。"), "这件我真记不清。")

    def test_actual_study_and_recall(self):
        with temporary() as r:
            s = live(r, 365)
            rows = s.hobby_history()
            for question in (BETTER, FAIL, RETURN, "你试过把以前的改法用到新的作品里吗？"):
                cue = r.say(question)
                self.assertEqual(r.service.hub.last_decision.action, "practice_review")
                self.assertTrue(any(h["title"] in cue for h in rows), cue)
                self.assertTrue(r.service.hub.last_attention.uses_projects)
                if question == FAIL:
                    self.assertIn("没减少", cue)
                    self.assertNotIn("仍是 0 处", cue)
                if question == RETURN:
                    self.assertIn("搁下过", cue)
            self.assertNotIn("书房做的练习", r.say(BETTER, who="guest"))
            s = book(r)
            s.hobbies.quarantined = True
            self.assertIsNone(review(s.mind, BETTER, r.now, s))


if __name__ == "__main__":
    unittest.main()
