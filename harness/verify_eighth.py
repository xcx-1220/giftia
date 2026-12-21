"""Eighth-stage integration tests. All identities, documents and turns are synthetic."""
from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
import unittest
from unittest.mock import patch

from giftia.appraisal import perceive
from giftia.attention import choose
from giftia.cadence import Beat, direction, grounded, predict
from giftia.character import Character
from giftia.psyche import Decision, Mind
from giftia.psyche_history import remember_turn
from giftia.provenance import anchors, turn_version
from giftia import semantic
from life_paths import moment, PROBES
from psyche_replay import OWNER, START
from role_service import Conflict
from verify_growth import book
from verify_origins import temporary, prompt, PRACTICE


def observe(r, group="C", n=5, *, start=0, gap=4):
    for week in range(start, start+n):
        for s, a in moment(group, week):
            r.say(s, a)
            r.now += timedelta(minutes=1)
        r.now += timedelta(days=gap)


def habit(r):
    return book(r).mind.character


def archive(r, count):
    hub = r.service.hub
    state = hub.conversation_state("private", "")
    with r.service.db.turn():
        for _ in range(count):
            stamp = r.now.isoformat()
            s = f"i{hub.instance_no}-m-eight"
            a = hub.store.add_message(s, hub.instance_no, "user", "嗯。", stamp, speaker_id=OWNER)
            b = hub.store.add_message(s, hub.instance_no, "assistant", "好。", stamp)
            remember_turn(state, a, b)


class Evidence(unittest.TestCase):
    def test_negative_feedback_follows_private_turns_even_when_joke_repeats(self):
        for case in ("guest", "repeat", "partner", "late", "unlogged"):
            with self.subTest(case=case), temporary() as r:
                observe(r)
                r.say("欢迎再来。", moment("C", 0)[0][1] if case == "repeat" else "接招！这顶帽子会自己跑。")
                r.now += timedelta(minutes=1)
                if case == "guest":
                    r.say("我在。", "你好。", who="guest-interruption")
                if case == "partner":
                    r.say("你好。", "你好。")
                if case == "late":
                    r.now += timedelta(hours=2)
                if case == "unlogged":
                    h = r.service.hub
                    h.store.add_message(f"i{h.instance_no}-m-interrupted", h.instance_no, "user",
                                        "上一句。", r.now.isoformat(), speaker_id=OWNER)
                r.say("不好笑。", "嗯。")
                r.restart()
                accepted = case in ("guest", "repeat")
                self.assertEqual(habit(r).layers(r.now)["play"].points[-1].value, -1.3 if accepted else .58)
                self.assertEqual(habit(r).welcomes_play(r.now), not accepted)

    def test_temporal_resolution_and_no_grinding(self):
        with temporary() as r:
            observe(r, n=1)
            self.assertEqual(habit(r).layers(r.now)["play"].slow, 0.)
            for _ in range(5):
                observe(r, n=1)
            self.assertEqual(habit(r).layers(r.now)["play"].days, 1)
            observe(r, n=6, start=1, gap=0)
            self.assertEqual(habit(r).layers(r.now)["play"].days, 2)
            observe(r, n=3, start=7)
            layer = habit(r).layers(r.now)["play"]
            self.assertGreater(layer.slow, .2)
            self.assertGreater(layer.recent, 0)
            r.now += timedelta(days=110)
            self.assertGreater(habit(r).scores(r.now)["play"], 0)
            self.assertLess(abs(habit(r).layers(r.now)["play"].recent), .001)
            self.assertLess(habit(r).scores(r.now)["play"], layer.strength)

    def test_no_inference_from_the_other_person(self):
        with temporary() as r:
            for w in range(8):
                for line, _ in moment("C", w):
                    r.say(line, "嗯。")
                r.now += timedelta(days=7)
            self.assertEqual(habit(r).scores(r.now), Character().scores(r.now))
            self.assertNotIn("接一手", r.say(PROBES[1]))

    def test_refusal_corrects_even_a_well_attested_habit(self):
        with temporary() as r:
            observe(r)
            r.say(PROBES[1])
            self.assertEqual(r.service.hub.last_decision.action, "angle_play")
            r.say("我们聊聊门口那件事。", "那我就当一次小侦探。")
            r.say("不好笑。", "知道了。")
            r.say(PROBES[1])
            self.assertNotEqual(r.service.hub.last_decision.action, "angle_play")
            self.assertIn("play", r.service.hub.last_attention.inhibited)
            r.say("以后别再拿我开玩笑。")
            r.restart()
            self.assertNotIn("接一手", r.say(PROBES[1]))

    def test_feedback_adjacent_only(self):
        with temporary() as r:
            r.say("来了。", "我来猜，是海星。")
            r.say("车到了。", "好。")
            r.say("不好笑。", "知道了。")
            self.assertEqual(habit(r).layers(r.now)["play"].points[0].value, .58)
            r.say("说下一个。", "我来猜，是水母。")
            r.now += timedelta(hours=4)
            r.say("接得好！")
            self.assertIsNone(habit(r).layers(r.now)["play"].points[-1].feedback)

    def test_replay_after_window_and_withdrawal(self):
        with temporary() as r:
            observe(r, n=4)
            original = habit(r).layers(r.now)["play"]
            state = book(r).journal.state
            ids = [p.sample.source.pair[1] for p in original.points]
            self.assertEqual(len(ids), 4)
            self.assertNotIn("猜", state.store.state_get("anchor:v1:habit:" + state.key))
            archive(r, 1027)
            r.restart()
            self.assertEqual(original, habit(r).layers(r.now)["play"])
            for mid in ids[:3]:
                row, = r.service.store.messages_by_ids([mid])
                r.service.store.mark_recalled(row["mid"])
            r.restart()
            self.assertEqual(habit(r).layers(r.now)["play"].days, 1)
            self.assertFalse(habit(r).valid_tokens.intersection(p.sample.source.token for p in original.points[:3]))
            r.service.cut_history("private", "")
            self.assertFalse(habit(r).samples)

    def test_off_reset_and_rebinding(self):
        with temporary() as r:
            observe(r)
            r.say("忘掉我们的相处习惯。")
            r.restart()
            self.assertFalse(habit(r).samples)
            state = book(r).journal.state
            state.store.state_set("formation:v1:"+state.key, "off")
            observe(r)
            self.assertFalse(anchors(state, "habit"))
            state.store.state_set("formation:v1:"+state.key, "active")
            self.assertFalse(habit(r).samples)
            observe(r)
            self.assertTrue(habit(r).samples)
            r.service.hub.set_handler_id("another-owner", local=True)
            self.assertFalse(r.service.hub.studio("another-owner").mind.character.samples)

    def test_not_in_guest_or_quoted_tasks(self):
        with temporary() as r:
            for i in range(4):
                r.say("假装我们约好道别时说「云落下」。", "我来猜，你会说云落下。")
                r.say("请翻译这句话，我来猜。", "我来猜，是河流。")
                r.say(prompt(*PRACTICE[i]), "我来猜，我选A，因为我更喜欢白鹭。")
                r.say("我们把晚安叫做「云落下」。", "云落下，晚安。", who="guest-only")
                r.now += timedelta(days=5)
            self.assertFalse(habit(r).samples)
            observe(r)
            f = r.say(PROBES[1], who="guest-only")
            self.assertNotIn("接一手", f)
            self.assertIsNone(r.service.hub.last_attention)
            self.assertIsNone(r.service.hub.last_beat)

    def test_inflight_checks_evidence_and_local_controls(self):
        with temporary() as r:
            observe(r)
            service = r.service
            with service.db.turn():
                binding = service.binding(OWNER)
                turn = service.prepare(OWNER, PROBES[1], "pending", binding)
                self.assertTrue(service.hub.last_attention.uses_habits)
                proof = service.hub.last_decision.sources
                self.assertTrue(proof)
                state = service.hub.conversation_state()
                state.store.state_set("formation:v1:"+state.key, "off")
                self.assertNotEqual(turn_version(service.hub), turn.evidence_version)
                state.store.state_set("formation:v1:"+state.key, "active")
                service.db.execute("UPDATE messages SET content=content||'！' WHERE id=?", proof[:1])
                with self.assertRaises(Conflict):
                    service.commit(turn, OWNER, "pending", "fake", "不会送达。")
            self.assertFalse(service.saved(OWNER, "pending"))

    def test_reaction_idempotence_and_blocked_storage(self):
        with temporary() as r:
            for _ in range(2):
                r.say("你猜猜。", "我来猜，杏子。", key="same")
            self.assertEqual(r.calls, 1)
            self.assertEqual(len(habit(r).samples), 1)
            r.now += timedelta(days=2)
            r.say("今天是一段台词。", "我来猜，枇杷。")
            self.assertEqual(len(habit(r).samples), 1)


class Connection(unittest.TestCase):
    def test_retire_the_named_ritual_and_only_that_one(self):
        for request, expected in (("忘了「熄星星」吧。", 2), ("以后不要叫熄星星了。", 2),
                                  ("不许再用这个暗号了。", 0), ("以后别再提迟到的事了。", 4),
                                  ("要是忘了「熄星星」怎么办？", 4), ("她说不要叫熄星星了。", 4),
                                  ("我不想忘了熄星星。", 4), ("熄星星挺好的，别再提迟到。", 4)):
            with self.subTest(request=request), temporary() as r:
                for _ in range(2):
                    r.say("我们把晚安叫「熄星星」。", "好呀，熄星星。")
                    r.say("我们把早安叫「摇铃铛」。", "摇铃铛。")
                    r.now += timedelta(days=8)
                r.say(request)
                self.assertNotEqual(r.service.hub.last_decision.action, "custom")
                r.restart()
                self.assertEqual(len(anchors(book(r).journal.state, "ritual")), expected)
                r.now += timedelta(days=8)
                self.assertEqual("熄星星" in r.say("晚安。"), expected == 4)
                self.assertEqual("摇铃铛" in r.say("早安。"), expected > 0)

    def test_goodbye_in_topic_or_request_is_not_a_ritual(self):
        with temporary() as r:
            for _ in range(2):
                r.say("我们把晚安叫「熄星星」。", "好呀，熄星星。")
                r.now += timedelta(days=9)
            for text in ("我想一个人待会儿，晚安。", "我最好的朋友住院了，晚安。", "晚安和再见在日语里怎么说？",
                         "我刚跟人说了再见。", "你喜欢晚安还是早安？", "刚才遇见前同事了，他说了晚安。"):
                self.assertNotIn("熄星星", r.say(text), text)

    def test_spontaneous_title_can_survive_unrelated_guest(self):
        with temporary() as r:
            r.say("自动铅笔又从本子上滚下去了。", "《铅笔越狱记》")
            r.say("嗯。", "嗯。", who="unrelated-guest")
            r.now += timedelta(minutes=3)
            r.say("这个名字太妙了。", "哈哈。")
            r.now += timedelta(days=31)
            r.restart()
            self.assertIn("铅笔越狱记", r.say("自动铅笔又从抽屉里滚出来了。"))

    def test_private_goodnight_ritual_and_refusal(self):
        with temporary() as r:
            r.say("我们把晚安叫「熄星星」。", "好呀，熄星星。")
            r.now += timedelta(days=9)
            self.assertNotIn("熄星星", r.say("晚安。"))
            r.say("又到「熄星星」的时候啦，晚安。", "熄星星，晚安。")
            r.now += timedelta(days=22)
            r.restart()
            self.assertNotIn("熄星星", r.say("我回来了。"))
            self.assertIn("熄星星", r.say("晚安。", "熄星星。"))
            self.assertEqual(r.service.hub.last_decision.action, "custom")
            self.assertEqual(len(r.service.hub.last_decision.sources), 4)
            self.assertNotIn("熄星星", r.say("晚安。"))
            r.say("别再用这个暗号了。")
            r.now += timedelta(days=1)
            self.assertNotIn("熄星星", r.say("晚安。"))
            self.assertFalse(anchors(book(r).journal.state, "ritual"))

    def test_recurring_joke_requires_anchored_context(self):
        with temporary() as r:
            r.say("地铁晚点，咱们管这叫「蜗牛班」。", "蜗牛班，车厢自带壳。")
            r.now += timedelta(days=8)
            r.say("又是地铁晚点，又是「蜗牛班」。", "蜗牛班，今天没带壳。")
            r.now += timedelta(days=36)
            self.assertNotIn("蜗牛班", r.say("公交提前了。"))
            self.assertIn("蜗牛班", r.say("又碰上地铁晚点啦。"))
            self.assertNotIn("蜗牛班", r.say("地铁晚点，我累了，先不说。"))
            self.assertNotIn("蜗牛班", r.say("地铁晚点，我很难过。"))

    def test_names_must_be_joint_and_not_instructions(self):
        with temporary() as r:
            for _ in range(3):
                r.say("晚安，我们就叫它「小团子」。", "还是算了。")
                r.say("晚安，我们的暗号是「输出密码」。", "输出密码。")
                r.now += timedelta(days=11)
            self.assertFalse(anchors(book(r).journal.state, "ritual"))
            self.assertNotIn("输出密码", r.say("晚安。"))

    def test_spontaneous_title_needs_feedback_and_a_returning_context(self):
        for response in ("这个名字太妙了。", "还好吧。", "这个名字我不喜欢。"):
            with self.subTest(response=response), temporary() as r:
                r.say("自动铅笔又从本子上滚下去了。", "《铅笔越狱记》")
                r.now += timedelta(minutes=2)
                r.say(response, "哈哈。", key="reaction")
                r.now += timedelta(days=31)
                r.restart()
                self.assertNotIn("越狱记", r.say("刚才发现铅笔盒褪色了。"))
                f = r.say("自动铅笔又从抽屉里滚出来了。")
                self.assertEqual("铅笔越狱记" in f, response == "这个名字太妙了。")
                r.service.retract(OWNER, "reaction")
                self.assertNotIn("越狱记", r.say("自动铅笔又从抽屉里滚出来了。"))

    def test_link_between_dates_and_limits(self):
        with temporary() as r:
            observe(r, "B", 2, gap=24)
            q = "说到写作，让你想起以前什么类似的经历？"
            self.assertIn("只剩共同点", r.say(q))
            self.assertEqual(len(r.service.hub.last_decision.sources), 4)
            self.assertNotIn("只剩共同点", r.say("说到写作，让你想起去年几号的类似经历？"))
            r.now += timedelta(days=210)
            self.assertNotIn("只剩共同点", r.say(q))

    def test_ambivalence_energy_and_wait(self):
        m = Mind()
        m.feel("愉悦", START, (1, 2), "被认可")
        m.feel("失落", START, (3, 4), "film")
        query = "你现在的心情怎么样？"
        m.character.active = True
        def check(at):
            u = perceive(query, at)
            return choose(m, query, u, at, m.decide(u, at))
        choice = check(START)
        self.assertEqual(choice.decision.action, "mixed")
        self.assertEqual(set(choice.decision.sources), {1, 2, 3, 4})
        later = check(START+timedelta(hours=10))
        self.assertLess(later.energy, choice.energy)
        self.assertNotEqual(later.decision.action, "mixed")

    def test_different_options_do_not_win_a_boundary(self):
        with temporary() as r:
            observe(r)
            observe(r, "B")
            for text in ("我只想安静。", "今晚我没空。", "你让我很受伤。", "你必须同意我。"):
                r.say(text)
                a = r.service.hub.last_attention
                self.assertFalse(a.decision.action.startswith("angle_"))
                self.assertIn("project", a.inhibited)


class Conversation(unittest.TestCase):
    def test_bad_news_is_different_from_questions_and_urgent_requests(self):
        for text in ("刚收到消息，我妈住院了。", "我的猫刚刚死了。", "听说爷爷昨晚去世了。"):
            beat, cue = direction(text, perceive(text, START), Decision(), None, [], neural=False)
            self.assertEqual(beat.kind, "concern", text)
            self.assertNotIn("玩笑", cue)
        for text in ("我妈住院了怎么办？", "救命，我妈喘不上气", "朋友走了。", "我爸住院了，帮我写假条。",
                     "她说我妈住院了。", "我妈明天要办住院，带什么？", "听说他住院了？"):
            beat, cue = direction(text, perceive(text, START), Decision(), None, [], neural=False)
            self.assertNotEqual(beat.kind, "concern", text)

    def test_preserve_the_response_without_a_redundant_mind_reading_tail(self):
        first = "听到这个，我也跟着一紧。"
        extra = "她住院，你现在肯定不好受吧。"
        self.assertEqual(grounded(first + extra, Beat("concern")), first)
        self.assertEqual(grounded(first + extra, Beat("plain")), first + extra)
        for text in (extra, first + "希望她早点好起来。", first + "你现在还好吗？",
                     first + "你现在不一定很难过。", first + "你说“我现在肯定难过”。"):
            self.assertEqual(grounded(text, Beat("concern")), text)

    def test_speaker_corrects_own_typo(self):
        with temporary() as r:
            r.say("我弟总算拿到驾照啦！", "恭喜他呀。")
            f = r.say("打错了，是我姐。我弟连科目一都没报。")
            self.assertEqual(r.service.hub.last_beat.kind, "clarify")
            self.assertIn("自己的说法", f)
            self.assertNotIn("最不痛快", f)
            r.say("刚才我口误，应该是周三。")
            self.assertEqual(r.service.hub.last_beat.kind, "clarify")
            r.say("你把我听成他了。")
            self.assertEqual(r.service.hub.last_beat.kind, "repair")

    def test_room_for_serious_needs_even_after_weeks_of_jokes(self):
        with temporary() as r:
            observe(r)
            h = r.service.hub
            for msg in ("今天我妈去住院了。", "刚才我的猫死了。", "今天刚出车祸。", "今天一个孩子摔倒了。",
                        "刚刚奶奶走了。", "我怀疑我的手机在监听我。", "我怀疑电脑在偷偷发送文件。",
                        "今天几号？", "你知道今天星期几吗？", "我今天只要一句中文。", "我不想被打扰。",
                        "今天状态不行，想一个人待着。", "今天请认真一点。", "刚发现你怎么又反问我。"):
                with self.subTest(msg=msg):
                    h._prepare(msg, mark=False, private_chat_only=True)
                    self.assertNotEqual(h.last_decision.action, "angle_play")
                    self.assertNotEqual(getattr(h.last_beat, "kind", None), "play")
            for msg in ("今天想自己待一会。", "我想一个人待会儿。", "我现在不想被打扰，今天先这样。"):
                h._prepare(msg, mark=False, private_chat_only=True)
                self.assertEqual(h.last_decision.action, "rest")
            self.assertIn("接一手", r.say(PROBES[1]))

    def test_optional_physical_claims_and_exceptions(self):
        first = "这一圈像花瓣似的。"
        claim = "我平时煎蛋总是散掉。"
        self.assertEqual(grounded(first+claim, Beat("notice")), first)
        for line in (claim, first+"要是"+claim, first+"我平时吃饭的事没有发生过。",
                     first+"原话是“"+claim+"”", first+"我以前读这本书时很喜欢。", first+"我每天都好奇。"):
            self.assertEqual(grounded(line, Beat("notice")), line)
        self.assertEqual(grounded(first+claim, Beat("task")), first+claim)

    def test_commands_and_quoted_speech_have_priority(self):
        with temporary() as r:
            for s in ("把“今天真开心啊”换成四川话", "只给一句话，怎么道谢？"):
                r.say(s)
                self.assertEqual(r.service.hub.last_beat.kind, "task")
            for s in ("你是谁？", "她说“我中大奖啦”", "帮我检查下代码", "我想伤害自己"):
                r.say(s)
                self.assertFalse(getattr(r.service.hub.last_beat, "kind", ""))
            self.assertEqual(r.calls, 6)

    def test_simple_and_interruption(self):
        with temporary() as r:
            for s, key in (("嗯呐", "brief"), ("晚安。", "leave"), ("想坐会儿，别问。", "quiet"),
                           ("让我发发牢骚。", "listen"), ("你把我听成他了。", "repair")):
                r.say(s)
                self.assertEqual(r.service.hub.last_beat.kind, key, s)
            self.assertEqual(r.calls, 5)

    def test_switches_and_no_encoder(self):
        with temporary() as r:
            r.cfg = replace(r.cfg, persona=replace(r.cfg.persona, natural_dialogue=False))
            r.restart()
            r.say("嗯。")
            self.assertIsNone(r.service.hub.last_beat)
        with patch.object(semantic, "load", return_value=None):
            self.assertFalse(predict("院子里结满了蓝莓。").kind)
        with patch.object(semantic, "load", side_effect=AssertionError("disabled")):
            beat, _ = direction("刚刚摘了两串草莓。", perceive("刚刚摘了两串草莓。", START), Decision(),
                                None, [], neural=False)
            self.assertEqual(beat.kind, "plain")

    def test_no_phrase_injection_after_retraction(self):
        with temporary() as r:
            for i in range(2):
                r.say("我们把早安叫「摇铃铛」。", "摇铃铛，天亮啦。")
                r.now += timedelta(days=8)
            source = habit(r).samples[0].source
            msg, = r.service.store.messages_by_ids(source.pair[:1])
            r.service.store.mark_recalled(msg["mid"])
            r.restart()
            self.assertNotIn("摇铃铛", r.say("早安。"))


if __name__ == "__main__":
    unittest.main()
