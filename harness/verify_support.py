"""同一句话，不同的相处经历。只用合成身份与实际送达的脚本回复。"""
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from psyche_replay import Replay, OWNER, START
from giftia.appraisal import perceive
from giftia.support import observe


NERVOUS = "明天要答辩，我有点紧张。"
OTHER = "下午要做产品演示，我好紧张。"
STEP = "我们先试着说一句开场白，别的先放一放。"
POSITIVE = "刚刚你陪我拆成一小步，我就没那么慌了。"
NEGATIVE = "你刚才这么说反而让我更有压力了。"
LISTEN = "我听着呢。你慢慢说。"
APPROVE = "你刚才安静听我说完，我好受多了。"
WHY = "你怎么知道我紧张的时候这样陪我会好受点？"


class Company(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.r = Replay(Path(folder.name))
        self.addCleanup(self.r.close)

    def decision(self):
        return self.r.service.hub.last_decision

    def teach(self, opening=NERVOUS, reply=STEP, feedback=POSITIVE, *, gap=1, days=1):
        self.r.say(opening, reply)
        self.r.now += timedelta(minutes=gap)
        self.r.say(feedback)
        self.r.now += timedelta(days=days)
        return self.decision().action

    def test_two_real_days(self):
        self.teach(days=0)
        self.teach()
        self.assertNotIn("缩成一个", self.r.say(OTHER))
        self.assertEqual(self.teach(), "received")
        self.r.restart()
        self.assertIn("缩成一个", self.r.say(OTHER, STEP))
        self.assertEqual(self.decision().action, "familiar")
        self.assertEqual(len(set(self.decision().sources)), 6)
        self.assertNotIn("缩成一个", self.r.say("我一想到要当众说话，还是紧张。"))
        self.assertIn("不同日子", self.r.say(WHY))
        self.assertNotIn("缩成一个", self.r.say("我刚收到的拒信，心里好难过。"))
        self.r.now += timedelta(days=91)
        self.assertNotIn("缩成一个", self.r.say(OTHER))

    def test_negative_and_relearn(self):
        self.teach()
        self.teach()
        self.r.say(OTHER, STEP)
        self.assertEqual(self.decision().action, "familiar")
        self.assertIn("不辩解", self.r.say(NEGATIVE))
        self.assertEqual(self.decision().action, "adjust")
        self.r.restart()
        self.r.now += timedelta(days=1)
        self.assertNotIn("缩成一个", self.r.say(OTHER))
        self.teach(reply=LISTEN, feedback=APPROVE)
        self.teach(reply=LISTEN, feedback=APPROVE)
        self.assertIn("留点空白", self.r.say(OTHER))

    def test_retract_either_turn(self):
        self.teach()
        self.teach()
        self.r.service.retract(OWNER, "1")
        self.r.restart()
        self.assertNotIn("缩成一个", self.r.say(OTHER))
        # 网页从撤回处截断可用上下文，须重新得到两个不同日子的反馈。
        self.teach()
        self.teach()
        feedback_id = str(self.r.serial)
        self.assertIn("缩成一个", self.r.say(OTHER))
        self.r.service.retract(OWNER, feedback_id)
        self.r.restart()
        self.assertNotIn("缩成一个", self.r.say(OTHER))

    def test_current_request_and_prior_instruction(self):
        self.teach()
        self.teach()
        for text in ("我紧张，但今天请先听我说完。", "帮我写个开场白，我有点紧张。", "我今天不紧张。",
                     "他明天要答辩，现在挺紧张的。", "我有点紧张，别给建议。", "你呢，你容易紧张吗？"):
            self.assertNotIn("缩成一个", self.r.say(text), text)
        self.r.say("以后别急着给建议。")
        self.r.restart()
        self.assertNotIn("缩成一个", self.r.say(OTHER))
        self.r.say("以后你也可以给我建议。")
        self.assertIn("缩成一个", self.r.say(OTHER))
        self.assertNotIn("缩成一个", self.r.say(OTHER, who="visitor"))

    def test_no_implied_feedback(self):
        self.teach()
        for reply, feedback, gap in ((STEP, "谢谢。", 1), (STEP, "嗯。", 1), (LISTEN, POSITIVE, 1),
                                     (STEP, "朋友说你刚才这样他好受多了。", 1), (STEP, POSITIVE, 21),
                                     ("你要我做什么？", POSITIVE, 1), (STEP, "你刚才这么说真的有用吗？", 1),
                                     (STEP, "翻译一下“你刚才这样说我轻松多了”。", 1)):
            self.teach(reply=reply, feedback=feedback, gap=gap)
            self.assertNotIn("缩成一个", self.r.say(OTHER), feedback)

    def test_clear_and_switch(self):
        self.teach()
        self.teach()
        self.r.say("以后别再照以前那样安慰我了。")
        self.r.restart()
        self.assertNotIn("缩成一个", self.r.say(OTHER))
        self.teach()
        self.teach()
        self.r.service.bind("another-partner")
        self.assertNotIn("缩成一个", self.r.say(OTHER, who="another-partner"))

    def test_various_situations(self):
        for message, reply, expected in (
            ("老板把同事的错算我头上，太不公平了。", "明明是两个人分工，这样算确实不公平。", "stand"),
            ("我今天通过了！", "你坚持那么久，最后那一下真的做到了！", "effort"),
            ("上次那个岗位我落选了。", LISTEN, "space"),
            ("我今天特别累。", LISTEN, "space"),
            ("我今天特别累。", STEP, ""),
            ("你猜明天会怎么样？", STEP, ""),
            ("我明天答辩有点紧张。", "我听着呢。你应该马上开始练。", ""),
        ):
            self.assertEqual(observe(message, reply, perceive(message, START)).way, expected, message)


if __name__ == "__main__":
    unittest.main()
