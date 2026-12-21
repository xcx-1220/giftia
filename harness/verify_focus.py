"""Offline R7 regression tests. No model downloads, device, account or real conversation."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import Mock, patch
import unittest
import wave
import zlib

import web_voice as service
from voice_engine import (PREVIEW, SIXTH, SEVENTH, CHEERFUL, GENTLE, LIVELY, REPLIES, Voice, Unclear,
                          VoiceInterrupted, align_pauses, finish, short_name, spelling_break)
from voice_guard import matches
from voice_lab import distribute_sixth as delta
from voice_lab.sixth_words import prompts
from voice_phrasing import phrases, clean, pause_ms

try:
    import numpy as np
except ImportError:
    np = None


class Playback(unittest.TestCase):
    view, token = "demo", "af" * 16

    def setUp(self):
        self.history = Mock(owner=True)
        self.values = {"voice": "r7", "id": "draft", "part": 0, "playback": self.token}
        self.presence = {"expression": "quiet", "rate": .93, "playback": "untrusted", "preview": True, "seventh": False}
        self.history.ordinary.return_value = {
            "draft": {"reply": "我在听呢。等我一下，十二页的价钱是¥21。", "presence": self.presence}}
        control = patch.object(service, "READER", service.Reader())
        self.reader = control.start()
        self.addCleanup(control.stop)

    def ask(self, **kwargs):
        return service.authorized(self.history, self.values | kwargs, view=self.view)

    def test_recheck_uses_only_the_visible_reply_and_does_not_mutate_it(self):
        initial = self.ask()
        first, profile, more = initial
        self.assertEqual((first, profile["playback"], more), ("我在听呢。", (self.view, self.token, "r7"), True))
        self.assertTrue(profile["seventh"])
        self.assertNotIn("preview", profile)
        self.assertEqual(self.ask(), initial)
        self.assertFalse(self.presence["seventh"])
        self.assertEqual(self.values["playback"], self.token)
        self.assertIn("二十一元", "".join(self.ask(part=i)[0] for i in (1, 2) if self.ask(part=i)))
        self.assertTrue(self.ask(part=1)[1]["continuation"])
        self.history.ordinary.return_value = {}
        self.assertIsNone(self.ask())

    def test_cross_version_or_cross_view_interrupt_cannot_cancel_a_new_job(self):
        with patch.object(service, "monotonic", return_value=12):
            stop = {"voice": "r7", "stop": self.token}
            service.interrupt(self.history, stop, view="retired")
            self.assertTrue(self.ask())
            service.interrupt(self.history, stop, view=self.view)
            for part in (0, 1):
                with self.assertRaises(VoiceInterrupted):
                    self.ask(part=part)
            self.assertTrue(self.ask(playback="01" * 16))
            self.assertNotIn("seventh", self.ask(voice="r6")[1])
            with self.assertRaises(VoiceInterrupted):
                service.synthesize("我在听呢。", {"seventh": True, "playback": (self.view, self.token, "r7")})
        with patch.object(service, "monotonic", return_value=43):
            self.assertTrue(self.ask())
            service.interrupt(self.history, {"voice": "r6", "stop": self.token}, view=self.view)
            self.assertTrue(self.ask())

    def test_no_guest_even_for_preview_or_stop_no_arbitrary_text(self):
        for args in ({"playback": self.token.upper()}, {"text": "改写"}, {"part": False},
                     {"playback": True}, {"part": -1}, {"voice": "r7/../r6"}, {"preview": True}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.ask(**args)
        preview = {"voice": "r7", "preview": True}
        with self.assertRaises(ValueError):
            service.authorized(self.history, preview | {"playback": self.token}, view=self.view)
        stop = {"voice": "r7", "stop": self.token}
        with self.assertRaises(ValueError):
            service.interrupt(self.history, stop | {"id": "draft"}, view=self.view)
        self.history.owner = False
        with self.assertRaises(PermissionError):
            self.ask()
        with self.assertRaises(PermissionError):
            service.authorized(self.history, preview)
        with self.assertRaises(PermissionError):
            service.interrupt(self.history, stop, view=self.view)
        self.history.ordinary.assert_not_called()

    def test_only_the_required_model_starts_and_public_clips_need_no_slot(self):
        self.assertEqual(service.version("1"), "r3")
        self.assertEqual(service.package("r7").name, SEVENTH)
        self.assertEqual(service.package("r6").name, SIXTH)
        self.assertFalse(service.available("../r7"))
        with TemporaryDirectory() as td, patch.object(service, "ROOT", Path(td)/"r3"):
            dest = service.package("r7")
            self.assertFalse(service.available("r7"))
            for name in (*("model/" + x for x in service.MODELS),
                         *("python/" + x + "/__init__.py" for x in ("numpy", "onnxruntime", "sentencepiece"))):
                (dest/name).parent.mkdir(exist_ok=True, parents=True)
                (dest/name).touch()
            self.assertTrue(service.available("r7"))
            self.assertFalse(service.available("r6"))
            self.reader.start = Mock()
            service.prepare("r7")
            self.reader.start.assert_called_once_with("r7")
            self.reader.close()
            (dest/"preview.wav").write_bytes(b"preview")
            (dest/"short").mkdir()
            (dest/"short"/short_name("我在听呢。", seventh=True, expression="quiet")).write_bytes(b"soft")
            preview, flags, _ = service.authorized(self.history, {"voice": "r7", "preview": True})
            with patch.object(service, "prepare") as prime, service.SLOT:
                self.assertEqual(service.synthesize(preview, flags), b"preview")
                self.assertEqual(service.synthesize(*self.ask()[:2]), b"soft")
                self.assertEqual(prime.call_count, 2)
                prime.assert_called_with("r7")
                with self.assertRaises(service.VoiceBusy):
                    service.synthesize("这句需要合成。", flags | {"preview": False})
            with patch.object(self.reader, "read", return_value=b"dynamic") as read:
                self.assertEqual(service.synthesize(*self.ask(part=1)[:2]), b"dynamic")
                self.assertTrue(read.call_args.args[0]["seventh"])
                self.assertNotIn("playback", read.call_args.args[0])
                self.assertEqual(read.call_args.kwargs["playback"], (self.view, self.token, "r7"))


class Script(unittest.TestCase):
    def test_spoken_units_and_ranges_are_expanded_in_the_reading_copy_only(self):
        examples = {"¥1,298": "一千二百九十八元", "￥29.5": "二十九点五元", "¥20元": "二十元",
                    "9–12%": "百分之九到百分之十二", "10%到15%": "百分之十到百分之十五",
                    "1.2km": "一点二公里", "25 cm": "二十五厘米", "3kg": "三公斤",
                    "−3℃": "负三摄氏度", "09:00:30": "九点零分三十秒", "00:03": "零点零三分",
                    "11:25:00": "十一点二十五分零秒", "08:00:05–08:01": "八点零分零五秒到八点零一分",
                    "2027-03-19": "二零二七年三月十九日", "上午08:05": "上午八点零五分"}
        for src, target in examples.items():
            with self.subTest(src=src):
                self.assertEqual(clean(src, seventh=True), target)
        self.assertEqual(clean("25 cm"), "二十五 cm")
        self.assertEqual(clean("价格为¥20。[p.2] https://example.org/88", seventh=True), "价格为二十元。")

    def test_phrase_boundaries_preserve_units_and_repairs(self):
        for unit in ("百分之二十一", "一点九公里", "不对", "等一下", "汐音", "我记错了", "说错了", "听不见"):
            text = "之前我想告诉你的，是" + unit + "，你现在方便听我接着说吗？"
            parts = phrases(text, seventh=True, expression="shy")
            self.assertEqual("".join(parts), clean(text, seventh=True))
            self.assertIn(unit, "|".join(parts))
            self.assertTrue(all(0 < len(part) <= 26 for part in parts))
        self.assertEqual(phrases("等等。来啦。", seventh=True), ["等等。", "来啦。"])
        long = ("下午，老人来取盒子。我把桌上的东西摆给他看，说，我有两个办法。"
                "换上整片新的叶子，声音会亮一些。要是把旧的叶尖留在上面，声音就会低一点。")
        self.assertEqual(phrases(long, seventh=True)[0], "下午，老人来取盒子。")
        self.assertEqual(spelling_break("潮汐的汐。"), "潮汐的，汐。")
        self.assertEqual(spelling_break("外面的风。"), "外面的风。")
        self.assertEqual(spelling_break("我"*21 + "潮汐的汐。"), "我"*21 + "潮汐的汐。")
        mood = {"seventh": True, "expression": "quiet"}
        self.assertLess(pause_ms("慢点，", mood), pause_ms("等等，", mood))
        self.assertLess(pause_ms("等等，", mood), pause_ms("等等。", mood))
        self.assertLess(pause_ms("等等。", mood), pause_ms("等等…", mood))

    def test_lexical_readings_do_not_cross_punctuation_or_allow_dropped_digits(self):
        readings = {"乐": ["le", "yue"], "了": ["le"], "月": ["yue"], "汐": ["xi"], "西": ["xi"]}
        self.assertTrue(matches("听音乐", "听音了", readings, complete=True))
        self.assertFalse(matches("听音乐", "听音了", readings, complete=True, lexical=True))
        self.assertTrue(matches("听音乐", "听音月", readings, complete=True, lexical=True))
        self.assertTrue(matches("汐音，乐意吗？", "西音了意吗", readings, complete=True, lexical=True))
        line = "这次我不是二十二点四十分出门。"
        for word in ("二十", "分", "不", "我", "出"):
            self.assertFalse(matches(line, line.replace(word, ""), readings, complete=True, lexical=True))

    def test_released_adapter_and_waveforms_have_separate_pins(self):
        root = Path(__file__).with_name("voice_sources")
        release = delta.R7
        self.assertEqual((release.OLD, release.NEW), (SIXTH, SEVENTH))
        self.assertEqual(release.START, delta.R6.TARGET)
        self.assertNotEqual(release.START, release.TARGET)
        self.assertEqual(delta.signature(root/"focus.npz"), release.ADAPTER)
        self.assertEqual(delta.signature(root/"seventh_short.json"), release.FRAMES)
        clips = json.loads((root/"seventh_short.json").read_bytes())
        self.assertEqual(set(clips), {tag for tag, _, _ in prompts(True)})
        self.assertEqual(len(clips), 180)
        for tag, text, mood in prompts(True):
            if text == PREVIEW:
                continue
            path = short_name(text, seventh=True, expression=mood if tag != text else None)
            self.assertEqual(path, sha256(tag.encode()).hexdigest()[:24]+".wav")
            self.assertIsNone(short_name(text+"，", seventh=True))
        self.assertTrue(all(short_name(text, sixth=True) is None for text in REPLIES))
        self.assertTrue(all(short_name(text, seventh=True, expression="quiet") is None for text in CHEERFUL))
        for variant, words in (("soft:", GENTLE), ("bright:", LIVELY)):
            self.assertTrue(all(clips[text] != clips[variant+text] for text in words))
        for suffix in ("", "-reading", "-dialogue", "-expressions"):
            path = root.parents[1]/"docs"/"samples"/("xiyin-qianxia"+suffix+".wav")
            with wave.open(str(path), "rb") as wav:
                self.assertEqual((wav.getnchannels(), wav.getsampwidth(), wav.getframerate()), (1, 2, 24000))
                self.assertGreater(wav.getnframes(), 24000)

    def test_r6_r7_delta_confusion_suffix_and_overwrite_refused(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            path = root/"candidate.delta"
            for prefix, suffix in ((delta.R6.PREFIX, b""), (delta.R7.PREFIX, b"x")):
                blob = zlib.compress(prefix + bytes(8*delta.SLICE + 1)) + suffix
                path.write_bytes(blob)
                with self.assertRaises(ValueError):
                    delta.read_delta(path, sha256(blob).hexdigest(), release=delta.R7)
            with self.assertRaises(ValueError):
                delta.read_delta(path, "f"*64, release=delta.R7)
            (root/SEVENTH).mkdir()
            with self.assertRaises(ValueError):
                delta.install(root, path, sha256(blob).hexdigest(), release=delta.R7)
            self.assertEqual(list((root/SEVENTH).iterdir()), [])

    def test_story_export_requires_complete_checked_audio_and_keeps_subtitles_in_sync(self):
        from voice_lab import marathon
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, dest = root/"story.txt", root/"sample.wav"
            source.write_text("[quiet]\n晚安。", encoding="utf8")
            folder = root/"r7"
            folder.mkdir()
            row = dict(paragraph=1, part=1, more=False, ok=False, generationMs=5, audioMs=400,
                       newWorker=False, memory={}, extraMs=0, pauseMs=420, characters=3)
            doc = dict(rows=[row], source=sha256(source.read_bytes()).hexdigest(), voice="r7")
            trace = folder/"trace.json"
            trace.write_text(json.dumps(doc), encoding="utf8")
            with patch.object(marathon, "BOOK", source), patch("builtins.print"):
                with self.assertRaises(ValueError):
                    marathon.export(root, "r7", dest)
                self.assertFalse(dest.exists())
                row["ok"] = True
                trace.write_text(json.dumps(doc), encoding="utf8")
                with wave.open(str(folder/"00.wav"), "wb") as chapter:
                    chapter.setparams((1, 2, 24000, 0, "NONE", "NONE"))
                    chapter.writeframes(bytes(820*48))
                marathon.export(root, "r7", dest)
                with self.assertRaises(ValueError):
                    marathon.export(root, "r7", dest)
            self.assertIn("00:00:00,000 --> 00:00:00,400\n晚安。", dest.with_suffix(".srt").read_text(encoding="utf8"))
            with wave.open(str(dest)) as recorded:
                self.assertEqual(recorded.getnframes(), 820*24)


@unittest.skipIf(np is None, "Offline signal tests require NumPy")
class Acoustic(unittest.TestCase):
    def test_each_original_line_has_one_location_and_no_older_script_occurs_in_it(self):
        from voice_lab import synthesize as synth
        from voice_lab.focus import alignment
        items = list(synth.annotated(synth.SEVENTH))
        styles = Counter(group for group, _, _ in items)
        self.assertEqual((len(items), len(styles), set(styles.values())), (480, 8, {60}))
        for _, line, (a, b) in items:
            self.assertTrue(0 <= a < b <= len(re.findall("[一-鿿]", line)))
        self.assertEqual(Counter(synth.partition(synth.SEVENTH, i) for i in range(480)),
                         {"train": 320, "dev": 80, "check": 80})
        current = {re.sub(r"\W", "", line) for _, line, _ in items}
        self.assertEqual(len(current), 480)
        for older in (synth.SCRIPT, synth.FOURTH, synth.FIFTH, synth.SIXTH):
            self.assertFalse(current.intersection(re.sub(r"\W", "", line) for _, line in synth.examples(older)))
        np.testing.assert_allclose(alignment(np.arange(19), 2), [3.5, 11.5])
        with self.assertRaises(ValueError):
            alignment(np.arange(19), 3)

    def test_onset_emphasis_question_release_and_unambiguous_pauses(self):
        self.assertEqual(align_pauses("等等，开门。", "calm", [9, 49], 100), {49: 18})
        self.assertEqual(align_pauses("等等，开门。", "calm", [48, 50], 100), {})
        self.assertEqual(align_pauses("等等…开门。", "calm", [49], 100), {})
        tone = np.float32(.25*np.sin(2*np.pi*220*np.arange(48000)/48000))
        x = np.concatenate([tone, np.zeros(24000, np.float32), tone])
        short = finish(x, "quiet", np, seventh=True, text="再往前，走两步。")
        long = finish(x, "quiet", np, seventh=True, text="再往前…走两步。")
        self.assertLess(len(short), len(long))
        self.assertLess(np.max(abs(short)), .926)
        self.assertEqual(np.argmax(abs(np.fft.rfft(short[12000:36000]))), 110)
        plain = finish(tone, "shy", np, seventh=True, text="这次你会去。")
        rising = finish(tone, "shy", np, seventh=True, text="这次你会去？")
        self.assertGreater(np.mean(abs(rising[-4800:])), np.mean(abs(plain[-4800:])))
        with self.assertRaises(Unclear):
            finish(tone * np.nan, "shy", np, seventh=True)

    def test_stop_during_failed_take_prevents_retries_and_split_repair(self):
        engine = Voice.__new__(Voice)
        engine.np, engine.styles, engine.overlap = np, {"mood_calm": []}, False
        cancel = Event()
        def halt(*args, **kwargs):
            cancel.set()
            raise Unclear()
        engine.frames, engine.decode = Mock(side_effect=halt), Mock()
        with self.assertRaises(VoiceInterrupted):
            engine.say("等我再确认一次，记错了吗？", "calm", seventh=True, cancel=cancel)
        engine.frames.assert_called_once()
        engine.decode.assert_not_called()

    def test_retry_respects_elapsed_time_and_never_adds_a_substitute_word(self):
        engine = Voice.__new__(Voice)
        engine.np, engine.styles, engine.overlap = np, {"mood_calm": []}, False
        engine.frames, engine.check = Mock(side_effect=Unclear()), Mock(readings={"铜": ["tong"]})
        text = "铜钱上有个小小的方孔。"
        with patch("voice_engine.monotonic", side_effect=[0., 0., 7.1, 8.1]), self.assertRaises(Unclear):
            engine.say(text, "calm", seventh=True)
        self.assertEqual(engine.frames.call_count, 3)
        engine.frames.reset_mock()
        with self.assertRaises(Unclear):
            engine.say(text, "calm", seventh=True)
        self.assertEqual([c.args[0] for c in engine.frames.call_args_list], [text, text, text, "…"+text])
        engine.frames.reset_mock()
        with self.assertRaises(Unclear):
            engine.say(text, "calm", sixth=True)
        self.assertEqual(engine.frames.call_count, 3)

    def test_late_cancel_after_a_valid_scan_returns_no_audio(self):
        engine = Voice.__new__(Voice)
        engine.np, engine.styles, engine.overlap = np, {"mood_calm": []}, False
        engine.frames, engine.downsample = Mock(), Mock()
        engine.decode = Mock(return_value=np.float32(.15*np.sin(np.arange(24000)/16)))
        cancelled = Event()
        engine.check = Mock(readings={})
        def accept(*args, **kwargs):
            cancelled.set()
            return True
        engine.check.accepts.side_effect = accept
        with self.assertRaises(VoiceInterrupted):
            engine.say("我在看那只猫。", "calm", seventh=True, cancel=cancelled)
        engine.check.accepts.assert_called_once()
        engine.downsample.assert_not_called()

    def test_failed_split_rechecks_the_whole_waveform_before_release(self):
        engine = Voice.__new__(Voice)
        engine.np, engine.check, engine.downsample = np, Mock(), Mock()
        engine.check.accepts.return_value = False
        engine._take = Mock(side_effect=[Unclear(), np.ones(4800), np.ones(4800)])
        text = "请再确认一次，门票已经买好了吗？"
        with self.assertRaises(Unclear):
            engine.say(text, "calm", seventh=True)
        self.assertEqual(engine._take.call_count, 3)
        self.assertEqual("".join(call.args[0] for call in engine._take.call_args_list[1:]), text)
        self.assertTrue(all(call.kwargs["single"] for call in engine._take.call_args_list[1:]))
        engine.check.accepts.assert_called_once()
        self.assertEqual(engine.check.accepts.call_args.kwargs, {"complete": True, "lexical": True})
        engine.downsample.assert_not_called()


if __name__ == "__main__":
    unittest.main()
