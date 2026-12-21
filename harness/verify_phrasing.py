"""不接外部模型。重点找原本说对、说反、替别人决定，以及不该学的共同偏好。"""

import unittest
from datetime import timedelta
from types import SimpleNamespace

from verify_eleventh import MUSIC, book, decision, learn_music, listen, music
from verify_origins import temporary

from giftia import phrasing as p
from giftia import together as t
from giftia.provenance import anchors
from giftia.psyche import Decision


class Meaning(unittest.TestCase):
    def test_only_unambiguous_complete_corrections(self):
        for line in (
            "要是我说开玩笑的，其实我想去。",
            "转述：开玩笑的，我挺想去。",
            "我没说过，其实我想去。",
            "我开玩笑的，我其实想参加吗？",
            "我不是不想去",
            "其实我想参加，他不想。",
            "其实，我想参加但没空。",
            "其实，我想参加的是下周的演出。",
            "其实我真的",
            "开玩笑的，其实我不想去，别替我报名。",
            "我刚才说的“其实我想去”是台词。",
        ):
            self.assertIsNone(p.meaning(line), line)
        for line in (
            "开玩笑的，我挺想参加。",
            "哈哈开玩笑的我其实挺想参加",
            "逗你的，我确实挺想参加。",
            "说真的，我还是挺想参加。",
        ):
            self.assertEqual(p.meaning(line), p.Meaning("", "挺", "想参加"), line)
        self.assertTrue(p.meaning("其实我不想去").negative)

    def test_speaker_degree_direction(self):
        f = p.meaning("说真的，我不太想参加。")
        self.assertTrue(p.was_wrong(f, "你还挺想参加的吧。"))
        self.assertFalse(p.was_wrong(f, "你是不太想参加吗？"))
        self.assertEqual(f.check("是不太想参加啊。"), 1)
        self.assertEqual(f.check("是你朋友不想参加啊。"), -1)
        self.assertFalse(f.check("我以为你不想参加。"))
        self.assertFalse(f.check("我也不太想参加。"))
        self.assertFalse(p.was_wrong(p.meaning("说真的，我挺想参加。"), "你还挺想参加的吧。"))
        f = p.meaning("逗你的，其实是我室友想参加。")
        self.assertEqual(f.check("哦，是你室友想参加啊。"), 1)
        for bad in ("哦，你想参加。", "你同学想参加。", "你室友不想参加。"):
            self.assertEqual(f.check(bad), -1, bad)
        self.assertFalse(f.check("挺想参加啊。"))

    def test_delivery_keeps_good_model_lines(self):
        t = ("听说剧团要试演。", "你还挺想参加的吧。", "说真的，我不太想参加。")
        f = p.meaning(t[2])
        for line in ("是我听岔了，你说的是不太想参加。", "啊，我刚才听反了。", "演出的服装倒是很有意思。"):
            self.assertIsNone(p.correction(f, t, line, was_mistake=True, evasive=False))
        bad = "我一听就知道你肯定想参加。"
        got = p.correction(f, t, bad, was_mistake=True, evasive=False)
        self.assertIn("不太想参加", got)
        self.assertTrue(p.OWN_FAULT.search(got))
        t = (*t[:2], "开玩笑的，是我室友想参加。")
        f = p.meaning(t[2])
        for line in (
            "你肯定想参加的。",
            "你室友想参加。那他练了两个月也挺不容易的。",
            "你室友想参加。上次没选上确实不好受。",
        ):
            got = p.correction(f, t, line, was_mistake=True, evasive=False)
            self.assertEqual(f.check(got), 1)
            self.assertNotRegex(got, "个月|上次|没选上|肯定")
        got = p.correction(f, t, "哦，是你室友想参加。我听反了。让他自己来找我。", was_mistake=True, evasive=False)
        self.assertEqual(got, "哦，是你室友想参加。我听反了。")

    def test_no_stealing_the_task_or_experience(self):
        for line in ("请你翻译这两句话。", "周三上午 10 点去开会。", "你再问我一句。", "记得别迟到。"):
            self.assertIsNone(p.trim("plain", ("开始", "后面呢？", line), ["天还挺早。", "你呢？"]))
        b = SimpleNamespace(kind="plain")
        good = "我也常这样，舍不得的先留着。"
        self.assertEqual(p.everyday("故事里最后一口汤。", good, b), good)
        self.assertEqual(p.everyday("最后一口汤。", good, b), "换成我大概也会这样，舍不得的先留着。")
        self.assertEqual(p.everyday("最后一口汤。", good, None), good)


class Orders(unittest.TestCase):
    def test_turn_in_the_other_direction_not_backwards(self):
        first = Decision("once_other_way", order=("music", 1))
        self.assertTrue(first.text_only)
        for good in (
            "我想先听开头四小节，停一停，再决定要不要往下。",
            "先别起名字。我想从头四小节听起。",
            "不如先听四小节，后面再说。",
        ):
            self.assertEqual(t.deliver(first, good), good)
        for bad in (
            "我不要听头四小节。",
            "我已经播放了四小节。",
            "我们先听整首，再放一遍。",
            "那就先听第四小节，再往前。听完四小节停一停。",
            "你想怎么换？",
        ):
            fixed = t.deliver(first, bad)
            self.assertNotEqual(fixed, bad)
            self.assertEqual(t.order("music", fixed), 1)
        last = "我想先听开头四小节，听完再聊。"
        self.assertEqual(t.deliver(first, "一口气听完整首吗？" + last), last)
        self.assertEqual(t.deliver(Decision(), "请听完第四小节。"), "请听完第四小节。")
        self.assertEqual(t.order("music", "从第四小节开始。"), 0)
        self.assertFalse(t.relevant("这首诗怎么读？"))
        self.assertTrue(t.relevant("吉他曲子怎么听？"))

    def test_withdrawal_finds_the_actual_feedback(self):
        with temporary() as r:
            learn_music(r)
            r.say(MUSIC, "要不先听四小节。")
            r.say("我收回刚才那条评价。")
            r.restart()
            self.assertIsNone(music(r))
        with temporary() as r:
            learn_music(r)
            r.say("今天写什么？", "我有一句初稿，先给你看。")
            r.say("我喜欢你让我看没写完的草稿。")
            r.say("我收回刚才那条评价。")
            r.restart()
            self.assertEqual(music(r).side, 1)
            r.say("我不喜欢先听整首。")
            self.assertEqual(music(r).side, 1)
            r.say("我不喜欢先听四小节。")
            r.restart()
            self.assertIsNone(music(r))

    def test_courtesy_pause_and_new_context(self):
        with temporary() as r:
            listen(r, "海底")
            r.now += timedelta(days=1)
            listen(r, "木叶", reaction="好，就这样吧。")
            self.assertIsNone(music(r))
            r.now += timedelta(days=1)
            listen(r, "薄冰")
            self.assertEqual(music(r).side, 1)
            self.assertFalse(decision(r, "这首诗你觉得怎么读？").order)
            self.assertFalse(decision(r, "反过来吧。").order)
            chosen = decision(r, MUSIC)
            self.assertEqual(chosen.order, ("music", 1))
            r.now += timedelta(hours=3)
            self.assertFalse(decision(r, "今天反过来吧。").order)
            s = book(r).journal.state
            s.store.state_set("formation:v1:" + s.key, "off")
            r.say("以后别再先听四小节了。")
            s.store.state_set("formation:v1:" + s.key, "on")
            r.restart()
            self.assertIsNone(music(r))
            self.assertLessEqual(len(anchors(book(r).journal.state, "together")), 112)


if __name__ == "__main__":
    unittest.main()
