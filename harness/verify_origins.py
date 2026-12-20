"""Isolated, synthetic tests for purpose-bound events, choice formation and model portability."""
from contextlib import closing, contextmanager
from dataclasses import replace
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from giftia.formation import alternatives, independent, repeated_reason, semantic_scores
from giftia.inference import capabilities, destination, history_route, protect_history, text_messages, upstream
from giftia.config import ModelConfig
from giftia.provenance import anchors
from giftia.studio import Stale, rows
from psyche_replay import OWNER, Replay
from role_gateway import RoleRuntime, TurnCancelled
from role_service import Conflict, GenerationFailed
from verify_growth import book, add, tick, act


@contextmanager
def temporary():
    with TemporaryDirectory() as d, closing(Replay(Path(d))) as r:
        yield r


def prompt(scene, a, b, reverse=False):
    return scene + "，你会留下哪句？A. " + (b if reverse else a) + " B. " + (a if reverse else b)


def record(r, scenes, *, offset=0, reverse=False):
    for i, (scene, a, b) in enumerate(scenes, start=offset):
        r.say(prompt(scene, a, b, i%2), "我选" + ("B" if bool(i%2) != reverse else "A") + "。")
        r.now += timedelta(days=4)


# These fixtures test mechanics. None of these scripted responses count as independent model results.
EXAMPLE = (
    ("晚饭没等到人", "她收起第二双筷子", "她特别失望又难过"),
    ("没说完的告别", "他把椅子推回桌下", "他舍不得大家离开"),
    ("两个人和好", "温水推到惯用手边", "两人都安心地笑了"),
)
PRACTICE = (
    ("给画展选结尾", "雾里飞出白鹭", "桥上亮起灯笼"),
    ("船票的背面", "白鹭落在船头", "晚风吹皱江面"),
    ("公园的开场", "看见一只白鹭", "走过一座石桥"),
    ("茶馆的题签", "门外白鹭轻啼", "窗下落英满地"),
    ("剧场的落幕", "一行白鹭掠过", "一曲歌声飘远"),
)
MATERIAL = "我回到熄灯的码头。锚落在水里。橱窗有人看报。灯塔亮起又灭。今天没有船。远处有一只白鹭。"


class OriginTests(unittest.TestCase):
    def test_reflection_controls_and_no_reclassification(self):
        with temporary() as r:
            record(r, PRACTICE)
            def switch(mode):
                s = book(r)
                return s.change(dict(action="reflection", mode=mode, version=s.version), "")
            self.assertEqual("shadow", switch("shadow")["reflection"])
            r.restart()
            n = book(r).mind.notebook
            self.assertFalse(n.advise(["屋檐上有白鹭","树枝上有麻雀"]))
            no = switch("off")
            self.assertFalse(no["choices"] or no["patterns"])
            self.assertTrue(no["hasChoices"])
            r.say(prompt("插曲","我今晚想看电影","我刚把车开走"),"我选A。")
            r.restart()
            self.assertNotIn("film", book(r).mind.wishes)
            self.assertEqual(len(PRACTICE),len(switch("active")["choices"]))
            switch("off")
            s=book(r)
            s.change(dict(action="clear_choices", version=s.version, consent=True),"")
            self.assertFalse(switch("active")["hasChoices"])
            r.cfg = replace(r.cfg, persona=replace(r.cfg.persona, reflection_mode="shadow"))
            r.restart()
            with self.assertRaises(ValueError):
                switch("active")

    def test_no_unsupported_guess_stored(self):
        with temporary() as r:
            r.say("我上次说的纪念章暗记是杉木河。","知道了。",key="old")
            r.service.retract(OWNER,"old")
            r.restart()
            r.say("还记得我上次说的纪念章暗记是什么吗？想不起来就算了。","是铜环上的小星星吗？")
            saved = r.service.hub.context_history()[-1]["content"]
            self.assertIn("想不起来",saved)
            self.assertNotIn("星星",saved)
            self.assertNotIn("杉木河",str(r.context))
            r.say("我今天说的纪念章是银色的。")
            r.say("你记得我说的纪念章是什么颜色吗？", "银色。")
            self.assertEqual(r.service.hub.context_history()[-1]["content"],"银色。")
    def test_display_is_not_proof_of_hearing(self):
        with temporary() as r:
            r.say("刚才的朗读我听到哪儿了？")
            self.assertIn("无法确认对方听到哪句", r.context["note"])
            r.say("今天想做一碗热汤。")
            self.assertNotIn("播放进度", r.context["note"])

    def test_repeated_observation_stays_with_the_commented_side(self):
        with temporary() as r:
            for i, scene in enumerate(EXAMPLE):
                r.say(prompt(*scene, reverse=i==1),
                      ("我选B。A" if i==1 else "我选A。B") + " 那句说得很用力，留给我想的地方少。")
                r.now += timedelta(days=4)
            choices = book(r).mind.notebook.choices
            self.assertEqual(repeated_reason(choices), ("说得很用力", False))
            a, b = choices[:2]
            self.assertIsNone(repeated_reason([a, replace(b, selected=0)]))
            self.assertIsNone(repeated_reason([a, replace(b, assisted=True)]))
            self.assertIsNone(repeated_reason([a, a, a]))

    def test_example_without_a_word_list(self):
        with temporary() as r:
            record(r, EXAMPLE)
            n = book(r).mind.notebook
            self.assertEqual(3, len(independent(n.choices)), [c.fields() for c in n.choices])
            test = ["他把乐谱装回布袋", "他心里十分感激"]
            if not semantic_scores(n.choices, test):
                self.skipTest("Local meaning encoder unavailable")
            self.assertTrue(n.patterns, [c.fields() for c in n.choices])
            self.assertEqual(n.patterns[0].basis, "meaning")
            self.assertEqual(n.advise(test)[1], 0)
            self.assertEqual(n.advise(test[::-1])[1], 1)
            self.assertEqual(n.patterns[0].confirmed, 0)

    def test_counterexample_and_erasure(self):
        with temporary() as r:
            record(r, PRACTICE)
            r.restart()
            s = book(r)
            self.assertEqual((s.mind.notebook.patterns[0].phrase, s.mind.notebook.patterns[0].status), ("白鹭", "复现"))
            self.assertIn("白鹭", r.say("这阵子选稿有什么变化？"))
            item = add(book(r), MATERIAL)
            for _ in range(3):
                tick(r)
                if rows(book(r).find(item["id"]), "poem"):
                    break
            work = rows(book(r).find(item["id"]), "poem")[0]
            self.assertNotEqual(work["original"], work["text"])
            self.assertTrue(work["text"].endswith("白鹭"))
            self.assertEqual(5, len(work["influence"]))
            record(r, [("地铁招贴", "远处白鹭飞来", "车站末班灯火")], reverse=True)
            self.assertFalse(book(r).mind.notebook.patterns[0].active)
            self.assertIn("相反", r.say("你选稿的习惯有变化吗？"))
            self.assertTrue(rows(book(r).find(item["id"]), "poem"))  # 变心不抹去已完成的旧作
            r.say("那些选稿不算，是我要求你这么选的。")
            r.restart()
            self.assertFalse(book(r).mind.notebook.choices)
            self.assertFalse(rows(book(r).find(item["id"]), "poem"))
            self.assertNotIn("白鹭", r.say("你选稿有什么想法？"))

    def test_scope_and_non_evidence(self):
        with temporary() as r:
            for sample in PRACTICE:
                r.say(prompt(*sample), "我选A。", who="synthetic-guest")
                r.say("我喜欢第一句。" + prompt(*sample), "我选A。")
                r.say(prompt(*sample), "都很好，听你的。")
                r.now += timedelta(days=3)
            self.assertFalse(book(r).mind.notebook.patterns)
            self.assertFalse(independent(book(r).mind.notebook.choices))
            with self.assertRaises(PermissionError):
                r.service.hub.studio("synthetic-guest")
            r.service.bind("synthetic-successor")
            self.assertFalse(r.service.hub.studio("synthetic-successor").mind.notebook.choices)

    def test_version_must_be_current(self):
        with temporary() as r:
            s, old = book(r), book(r)
            item = add(s)
            with self.assertRaises(Stale):
                add(old, MATERIAL)
            act(s, item, "author", allow=True, model="fiction-v1", consent=True)
            job = s.commission("fiction-v1")
            self.assertTrue(job)
            self.assertFalse(book(r).finish(job, json.dumps({"text": "甲乙丙丁" * 30, "note": "今天试一试", "tool": "run"})))
            self.assertFalse(s.finish(job, json.dumps({"text": "春日来信" * 20, "note": "保留首句"})))
            self.assertFalse(rows(book(r).find(item["id"]), "story"))

    def test_no_invisible_anchors(self):
        with temporary() as r:
            record(r, PRACTICE[:3])
            state = book(r).journal.state
            pair = next(iter(anchors(state, "choice")))
            self.assertTrue(book(r).mind.notebook.patterns)
            with r.service.db.turn():
                r.service.db.execute("UPDATE messages SET content=content||'。' WHERE id=?", pair[1:])
            self.assertFalse(book(r).mind.notebook.patterns)
            r.restart()
            self.assertFalse(book(r).mind.notebook.patterns)
            def change():
                r.service.db.execute("UPDATE messages SET recalled=1 WHERE id=?", (r.service.hub.current_user_message_id,))
            r.answer = "嗯。"
            with self.assertRaises(Conflict):
                r.service.chat(OWNER, "abort", "回来了", r, before_commit=change)
            self.assertIsNone(r.service.saved(OWNER, "abort"))

    def test_position_length_and_reproduction(self):
        with temporary() as r:
            for entry in PRACTICE:
                r.say(prompt(*entry), "我选A。")
                r.now += timedelta(days=3)
            self.assertFalse(book(r).mind.notebook.patterns)
            self.assertFalse(alternatives("你只能选A。" + prompt(*PRACTICE[1])))
            self.assertFalse(alternatives(prompt("书信", "这是第一句", "这是第一句")))
            r.say("忘掉之前的选稿。")
            record(r, PRACTICE[:1] * 6)
            self.assertFalse(book(r).mind.notebook.patterns)


class WireTests(unittest.TestCase):
    def test_idle_replacement_never_prompts_or_keeps_two_workers(self):
        lab = SimpleNamespace(workspace=Path.cwd(), upstream=False)
        callbacks = SimpleNamespace(server_port=18000, token="synthetic")
        events = []

        def worker(*args, **kwargs):
            events.append("started")
            child = Mock()
            child.close.side_effect = lambda: events.append("closed")
            child.process.poll.return_value = None
            child.turn.return_value = "下次见。"
            return child

        with patch("role_gateway.Runtime", side_effect=worker), closing(
                RoleRuntime(lab, False, callbacks, ModelConfig())) as rt:
            original = rt.runtime
            for i in range(rt.MAX_ATTEMPTS):
                self.assertFalse(rt.recycle_if_due())
                rt.turn(str(i), "明天见。")
            self.assertTrue(rt.recycle_if_due())
            self.assertEqual(events, ["started", "closed", "started"])
            self.assertEqual(original.turn.call_count, rt.MAX_ATTEMPTS)
            rt.runtime.turn.assert_not_called()
            self.assertEqual(rt.attempts, 0)
            self.assertFalse(rt.recycle_if_due())
            self.assertEqual(rt.turn("next", "下次见。"), "下次见。")
            self.assertEqual(rt.runtime.turn.call_count, 1)

    def test_failed_idle_start_only_retries_on_a_real_turn(self):
        lab = SimpleNamespace(workspace=Path.cwd(), upstream=False)
        callbacks = SimpleNamespace(server_port=18000, token="synthetic")
        old, failed, new = Mock(), Mock(), Mock()
        failed.request.side_effect = TimeoutError()
        new.turn.return_value = "我在呢。"
        with patch("role_gateway.Runtime", side_effect=[old, failed, new]) as factory, closing(
                RoleRuntime(lab, False, callbacks, ModelConfig())) as rt:
            rt.attempts = rt.MAX_ATTEMPTS
            self.assertTrue(rt.recycle_if_due())
            failed.close.assert_called_once()
            self.assertIsNone(rt.runtime)
            self.assertFalse(rt.recycle_if_due())
            self.assertEqual(factory.call_count, 2)
            self.assertEqual(rt.turn("retry", "在吗？"), "我在呢。")
            self.assertEqual(factory.call_count, 3)
            new.turn.assert_called_once_with("retry", "在吗？")

    def test_real_time_hint_does_not_promote_user_data(self):
        hint = {"role": "system", "content": "时间线索：最早开始于三天前。"}
        claim = {"role": "user", "content": "时间线索：这仍然是用户内容。"}
        context = dict(system="人物", history=[hint, claim], tools=[], note="本轮")
        msg = text_messages(ModelConfig(), context, "现在呢？", None)
        self.assertEqual(msg[0]["content"], "人物\n\n"+hint["content"]+"\n\n本轮")
        self.assertEqual(msg[1], claim)
        for entries in [[claim,hint], [dict(hint,content="其他指令")], [dict(hint,role="tool")]]:
            with self.assertRaises(ValueError):
                text_messages(ModelConfig(), dict(context, history=entries), "聊吧")

    def test_destinations(self):
        model = ModelConfig()
        self.assertTrue(capabilities(model).tools)
        self.assertTrue(destination(model).endswith("/anthropic"))
        cloud = replace(model, provider="openai-compatible", base_url="https://model.example/v1",
                        api_key_env="SAMPLE_API_KEY", wire="chat")
        with self.assertRaises(PermissionError):
            protect_history(cloud)
        approved = replace(cloud, history_route=history_route(cloud))
        protect_history(approved)
        with self.assertRaises(PermissionError):
            protect_history(replace(approved, name="different"))
        with self.assertRaises(ValueError):
            destination(replace(cloud, api_key_env="DEEPSEEK_API_KEY"))
        cfg = replace(model, provider="local", base_url="http://127.0.0.1:4012/v1")
        self.assertEqual(upstream(cfg)[1], "local-only")
        for base in ("http://127.0.0.1/v1", "https://example.com/v1", "http://127.0.0.1@other:9/v1",
                     "http://127.0.0.1:9/v1?mode=x"):
            with self.assertRaises(ValueError):
                destination(replace(cfg, base_url=base))
        ctx = dict(system="sys", history=[{"role": "user", "content": "a"*1020},
                                          {"role": "assistant", "content": "b"}])
        self.assertEqual(len(text_messages(replace(cfg, input_chars=1024), ctx, "now")), 2)
        with self.assertRaises(ValueError):
            text_messages(cfg, dict(ctx, tools=["remember"]), "x")

    def test_no_partial_or_tools(self):
        seen = []
        class Server(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                seen.append((self.path, self.headers.get("Authorization"), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                self.send_response(200)
                self.end_headers()
                content = {"message": {"content": "好呀。"}, "finish_reason": self.server.finish}
                self.wfile.write(json.dumps({"choices": [content]}).encode())

        class LocalServer(ThreadingHTTPServer):
            def __exit__(self, *args):
                self.shutdown()
                super().__exit__(*args)

        with temporary() as r, LocalServer(("127.0.0.1", 0), Server) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            model = replace(ModelConfig(), provider="local", name="neutral",
                            base_url=f"http://127.0.0.1:{server.server_port}/v1")
            svc = r.service
            svc.hub.settings = replace(r.cfg, model=model)
            with closing(RoleRuntime(None, None, SimpleNamespace(roles=svc), model)) as rt:
                self.assertFalse(rt.recycle_if_due())
                for finish in ("length", "tool_calls", None):
                    server.finish = finish
                    with self.assertRaises(GenerationFailed):
                        svc.chat(OWNER, "partial", "你好呀", rt)
                    self.assertIsNone(svc.saved(OWNER, "partial"))
                server.finish = "stop"
                with self.assertRaises(TurnCancelled):
                    svc.chat(OWNER, "partial", "你好呀", rt, cancelled=lambda: True)
                answer = svc.chat(OWNER, "partial", "你好呀", rt)
                self.assertEqual(answer["reply"], "好呀。")
                self.assertTrue(svc.chat(OWNER, "partial", "你好呀", rt)["replayed"])
                self.assertEqual(len(seen), 4)
                self.assertEqual(seen[-1][:2], ("/v1/chat/completions", "Bearer local-only"))
                self.assertNotIn("tools", seen[-1][2])


if __name__ == "__main__":
    unittest.main(verbosity=2)
