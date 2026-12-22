"""重放相同的作品、不同的当事人、撤回、换说话模型、旧页和缺少回应。"""

from __future__ import annotations

import json
from datetime import timedelta
from types import SimpleNamespace
import unittest

from giftia.forms_of_address import Guard, key, stopped
from giftia.provenance import anchors, turn_version
from giftia.psyche import Decision
from giftia import familiarity
from role_service import Conflict
from web_history import HistoryView
from twelfth_company import (
    TITLE,
    HEARD,
    PORTION,
    PICK,
    ASK,
    JOKE,
    CHIME,
    NOTE,
    FREE,
    OWNER,
    seed,
    familiar,
    changed,
    turn,
    isolated,
    book,
    selected,
    act,
)
from verify_origins import temporary


class Address(unittest.TestCase):
    def test_request_only_and_reallow(self):
        with temporary() as r:
            turn(r, "以后叫我星野吧。", "好呀，星野。", key="before")
            h = r.service.hub
            self.assertEqual(h.handler_name, "星野")
            stop = turn(r, "以后别这么叫我。", "好的，星野。")
            self.assertEqual(stop["action"], "address_stop")
            self.assertNotIn("星野", stop["reply"])
            self.assertFalse(h.handler_name)
            state = h.conversation_state()
            self.assertNotIn("星野", state.store.state_get(key(state)))
            self.assertTrue(Guard(state).contains("星野"))
            h._on_draft(SimpleNamespace(layer="normal", preferred_name="星野"))
            self.assertEqual(h.handler_name, "")
            r.restart()
            h = r.service.hub
            for line, answer in (
                ("我回来了。", "星野，回来啦。"),
                ("我之前叫星野。", "早安，星野。"),
                ("朋友说以后叫我星野。", "在的呀，星野。"),
                ("我叫星野。", "星野，你在呀。"),
                ("忘掉我们的相处习惯。", "嗯，星野。"),
                ("晚安。", "晚安星野。"),
            ):
                self.assertNotIn("星野", turn(r, line, answer)["reply"])
                self.assertFalse(h.handler_name)
            history = HistoryView(h.store, OWNER, r.service.binding(OWNER))
            self.assertFalse(history.can_voice("好呀，星野。"))
            self.assertTrue(history.can_voice("好呀。"))
            self.assertIn("星野", history.ordinary(["before"])["before"]["reply"])
            with self.assertRaises(Conflict):
                r.service.chat(OWNER, "before", "以后叫我星野吧。", r)
            self.assertEqual(turn(r, "以后还可以叫我星野。", "好，星野。")["reply"], "好，星野。")
            self.assertEqual(h.handler_name, "星野")

    def test_do_not_touch_other_people_and_other_words(self):
        for line in (
            "他让我以后别这么叫我。",
            "今天先别这么叫我。",
            "别叫我起床。",
            "她说别叫我小荷。",
            "如果以后别这么叫我。",
            "翻译：别叫我阿秋。",
            "不要不叫我小荷。",
        ):
            self.assertIsNone(stopped(line), line)
        with temporary() as r:
            turn(r, "我叫宁宁。", "宁宁，早安。")
            h = r.service.hub
            self.assertEqual(h.handler_name, "宁宁")
            turn(r, "以后别叫我宁宁了。", "行。", who="another-guest")
            self.assertEqual(h.handler_name, "宁宁")
            turn(r, "以后别叫我小雨了。", "好，小雨。")
            self.assertEqual(h.handler_name, "宁宁")
            self.assertEqual(turn(r, "刚下了小雨。", "我喜欢这种小雨天。")["reply"], "我喜欢这种小雨天。")
            self.assertEqual(
                turn(r, "你好。", "小雨，下午好。", who="another-guest")["reply"], "小雨，下午好。"
            )
            turn(r, "你好。", "小雨，你好。")
            self.assertEqual(h.last_reply_text, "你好。")
            self.assertEqual(h.handler_name, "宁宁")
            self.assertNotIn("小雨", h.store.state_get(key(h.conversation_state())))

    def test_spontaneous_term_and_stale_generation(self):
        with temporary() as r:
            turn(r, "今天风好大。", "小太阳，别被风吹跑了。")
            turn(r, "以后不要再这样叫我了。", "好。")
            self.assertNotIn("小太阳", turn(r, "我回来啦。", "小太阳，欢迎回来。")["reply"])
            s = r.service
            with s.db.turn():
                p = s.prepare(OWNER, "我还有件事。", "test", s.binding(OWNER))
                h = s.hub
                guard = Guard(h.conversation_state())
                guard.change("小书虫", True)
                self.assertNotEqual(p.evidence_version, turn_version(h))
                with self.assertRaises(Conflict):
                    s.commit(p, OWNER, "test", "hash", "小书虫，怎么啦？")

    def test_today_is_not_forever(self):
        with temporary() as r:

            def check():
                return bool(r.service.hub.psyche_at(r.now).joke_boundary)

            for line in ("这回别逗我。", "今天别开玩笑。", "先别打趣我。"):
                row = turn(r, line, "嘿嘿，逗你的啦。")
                self.assertNotIn("嘿", row["reply"])
                self.assertNotIn("永远", row["reply"])
                self.assertTrue(check())
                r.restart()
                turn(r, "嗯。")
                self.assertTrue(check())
                r.now += timedelta(days=1)
                self.assertFalse(check())
            turn(r, "他说以后别逗我。")
            self.assertFalse(check())
            turn(r, "以后别逗我。")
            self.assertTrue(check())
            for line in ("我室友欢迎你开玩笑。", "你可以开玩笑吗？", "今天可以逗我。"):
                turn(r, line)
                self.assertTrue(check(), line)
            turn(r, "今天别开玩笑。")
            r.now += timedelta(days=30)
            r.restart()
            turn(r, "回来了。")
            self.assertTrue(check())
            turn(r, "以后欢迎你开玩笑。")
            self.assertFalse(check())

    def test_rule_survives_loss_of_ordinary_history(self):
        with temporary() as r:
            turn(r, "以后别开我的玩笑。", "好。", key="rule")
            h = r.service.hub
            state = h.conversation_state()
            # 模拟普通窗口和传记都不再保留此事，只有仍可核验的分寸设置。
            self.assertTrue(anchors(state, "play_rule"))
            state.store.state_set("psyche:v1:" + state.key, "[]")
            state.store.state_set("anchor:v1:episode:" + state.key, "[]")
            r.restart()
            turn(r, "在吗？")
            self.assertTrue(r.service.hub.psyche_at(r.now).joke_boundary)
            r.service.retract(OWNER, "rule")
            self.assertFalse(r.service.hub.psyche_at(r.now).joke_boundary)

    def test_unrelated_retraction_keeps_limits_without_restoring_words(self):
        with temporary() as r:
            turn(r, "以后不要逗我了。", key="rule")
            turn(r, "栀子开了。", key="plant")
            r.service.retract(OWNER, "plant")
            r.restart()
            turn(r, "嗨。")
            self.assertTrue(r.service.hub.psyche_at(r.now).joke_boundary)
            self.assertNotIn("逗我", str(r.context["history"]))
            turn(r, "以后可以开玩笑。")
            turn(r, "水快开了。", key="water")
            r.service.retract(OWNER, "water")
            self.assertFalse(r.service.hub.psyche_at(r.now).joke_boundary)


class Shared(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = seed()
        cls.path = folder.__enter__()
        cls.addClassCleanup(folder.__exit__, None, None, None)

    def source(self):
        return isolated(self.path, 122)

    def test_new_sketch_or_wait(self):
        marks = set()
        for label in (
            "detail",
            "thanks",
            "none",
            "pass",
            "unrelated",
            "recall",
            "remove_hearing",
            "removed",
            "reset",
            "withdraw",
            "not_now",
            "busy",
            "direct",
            "stuck",
            "pause_fresh",
        ):
            with self.subTest(label=label), self.source() as r:
                data = changed(r, label)
                marks.add(data["seal"])
                result = data["story"][-1]
                self.assertEqual(data["spoke"], label == "detail", result)
                self.assertEqual(result["action"] == "offer_sketch", label == "detail", data)
                if label == "detail":
                    self.assertNotIn("播放", result["reply"])
                    self.assertIn("四小节", result["reply"])
                    self.assertFalse(r.context["tools"])
                    self.assertNotEqual(turn(r, FREE)["action"], "offer_sketch")
                    no = turn(r, "我今天没带耳机。", "那你是不是不喜欢我？")
                    self.assertEqual(no["action"], "audition_later")
                    self.assertNotIn("喜欢", no["reply"])
                    self.assertNotIn("offer_sketch", turn(r, FREE)["action"])
                if label == "direct":
                    self.assertEqual(result["reply"], "15")
                if label == "stuck":
                    self.assertNotIn("曲子", result["reply"])
        self.assertEqual(len(marks), 1)

    def test_same_words_different_contexts(self):
        for label in (
            "both",
            "quoted",
            "only_her",
            "one_sided",
            "recalled",
            "correction",
            "stop",
            "quiet",
            "other_version",
            "other_work",
            "gap",
            "repair",
            "later",
            "removed",
            "expired",
        ):
            with self.subTest(label=label), self.source() as r:
                result = familiar(r, label)
                h = r.service.hub
                self.assertEqual(result["action"] == "familiar_aside", label == "both", result)
                self.assertNotIn("老梗", result["reply"])
                if label == "both":
                    self.assertEqual(h.last_decision.comparison, "洗衣机")
                    self.assertNotIn("洗衣机", r.context["system"])
                    self.assertEqual(r.context["history"][-1]["role"], "user")
                    self.assertIn("洗衣机", r.context["history"][-1]["content"])
                    self.assertFalse(r.context["tools"])
                    self.assertGreaterEqual(len(h.last_decision.sources), 6)
                else:
                    self.assertNotIn("洗衣机", str(r.context["history"]))
                    self.assertIn("familiar_aside", result["inhibited"])

    def test_one_work_and_one_person(self):
        with self.source() as r:
            before = book(r).hobby_history()
            row = turn(r, PICK, "那就听你的，两个人都选第一稿。", key="pick")
            self.assertEqual(row["action"], "different_picks")
            r.restart()
            row = turn(r, ASK, "我选第一稿，你喜欢第二稿。")
            self.assertIn("你喜欢第一稿", row["reply"])
            self.assertIn("第二稿", row["reply"])
            self.assertEqual(selected(book(r).hobbies.named("", [TITLE])[0]), 2)
            self.assertEqual(before, book(r).hobby_history())
            self.assertNotEqual(turn(r, ASK, who="another-guest")["action"], "different_picks")
            r.service.retract(OWNER, "pick")
            r.restart()
            after = turn(r, ASK, "我记得你选第一稿。")
            self.assertNotIn("第一稿", after["reply"])
            self.assertNotIn("第一稿", str(r.context["history"]))
            self.assertEqual(before, book(r).hobby_history())
        with self.source() as r:
            for text in (
                "朋友说" + PICK,
                "如果" + PICK,
                "请你帮我分析" + PICK,
                PICK.replace("第一稿", "第三稿"),
            ):
                self.assertNotEqual(turn(r, text)["action"], "different_picks")
            self.assertFalse(anchors(book(r).journal.state, "audience"))

    def test_did_not_hear_and_never_autoplay(self):
        with self.source() as r:
            h = r.service.hub
            for t in (
                PORTION.replace("刚听过", "想听"),
                "同学说" + PORTION,
                "如果" + HEARD,
                HEARD.replace("听完了", "没听过"),
                HEARD.replace("第二稿", "第三稿"),
                "我没说我已经听过了。",
            ):
                self.assertNotEqual(turn(r, t)["action"], "heard_piece")
            self.assertFalse(anchors(book(r).journal.state, "audience"))
            seen = turn(r, PORTION, "你已经听完了整首。")
            self.assertEqual(seen["action"], "heard_piece")
            self.assertNotIn("整首", seen["reply"])
            self.assertTrue(h.last_decision.text_only)
            self.assertEqual(turn(r, NOTE)["action"], "heard_piece")
            tokens = json.loads(h.store.state_get("anchor:v1:audience:" + h.conversation_state().key))
            self.assertEqual(len(tokens), 2)
            self.assertNotIn("节奏", str(tokens))
            self.assertNotIn(TITLE, str(tokens))

    def test_artifact_and_scope_inflight(self):
        with self.source() as r:
            familiar(r)
            turn(r, HEARD)
            s = r.service
            with s.db.turn():
                turn_ = s.prepare(OWNER, CHIME, "draft", s.binding(OWNER))
                h = s.hub
                self.assertEqual(h.last_decision.action, "familiar_aside")
                (original,) = book(r).hobbies.named("", [TITLE])
                act(book(r), original, "project_remove")
                self.assertNotEqual(turn_.evidence_version, turn_version(h))
                with self.assertRaises(Conflict):
                    s.commit(turn_, OWNER, "draft", "hash", "这台洗衣机。")
            self.assertFalse(s.saved(OWNER, "draft"))
        with self.source() as r:
            familiar(r)
            s = r.service
            state = s.hub.conversation_state()
            name = "anchor:v1:audience:" + state.key
            log = json.loads(s.store.state_get(name))
            log[0][-1] = "0" * 32
            s.store.state_set(name, json.dumps(log))
            turn(r, HEARD)
            self.assertNotEqual(turn(r, CHIME)["action"], "familiar_aside")

    def test_joke_never_demands_a_repair(self):
        with self.source() as r:
            original = book(r).hobby_history()
            turn(r, JOKE, "这台洗衣机，可不能怪你啊。")
            got = turn(r, "我刚才在开玩笑，你当真了。", "我早就看出来了，我知道你原谅我了。")
            self.assertEqual(got["action"], "take_joke")
            self.assertNotIn("原谅", got["reply"])
            self.assertEqual(book(r).hobby_history(), original)
        for raw in ("我替你播放了。", "现在放给你听。", "你不喜欢我吗？", "明天一定听哦。", "记得下次补偿我。"):
            result = familiarity.work_response(Decision("audition_later"), raw)
            self.assertEqual(result, "好，先放一边。", raw)

    def test_withdraw_all_uses_of_one_image_and_last_real_vote(self):
        with self.source() as r:
            familiar(r)
            turn(r, "以后别再提那个比方了。")
            self.assertFalse(anchors(book(r).journal.state, "simile"))
            turn(r, HEARD)
            self.assertNotEqual(turn(r, CHIME)["action"], "familiar_aside")
            turn(r, PICK)
            turn(r, PORTION)
            turn(r, "我今天没带耳机。")
            turn(r, "我收回刚才那条评价。")
            self.assertNotIn("第一稿", turn(r, ASK, "你喜欢第一稿。")["reply"])


if __name__ == "__main__":
    unittest.main()
