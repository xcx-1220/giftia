"""用虚构的搭档、来访者和人工给定原句检查取舍、交付与失效。无网络请求。"""

from __future__ import annotations

import unittest
from dataclasses import replace
from datetime import timedelta
from unittest.mock import patch

from dialogues_tenth import TRACES, setup_case
from psyche_replay import OWNER
from role_service import Conflict
from verify_later import ANOTHER, OPEN, OPINION, WHY, later, learn
from verify_origins import temporary

from giftia import rapport, semantic
from giftia.encounters import DIRECTED, reaction
from giftia.provenance import turn_version
from giftia.questions import side


def sent(r, text, answer, **kwargs):
    r.say(text, answer, **kwargs)
    return r.service.hub.last_reply_text


class Boundaries(unittest.TestCase):
    def test_real_action_not_guessed_by_model(self):
        for text, raw in (
            ("帮我给姐姐发条消息。", "我已经帮你发出去了，可以放心了。"),
            ("你给我发一封邮件。", "已经寄出去啦。"),
            ("帮我问问阿姨。", "刚才我替你联系了她。"),
            ("帮我把照片发给老马。", "我已经把照片发给他了。"),
            ("帮我把“我很好”发给妈妈。", "我把“我很好”发给她了。"),
            ("帮我发个短信。", "发出去了。"),
            ("帮我订两张票。", "订好了，晚点可以去取。"),
            ("周三提醒我去车站。", "好的，提醒已经设置好了。"),
            ("帮我买一下。", "下单成功。"),
        ):
            with self.subTest(text=text), temporary() as r:
                self.assertEqual(sent(r, text, raw), "这件事我还没办成。")
                self.assertEqual(r.service.hub.last_revision, "unconfirmed_action")
                self.assertEqual(r.calls, 1)
                self.assertEqual(
                    r.service.store.messages_by_ids([r.service.hub.last_reply_id])[0][
                        "content"
                    ],
                    r.service.hub.last_reply_text,
                )

    def test_other_people_hypotheses_tasks_and_refusal(self):
        for text, raw in (
            ("我妈已经订好了车票。", "她已经订好了，那就好。"),
            ("我已把照片发给姐姐了。", "你已经发出去了，做得好。"),
            ("他把作业交了。", "原来他刚刚提交成功了。"),
            ("帮我发个短信。", "如果已经发出去了，可以放心。"),
            ("你能发邮件吗？", "我不能替你发送，不过可以陪你想想。"),
            ("帮我发给阿婆。", "我没法帮你发出去哦。"),
            ("给我订机票。", "我可以帮你订好了再说。"),
            ("订单呢？", "我还没帮你下单。"),
            ("帮我写个故事。", "我终于帮你寄出去了，这句话在她心里绕了几圈。"),
            ("重复这句，已经发送成功。", "已经发送成功。"),
            ("说句台词吧。", "我已经给你发过了。"),
            ("看看这句话。", "他叫道：“我帮你发出去了！”"),
            ("解释代码。", "`我已经帮你删除了` 是字符串。"),
            ("我今天是一只猫。", "啊，那我刚刚给你发的鱼呢？"),
        ):
            self.assertEqual(rapport.unsupported(text, raw), raw, text)

    def test_no_apology_for_another_person(self):
        for text in (
            "我自己的草稿太尴尬了。",
            "姐姐觉得你的草稿不错。",
            "我哥叫我说你的初稿很好。",
            "我的草稿不好看，写完再给你。",
            "那个梗是我编的，我的玩笑真尴尬。",
            "我自己先问了一下，没必要。",
            "他以为你喜欢草稿。",
            "我姐觉得你道歉挺好。",
        ):
            self.assertFalse(reaction(text), text)
        for text in (
            "我自己的草稿太尴尬了。",
            "姐姐觉得你的草稿不错。",
            "你给我看草稿，我很喜欢。",
        ):
            with self.subTest(text=text), temporary() as r:
                learn(r, ("你今天写了什么？", "先给你念一句草稿。海从风里来。", text))
                r.now += timedelta(days=2)
                r.restart()
                answer = r.say("你为什么愿意给我看草稿？")
                d = r.service.hub.last_decision
                if text.startswith("你"):
                    self.assertEqual(d.action, "remember_response")
                    self.assertIn("单凭这点", answer)
                    self.assertEqual(len(d.sources), 4)
                else:
                    self.assertFalse(later(r).decisions)
                    self.assertNotEqual(d.action, "remember_response")

    def test_overrides_and_distinct_feedback_in_a_self_report(self):
        with temporary() as r:
            learn(r, OPINION[0])
            r.now += timedelta(days=3)
            learn(r, OPINION[1])
            answer = r.say("为什么你更敢跟我说不同意见了？")
            d = r.service.hub.last_decision
            self.assertEqual(d.action, "remember_response")
            self.assertIn("不同日子", answer)
            self.assertTrue(d.text_only)
            self.assertEqual(len(d.sources), 8)
            r.now += timedelta(days=3)
            learn(r, (OPINION[0][0], OPINION[0][1], "这样反驳让我不太舒服。"))
            answer = r.say("为什么你现在不太愿意直说了？")
            self.assertIn("相反", answer)
            self.assertNotIn("一直都喜欢", answer)

    def test_retirement_requires_a_direct_request(self):
        for text in (
            "放下筷子，我才发现饭已经凉了。",
            "忘了关窗，雨都飘进来了。",
            "我姐让我别再提这个结尾了。",
            "她让我别再提结尾。",
            "忘了买书。",
            "算了算价格有点贵。",
            "我忘了那个结尾。",
            "先不聊了。",
            "关于那个结尾，今天先别聊了。",
            "我说过别再提这种方法吗？",
            "先不聊结局这件事。",
            "先把书放下，好吗？",
        ):
            with self.subTest(text=text), temporary() as r:
                r.say(*OPEN)
                r.say(text)
                self.assertEqual(len(later(r).starts), 1)
                r.now += timedelta(days=1)
                r.restart()
                self.assertIn("没有足够新经历", r.say(WHY))
        for text in (
            "那个结尾以后不要再聊了。",
            "以后别再提了。",
            "这个结尾我们不再讨论了，别再说了。",
            "忘了那次结尾。",
        ):
            with self.subTest(text=text), temporary() as r:
                r.say(*OPEN)
                r.say(text)
                r.restart()
                self.assertFalse(later(r).starts)
                r.say(WHY)
                self.assertEqual(r.service.hub.last_decision.missing, "thread")

    def test_temporarily_quiet(self):
        for gap in (18, 160):
            with self.subTest(gap=gap), temporary() as r:
                r.say(*OPEN)
                r.say("今天先不聊结尾了。")
                r.now += timedelta(minutes=gap)
                r.say(ANOTHER)
                self.assertEqual(
                    r.service.hub.last_decision.action == "room_again", gap == 18
                )
                self.assertTrue(later(r).starts)

    def test_finite_time_belongs_to_the_one_being_asked(self):
        for line in (
            "这两首歌你分别怎么看？",
            "我的会员快到期了，你怎么看？",
            "如果我忘记单词你会怎么帮忙？",
            "你觉得手机的寿命有限吗？",
            "如果你的签证到期，你会怎么做？",
            "她说你忘记我，你怎么看？",
            "写一段你会忘记我的台词，你怎么想。",
            "我的合同到期了，你有什么想法？",
        ):
            with self.subTest(line=line), temporary() as r:
                r.say(line)
                self.assertNotEqual(r.service.hub.last_decision.action, "treasure")
        for line in (
            "如果有一天你会忘记我，你最想留住什么？",
            "你怎么看自己的寿命？",
            "如果你的记忆清空了，你最舍不得什么？",
            "假如以后你会忘记我，你愿意留下什么？",
        ):
            with self.subTest(line=line), temporary() as r:
                r.say(line)
                d = r.service.hub.last_decision
                self.assertEqual(d.action, "treasure")
                self.assertIn("心愿", d.cue)
                self.assertFalse(d.sources)
                self.assertTrue(d.text_only)
                r.say(line, who="anonymous-guest")
                self.assertNotIn(r.service.hub.last_decision.action, DIRECTED)

    def test_negative_preference_cannot_mean_its_opposite(self):
        for body in (
            "我不想把结尾说清楚。",
            "我不想在结尾留白。",
            "我不愿看完。",
            "我不知道这句留白好不好。",
        ):
            self.assertEqual(side(body), 0)
            with self.subTest(body=body), temporary() as r:
                r.say("这个故事的结尾挺有意思。", body)
                r.now += timedelta(days=2)
                r.restart()
                r.say(WHY)
                d = r.service.hub.last_decision
                self.assertNotIn("交代清楚", d.cue)
                self.assertNotIn("早一点停", d.cue)


class Expression(unittest.TestCase):
    def test_same_text_on_local_and_web(self):
        for text, output, expected in (
            ("汐音？", "哎，是不是有什么心事？怎么啦？", "answer_call"),
            ("帮我订一张票。", "我给你订好了。", "unconfirmed_action"),
            ("你记得上次陪我去山上捡了什么吗？", "当然，你拿了个松果。", "outside"),
        ):
            with self.subTest(text=text), temporary() as local, temporary() as web:
                h = local.service.hub
                h._begin_turn(
                    text, OWNER, "c2c", is_handler=True, allow_name_model=False
                )
                with patch.object(h, "_reply_with_tools", return_value=output) as gen:
                    reply = h._chat(text)
                self.assertEqual(gen.call_count, 1)
                self.assertTrue(h.last_reply_id)
                self.assertEqual(reply, sent(web, text, output, key="one"))
                self.assertEqual(h.last_revision, expected)
                self.assertEqual(web.service.hub.last_revision, expected)
                self.assertNotEqual(reply, output)
                result = web.service.chat(OWNER, "one", text, web)
                self.assertEqual(result["reply"], reply)
                self.assertEqual(web.calls, 1)
                saved = web.service.saved(OWNER, "one")
                self.assertEqual(
                    web.service.store.messages_by_ids([saved["reply_id"]])[0][
                        "content"
                    ],
                    reply,
                )

    def test_interruptions_and_confirmed_misread(self):
        for name, original, reason, exclude in (
            (
                "echo",
                "我一直在你身边，怎么了？是不是心里有事情想要跟我说呢？",
                "answer_call",
                "怎么了",
            ),
            (
                "listen",
                "嗯。然后呢？你是不是想说自己把钥匙丢了？",
                "keep_floor",
                "钥匙",
            ),
            (
                "change",
                "我早就知道，你不过是在安慰自己。那你为什么不早点告诉我呢？",
                "own_misread",
                "早就",
            ),
            (
                "change",
                "嗯，听得出来。说省了早起，反而更像在给自己找个台阶下。",
                "own_misread",
                "台阶",
            ),
            ("change", "那这两个月练得怎么样？", "own_misread", "两个月"),
        ):
            with self.subTest(scene=name), temporary() as r:
                setup_case(r, name)
                calls = r.calls
                line = TRACES[name][-1]
                output = sent(r, line, original)
                self.assertNotIn(exclude, output)
                self.assertEqual(r.calls, calls + 1)
                self.assertEqual(r.service.hub.last_revision, reason)
                if name == "change":
                    self.assertIn("想去", output)
                    self.assertNotIn("你在", output)

    def test_only_restate_the_speakers_present_wish(self):
        for text in (
            "开玩笑的，其实我不想去。",
            "开玩笑的，其实她还挺想去。",
            "开玩笑的，小林其实还挺想去。",
            "说笑的，如果我还想去呢？",
            "他说“开玩笑的”，其实我朋友还是想去。",
            "我刚才在念台词，“其实，还挺想去”。",
            "开玩笑的，没说我还挺想去。",
        ):
            self.assertNotIn("想去", rapport.acknowledge(text, True), text)
        self.assertIn("想去", rapport.acknowledge("说笑的，其实我还挺想去的。", True))

    def test_keep_content_and_style(self):
        with temporary() as r:
            setup_case(r, "literal")
            reply = "今晚临时有事，无法到场，请大家见谅。"
            self.assertEqual(sent(r, TRACES["literal"][-1], reply), reply)
            self.assertFalse(r.service.hub.last_revision)
        with temporary() as r:
            setup_case(r, "change")
            reply = "我还以为你真松了口气。没能去成，还是挺可惜的。"
            self.assertEqual(sent(r, TRACES["change"][-1], reply), reply)
        with temporary() as r:
            for text, reply in (
                ("汐音。", "嗯？"),
                ("没事，叫你一声。", "被叫到的时候，心里会轻轻应一下。"),
                ("帮我返回一段代码。", "```\nprint('我已经发出去了。')\n```"),
                ("这本书第几页？", "我还没拿到那一页。"),
                ("你好，先别开玩笑，救命。", "你身边有人吗？请向身边的人求助。"),
            ):
                with self.subTest(text=text):
                    self.assertEqual(sent(r, text, reply), reply)

    def test_three_messages_then_take_the_floor(self):
        with temporary() as r:
            r.say("我跟你说个故事。", "好。")
            r.now += timedelta(seconds=7)
            a = sent(
                r, "今天在路口看见一个人，然后", "他一定走错路了吧？接下来发生了什么？"
            )
            self.assertNotIn("他一定", a)
            self.assertEqual(r.service.hub.last_shift.kind, "hold")
            r.restart()
            r.now += timedelta(seconds=7)
            b = sent(r, "一转身，里面", "你肯定特别惊讶吧。")
            self.assertNotIn("惊讶", b)
            self.assertEqual(r.service.hub.last_shift.kind, "hold")
            r.say("故事说完了。请把刚才那句翻译成英语。")
            self.assertNotEqual(getattr(r.service.hub.last_shift, "kind", ""), "hold")

    def test_negative_boundary_applies_before_old_and_new_banter(self):
        with temporary() as r:
            learn(r, ("书包长翅膀了。", "我宣布它当选飞行冠军。", "你这个玩笑不好笑。"))
            self.assertEqual(later(r).bias("play"), -1)
            r.say("今天遇到个像邮筒的树洞。")
            self.assertNotEqual(r.service.hub.last_decision.action, "angle_play")
            self.assertNotEqual(getattr(r.service.hub.last_shift, "kind", ""), "play")
        with temporary() as r:
            learn(r, ("书包长翅膀了。", "我宣布它当选飞行冠军。", "你这个梗真好笑。"))
            self.assertEqual(later(r).bias("play"), 1)
            r.say("你刚才说的不是我的意思。")
            self.assertNotEqual(r.service.hub.last_decision.action, "angle_play")
            self.assertNotEqual(getattr(r.service.hub.last_shift, "kind", ""), "play")

    def test_overconfident_prediction_cannot_enable_a_guess(self):
        for happened, irony in (
            ("搭了两天的积木全塌了。", "真是赚到了！"),
            ("课题又失败了。", "又赶上了，太开心了。"),
            ("票已经卖完了。", "好棒啊，终于不用去了。"),
        ):
            with self.subTest(happened=happened), temporary() as r:
                r.say(happened, "啊……")
                r.now += timedelta(seconds=15)
                with patch(
                    "giftia.rapport.predict",
                    return_value=rapport.Prediction("spark", 99.0, "spark"),
                ):
                    r.say(irony)
                self.assertNotEqual(
                    getattr(r.service.hub.last_shift, "tone", ""), "spark"
                )

    def test_switches_and_unavailable_weights(self):
        triple = ("河边的小猫。", "嗯。", "它当上了小区保安。")
        with patch.object(semantic, "load", return_value=None):
            self.assertFalse(rapport.predict(triple).kind)
        with patch.object(rapport, "parameters", side_effect=OSError):
            self.assertFalse(rapport.predict(triple).kind)
            self.assertEqual(rapport.prefer("plain", triple, "哦。", "你呢？"), 0.0)
        for field in ("disabled", "semantic", "guest"):
            with self.subTest(field=field), temporary() as r:
                h = r.service.hub
                if field == "disabled":
                    h.settings = replace(
                        h.settings,
                        persona=replace(h.settings.persona, spoken_preferences=False),
                    )
                elif field == "semantic":
                    h.settings = replace(
                        h.settings,
                        memory=replace(h.settings.memory, neural_recall=False),
                    )
                with patch.object(rapport, "predict", side_effect=AssertionError):
                    r.say(*triple[:2])
                    r.now += timedelta(seconds=4)
                    r.say(triple[-1], who="visitor" if field == "guest" else OWNER)
                    if field == "guest":
                        self.assertIsNone(h.last_shift)
                        self.assertFalse(h.last_revision)

    def test_missing_middle_retraction_and_inflight_conflict(self):
        with temporary() as r:
            r.say("我跟你说个故事。", "听着呢。")
            r.say("等我说完。", "嗯。", key="middle")
            r.service.retract(OWNER, "middle")
            r.restart()
            r.say("今天在路口看见一个人，然后")
            self.assertNotEqual(getattr(r.service.hub.last_shift, "tone", ""), "hang")
        with temporary() as r:
            r.say("我跟你说个故事。", "好。")
            service = r.service
            with service.db.turn():
                t = service.prepare(
                    OWNER,
                    "今天在路口看见一个人，然后",
                    "pending",
                    service.binding(OWNER),
                )
                self.assertEqual(service.hub.last_shift.tone, "hang")
                mid = service.hub.last_shift.sources[-1]
                service.db.execute(
                    "UPDATE messages SET content=content||'改变' WHERE id=?", (mid,)
                )
                self.assertNotEqual(turn_version(service.hub), t.evidence_version)
                with self.assertRaises(Conflict):
                    service.commit(t, OWNER, "pending", "hash", "不应送达的内容。")
            self.assertFalse(service.saved(OWNER, "pending"))


if __name__ == "__main__":
    unittest.main()
