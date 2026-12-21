"""通过正式接话、提交和撤回入口，使用本机虚构会话。"""

from dataclasses import replace
from datetime import timedelta
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from giftia import endings, semantic, turn_model
from giftia.appraisal import perceive
from giftia.cadence import Beat
from giftia.provenance import turn_version
from giftia.turntaking import Shift, setback
from psyche_replay import OWNER, START
from role_service import Conflict
from verify_origins import temporary


def ask(r, text, reply="嗯。", **kwargs):
    r.now += timedelta(seconds=12)
    r.say(text, reply, **kwargs)
    shift = r.service.hub.last_shift
    return shift.kind if shift else ""


class Timing(unittest.TestCase):
    def test_names_answer_calls_not_requests_for_names(self):
        with temporary() as r:
            for text in ("汐音？", "艾拉！", "小汐～", "汐音，在吗", "汐音——", "汐音，汐音？"):
                self.assertEqual(ask(r, text), "call", text)
            for text in (
                "你的名字是什么？",
                "你知道汐音是什么意思吗？",
                "有个新角色叫小汐。",
                "你怎么这么早就起了？",
            ):
                self.assertNotEqual(ask(r, text), "call", text)

    def test_wait_through_pause_restart_and_payoff(self):
        with temporary() as r:
            self.assertEqual(ask(r, "先听我讲完，分几条发。"), "hold")
            r.restart()
            self.assertEqual(ask(r, "我骑车去跟朋友碰面", "所以你一定很想快点见他。"), "hold")
            self.assertNotIn("一定", r.service.hub.last_reply_text)
            self.assertEqual(ask(r, "结果我们俩都骑到了对方家门口。"), "turn")
            self.assertNotEqual(ask(r, "对了，给我一道二次方程"), "hold")

    def test_ended_floor_not_reopened(self):
        with temporary() as r:
            for text in (
                "我打完球刚回来。",
                "我先说完了，她还在想。",
                "别等我说完，给点建议。",
                "听我说完了，现在换你。",
                "他说完就走了",
                "我打好饭了",
            ):
                self.assertNotEqual(ask(r, text), "hold", text)
            ask(r, "别接话，让我讲完。")
            self.assertNotEqual(ask(r, "不用等，给我一个办法。"), "hold")

    def test_visitor_and_missing_private_pair(self):
        with temporary() as r:
            ask(r, "等我发完。", "嗯。", key="first")
            self.assertFalse(ask(r, "汐音？", who="synthetic-guest"))
            self.assertEqual(ask(r, "昨天跟同事聚餐", key="second"), "hold")
            self.assertTrue(r.service.hub.last_shift.sources)
            r.service.retract(OWNER, "second")
            r.restart()
            self.assertNotEqual(ask(r, "昨晚快到寝室时"), "hold")

    def test_wait_is_short_lived(self):
        with temporary() as r:
            ask(r, "等我发完。")
            r.now += timedelta(minutes=15)
            self.assertFalse(ask(r, "我在回家路上。"))

    def test_direct_constraints_and_request_revision(self):
        with temporary() as r:
            ask(r, "先别打岔，我没发完")
            self.assertNotEqual(ask(r, "现在请解释一下万有引力。"), "hold")
            self.assertNotEqual(ask(r, "帮我写一句招呼。", "欢迎光临。"), "hold")
            with patch("giftia.turntaking.predict", return_value=turn_model.Prediction("revise", 3, "revise")):
                self.assertEqual(ask(r, "换个亲切点的"), "revise")
            self.assertEqual(ask(r, "六加九，只要结果。"), "literal")

    def test_explicit_no_crosstalk_and_retraction(self):
        with temporary() as r:
            self.assertEqual(ask(r, "我还是没入选。", key="loss"), "setback")
            self.assertEqual(r.service.hub.last_presence.expression, "tender")
            self.assertEqual(ask(r, "多好，路费都省了。"), "wry")
            self.assertTrue(r.service.hub.last_shift.sources)
            version = turn_version(r.service.hub)
            r.service.retract(OWNER, "loss")
            self.assertNotEqual(version, turn_version(r.service.hub))
            self.assertEqual(ask(r, "开玩笑的，其实还挺在意。"), "sincere")

    def test_bad_luck_and_success(self):
        for text in ("没选上。", "练了半天考砸了。", "还是没过", "快到我的时候就卖完了。"):
            self.assertTrue(setback(text), text)
        for text in (
            "我刚没上班。",
            "差点没赶上！",
            "幸好没被淘汰",
            "他没想到我入选了。",
            "笑坏了",
            "玩坏了吧？",
            "谁说没通过",
            "我怎么没抢上？",
            "要是没选上怎么办呢",
        ):
            self.assertFalse(setback(text), text)

    def test_goodbye_does_not_accept_offer(self):
        self.assertNotEqual(perceive("好啦，我先去买菜。", START).act, "accept")
        self.assertEqual(perceive("好啦。", START).act, "accept")
        with temporary() as r:
            self.assertEqual(ask(r, "好啦，我先去买菜。"), "away")

    def test_honesty(self):
        with temporary() as r:
            self.assertEqual(ask(r, "你记得陪我去山上捡松果那回吗？"), "outside")
            for line in (
                "你记得他说过陪我去山上玩吗？",
                "我们的小说里你跟我去爬山了，记得吗？",
                "约好你陪我去爬山，还记得吗？",
                "上次她陪我去捡贝壳，你记得吗？",
            ):
                self.assertNotEqual(ask(r, line), "outside", line)

    def test_disable_and_neural_absence(self):
        with temporary() as r:
            h = r.service.hub
            h.settings = replace(h.settings, persona=replace(h.settings.persona, natural_dialogue=False))
            self.assertFalse(ask(r, "汐音？", "嗯。你找我有什么事吗？"))
            self.assertIsNone(h.last_beat)
        with patch.object(semantic, "load", return_value=None):
            self.assertEqual(turn_model.predict("买到了？", "好呀。", "最后一个。").kind, "")
        with temporary() as r:
            h = r.service.hub
            h.settings = replace(h.settings, memory=replace(h.settings.memory, neural_recall=False))
            with patch("giftia.turntaking.predict", side_effect=AssertionError):
                ask(r, "旧车站门口。")
                self.assertEqual(ask(r, "汐音？"), "call")
                ask(r, "那里有一棵树。")

    def test_serious_message_cannot_continue_banter(self):
        with (
            temporary() as r,
            patch("giftia.turntaking.predict", return_value=turn_model.Prediction("play", 4, "play")),
        ):
            ask(r, "灯泡偷偷睡着了。")
            for line in (
                "家里的狗生病了。",
                "被人欺负很难过。",
                "骨头受伤了。",
                "我妈刚住院了。",
                "请别再开玩笑。",
            ):
                self.assertNotIn(ask(r, line), ("play", "company", "turn", "call"))

    def test_safe_rerender_on_inflight_change(self):
        with temporary() as r:
            ask(r, "等我讲完。", key="prev")

            def change(session, text, **kw):
                r.service.get_context(session)
                r.service.store.conn.execute(
                    "UPDATE messages SET recalled=1 WHERE id=?", (r.service.hub.last_shift.sources[0],)
                )
                return "嗯。"

            r.turn = change
            with self.assertRaises(Conflict):
                ask(r, "刚才去了操场")
            self.assertEqual(r.service.hub.last_shift.kind, "hold")


class LastLine(unittest.TestCase):
    def test_keep_substance_and_question_with_a_job(self):
        for reply in (
            "你喜欢哪一件呢？",
            "我没听懂。是你哥还是你姐？",
            "我指的是旧车站。你指的是哪儿？",
            "他问「你在吗？」你接下来打算做什么？",
            "把这行加到 [清单]。你会加吗？",
            "这是原文。你接下来打算做什么？",
            "恭喜。\\n[1] 你怎么看？",
            "好。那你打算怎么办呢？",
        ):
            self.assertEqual(endings.finish("我等到啦", reply, Beat("plain"), None), reply)
        for k in ("task", "play", "repair", "open"):
            a = "我想开个小吃店。你打算给我开多少工资？"
            self.assertEqual(endings.finish("你来当店长", a, Beat(k), None), a)

    def test_only_redundant_last_sentence(self):
        for kind, main, appendix in (
            ("setback", "啊，明明只差那一点。", "你接下来打算怎么办呢？"),
            ("call", "嗯？", "你现在是有什么心事吗？"),
            ("listen", "嗯，我明白。", "要不要我帮你想个办法？"),
        ):
            self.assertEqual(endings.finish("排队排了一个晚上。", main + appendix, Beat(kind), None), main)

    def test_soft_pause_never_forces_replacement_or_truncates_a_serious_message(self):
        with temporary() as r:
            ask(r, "就是")
            ask(r, "我今天决定搬走了。", "今天就决定了啊，那房子找好了吗？")
            shift = r.service.hub.last_shift
            self.assertFalse(shift and shift.kind == "hold" and shift.via == "context")
        emergency = "如果受伤了，先确认自己身边是否安全。"
        self.assertEqual(
            endings.finish("我刚才摔倒了。", emergency, Beat("brief"), Shift("hold", "context")), emergency
        )

    def test_no_rules_without_model(self):
        with patch.object(endings, "weights", side_effect=OSError):
            msg = "我替你惋惜了一下。你打算怎么办呢？"
            self.assertEqual(endings.finish("没赶上。", msg, Beat("listen"), None), msg)

    def test_persist_actual_reply_and_replay(self):
        with temporary() as r:
            ask(r, "等我讲完。")
            ask(r, "我去了一趟仓库", "你是打算在里面找东西吧？", key="one")
            row = r.service.saved(OWNER, "one")
            delivered = r.service.store.messages_by_ids([row["reply_id"]])[0]["content"]
            self.assertNotIn("找东西", delivered)
            count = r.calls
            replay = r.service.chat(OWNER, "one", "我去了一趟仓库", r)
            self.assertEqual(delivered, replay["reply"])
            self.assertEqual(r.calls, count)


class Unavailable(unittest.TestCase):
    def test_permanent_rejection_is_not_retried(self):
        from giftia.llm import DeepSeekLLM, LLMError, ModelConfig

        engine = DeepSeekLLM(ModelConfig(), api_key="offline-example")
        failure = HTTPError("https://example.invalid", 402, "private detail", {}, None)
        with (
            patch("urllib.request.urlopen", side_effect=failure) as call,
            patch("urllib.request.build_opener") as opener,
            patch("time.sleep") as wait,
        ):
            opener.return_value.open = call
            with self.assertRaisesRegex(LLMError, "HTTP 402$"):
                engine._post({})
            call.assert_called_once()
            wait.assert_not_called()

    def test_failed_turn_retains_message_without_exposing_provider_details(self):
        from web_gateway import GenerationFailed, WebWorker

        worker, roles = Mock(), Mock()
        worker.views = {"fixture": ("room", "binding")}
        roles.binding.return_value = "binding"
        worker.answer.side_effect = GenerationFailed("private detail")
        job = {"kind": "turn", "conversation": "room", "id": "example"}
        with patch("builtins.print") as log:
            WebWorker.run_job(worker, job, roles, Mock())
        worker.state.transition.assert_called_once()
        args, kwargs = worker.state.transition.call_args
        self.assertEqual((job, ("running", "committing"), "failed"), args)
        self.assertFalse(kwargs.get("drop_payload"))
        self.assertIn("重试回复", kwargs["error"])
        self.assertNotIn("private detail", repr((kwargs, log.mock_calls)))


if __name__ == "__main__":
    unittest.main()
