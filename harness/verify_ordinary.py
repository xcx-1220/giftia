"""只用虚构身份，走网页和本地共用的实际交付路径。"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from unittest import TestCase
from unittest.mock import patch

from giftia import ordinary as tiny
from giftia import phrasing
from giftia.provenance import turn_version
from giftia.rapport import SPLIT
from psyche_replay import OWNER
from role_service import Conflict
from twelfth_talk import EVERYDAY, PRESERVE, SETUP
from verify_origins import temporary


def send(r, text, reply="嗯。", **kw):
    r.now += timedelta(seconds=16)
    r.say(text, reply, **kw)
    return r.service.hub.last_reply_text


def move(r):
    return getattr(r.service.hub.last_shift, "kind", "")


class Before(TestCase):
    def test_unspecific_free_time_does_not_resume_shelved_commitment(self):
        from giftia.appraisal import perceive

        with temporary() as r:
            r.say("明天一起挑电影吧。", "好，明天一起。")
            send(r, "现在先不挑了。")
            for s in ("现在有空，随便聊一会。", "你现在有空吗？", "现在可以聊点别的。", "你现在方便么"):
                self.assertFalse(perceive(s, r.now).act, s)
                send(r, s)
                self.assertNotEqual(r.service.hub.last_decision.action, "resume", s)
            for s in ("现在有空，继续挑电影吧。", "接着刚才的。", "现在有空了。"):
                self.assertEqual(perceive(s, r.now).act, "resume", s)

    def test_same_utterance(self):
        for name, text, head, extra in EVERYDAY:
            for setup, before in SETUP.items():
                with self.subTest(name=name, setup=setup), temporary() as r:
                    r.say(*before)
                    result = send(r, text, head + extra)
                    if setup == "copy":
                        self.assertEqual(result, "“" + text + "”")
                        self.assertEqual(r.calls, 1)
                        self.assertTrue(r.service.hub.last_decision.text_only)
                    elif setup == "continue":
                        self.assertEqual(move(r), "hold")
                        self.assertFalse("？" in result or head in result)
                    else:
                        self.assertEqual(result, head)
        for name, text, original in PRESERVE:
            with self.subTest(name=name), temporary() as r:
                self.assertEqual(send(r, text, original), original)

    def test_full_story_and_question(self):
        with temporary() as r:
            r.say("我分四段讲，等我打完。", "嗯。")
            for i, start in enumerate(
                ("我早上去了动物园。", "门外有一条很长的队。", "队伍末尾有一把小红伞。"), 1
            ):
                self.assertNotIn("青蛙", send(r, start, "是只青蛙吧。"))
                self.assertEqual(move(r), "hold")
                self.assertEqual(len(r.service.hub.last_shift.sources), i * 2)
            reveal = "那这把伞也太守规矩了。"
            self.assertEqual(send(r, "结果伞底下只有一条狗。", reveal), reveal)
            self.assertEqual(move(r), "turn")
            send(r, "我发现了一只萤火虫。")
            self.assertNotEqual(move(r), "hold")
        for part in (
            "为什么叫它风筝？",
            "请把前一句翻译成英语。",
            "对了，我想换个话题。",
            "没讲完，先不聊了。",
            "现在轮到你说了。",
            "忘掉刚才的事。",
        ):
            with self.subTest(part=part), temporary() as r:
                r.say("我分三条讲。")
                send(r, "今天看见了一辆公交车。")
                send(r, part, "行。")
                self.assertNotEqual(move(r), "hold")
                send(r, "地上有一枚硬币。")
                self.assertNotEqual(move(r), "hold")

    def test_crossed_boundary(self):
        for intro in ("他说我分三段讲。", "要是我分三段讲。", "不让他分三条说。", "我不打算分三条说。"):
            with self.subTest(intro=intro), temporary() as r:
                r.say(intro)
                send(r, "我发现窗外多了个梯子。")
                self.assertNotEqual(move(r), "hold")
        with temporary() as r:
            r.say("先听我说完哈，我分三条讲。", "好。")
            send(r, "我昨天碰到一个人。", "嗯。", key="gap")
            r.service.retract(OWNER, "gap")
            r.restart()
            send(r, "手上拿着一张票。")
            self.assertNotEqual(move(r), "hold")
        with temporary() as r:
            r.say("我分三条发。", "好，我听着。")
            r.now += timedelta(minutes=12)
            send(r, "我到站了。")
            self.assertNotEqual(move(r), "hold")

    def test_no_stale_inflight(self):
        for intro in (SETUP["copy"], SETUP["continue"]):
            with self.subTest(intro=intro), temporary() as r:
                r.say(*intro)
                s = r.service
                with s.db.turn():
                    t = s.prepare(OWNER, "雨刚停。", "flight", s.binding(OWNER))
                    h = s.hub
                    ids = h.last_decision.sources or h.last_shift.sources
                    self.assertTrue(ids)
                    s.db.execute("UPDATE messages SET recalled = 1 WHERE id=?", (ids[0],))
                    self.assertNotEqual(turn_version(h), t.evidence_version)
                    with self.assertRaises(Conflict):
                        s.commit(t, OWNER, "flight", "hash", "不应送达")
                self.assertFalse(s.saved(OWNER, "flight"))

    def test_copy_once_and_stop(self):
        with temporary() as r:
            r.say("给我下一句加上书名号。", "好。")
            self.assertEqual(send(r, "乌云的秘密", key="format"), "《乌云的秘密》")
            self.assertEqual(r.calls, 1)
            got = r.service.chat(OWNER, "format", "乌云的秘密", r)
            self.assertEqual((got["reply"], r.calls), ("《乌云的秘密》", 1))
            self.assertEqual(send(r, "刚撒了一把种子。", "等它发芽。"), "等它发芽。")
            self.assertEqual(r.calls, 2)
        for text in (
            "不用了。",
            "对了，换个话题。",
            "帮我算一下三加五。",
            "我的口令我忘了。",
            "撤销这条。",
            "麻烦你回答我。",
            "先别加了。",
            "晚安。",
            "小王说「下一句」。",
            "谁有问题？",
            "打住，不发了。",
        ):
            with self.subTest(text=text), temporary() as r:
                r.say(*SETUP["copy"])
                send(r, text)
                self.assertNotEqual(r.service.hub.last_decision.action, "wrap_text")
        for mode in ("older", "declined", "quoted", "guest", "expired", "withdrawn", "off"):
            with self.subTest(mode=mode), temporary() as r:
                request, agree = SETUP["copy"]
                r.say(
                    ("有人说" if mode == "quoted" else "") + request,
                    "好，但是我没法按这个格式。" if mode == "declined" else agree,
                    key="start",
                )
                if mode == "older":
                    send(r, "对了，先问你一件事。")
                if mode == "withdrawn":
                    r.service.retract(OWNER, "start")
                if mode == "expired":
                    r.now += timedelta(minutes=15)
                if mode == "off":
                    h = r.service.hub
                    h.settings = replace(
                        h.settings, persona=replace(h.settings.persona, spoken_preferences=False)
                    )
                send(r, "雨停了。", who="visitor" if mode == "guest" else OWNER)
                self.assertNotEqual(r.service.hub.last_decision.action, "wrap_text")

    def test_not_every_arrival_is_good_news(self):
        with temporary() as r:
            send(r, "夹在我书里的票根掉出来了。", "那它落在哪儿了？")
            send(r, "掉到了另一页。", "那一页给它留了个座位。")
            self.assertEqual(move(r), "everyday")
            self.assertEqual(r.service.hub.last_shift.tone, "catch")
        with temporary() as r:
            send(r, "今天门外有辆三轮车。", "在哪儿？")
            send(r, "停在树下。", "有人的那棵吗？")
            send(r, "上面有一把小勺子。", "勺子搭了趟顺风车。")
            self.assertEqual(r.service.hub.last_shift.tone, "breath")

    def test_qualified_and_wrong_actor(self):
        for text, expected in (
            ("我不太想去。", "不太想去"),
            ("其实我没那么想去。", "没那么想去"),
            ("说真的，我不太想参加。", "不太想参加"),
            ("我有点不想去。", "有点不想去"),
            ("我室友不怎么想参加。", "你室友不怎么想参加"),
        ):
            with self.subTest(text=text), temporary() as r:
                r.say("我报名的社团排练了很久。", "辛苦啦。")
                got = send(r, text, "那就不参加。你都已经决定了。")
                self.assertIn(expected, got)
                self.assertNotIn("决定了", got)
        for ok in ("不用现在就决定。", "嗯，那先放一放。", "不太想去啊。", "你还没决定，我知道。"):
            with self.subTest(ok=ok), temporary() as r:
                self.assertEqual(send(r, "说真的，我不太想去。", ok), ok)
        for text in (
            "如果我不太想去呢？",
            "我不是不太想参加。",
            "我不太想去，但想看你。",
            "把“我不太想去”翻译一下。",
        ):
            self.assertIsNone(phrasing.meaning(text))

    def test_protected(self):
        t = (*SETUP["notice"], "街角的小狗穿了双鞋。")
        for s in (
            "这是左脚先跑吗？你猜它怎么走？",
            "你好呀。你看完有何感想？",
            "我喜欢这双。它穿几号的？",
            "歪歪的也好看。但是你怎么想？",
            "先别碰那只狗。它是不是受伤了？",
            "这小狗也穿鞋。主人买的是哪一双呀？",
            "先告诉你个数字。2。",
            "好好看的鞋。要是给它换个颜色呢？",
            "门口的小狗。你还觉得它在等人吗？",
            "亮蓝色的。原文是你觉得呢？",
            "它还会自己系鞋带。你觉得它会选左脚还是右脚？",
        ):
            self.assertEqual(tiny.keep_prefix(t, SPLIT.split(s)), s, s)
        with patch("giftia.ordinary.parameters", return_value=None):
            self.assertIsNone(tiny.keep_prefix(t, ["鞋挺好看的。", "还有呢？"]))


class Subject(TestCase):
    STORY = "今天我的同事和室友都到车站了，她带了两把伞。"

    def examples(self, r):
        from long_tenth import TARGETS
        from giftia.encounters import reaction

        a, b, c, _ = TARGETS["repair"]
        for when, thing in enumerate(("蓝莓", "豆浆", "红豆")):
            r.now += timedelta(days=2)
            send(r, a.format(m=thing), b)
            self.assertEqual(reaction(c), ("repair", 1))
            send(r, c, "嗯。", key=f"ok{when}")
        r.now += timedelta(days=1)
        r.restart()

    def test_ask_only_when_context_supports_it(self):
        with temporary() as r:
            reply = send(r, self.STORY, "你同事可真周到。")
            self.assertNotIn("同事", reply)
            self.assertEqual(r.service.hub.last_decision.action, "open_subject")
            self.examples(r)
            output = send(r, self.STORY, "你室友肯定是特意给你带的。")
            d = r.service.hub.last_decision
            self.assertEqual(d.action, "check_subject")
            self.assertTrue(d.sources and d.text_only)
            self.assertIn("同事", output)
            self.assertIn("室友", output)
            self.assertIn("？", output)
            self.assertNotIn("肯定", output)
            self.assertEqual(send(r, self.STORY, "伞总算派上用场了。"), "伞总算派上用场了。")
            self.assertEqual(r.service.hub.last_decision.action, "open_subject")
            for k in range(3):
                r.service.retract(OWNER, f"ok{k}")
            r.now += timedelta(days=1)
            r.restart()
            send(r, self.STORY)
            self.assertEqual(r.service.hub.last_decision.action, "open_subject")

    def test_nobody_asked_to_be_interrupted(self):
        with temporary() as r:
            self.examples(r)
            for t in (
                "我的堂妹和哥哥都来了，她把围巾送给我了。",
                "我同事和室友是同一个人，她穿绿色的衣服。",
                "室友说今天我的同事和室友都去玩了，她也想去。",
                "今天我同事和室友都到了，她摔倒了。",
                "同事和室友都到了，她们带了气球。",
                "同事和室友都到了，她还没来，怎么回事？",
                "同事和室友都回来了，她让你别问。",
                "请翻译" + self.STORY,
            ):
                send(r, t)
                self.assertFalse(r.service.hub.last_decision.people, t)
            r.now += timedelta(days=1)
            send(r, SETUP["continue"][0], "嗯。")
            send(r, self.STORY)
            self.assertFalse(r.service.hub.last_decision.people)
            self.assertEqual(move(r), "hold")
