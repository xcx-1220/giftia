"""相似经历和自我变化的边界。仅用隔离数据库和合成对话，发问本身不充当倾向证据。"""
from datetime import timedelta
import unittest

from giftia.appraisal import perceive
from giftia.continuity import asks_about_other, connect, movement
from life_paths import PROBES
from verify_eighth import observe
from verify_growth import book
from verify_origins import temporary


class Continuity(unittest.TestCase):
    def test_recommendations_are_not_recollections(self):
        for question in ("有没有类似的书推荐？", "你有没有类似的建议？"):
            with self.subTest(question=question), temporary() as r:
                focus = r.say(question)
                self.assertNotEqual(r.service.hub.last_decision.action, "missing_link")
                self.assertNotIn("想不起两次", focus)
        with temporary() as r:
            observe(r, "B", n=4, gap=8)
            m = book(r).mind
            for question in ("有没有类似的书推荐？", "你有没有类似的建议？", "哪两次实验结果接近？",
                             "能把这两个词联系起来吗？", "这两本书有什么相像的地方？", "我的猫以前也这样吗？",
                             "以前也有过这种天气吗？", "有没有类似经历的书可以推荐？", "有没有类似的聊天软件？",
                             "你觉得我有没有类似的经历？", "他以前也这样吗？", "这首曲子让你想起哪本书？"):
                with self.subTest(question=question):
                    self.assertIsNone(connect(m, question, perceive(question, r.now), r.now))

    def test_the_person_asking_and_the_person_changing(self):
        with temporary() as r:
            observe(r, "B")
            m = book(r).mind
            for question in ("你觉得我的说话习惯有什么变化？", "我最近说话的习惯跟以前有什么不同吗？",
                             "最近我说话的习惯跟以前一样吗？", "你觉得我比以前更敢说真话了吗？",
                             "你觉得我最近说话的习惯跟以前有什么不同吗？", "你能不能分析下我的性格有什么变化？",
                             "你觉得我最近跟朋友相处有什么不同吗？", "你觉得他的说话习惯变了吗？",
                             "她最近说话的习惯和以前一样吗？", "你觉得小林的性格和以前有什么不同？",
                             "我跟你说话的习惯变了吗？", "你觉得今天我穿的这件衣服好看吗？"):
                with self.subTest(question=question):
                    self.assertIsNone(movement(m, question, r.now))
                    self.assertTrue(asks_about_other(question))
                    h = r.service.hub
                    h._prepare(question, mark=False, private_chat_only=True)
                    self.assertNotIn(h.last_decision.action, {"tendency", "revision", "contrast", "hesitation"})
                    self.assertFalse(h.last_decision.action.startswith("angle_"))
            for question in (PROBES[3], "你觉得自己最近变了么？", "你最近和我说话的习惯变了吗？",
                             "汐音，你最近的写作习惯有什么变化？", "我觉得你最近说话的习惯和以前不一样了。"):
                with self.subTest(question=question):
                    self.assertFalse(asks_about_other(question))
                    result = movement(m, question, r.now)
                    self.assertEqual(result.action, "tendency")
                    self.assertIn("画面", result.cue)
                    self.assertTrue(result.sources)
            r.say(PROBES[3])
            self.assertEqual(r.service.hub.last_decision.action, "tendency")

    def test_hesitation_then_honest_disagreement(self):
        with temporary() as r:
            observe(r, "D", n=2, start=1)
            question = "你最近是不是总在回避说出自己的看法？"
            early = movement(book(r).mind, question, r.now)
            self.assertEqual(early.action, "hesitation")
            self.assertIsNone(movement(book(r).mind, "你觉得我最近是不是总在回避说出自己的看法？", r.now))
            r.now += timedelta(days=8)
            observe(r, "D", n=3, start=34)
            later = movement(book(r).mind, question, r.now)
            self.assertEqual(later.action, "contrast")
            self.assertTrue(set(early.sources) < set(later.sources))

    def test_real_dates_and_missing_evidence(self):
        direct = "你还记得咱们也有过这种时候吗？"
        event = "说到写作，让你想起以前什么类似的经历？"
        with temporary() as r:
            self.assertEqual(connect(book(r).mind, direct, perceive(direct, r.now), r.now).action, "missing_link")
            observe(r, "B", n=2, gap=22)
            m = book(r).mind
            for question in (direct, event, "你能把这两次写作经历联系起来吗？", "我们以前也有过类似的经历吗？"):
                with self.subTest(question=question):
                    result = connect(m, question, perceive(question, r.now), r.now)
                    self.assertEqual(result.action, "connection")
                    self.assertEqual(len(set(result.sources)), 4)
            r.now += timedelta(days=4)
            self.assertIn("只剩共同点", r.say(event))
            self.assertEqual(r.service.hub.last_decision.action, "outline")
            exact = "说到写作，让你想起去年几号的类似经历？"
            self.assertIsNone(connect(m, exact, perceive(exact, r.now), r.now))
            r.now += timedelta(days=210)
            self.assertEqual(connect(m, event, perceive(event, r.now), r.now).action, "missing_link")


if __name__ == "__main__":
    unittest.main()
