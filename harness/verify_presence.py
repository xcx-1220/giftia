"""固定回复和隔离历史，检查神态、语音权限与降级。"""
from dataclasses import replace
import json
import shutil
import subprocess
import sys
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from psyche_replay import Replay, OWNER
from web_history import history_snapshot
import web_voice as voice
from voice_engine import short_name, FIXED
from voice_guard import matches
from voice_phrasing import clean, pause_ms


class Presence(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.r = Replay(Path(tmp.name))
        self.addCleanup(self.r.close)

    def view(self, principal=OWNER):
        return history_snapshot(self.r.path, principal, self.r.service.binding(principal))

    def test_motion_and_tone(self):
        r = self.r
        for _ in range(3):
            r.say("我通过考试啦，好开心！", "我也很开心！")
            r.now += timedelta(minutes=1)
        r.restart()
        with self.view() as history:
            rows = history.ordinary(["1", "2", "3"])
            styles = [rows[str(n)]["presence"] for n in range(1, 4)]
        self.assertEqual(set(styles[0]), {"expression", "gesture", "rate", "pitch", "pauseMs"})
        self.assertEqual(styles[0]["expression"], "bright")
        self.assertNotEqual(styles[0]["gesture"], "still")
        self.assertEqual(styles[1]["gesture"], "still")
        r.say("今天真累，什么都不想做。", "那就先歇一会儿。")
        with self.view() as history:
            quiet = history.ordinary(["4"])["4"]["presence"]
        self.assertEqual(quiet["expression"], "quiet")
        self.assertLess(quiet["rate"], styles[0]["rate"])
        self.assertGreater(quiet["pauseMs"], styles[0]["pauseMs"])

    def test_no_inner_state_for_visitors_and_disabled(self):
        self.r.say("遇到了一件很开心的事。", "我也很开心。", who="guest")
        with self.view("guest") as guest:
            self.assertNotIn("presence", guest.ordinary(["1"])["1"])
            with self.assertRaises(PermissionError):
                voice.authorized(guest, {"preview": True})
        self.r.cfg = replace(self.r.cfg, persona=replace(self.r.cfg.persona, expressive_delivery=False))
        self.r.restart()
        self.r.say("我通过啦。")
        with self.view() as history:
            self.assertNotIn("presence", history.ordinary(["2"])["2"])

    def test_authorized_fragments(self):
        self.r.say("用户原话", "你回来了呀。我想告诉你一件事。今天我把那本故事看到了最后一页。[m.1]")
        request = {"id": "1", "part": 0}
        with self.view() as history:
            self.assertEqual(voice.authorized(history, {"preview": True}), (voice.PREVIEW, None, False))
            first, style, more = voice.authorized(history, request)
            self.assertTrue(more)
            self.assertNotIn("用户原话", first)
            second, _, more = voice.authorized(history, dict(request, part=1))
            self.assertFalse(more)
            self.assertNotIn("[m.1]", second)
            self.assertEqual(style, history.ordinary(["1"])["1"]["presence"])
            self.assertIsNone(voice.authorized(history, dict(request, part=2)))
            for item in (dict(request, part=True), dict(request, part=-1), dict(request, text="代读"),
                         {"preview": 1}, {"text": "代读"}, {"id": 1}):
                with self.assertRaises(ValueError):
                    voice.authorized(history, item)
        self.r.service.retract(OWNER, "1")
        with self.view() as history:
            self.assertIsNone(voice.authorized(history, request))

    def test_unavailable_and_busy(self):
        with patch.object(voice, "ROOT", self.r.path.parent / "missing"):
            self.assertFalse(voice.available())
            with self.assertRaises(OSError):
                voice.synthesize("短句", {})
        with patch.object(voice, "available", return_value=True), voice.SLOT:
            with self.assertRaises(voice.VoiceBusy):
                voice.synthesize("短句", {})

    def test_no_markup_or_external_resources(self):
        self.assertEqual(voice.phrases("**那天** [m.123]\nhttps://example.org/path [p.21]"), ["那天"])
        self.assertEqual(voice.phrases("……"), [])
        text = "这是一个长句" * 120
        parts = voice.phrases(text)
        self.assertTrue(all(len(line) <= 30 for line in parts))
        self.assertEqual("".join(parts), text)


class Speech(unittest.TestCase):
    def test_normalize_without_changing_sign_or_numbers(self):
        self.assertEqual(clean("今天是2026-12-20。明天08:05，完成率75.3%。"),
                         "今天是二零二六年十二月二十日。明天八点零五分，完成率百分之七十五点三。")
        self.assertEqual(clean("14:00-15:30，-5℃。"), "十四点整到十五点三十分，负五摄氏度。")
        self.assertEqual(clean("1,254,110"), "一百二十五万四千一百一十")
        self.assertEqual(clean("Xiyin，试试 DeepSeek 和 AI。"), "汐音，试试 DeepSeek 和 AI。")
        self.assertEqual(clean("我写了[一封信](https://example.net/a)。[p.4]"), "我写了一封信。")
        self.assertEqual(clean("先看这段\n```py\nprint('ignore')\n```\n看完啦。"), "先看这段。看完啦。")

    def test_planned_breaths(self):
        text = "说到这个我突然想起上次看到的那封信后来我又回去读了一遍"
        self.assertEqual(voice.phrases(text), ["说到这个我突然想起上次看到的那封信", "后来我又回去读了一遍"])
        text = "你说要试试 DeepSeek 的 AI 语音，对吗？"
        self.assertEqual(voice.phrases(text), [text])
        for t in ("我要读完这个故事才能告诉你为什么我觉得结局其实很好", "这是一个无标点的长句" * 100):
            parts = voice.phrases(t)
            self.assertEqual("".join(parts), t)
            self.assertTrue(all(1 <= len(p) <= 26 for p in parts))
        self.assertLess(pause_ms("那天，", {}), pause_ms("那天。", {}))
        self.assertLess(pause_ms("好。", {"pauseMs": 130}), pause_ms("好。", {"pauseMs": 320}))

    def test_phonetic_guard(self):
        d = {"汐": ["xi"], "吸": ["xi"], "音": ["yin"]}
        self.assertTrue(matches("嗯，我是汐音。", "我是吸音", d))
        self.assertTrue(matches("那我就在这儿。", "那我就在这", d))
        self.assertFalse(matches("我不想再说。", "我想再说", d))
        self.assertFalse(matches("我已经想了好久还是不想读完这一页。", "我已经想了好久还是想读完这一页", d))
        self.assertFalse(matches("明天上午八点十五分见。", "明天上午八点五十分见", d))
        self.assertFalse(matches("好。那我就在这儿，陪你安静一会儿。", "好那我就在这儿陪你安静一会儿冷静一会", d))
        self.assertFalse(matches("晚安", "", d))

    def test_fixed_clips_are_exact_and_closed(self):
        bank = json.loads(Path(__file__).with_name("voice_sources").joinpath("short.json").read_bytes())
        self.assertEqual(bank.keys(), FIXED)
        self.assertNotEqual(short_name("嗯？"), short_name("嗯。"))
        self.assertIsNone(short_name("晚安，我先回去。"))
        self.assertIsNone(short_name("../preview"))
        with TemporaryDirectory() as tmp, patch.object(voice, "ROOT", Path(tmp)), patch.object(voice, "available", return_value=True):
            folder = Path(tmp) / "short"
            folder.mkdir()
            (folder / short_name("晚安。")).write_bytes(b"verified")
            with voice.SLOT:
                self.assertEqual(voice.synthesize("晚安。", {}), b"verified")
                with self.assertRaises(voice.VoiceBusy):
                    voice.synthesize("我在学习。", {})


def browser():
    source = Path(__file__).resolve().parent
    root = source / ".stage1" / "isla-presence" / "output" / "playwright"
    root.mkdir(parents=True, exist_ok=True)
    files = {path: str(source / "web" / name) for path, name in
             (("/", "index.html"), ("/chat.js", "chat.js"), ("/chat.css", "chat.css"))}
    files["/icons/icon-192.png"] = str(source.parent / "web" / "icons" / "icon-192.png")
    files["/isla-0659c342.webp"] = str(source / "web/isla-0659c342.webp")
    fixture = {"files": files, "sample": str(source.parent / "docs/samples/xiyin-voice.wav"), "root": root.as_posix()}
    script = (source / "verify_presence_browser.js").read_text(encoding="utf-8")
    (root / "browser.js").write_text(script.replace('"__FIXTURE__"', json.dumps(fixture)), encoding="utf-8")
    command = [shutil.which("playwright-cli") or "playwright-cli", "-s=isla-presence"]
    try:
        subprocess.run([*command, "open", "about:blank", "--browser=msedge"], cwd=root, check=True)
        result = subprocess.run([*command, "--raw", "run-code", "--filename", "browser.js"], cwd=root,
                                capture_output=True, timeout=100)
        sys.stdout.buffer.write(result.stdout + result.stderr)
        if result.returncode or b'"status":"PASS"' not in result.stdout:
            raise RuntimeError("Browser rehearsal failed")
    finally:
        subprocess.run([*command, "close"], cwd=root, check=False)


if __name__ == "__main__":
    if sys.argv[1:] == ["--browser"]:
        browser()
    else:
        unittest.main()
