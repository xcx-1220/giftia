"""R5 boundaries, independently selected readers, fixed clips and speech checks. No external services."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
import zlib

import web_voice as service
from voice_engine import (CANDIDATE, FIFTH, VERSION, FIRST_WORDS, FIXED, PREVIEW, NAME_LEAD, PROFILES,
                          Unclear, Voice, finish, short_name, soften_onset)
from voice_guard import matches
from voice_phrasing import phrases, clean, pause_ms
from voice_lab import distribute_fifth as delta

try:
    import numpy as np
except ImportError:
    np = None


class Profile(unittest.TestCase):
    def setUp(self):
        self.original = {"expression": "shy", "rate": .96, "pauseMs": 265}
        self.history = Mock(owner=True)
        self.history.ordinary.return_value = {
            "1": {"reply": "我在听。慢慢说，今天不用赶时间。", "presence": self.original},
        }
        self.request = {"id": "1", "part": 0, "voice": "r5"}

    def test_only_owner_visible_message_or_closed_preview(self):
        self.assertEqual(service.authorized(self.history, {"preview": True, "voice": "r5"}),
                         (PREVIEW, {"linked": True, "expression": "shy", "fifth": True, "preview": True}, False))
        first, profile, more = service.authorized(self.history, self.request)
        self.assertTrue(more)
        self.assertEqual(first, "我在听。")
        self.assertEqual(profile, dict(self.original, linked=True, fifth=True, more=True, continuation=False))
        _, profile, more = service.authorized(self.history, dict(self.request, part=1))
        self.assertFalse(more)
        self.assertTrue(profile["continuation"])
        self.assertNotIn("fifth", self.original)
        self.assertIsNone(service.authorized(self.history, dict(self.request, part=2)))
        self.history.ordinary.return_value = {}
        self.assertIsNone(service.authorized(self.history, self.request))
        for payload in (dict(self.request, text="代读"), dict(self.request, part=False),
                        dict(self.request, voice="../r5"), dict(self.request, voice=True),
                        {"preview": True, "voice": "r5", "part": 0}, {"preview": 1, "voice": "r5"}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                service.authorized(self.history, payload)
        self.history.owner = False
        with self.assertRaises(PermissionError):
            service.authorized(self.history, {"voice": "r5", "preview": True})

    def test_current_selection_is_not_read_from_history(self):
        self.original.update(linked=True, fifth=True, preview=True, more=True, continuation=True)
        _, profile, _ = service.authorized(self.history, {"id": "1", "part": 0})
        self.assertEqual(set(profile), {"expression", "rate", "pauseMs"})
        _, profile, _ = service.authorized(self.history, dict(self.request, voice="r4"))
        self.assertTrue(profile["linked"])
        self.assertNotIn("fifth", profile)
        self.assertNotIn("preview", profile)

    def test_compatibility_and_bad_paths(self):
        for selector, folder in [(False, VERSION), ("1", VERSION), (True, CANDIDATE),
                                 ("r4", CANDIDATE), ("r5", FIFTH)]:
            self.assertEqual(service.package(selector).name, folder)
        for selector in ("..", "../../", "R5", 5, None):
            self.assertFalse(service.available(selector))
            with self.assertRaises(ValueError):
                service.package(selector)

    def test_public_clips_warm_next_part_only(self):
        with TemporaryDirectory() as tmp, patch.object(service, "ROOT", Path(tmp)/VERSION), \
                patch.object(service, "available", return_value=True), patch.object(service, "prepare") as prepare:
            folder = Path(tmp)/FIFTH/"short"
            folder.mkdir(parents=True)
            (folder/short_name("我在听", fifth=True)).write_bytes(b"public-r5")
            flags = {"fifth": True, "linked": True}
            with service.SLOT:
                self.assertEqual(service.synthesize("我在听。", flags), b"public-r5")
                prepare.assert_not_called()
                self.assertEqual(service.synthesize("我在听。", dict(flags, more=True)), b"public-r5")
                prepare.assert_called_once_with("r5")
                with self.assertRaises(service.VoiceBusy):
                    service.synthesize("我在听。", {"linked": True})
                with self.assertRaises(service.VoiceBusy):
                    service.synthesize("我在听。今天怎么样？", flags)
            self.assertEqual(list(folder.iterdir()), [folder/short_name("我在听", fifth=True)])

    def test_selection_switches_the_worker_without_reusing_a_previous_voice(self):
        processes = []

        def create(*args, **kwargs):
            p = Mock()
            p.__enter__ = Mock(return_value=p)
            p.__exit__ = Mock(return_value=False)
            p.poll.return_value = None
            p.stdin = BytesIO()
            p.stdout = BytesIO((4).to_bytes(4, "big")+b"skip")
            processes.append(p)
            return p

        reader = service.Reader()
        with patch.object(service.subprocess, "Popen", side_effect=create), patch.object(service, "Timer"):
            for flags, version in [({"linked": True}, "r4"), ({"linked": True, "fifth": True}, "r5"), ({}, "r3")]:
                with self.assertRaises(Unclear):
                    reader.read(dict(flags, expression="shy", text="测试。"))
                self.assertEqual(version, reader.voice)
            reader.close()
        self.assertEqual(len(processes), 3)
        for p in processes:
            p.kill.assert_called_once_with()


class Delivery(unittest.TestCase):
    def test_static_words_have_no_overlap_or_partial_match(self):
        self.assertEqual((len(FIXED), len(FIRST_WORDS), len(FIXED & FIRST_WORDS)), (31, 16, 0))
        for name in FIRST_WORDS:
            self.assertIsNone(short_name(name))
            self.assertRegex(short_name(name+"。", fifth=True), r"^[0-9a-f]{24}\.wav$")
            self.assertIsNone(short_name(name+"？", fifth=True))
            self.assertIsNone(short_name(name+"，", fifth=True))

    def test_prosody_and_breath_boundaries(self):
        for text in ("你慢慢说。这里的灯还亮着呢。", "我听着。今天出了点什么事吗？",
                     "太好了！拼图终于拼完了。我还以为少了最要紧的那一片。"):
            self.assertTrue(short_name(phrases(text, fifth=True)[0], fifth=True))
        self.assertEqual(phrases("我在听。是吗？", fifth=True), ["我在听。是吗？"])
        self.assertNotEqual(phrases("我在听，你继续说就好。", fifth=True)[0], "我在听")
        self.assertNotEqual(phrases("我在听？你怎么会这样想呢？", fifth=True)[0], "我在听。")
        for sentence in ("汐音说的是12月24日18:35，不是12月23日。这次别再弄错啦。",
                         "好呀。明天下午三点四十五分在这里见。还可以把那本书带过来。",
                         "既然说到这件事我想还是先听听不同的意见再决定" * 10):
            parts = phrases(sentence, fifth=True)
            self.assertEqual("".join(parts), clean(sentence))
            self.assertTrue(all(1 <= len(s) <= 26 for s in parts))
            self.assertNotIn("汐|音", "|".join(parts))
            self.assertNotRegex("|".join(parts), "[零一二三四五六七八九十]\\|[一二三四五六七八九十点分月日]")
        quiet = {"fifth": True, "expression": "quiet", "pauseMs": 320}
        bright = {"fifth": True, "expression": "bright", "pauseMs": 130}
        self.assertLess(pause_ms("等一下，", quiet), pause_ms("等一下。", quiet))
        self.assertLess(pause_ms("等一下！", bright), pause_ms("等一下！", quiet))
        self.assertLess(pause_ms("等一下。", quiet), pause_ms("等一下…", quiet))

    def test_voice_check_rejects_substituted_or_missing_edges(self):
        readings = {"吸": ["xi"], "汐": ["xi"], "音": ["yin"]}
        for text, heard in [("猜错了，最后一个是留给你的。", "开错了最后一个是留给你的"),
                            ("刚刚有只麻雀停在栏杆上，左右各看了一眼。", "刚刚有只麻雀停在栏杆上左右各看了一"),
                            ("你明天中午一定要把最后一段读完。", "你明天中午一定要把最后一段读好"),
                            ("我不想把那张照片放在这里。", "我想把那张照片放在这里"),
                            ("汐音说的是星期六晚上七点。", "新音说的是星期六晚上七点"),
                            ("明天上午八点五十分。", "明天上午八点十五分")]:
            self.assertFalse(matches(text, heard, readings, strict=True, anchored=True))
        self.assertTrue(matches("嗯，我是汐音。", "我是吸音", readings, strict=True, anchored=True))

    def test_pinned_public_sources(self):
        root = Path(__file__).with_name("voice_sources")
        self.assertEqual(delta.signature(root/"intonation.npz"), delta.ADAPTER)
        self.assertEqual(delta.signature(root/"fifth_short.json"), delta.FRAMES)
        voices = json.loads((root/"fifth_short.json").read_bytes())
        self.assertEqual([list(r) for r in NAME_LEAD], voices["汐音"][:5])
        self.assertTrue(FIRST_WORDS | {PREVIEW} <= voices.keys() <= FIRST_WORDS | FIXED | {PREVIEW})

    def test_installer_rejects_extra_bytes_and_existing_targets(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            path = root/"r5.delta"
            blob = zlib.compress(delta.PREFIX+b"words")
            path.write_bytes(blob)
            with self.assertRaises(ValueError):
                delta.read_delta(path, "0"*64)
            path.write_bytes(blob+b"extra")
            with self.assertRaises(ValueError):
                delta.read_delta(path, sha256(path.read_bytes()).hexdigest())
            (root/FIFTH).mkdir()
            with self.assertRaises(ValueError):
                delta.install(root, path, sha256(path.read_bytes()).hexdigest())
            self.assertTrue((root/FIFTH).is_dir())


@unittest.skipIf(np is None, "The build-time acoustic checks require NumPy")
class Acoustic(unittest.TestCase):
    def test_isolated_pulse_is_softened_only_before_a_vowel(self):
        x = np.zeros(48000, np.float32)
        x[2160:2880] = .1
        x[8160:] = .22
        for readings in (["pa"], ["ke"], ["yin", "min"], []):
            probe = x.copy()
            soften_onset(probe, readings, np)
            self.assertTrue(np.array_equal(probe, x))
        probe = x.copy()
        soften_onset(probe, ["wo"], np)
        self.assertLess(probe[2160], .0031)
        self.assertTrue(np.array_equal(probe[8160:], x[8160:]))

    def test_contours_keep_frequency_and_are_bounded(self):
        tone = np.float32(.26*np.sin(2*np.pi*220*np.arange(48000)/48000))
        for mood in PROFILES:
            speech = finish(tone, mood, np, fifth=True)
            self.assertTrue(np.isfinite(speech).all())
            self.assertLess(np.max(abs(speech)), .926)
            self.assertEqual(float(speech[0]), 0.)
            self.assertEqual(float(speech[-1]), 0.)
            self.assertEqual(np.argmax(abs(np.fft.rfft(speech[12000:36000]))), 110)
        q, b = [finish(tone, k, np, fifth=True) for k in ("quiet", "bright")]
        self.assertLess(np.mean(abs(q[:4800])), np.mean(abs(b[:4800])))
        self.assertLess(len(finish(tone, "quiet", np, fifth=True, continuation=True, more=True)), len(q))
        for bad in (tone[:500], np.zeros_like(tone), np.full_like(tone, np.nan)):
            with self.assertRaises(Unclear):
                finish(bad, "quiet", np, fifth=True)

    def test_unaudited_fragments_never_escape(self):
        v = Voice.__new__(Voice)
        v.np, v.styles = np, {"mood_calm": []}
        v.frames = Mock(return_value=[])
        v.decode = Mock(return_value=np.float32(.1*np.sin(np.arange(25000)*.05)))
        v.check, v.downsample = Mock(), Mock()
        v.check.accepts.return_value = False
        with self.assertRaises(Unclear):
            v.say("汐音读完这一页。", "calm", fifth=True)
        self.assertEqual(v.frames.call_count, 3)
        self.assertEqual(v.check.accepts.call_count, 3)
        self.assertTrue(all(call.kwargs == {"strict": True, "anchored": True} for call in v.check.accepts.call_args_list))
        self.assertTrue(all(np.array_equal(call.kwargs["lead"], NAME_LEAD) for call in v.frames.call_args_list))
        v.downsample.assert_not_called()


if __name__ == "__main__":
    unittest.main()
