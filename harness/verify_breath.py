"""R6 speech authorization, interruption, pinned public clips and phonetic checks. Offline only."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import Mock, patch
import unittest
import zlib

import web_voice as service
from voice_engine import (ANSWERS, CHEERFUL, FIRST_WORDS, FIXED, SOFT_ANSWERS, PREVIEW, SIXTH, FIFTH, Voice,
                          Unclear, VoiceInterrupted, finish, short_name)
from voice_guard import matches
from voice_lab import distribute_sixth as delta
from voice_lab.sixth_words import prompts
from voice_phrasing import phrases, clean, pause_ms

try:
    import numpy as np
except ImportError:
    np = None


class Access(unittest.TestCase):
    token = "a5" * 16
    view = "synthetic"

    def setUp(self):
        self.history = Mock(owner=True)
        self.presence = {"expression": "quiet", "rate": .93, "playback": "stale", "preview": True}
        self.history.ordinary.return_value = {
            "visible": {"reply": "没事的。先在这里坐一会儿。", "presence": self.presence}}
        self.request = {"id": "visible", "part": 0, "voice": "r6", "playback": self.token}
        self.stop = {"voice": "r6", "stop": self.token}
        scope = patch.object(service, "READER", service.Reader())
        self.reader = scope.start()
        self.addCleanup(scope.stop)

    def ask(self, request, view=None):
        return service.authorized(self.history, request, view=view or self.view)

    def test_only_owner_may_play_or_stop_and_the_payload_is_closed(self):
        for data in ({"preview": True, **self.stop}, dict(self.request, text="代读"), dict(self.request, part=True),
                     dict(self.request, voice="r5"), dict(self.request, playback=self.token.upper()),
                     {"voice": "r6", "preview": True, "playback": self.token}):
            with self.subTest(request=data), self.assertRaises(ValueError):
                self.ask(data)
        for data in (None, {}, dict(self.stop, voice="r5"), dict(self.stop, part=0),
                     dict(self.stop, stop=self.token[:-1]), dict(self.stop, stop=0)):
            with self.subTest(stop=data), self.assertRaises(ValueError):
                service.interrupt(self.history, data, view=self.view)
        self.history.owner = False
        with self.assertRaises(PermissionError):
            self.ask(self.request)
        with self.assertRaises(PermissionError):
            self.ask({"voice": "r6", "preview": True})
        with self.assertRaises(PermissionError):
            service.interrupt(self.history, self.stop, view=self.view)

    def test_recheck_is_idempotent_and_an_unrelated_view_cannot_stop_this_playback(self):
        value = self.ask(self.request)
        text, profile, more = value
        self.assertEqual((text, more, profile["playback"]), ("没事的。", True, (self.view, self.token)))
        self.assertEqual(self.ask(self.request), value)
        self.assertEqual(self.request["playback"], self.token)
        self.assertNotIn("preview", profile)
        self.assertNotIn("sixth", self.presence)
        service.interrupt(self.history, self.stop, view="old")
        self.assertEqual(self.ask(self.request), value)
        self.assertTrue(self.ask(dict(self.request, part=1))[1]["continuation"])
        self.assertIsNone(self.ask(dict(self.request, part=2)))
        self.history.ordinary.return_value = {}
        self.assertIsNone(self.ask(self.request))

    def test_stop_before_queued_request_suppresses_all_parts_but_not_the_next_playback(self):
        service.interrupt(self.history, self.stop, view=self.view)
        for i in (0, 1):
            with self.assertRaises(VoiceInterrupted):
                self.ask(dict(self.request, part=i))
        self.assertTrue(self.ask(dict(self.request, playback="b"*32))[1]["sixth"])
        self.assertNotIn("playback", self.ask(dict(voice="r6", id="visible", part=0))[1])
        self.assertNotIn("playback", self.ask(dict(voice="r5", id="visible", part=0))[1])
        self.assertEqual(self.ask({"preview": True, "voice": "r6"})[0], PREVIEW)

    def test_pending_stop_ids_are_bounded_and_expire(self):
        with patch.object(service, "monotonic", return_value=42):
            for i in range(200):
                self.reader.stop((self.view, f"{i:032x}"))
            self.assertLessEqual(len(self.reader.stopped), 64)
            with self.assertRaises(VoiceInterrupted):
                self.reader.check((self.view, f"{199:032x}"))
        with patch.object(service, "monotonic", return_value=73):
            self.reader.check((self.view, f"{199:032x}"))

    def test_stop_writes_only_internal_sequence_and_an_old_take_cannot_escape(self):
        started, sent = Event(), Event()
        job = dict(text="给窗台的花浇点水。", expression="tender", sixth=True, linked=True, fifth=True)
        sound = b"RIFF" + bytes(4) + b"WAVE" + bytes(300)

        def recv(size):
            if size == 4:
                started.set()
                if not sent.wait(3):
                    raise TimeoutError("No cancellation")
                return len(sound).to_bytes(4, "big")
            return sound

        child = Mock()
        child.poll.return_value = None
        child.stdin = BytesIO()
        child.stdout.read.side_effect = recv
        self.reader.voice, self.reader.process = "r6", child
        key = (self.view, self.token)
        with patch.object(service, "Timer"), ThreadPoolExecutor(max_workers=1) as pool:
            result = pool.submit(self.reader.read, job, playback=key)
            self.assertTrue(started.wait(2))
            self.reader.stop(("different", self.token))
            self.reader.stop(key)
            self.reader.stop(key)
            sent.set()
            with self.assertRaises(VoiceInterrupted):
                result.result(timeout=3)
        commands = [json.loads(line) for line in child.stdin.getvalue().splitlines()]
        self.assertEqual(commands, [dict(job, ticket=1), {"stop": 1}])
        self.assertNotIn(self.token.encode(), child.stdin.getvalue())
        self.assertIsNone(self.reader.active)
        child.kill.assert_not_called()

    def test_only_one_replacement_can_wait_for_cancelled_startup_in_the_same_view(self):
        key = self.view, self.token
        other = self.view, "8"*32
        self.reader.active = key
        with patch.object(service, "SLOT") as slot:
            self.assertFalse(self.reader.take_after_stop(other))
            self.reader.stop(key)
            self.assertFalse(self.reader.take_after_stop(("different", other[1])))
            self.assertFalse(self.reader.take_after_stop(None))
            with self.reader.replacement:
                self.assertFalse(self.reader.take_after_stop(other))
            slot.acquire.assert_not_called()
            slot.acquire.side_effect = (False, True)
            self.assertTrue(self.reader.take_after_stop(other))
            self.assertEqual(slot.acquire.call_count, 2)
            self.reader.stop(other)
            with self.assertRaises(VoiceInterrupted):
                self.reader.take_after_stop(other)

    def test_sixth_preview_primes_worker_and_short_response_respects_the_selected_mood(self):
        with TemporaryDirectory() as tmp, patch.object(service, "ROOT", Path(tmp) / service.VERSION), \
                patch.object(service, "available", return_value=True), patch.object(service, "prepare") as prime:
            folder = Path(tmp) / SIXTH
            (folder / "short").mkdir(parents=True)
            (folder / "preview.wav").write_bytes(b"preview")
            for name in ("bright", "quiet"):
                path = short_name("好的", sixth=True, expression=name)
                (folder / "short" / path).write_bytes(name.encode())
            self.assertEqual(service.package("r6"), folder)
            self.assertEqual(service.package("r5").name, FIFTH)
            with service.SLOT:
                self.assertEqual(service.synthesize(PREVIEW, {"sixth": True, "preview": True}), b"preview")
                prime.assert_called_once_with("r6")
                for name in ("bright", "quiet"):
                    self.assertEqual(service.synthesize("好的。", {"sixth": True, "expression": name}), name.encode())
                with self.assertRaises(service.VoiceBusy):
                    service.synthesize("好的。", {"fifth": True})
                with self.assertRaises(service.VoiceBusy):
                    service.synthesize("好的，不用担心。", {"sixth": True})


class Reading(unittest.TestCase):
    def test_whole_public_words_only_and_no_cheerful_take_in_a_quiet_scene(self):
        self.assertFalse(ANSWERS & (FIRST_WORDS | FIXED))
        for line in ANSWERS:
            self.assertIsNone(short_name(line, fifth=True))
            self.assertIsNone(short_name(line+"，", sixth=True))
            self.assertTrue(short_name(line, sixth=True))
        for text in CHEERFUL:
            self.assertIsNone(short_name(text, sixth=True, expression="quiet"))
        for text in SOFT_ANSWERS:
            self.assertNotEqual(short_name(text, sixth=True), short_name(text, sixth=True, expression="quiet"))

    def test_sentence_boundaries_protect_names_numbers_and_the_next_breath(self):
        self.assertEqual(phrases("没事的。慢慢来。", sixth=True), ["没事的。", "慢慢来。"])
        self.assertNotEqual(phrases("没事的，坐下听我说。", sixth=True)[0], "没事的")
        for text in ("汐音说的是12月24日18:35，不是12月23日。我们再确认一次。",
                     "我听到了。先说那天傍晚的事，再把第二天早上发生的事讲给你听。",
                     "说起来我一直都没弄明白为什么汐音忽然换了本书" * 9):
            parts = phrases(text, sixth=True)
            self.assertEqual("".join(parts), clean(text))
            self.assertTrue(all(0 < len(p) <= 26 for p in parts))
            self.assertNotIn("汐|音", "|".join(parts))
            self.assertNotRegex("|".join(parts), r"[零一二三四五六七八九十]\|[零一二三四五六七八九十点分月日]")
        mood = {"sixth": True, "expression": "quiet"}
        self.assertLess(pause_ms("等等，", mood), pause_ms("等等。", mood))
        self.assertLess(pause_ms("等等。", mood), pause_ms("等等…", mood))

    def test_a_negative_complement_is_not_a_turn_in_the_conversation(self):
        for word in ("撑不过", "听不懂", "看得见", "读不下去", "忍不住"):
            line = "我昨天试了很多次，可我还是" + word + "那一段。你可以帮我看看吗？"
            self.assertIn(word, "|".join(phrases(line, sixth=True)))
        line = ("之前好几天都没动静，我还以为它撑不过这个冬天。"
                "刚刚浇水的时候，才发现那片叶子一直藏在后面。等你想看了，我再把花盆转过来。")
        self.assertIn("撑不过", "|".join(phrases(line, sixth=True)))

    def test_mid_sentence_omissions_trigger_retry_even_in_long_utterances(self):
        line = "我看见窗台上还有一盏灯在亮着。"
        for word in ("灯", "窗", "盏", "一", "还"):
            self.assertFalse(matches(line, line.replace(word, ""), {}, complete=True))
        self.assertFalse(matches(line, line.replace("灯", "花"), {}, complete=True))
        self.assertTrue(matches("嗯，汐音来了。", "吸音来了", {"汐": ["xi"], "吸": ["xi"]}, complete=True))

    def test_public_frames_and_installer_are_pinned(self):
        source = Path(__file__).with_name("voice_sources")
        self.assertEqual(delta.signature(source / "breath.npz"), delta.ADAPTER)
        self.assertEqual(delta.signature(source / "sixth_short.json"), delta.FRAMES)
        clips = json.loads((source / "sixth_short.json").read_bytes())
        self.assertEqual(set(clips), {tag for tag, _, _ in prompts()})
        self.assertEqual(len(clips), delta.CLIPS)
        self.assertEqual((len(ANSWERS | FIRST_WORDS | FIXED), len(SOFT_ANSWERS)), (95, 16))
        self.assertTrue(all(clips[s] != clips["soft:"+s] for s in SOFT_ANSWERS))

    def test_conversational_script_is_disjoint_from_earlier_training(self):
        root = Path(__file__).with_name("voice_sources")
        def phrases_in(file):
            return [re.sub(r"\W", "", t) for t in (root / file).read_text(encoding="utf8").splitlines()
                    if t and not t.startswith("[")]
        lines = phrases_in("breath.txt")
        self.assertEqual((len(lines), len(set(lines))), (384, 384))
        for old in ("spoken.txt", "continuity.txt", "intonation.txt"):
            self.assertFalse(set(lines).intersection(phrases_in(old)))

    def test_reject_tampered_or_extended_delta_and_never_replace_an_existing_release(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            path = root / "r6.delta"
            data = zlib.compress(delta.PREFIX + bytes(8*delta.SLICE + 1))
            path.write_bytes(data)
            with self.assertRaises(ValueError):
                delta.read_delta(path, "f"*64)
            path.write_bytes(data+b"extra")
            with self.assertRaises(ValueError):
                delta.read_delta(path, sha256(path.read_bytes()).hexdigest())
            (root / SIXTH).mkdir()
            with self.assertRaises(ValueError):
                delta.install(root, path, sha256(path.read_bytes()).hexdigest())
            self.assertTrue((root / SIXTH).is_dir())


@unittest.skipIf(np is None, "Build-time acoustic checks require NumPy")
class Acoustic(unittest.TestCase):
    def test_active_cancel_breaks_frame_generation_without_attempting_any_retry(self):
        engine = Voice.__new__(Voice)
        engine.np, engine.styles = np, {"mood_calm": []}
        engine.frames, engine.decode = Mock(), Mock()
        cancelled = Event()
        cancelled.set()
        with self.assertRaises(VoiceInterrupted):
            engine.say("今天风有点大。", "calm", sixth=True, cancel=cancelled)
        engine.frames.assert_not_called()
        engine.decode.assert_not_called()

    def test_quiet_onset_and_natural_pause_without_retiming_words(self):
        tone = np.float32(.2*np.sin(2*np.pi*220*np.arange(48000)/48000))
        silence = np.zeros(22080, np.float32)
        signal = np.concatenate([tone, silence, tone, silence, tone])
        x = finish(signal, "shy", np, sixth=True, text="今天好了。我没事，放心吧。")
        quiet = finish(tone, "quiet", np, sixth=True)
        earlier = finish(tone, "quiet", np, fifth=True)
        self.assertLess(np.mean(abs(quiet[:4800])), np.mean(abs(earlier[:4800])))
        self.assertEqual(np.argmax(abs(np.fft.rfft(quiet[12000:36000]))), 110)
        self.assertLess(len(x), len(finish(signal, "shy", np, sixth=True, text="没有停顿。")))
        self.assertLess(np.max(abs(x)), .926)
        with self.assertRaises(Unclear):
            finish(np.zeros_like(tone), "shy", np, sixth=True)


if __name__ == "__main__":
    unittest.main()
