"""十一阶段。只用临时搭档、临时时钟及自行写的文本，不需要模型、线上数据库或网络。"""

import unittest
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace

from psyche_replay import OPENING, OWNER, START
from role_service import Conflict
from verify_growth import book
from verify_origins import temporary

from giftia import self_image
from giftia.lifespan import season
from giftia.provenance import anchors, turn_version


def listen(r, title, side=1, reaction="", *, who=OWNER):
    r.say("这首" + title + "的曲子怎么听？", "我想先听四小节。" if side == 1 else "我想先听整首。")
    r.now += timedelta(minutes=2)
    r.say(reaction or ("就这么听，我喜欢先听四小节。" if side == 1 else "就这么定了，先听整首。"), who=who)
    r.now += timedelta(minutes=1)


def learn_music(r, side=1, *, second="海港"):
    listen(r, "山洞", side)
    r.now += timedelta(days=1)
    listen(r, second, side)
    r.restart()


def decision(r, q):
    r.say(q)
    return r.service.hub.last_decision


def music(r):
    return book(r).mind.later.customs.get("music")


MUSIC = "新曲子叫天外来信，怎么听？"


class LocalCustoms(unittest.TestCase):
    def test_two_lives_and_exception(self):
        for side, usual, reverse in [(1, "四小节", "整首"), (-1, "整首", "四小节")]:
            with self.subTest(side=side), temporary() as r:
                learn_music(r, side)
                self.assertEqual(music(r).days, 2)
                self.assertIn(usual, decision(r, MUSIC).cue)
                self.assertIn(reverse, decision(r, "今天反过来吧。").cue)
                self.assertEqual(music(r).side, side)
                self.assertIn(usual, decision(r, MUSIC).cue)
                for q in (
                    "这篇文章怎么读？",
                    "新曲怎么听，先听整首吧。",
                    "我在忙，音乐你自己看着办。",
                    "帮我写一首关于音乐的诗。",
                    "我没带耳机，这首音乐怎么听？",
                    "室友说这首新曲怎么听？",
                    "请解释一下四小节的含义。",
                    "曲子的事算了，我想静静。",
                ):
                    self.assertNotEqual(decision(r, q).action, "familiar_way", q)

    def test_distinguish_friendly_echo_and_mutual_choice(self):
        for case in (
            "first",
            "same_day",
            "repeat",
            "thanks",
            "other",
            "interrupted",
            "joke",
            "late",
            "wrong",
            "wish",
        ):
            with self.subTest(case=case), temporary() as r:
                listen(r, "雨线")
                if case != "same_day":
                    r.now += timedelta(days=1)
                if case != "first":
                    r.say(
                        "这首雨线的曲子怎么听？" if case == "repeat" else "这首新曲子怎么听？", "要不先听四小节？"
                    )
                    if case == "interrupted":
                        r.say("我离开一下。")
                    if case == "late":
                        r.now += timedelta(hours=2)
                    r.say(
                        {
                            "thanks": "谢谢。",
                            "joke": "开玩笑的，喜欢这样。",
                            "wrong": "我想先听整首。",
                            "wish": "我想买个面包。",
                        }.get(case, "我喜欢先听四小节。"),
                        who="other" if case == "other" else OWNER,
                    )
                self.assertIsNone(music(r))

    def test_remove_at_the_root(self):
        for case in (
            "propose",
            "endorse",
            "retract",
            "edit",
            "reject",
            "reset",
            "disable",
            "owner",
            "age",
            "hide",
        ):
            with self.subTest(case=case), temporary() as r:
                learn_music(r)
                ids = music(r).pairs
                s = book(r)
                if case in ("propose", "endorse"):
                    r.service.retract(OWNER, "3" if case == "propose" else "4")
                elif case == "edit":
                    r.service.db.execute("UPDATE messages SET content='改过' WHERE id=?", (ids[-1],))
                elif case == "hide":
                    r.service.db.execute("UPDATE messages SET recalled=1 WHERE id=?", (ids[-3],))
                elif case == "reject":
                    r.say("以后别再先听四小节了。")
                elif case == "reset":
                    r.say("忘掉我们的相处习惯。")
                    self.assertFalse(anchors(s.journal.state, "together"))
                elif case == "owner":
                    r.service.hub.set_handler_id("later", local=True)
                    self.assertFalse(r.service.hub.studio("later").mind.later.customs)
                    continue
                elif case == "age":
                    r.now += timedelta(days=91)
                elif case == "retract":
                    r.say("我收回刚才那条评价。")
                elif case == "disable":
                    s.journal.store.state_set("formation:v1:" + s.journal.state.key, "off")
                r.restart()
                self.assertIsNone(music(r))

    def test_current_choice_and_permission_recheck(self):
        with temporary() as r:
            learn_music(r)
            r.say("今天先不听四小节。")
            self.assertIsNone(music(r))
            r.now += timedelta(days=1)
            self.assertTrue(music(r))
            srv = r.service
            with srv.db.turn():
                pending = srv.prepare(OWNER, MUSIC, "stop", srv.binding(OWNER))
                self.assertEqual(srv.hub.last_decision.action, "familiar_way")
                state = srv.hub.conversation_state()
                state.store.state_set("anchor:v1:together:" + state.key, "[]")
                self.assertNotEqual(turn_version(srv.hub), pending.evidence_version)
                with self.assertRaises(Conflict):
                    srv.commit(pending, OWNER, "stop", "fake", "就这么听。")

    def test_multi_domain(self):
        for surface, offered, reply, unseen, topic in [
            ("读书", "我想先读一小段。", "我也喜欢先读一小段。", "这篇文章，怎么读？", "reading"),
            ("草稿", "那就先各自选。", "我也喜欢先各自选。", "两版新稿，先看哪一个？你定吧。", "draft"),
            ("接龙", "要不我先来？", "我赞成你先来。", "这轮故事接龙谁先来？", "play"),
        ]:
            with self.subTest(topic=topic), temporary() as r:
                for material in ("秋风", "潮湿"):
                    r.say(material + "这个题材，" + surface + "怎么来？", offered)
                    r.say(reply)
                    r.now += timedelta(days=1)
                self.assertIn(topic, book(r).mind.later.customs)
                self.assertEqual(decision(r, unseen).action, "familiar_way")
                self.assertNotEqual(decision(r, MUSIC).action, "familiar_way")


def appointment(r, branch):
    if branch != "none":
        r.say(*OPENING[0])
    if branch == "arrive":
        r.now = r.now.replace(hour=20)
        r.say("我来啦，挑电影。", "从这两部挑吧。")
    elif branch == "cancel":
        r.now += timedelta(hours=3)
        r.say("我们今晚挑电影的约定取消吧。", "嗯。")
    r.now = START + timedelta(hours=9)
    if branch in ("explain", "none"):
        r.say("我昨晚临时有事没赶上。", "嗯，你先歇一歇。")
    r.restart()


class Afterglow(unittest.TestCase):
    def test_five_branches(self):
        for branch in ("arrive", "cancel", "explain", "elapsed", "none"):
            with self.subTest(branch=branch), temporary() as r:
                appointment(r, branch)
                m = book(r).mind
                flags = m.feelings_at(r.now)
                self.assertEqual("失落" in flags, branch == "elapsed")
                self.assertEqual("担心" in flags, branch == "elapsed")
                self.assertEqual("遗憾" in flags, branch == "explain")
                if branch == "explain":
                    self.assertIn("安心", flags)
                    self.assertEqual(decision(r, "你现在的心情怎么样？").action, "lingering")
                    self.assertNotIn("电影", decision(r, "说说你觉得米饭怎么煮好吃？").cue)
                if branch == "arrive":
                    self.assertEqual(m.wishes["film"].status, "started")
                    self.assertNotIn("film", m.growth.reflections)
                self.assertIsNone(m.confidence("信任"))
                r.now += timedelta(days=4)
                self.assertFalse(set(book(r).mind.feelings_at(r.now)) & {"担心", "遗憾", "期待", "失落"})
                self.assertNotIn("电影", decision(r, "我带了两张明信片。").cue)

    def test_what_was_praised(self):
        for text, specific in (
            ("我真的很喜欢你刚才写的那一句，好有意思！", True),
            ("朋友说她特别喜欢你刚才写的那一句。", False),
            ("谢谢啦。", False),
            ("不是很喜欢你写的那一句。", False),
            ("你觉得你的开头写得特别好吗？", False),
        ):
            with self.subTest(line=text), temporary() as r:
                r.say("有想给我看看的吗？", "我写了一个开头，还是草稿，给你看。走廊里躲着一架空琴。")
                r.say(text, "嗯。")
                r.restart()
                flags = book(r).mind.feelings_at(r.now)
                self.assertEqual("自豪" in flags, specific)
                if specific:
                    self.assertTrue({"羞涩", "自豪", "愉悦"} <= flags.keys())
                    self.assertEqual(decision(r, "你现在的心情怎么样？").action, "lingering")
                    r.now += timedelta(hours=2)
                    self.assertEqual(decision(r, "开个头吧。").action, "show_line")
                    r.service.retract(OWNER, "1")
                    self.assertNotIn("自豪", book(r).mind.feelings_at(r.now))

    def test_own_error_is_not_resolution(self):
        with temporary() as r:
            r.say("你刚才听错了，我其实不想去。", "我刚才听错了。原来是不想。")
            r.say("我还没说完。", "嗯。")
            before = book(r).mind
            self.assertTrue(before.pending_repair)
            self.assertTrue({"愧疚", "顾虑"} <= before.feelings_at(r.now).keys())
            self.assertIsNone(before.confidence("修复"))
            r.say("这次你听对了。", "嗯。")
            m = book(r).mind
            self.assertFalse(m.pending_repair)
            self.assertEqual(m.confidence("修复"), 1)
            self.assertFalse({"愧疚", "顾虑"}.intersection(m.feelings_at(r.now)))


def action(i, motif="voice", side=-1, *, field="reading", kind="book", act="again", day=None, key=None):
    return dict(
        domain=field,
        action=act,
        kind=kind,
        token=str(i),
        key=key or str(i),
        motif=motif,
        joint=False,
        at=(START + timedelta(days=i if day is None else day)).isoformat(),
        sources=[i],
        direction=side,
        lean=side,
    )


def table(rows):
    return SimpleNamespace(
        mind=SimpleNamespace(character=SimpleNamespace(active=True)), links=True, living_history=lambda: rows
    )


class SeeingSelf(unittest.TestCase):
    def test_my_actions_not_the_authors_position(self):
        now = START + timedelta(days=6)
        s = table([action(1), action(2)])
        self.assertEqual(self_image.next_trial(s, now), "voice")
        self.assertIn("也许", self_image.about(s, "你最近变了什么？", now).cue)
        s.living_history().append(action(3, side=1, act="read"))
        self.assertFalse(self_image.next_trial(s, now))
        self.assertFalse(self_image.hypotheses(s, now)[0].contrary)
        s.living_history().append(action(4, side=1))
        view = self_image.about(s, "你最近变了什么？", now)
        self.assertIn("相反", view.cue)
        self.assertEqual(view.sources, (1, 2, 4))
        s.living_history().pop(1)
        self.assertFalse(self_image.hypotheses(s, now))
        s.links = False
        self.assertFalse(self_image.next_trial(s, now))
        for false in (
            [action(1)],
            [action(1), action(2, day=1)],
            [action(1), action(2, key="1")],
            [action(1, act="read"), action(2, act="read")],
            [action(1), action(9)],
        ):
            self.assertFalse(self_image.hypotheses(table(false), now))

    def test_separation_and_reversal(self):
        rows = [
            action(i, "contrast", sign, field="taste", kind="melody", act="keep")
            for i, sign in enumerate((1, 1, -1, -1), start=1)
        ]
        s = table([*rows, action(6), action(7)])
        day = START + timedelta(days=9)
        self.assertEqual(self_image.hypotheses(s, day)[1].state, "revised")
        s.links = False
        self.assertEqual([p.state for p in self_image.hypotheses(s, day)], ["revised"])
        self.assertFalse(self_image.hypotheses(s, day + timedelta(days=65)))
        self.assertIsNone(self_image.about(s, "朋友说你最近有什么变化吗？", day))
        self.assertIsNone(self_image.about(s, "帮我写一段你最近变了什么的台词", day))

    def test_seasons_and_revocation(self):
        with temporary() as r:
            h = r.service.hub
            settings = h.settings
            prior = book(r)
            for ratio, label in [
                (0.99, "settled"),
                (0.9, "settled"),
                (0.639, "near"),
                (0.601, "near"),
                (0.599, "closed"),
                (0, "closed"),
            ]:
                life = replace(h.status(), remaining_ratio=ratio, used_hours=2000, stage=settings.stage_for(ratio))
                self.assertEqual(season(life, settings.stages), label)
            r.now = h.status().activated_at + timedelta(hours=h.status().total_hours * 0.401)
            with self.assertRaises(PermissionError):
                prior.living_history()
            with self.assertRaises(PermissionError):
                h.studio(OWNER)
            self.assertEqual(h.psyche_at(r.now).wishes, {})
