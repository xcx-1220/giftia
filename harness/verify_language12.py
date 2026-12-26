"""回归用的都是虚构内容，不连接模型或正式服务。"""

from unittest import TestCase
from unittest.mock import patch

from giftia.ordinary import grounded
from giftia.rapport import SPLIT
from verify_ordinary import send, temporary


class Everyday(TestCase):
    def test_avoid_forcing_an_explanation_or_claiming_sight(self):
        for text, raw, expected in (
            ("朗读课又开课了，我没报名。", "又开班啦。你是讨厌早起，还是嫌远？", "又开班啦。"),
            ("社团排了两周，我没上台。", "排了两周却没上台，中间是出了什么岔子吗。", "嗯，我听着呢。"),
            ("剪纸班开课了，我没报名。", "嗯，那你是打算先看看再说，还是已经不太想去了。", "嗯，我听着呢。"),
            ("码头上有把长桨靠着一把小桨。", "大的有划痕，小的边上还有毛边。看着像在排队。", "我想象了一下，像在排队。"),
            ("码头上有把带划痕的长桨。", "上头还有划痕。看着像旧船上的。", "上头还有划痕。看着像旧船上的。"),
            ("我刚看见了一栋歪房子。", "歪的？是屋顶斜了吗？你还在那里吗？", "歪的？是屋顶斜了吗？"),
        ):
            with self.subTest(text=text), temporary() as r:
                self.assertEqual(send(r, text, raw), expected)

    def test_a_specific_next_question_and_a_warning_survive(self):
        with temporary() as r:
            r.say("我陪姑姑去上舞蹈课了。", "你也跟着学啦？")
            line = "我在门边看，老师一喊换舞伴，我姑就把我拉进去了。"
            reply = "站门边也没躲过去。她拉你进去的时候，来得及教你先迈哪只脚吗？"
            self.assertEqual(send(r, line, reply), reply)
        for tail in ("看着脚下，千万别滑倒。", "一定要把火关了。", "是你自己做的吧？"):
            with temporary() as r:
                text = "厨房里放了两张小方凳。"
                raw = "比那把高的好坐些。" + tail
                self.assertEqual(send(r, text, raw), raw)

    def test_observation_vs_genuine_question(self):
        for line in ("长凳上摆了一排小风车。", "屋顶边多了一只小鸭子。", "屏幕里挂着一幅横画。"):
            for tail in ("这件事给了你怎样的启发？", "风一吹会一起转吗？"):
                with self.subTest(text=line, tail=tail), temporary() as r:
                    r.say("散步回来了。", "路上好玩吗？")
                    head = "倒是比昨天热闹了。"
                    raw = head + tail
                    self.assertEqual(send(r, line, raw), head if "启发" in tail else raw)

    def test_return_and_outcome(self):
        examples = (
            ("我刚从车站回来。", "车站？是去送人还是接人呀。", "回来啦。"),
            ("我刚从球场回来。", "你刚是去看球还是去跑步？", "回来啦。"),
            ("社团排了两周，我没上台。", "两周排下来，最后没轮到你上台……", "嗯，我听着呢。"),
            ("合唱团去海边了，我没参加。", "你是落选了吧？", "嗯，我听着呢。"),
        )
        for text, raw, expected in examples:
            with self.subTest(text=text), temporary() as r:
                self.assertEqual(send(r, text, raw), expected)
                self.assertEqual(r.calls, 1)

    def test_return_keeps_genuine_opening_or_context(self):
        for text, raw in (
            ("我刚从医院回来。", "你还好吗？"),
            ("我刚从车站回来。", "回来啦。路上顺利吗？"),
            ("我刚从体育馆回来。", "我也想活动一下。"),
            ("我刚从车站回来。", "明天是去学习还是去郊游？"),
            ("我没上台，因为压根没轮到我。", "没轮到你啊。"),
            ("我有点失望，最后我没上场。", "嗯，没轮到你上场，确实遗憾。"),
            ("社团排了两周，我没上台。", "那两周排的什么呀？"),
            ("小钟写信说我没参加。", "你没参加是因为没机会吗？"),
        ):
            with self.subTest(line=text), temporary() as r:
                self.assertEqual(send(r, text, raw), raw)
        before = ("等会儿去接人。", "好。", "我刚从车站回来。")
        raw = "是去送人还是接人呀？"
        self.assertEqual(grounded(before, raw, "returning"), raw)
        with temporary() as r:
            r.say("要去上台表演，没能轮到我。", "嗯。")
            self.assertEqual(send(r, "我没上台。", "没轮到你啊。"), "没轮到你啊。")

    def test_no_change_to_requests_even_if_they_contain_a_scene(self):
        for line, raw in (
            ("把这段话原样发回来：天台上放了个花盆。这件事给你什么启发？", "天台上放了个花盆。这件事给你什么启发？"),
            ("电车上多了一名乘客，帮我续写一句。", "多了一道影子。你觉得这件事说明了什么？"),
            ("我刚从海边回来，想听听你对旅行的看法。", "我会先在岸边走一走。你觉得呢？"),
            ("这是句台词「路旁摆了一排圆凳」。", "这句挺有意思的。你怎么评价这件事？"),
        ):
            with self.subTest(line=line), temporary() as r:
                output = send(r, line, raw)
                self.assertEqual(output, raw)
        from giftia.ordinary import keep_prefix
        pair = ("我给你讲个笑话。", "嗯。", "大堂里多了一个钟。")
        for phrase in (
            "你怎么评价这个钟的音色？", "还有什么歌我能跟着哼呢？", "你平时玩什么游戏呀？",
            "你平时也这么系吗？", "你平时用的也是棉线吗？", "这说明你快到家了。",
            "我就想知道你平时怎么剪出来的。", "这个图案有什么意义吗？", "粉红那颗一定是你最喜欢的吧？",
            "门口那块牌子上是什么标志？", "记得先关火呀。", "手摸上去会烫吗？",
        ):
            raw = "我想站在旁边听。" + phrase
            self.assertEqual(keep_prefix(pair, SPLIT.split(raw)), raw)
        with patch("giftia.ordinary.parameters", return_value=None):
            self.assertIsNone(keep_prefix(pair, ["这个钟是圆的。", "你怎么解读这件事？"]))
