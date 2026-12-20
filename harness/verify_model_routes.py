"""Offline release preflight. No credentials, database or network required."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import tomllib
import unittest
from unittest.mock import patch

from giftia.inference import bounded_context, history_route, text_messages
from giftia.llm import DeepSeekLLM
from switch_model import ENV_NAME, describe, inputs, plan, target

OTHER = {"model": "alternate", "base_url": "https://server.invalid/bridge/v1"}
FAKE = "loopback-test-only"


class Routes(unittest.TestCase):
    def test_destination_needs_separate_permission(self):
        description = describe(OTHER)
        self.assertEqual(description["endpoint"], "https://server.invalid/bridge")
        self.assertFalse(description["writing"])
        self.assertTrue(description["tools"])
        with self.assertRaises(PermissionError):
            plan(dict(OTHER, key=FAKE))
        with self.assertRaises(PermissionError):
            DeepSeekLLM(target(OTHER), api_key=FAKE)
        offered = dict(OTHER, history_route=description["history_route"], key=FAKE)
        planned, _ = plan(offered)
        for update in (dict(model="alternate-2"), dict(wire="chat"),
                       dict(base_url="https://another.invalid/v1")):
            with self.assertRaises(PermissionError):
                plan({**offered, **update})
        self.assertNotIn(FAKE, str(describe(offered)))
        self.assertEqual(planned.api_key_env, ENV_NAME)

    def test_local_writes_no_cloud_credential(self):
        data = {"provider": "local", "model": "indoor", "base_url": "http://127.0.0.1:1919"}
        self.assertFalse(describe(data)["tools"])
        with self.assertRaises(ValueError):
            plan(dict(data, key=FAKE))
        with TemporaryDirectory() as d:
            f = Path(d)/"settings.local.toml"
            f.write_text("[model]\nwire='messages'\nhistory_route='old'\n[push]\nenabled=true\n")
            with patch.object(Path,"read_bytes",side_effect=AssertionError):
                model, key, settings, env = inputs(f, Path(d)/"unopened", data)
            self.assertIsNone(env)
            self.assertEqual(key, "local-only")
            self.assertEqual(model.history_route, "")
            result = tomllib.loads(settings.decode())
            self.assertTrue(result["push"]["enabled"])
            self.assertFalse(result["model"]["studio_writing"])
            self.assertEqual(result["model"]["base_url"],"http://127.0.0.1:1919/v1")

    def test_preserve_other_slots(self):
        cloud = dict(OTHER, wire="chat", input_chars=8000)
        cloud.update(key=FAKE, history_route=history_route(target(cloud)))
        with TemporaryDirectory() as d:
            env, cfg = Path(d)/"secrets", Path(d)/"settings.local.toml"
            env.write_text("DEEPSEEK_API_KEY=another-stand-in\nKEEP=1\n")
            _, _, settings, new = inputs(cfg, env, cloud)
            self.assertIn(b"DEEPSEEK_API_KEY=another-stand-in", new)
            self.assertNotIn(FAKE.encode(), settings)
            self.assertEqual(tomllib.loads(settings.decode())["model"]["input_chars"],8000)
            cfg.write_bytes(settings)
            env.write_bytes(new)
            _, _, original, restored = inputs(cfg, env, {"provider":"deepseek","model":"deepseek-flash","key":FAKE})
            self.assertIn(b"KEEP=1",restored)
            self.assertEqual(tomllib.loads(original.decode())["model"]["history_route"],"")
            self.assertEqual(tomllib.loads(original.decode())["model"]["wire"],"auto")

    def test_trim_complete_turns_only(self):
        hint = dict(role="system",content="时间线索：昨天。")
        older = [dict(role="user",content="先前"),dict(role="assistant",content="旧"*1010)]
        last = [dict(role="user",content="后面"),dict(role="assistant",content="是的")]
        source = dict(system="系统",history=[hint,*older,*last],note="不能遗漏")
        for wire in ("messages", "chat"):
            model = replace(target(OTHER), input_chars=1024, wire=wire)
            trimmed = bounded_context(model, source, "现在呢")
            self.assertEqual(trimmed["history"],[hint,*last])
            self.assertEqual(len(source["history"]),5)
            self.assertEqual(text_messages(model, source, "现在呢")[1:3],last)
            for block in ([{"type":"text","text":"整本书"*600}], [{"type":"image"}]):
                with self.assertRaises(ValueError):
                    bounded_context(model,source,"问题",block)


if __name__=="__main__":
    unittest.main(verbosity=2)
