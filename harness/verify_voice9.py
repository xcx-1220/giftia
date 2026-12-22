"""R9 release, profile, replay, correction and sound regression checks. No external service."""
import json
import re
import unittest
import zlib
from collections import Counter
from contextlib import closing
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock, patch

import web_voice as service
from voice_engine import (
    EIGHTH, INTAKE, NINTH, PREVIEW, PROFILES, Unclear, Voice, VoiceInterrupted, finish,
    opening_gain, short_name, short_openings, short_pause, isolated_sound,
)
from voice_guard import matches
from voice_lab.distribute_sixth import R8, R9, read_delta, signature
from voice_lab.eighth_words import SOURCE, prompts
from voice_lab.listening_ninth import ANSWER, CONTEXT, GROUPS, HANDOFF, STYLES, scripts
from voice_phrasing import clean, pause_ms, phrases

try:
    import numpy as np
except ImportError:
    np = None


class Limits(unittest.TestCase):
    def setUp(self):
        self.view, self.token = "fictional-view", "ab" * 16
        self.reader = service.Reader()
        selected = patch.object(service, "READER", self.reader)
        selected.start()
        self.addCleanup(selected.stop)
        self.addCleanup(self.reader.close)
        self.entry = {"reply": "嗯。", "presence": {
            "expression": "quiet", "preview": True, "playback": "forged", "ninth": True, "fifth": True,
        }}
        self.history = SimpleNamespace(owner=True, ordinary=Mock(return_value={"x": self.entry}))
        self.request = {"id": "x", "part": 0, "voice": "r9", "playback": self.token}

    def ask(self, **kwargs):
        return service.authorized(self.history, self.request | kwargs, view=self.view)

    def test_capabilities_and_selection_are_cumulative_but_old_records_cannot_enable_them(self):
        for code, folder, flag in service.RELEASES:
            self.assertEqual(service.selection(service.features(code)), code)
            self.assertTrue(service.features(code)[flag])
            self.assertEqual(service.package(code).name, folder)
        self.assertEqual(service.package("r9").name, NINTH)
        self.assertEqual(service.package("r8").name, EIGHTH)
        self.assertEqual(self.ask()[1]["playback"], (self.view, self.token, "r9"))
        self.assertNotIn("ninth", self.ask(voice="r8")[1])
        self.assertNotIn("preview", self.ask()[1])
        self.assertEqual(service.authorized(self.history, {"id": "x", "part": 0})[1], {"expression": "quiet"})
        self.assertNotIn("ninth", service.authorized(self.history, {"voice": "r7", "preview": True})[1])
        self.assertEqual(service.version("1"), "r3")
        for invalid in ("r9/../r3", "R9", "09", "r10", 9, [], {}):
            with self.subTest(voice=invalid):
                self.assertFalse(service.available(invalid))
                with self.assertRaises(ValueError):
                    self.ask(voice=invalid)

    def test_guest_and_arbitrary_text_are_rejected_without_history_or_worker(self):
        for changes in (dict(text="临时加一句"), dict(ninth=True), dict(part=True),
                        dict(part=-1), dict(playback=self.token.upper()), dict(preview=True)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.ask(**changes)
        self.history.owner = False
        for action in (self.ask, lambda: service.authorized(self.history, {"voice": "r9", "preview": True}),
                       lambda: service.interrupt(self.history, {"voice": "r9", "stop": self.token}, view=self.view)):
            with self.assertRaises(PermissionError):
                action()
        self.history.ordinary.assert_not_called()
        self.assertIsNone(self.reader.process)

    def test_old_name_removed_while_rendering_cannot_be_retrieved_in_any_voice(self):
        self.entry["reply"] = "小月，你看。窗台上的那盆花又长出一片新叶子了。"
        self.entry["messageId"] = 42
        self.history.can_voice = Mock(return_value=True)
        self.assertIsNotNone(self.ask())
        self.history.can_voice.return_value = False
        for variant in ("r9", "r8", "r7", "r6"):
            self.assertIsNone(self.ask(voice=variant))
            self.assertIsNone(self.ask(voice=variant, part=1))
        self.assertIsNone(service.authorized(self.history, {"id": "x", "part": 0}))
        self.history.can_voice.assert_called_with(self.entry["reply"], 42)
        del self.entry["messageId"]
        self.assertIsNone(self.ask(voice="r9"))
        self.history.can_voice.assert_called_with(self.entry["reply"], None)
        self.assertEqual(service.authorized(self.history, {"voice": "r9", "preview": True})[0], PREVIEW)
        self.history.ordinary.return_value = {}
        self.assertIsNone(self.ask())
        self.assertIsNone(self.reader.process)

    def test_late_or_cross_view_stop_cannot_cancel_the_next_voice(self):
        stop = {"voice": "r9", "stop": self.token}
        service.interrupt(self.history, stop, view="former-view")
        self.assertTrue(self.ask()[1]["ninth"])
        service.interrupt(self.history, stop, view=self.view)
        for part in (0, 1):
            with self.assertRaises(VoiceInterrupted):
                self.ask(part=part)
        self.assertNotIn("ninth", self.ask(voice="r8")[1])
        self.assertTrue(self.ask(playback="cd" * 16)[1]["ninth"])
        with self.assertRaises(ValueError):
            service.interrupt(self.history, stop | {"voice": "r9/.."}, view=self.view)

    def test_bound_history_rejects_retired_address_after_first_segment_and_restart(self):
        from psyche_replay import OWNER, Replay
        from web_history import HistoryView

        with TemporaryDirectory() as tmp, closing(Replay(Path(tmp))) as replay:
            def history(principal=OWNER):
                return HistoryView(replay.service.store, principal, replay.service.binding(principal))

            replay.say("以后叫我小晴吧。", "小晴，你看。窗台上那盆桔梗开了。昨天还只有一个小小的花苞，今天就全开了。",
                       key="synthetic")
            first = {"id": "synthetic", "part": 0, "voice": "r9"}
            earlier = history()
            line, _, more = service.authorized(earlier, first)
            self.assertIn("小晴", line)
            self.assertTrue(more)
            with self.assertRaises(PermissionError):
                service.authorized(history("fixture-guest"), first)
            replay.now += timedelta(seconds=25)
            replay.say("以后别这么叫我。", "嗯，我记住了。")
            self.assertIsNone(service.authorized(earlier, first))
            self.assertIsNone(service.authorized(earlier, first | {"part": 1}))
            replay.restart()
            owner = history()
            self.assertIn("小晴", owner.ordinary(["synthetic"])["synthetic"]["reply"])
            for variant in ({}, *({"voice": code} for code in service.FOLDERS)):
                for part in (0, 1):
                    self.assertIsNone(service.authorized(owner, dict(variant, id="synthetic", part=part)))
            self.assertIsNone(self.reader.process)

    def test_a_cached_reply_and_a_running_turn_obey_the_same_stop(self):
        text, profile, _ = self.ask()
        with TemporaryDirectory() as temp, patch.object(service, "ROOT", Path(temp) / "r3"), \
                patch.object(service, "available", return_value=True), patch.object(self.reader, "read") as reader:
            folder = service.package("r9")
            (folder / "short").mkdir(parents=True)
            short = folder / "short" / short_name(text, ninth=True, expression="quiet")
            short.write_bytes(b"quiet")
            self.assertEqual(service.synthesize(text, profile), b"quiet")
            reader.assert_not_called()
            self.reader.stop(profile["playback"])
            with self.assertRaises(VoiceInterrupted):
                service.synthesize(text, profile)
            reader.assert_not_called()
            self.entry["reply"] = "这句需要现场合成。"
            self.assertEqual(service.synthesize(*self.ask(playback="de" * 16)[:2]), reader.return_value)
            job = reader.call_args.args[0]
            self.assertTrue(job["ninth"])
            self.assertNotIn("playback", job)
            self.assertEqual(reader.call_args.kwargs["playback"], (self.view, "de" * 16, "r9"))


class Corpus(unittest.TestCase):
    def test_public_bank_is_closed_and_contextual(self):
        self.assertEqual((R9.OLD, R9.START, R9.NEW), (R8.NEW, R8.TARGET, NINTH))
        self.assertEqual(signature(SOURCE / "intake.npz"), R9.ADAPTER)
        self.assertEqual(signature(SOURCE / "ninth_short.json"), R9.FRAMES)
        records = json.loads((SOURCE / "ninth_short.json").read_bytes())
        self.assertEqual(set(records), {tag for tag, _, _ in prompts(True)})
        self.assertEqual(len(records), R9.CLIPS)
        names = set()
        for tag, text, mood in prompts(True):
            if tag == PREVIEW:
                continue
            name = short_name(text, ninth=True, expression=mood if tag != text else None)
            self.assertRegex(name, r"^[a-f0-9]{24}\.wav$")
            self.assertNotIn(name, names)
            names.add(name)
            self.assertTrue(all(len(codes) == 16 and all(type(n) is int and 0 <= n <= 1023 for n in codes)
                                for codes in records[tag]))
        self.assertEqual(len(names), R9.CLIPS - 1)
        self.assertEqual(set(INTAKE["嗯"]), set(PROFILES))
        self.assertEqual(len({short_name("嗯。", ninth=True, expression=m) for m in PROFILES}), 8)
        for line in (ANSWER, "嗯，听你说。", "嗯，这本书。"):
            self.assertIsNone(short_name(line, ninth=True, expression="calm"))
        self.assertNotEqual(short_name("嗯？", ninth=True), short_name("嗯。", ninth=True))

    def test_training_has_no_listening_or_past_examples(self):
        def normalize(line):
            return re.sub(r"\W+", "", line)
        counter, bank = Counter(), set()
        group = ""
        for line in (SOURCE / "intake.txt").read_text("utf8").splitlines():
            if line.startswith("["):
                group = line[1:-1]
            elif line:
                self.assertRegex(line, r"^[^<>]*<[一-鿿]+>[^<>]*$")
                counter[group] += 1
                bank.add(normalize(line))
        self.assertEqual(counter, dict.fromkeys(PROFILES, 48))
        self.assertEqual(len(bank), 384)
        sealed = {normalize(t) for group in GROUPS for _, t in scripts(group)}
        for script in ("spoken", "continuity", "intonation", "breath", "focus", "exchange",
                       "prompt_eighth", "prompt_ninth"):
            sealed.update(normalize(t) for t in (SOURCE / (script + ".txt")).read_text("utf8").splitlines())
        self.assertFalse(bank & sealed)
        self.assertEqual(len(scripts("blind")), 32)
        self.assertEqual(len(scripts("fresh")), 24)
        self.assertEqual(scripts("context"), [(mood, ANSWER) for _, mood, _ in CONTEXT])

    def test_confirmation_does_not_reuse_calibration_or_recordings(self):
        from voice_lab.intake_probe import EDGES, PILOT, SHORT, WEAK

        def normalize(text):
            return re.sub(r"\W+", "", text)

        groups = ("confirmation", "unseen")
        sealed = {normalize(t) for group in groups for _, t in scripts(group)}
        known = {normalize(t) for group in GROUPS if group not in groups for _, t in scripts(group)}
        known.update(normalize(t) for _, t, _ in prompts(True))
        known.update(normalize(t) for _, t in (*PILOT, *SHORT, *EDGES, *WEAK))
        self.assertEqual(len(sealed), 48)
        self.assertFalse(known & sealed)

    def test_handoffs_keep_all_the_words_and_never_split_a_short_answer_to_wait(self):
        for mood in STYLES:
            old = phrases(HANDOFF, eighth=True, expression=mood)
            new = phrases(HANDOFF, ninth=True, expression=mood)
            self.assertEqual(old[0], "嗯。")
            self.assertEqual(new, [HANDOFF])
            self.assertEqual("".join(old), "".join(new))
        self.assertEqual(phrases("嗯。晚安。", ninth=True, expression="quiet"), ["嗯。", "晚安。"])
        for group in GROUPS:
            for mood, line in scripts(group):
                pieces = phrases(line, ninth=True, expression=mood)
                self.assertEqual("".join(pieces), clean(line, seventh=True))
                self.assertTrue(all(0 < len(p) <= 26 for p in pieces))
        self.assertGreater(pause_ms("我记错了。", {"ninth": True}), pause_ms("看这里。", {"ninth": True}))

    def test_cross_release_patch_and_wrong_input_are_rejected(self):
        with TemporaryDirectory() as tmp:
            file = Path(tmp) / "fixture"
            file.write_bytes(zlib.compress(R8.PREFIX + b"a" * 128))
            for digest in ("0" * 64, sha256(file.read_bytes()).hexdigest()):
                with self.assertRaises(ValueError):
                    read_delta(file, digest, R9)
            self.assertEqual(R8.MAX_UNPACKED, 16_000_000)


@unittest.skipIf(np is None, "NumPy is optional outside the acoustic lab")
class Sound(unittest.TestCase):
    def test_soft_consonants_and_returns_do_not_raise_silence_or_steady_vowels(self):
        levels = np.r_[np.zeros(6), np.full(6, .026), np.full(28, .12), np.zeros(16),
                       np.full(5, .019), np.full(23, .12), np.zeros(6)]
        gain, attention = opening_gain(levels, "quiet", np)
        self.assertGreater(gain[7], 1.05)
        self.assertGreater(gain[57], 1.05)
        self.assertLessEqual(max(gain), 10 ** (2.5 / 20))
        self.assertLessEqual(max(attention), 1.)
        wave = np.repeat(levels.astype(np.float32), 480)
        before = finish(wave, "quiet", np, eighth=True, text="去吧。")
        after = finish(wave, "quiet", np, ninth=True, text="去吧。")
        self.assertEqual(len(before), len(after))
        self.assertTrue(np.array_equal(before == 0, after == 0))
        # A 60 ms smoothing window spans the consonant-vowel transition. Its steady middle
        # must not move, and even the deliberately abrupt test signal stays within 1 dB.
        self.assertTrue(np.array_equal(before[480*20:480*34], after[480*20:480*34]))
        self.assertLess(float(abs(after).max() / abs(before).max()), 10 ** (1 / 20))
        self.assertIsNone(opening_gain(np.zeros(20), "quiet", np))

    def test_one_short_pause_can_be_compacted_but_an_isolated_sound_still_fails(self):
        speech = np.full(480 * 48, .12, dtype=np.float32)
        silence = np.zeros(480 * 24, dtype=np.float32)
        clear = np.r_[speech, silence, speech]
        self.assertTrue(isolated_sound(clear, "我记得在哪。", np))
        joined = short_pause(clear, "我记得在哪。", np)
        self.assertFalse(isolated_sound(joined, "我记得在哪。", np))
        self.assertEqual(len(clear) - len(joined), 480 * 8)
        self.assertEqual(np.count_nonzero(clear), np.count_nonzero(joined))
        for bad in (np.r_[speech, silence, speech[:480 * 8]], np.r_[speech, silence, silence, speech],
                    np.r_[speech, silence, speech, silence, speech]):
            self.assertIs(short_pause(bad, "我记得在哪。", np), bad)
            self.assertTrue(isolated_sound(bad, "我记得在哪。", np))
        self.assertIs(short_pause(clear, "我记得，在哪。", np), clear)

    def test_weak_consonants_use_silence_only_and_all_retries_stay_bounded(self):
        self.assertEqual(short_openings("quiet", ("mao",))[0], (2807, 2))
        self.assertEqual(short_openings("tender", ("lai",))[0], (2807, 0))
        for mood in PROFILES:
            for readings in ((), ("mao",), ("lai",)):
                attempts = short_openings(mood, readings)
                self.assertEqual(len(set(attempts)), 3)
                self.assertTrue(all(0 <= lead <= 2 for _, lead in attempts))

    def test_retries_preserve_names_numbers_and_previous_cancellation(self):
        voice = Voice.__new__(Voice)
        voice.styles = {"mood_calm": [], "mood_shy": []}
        voice.np, voice.overlap, voice.calibrated_openings = np, False, True
        voice.check = SimpleNamespace(readings={})
        voice.frames = Mock(side_effect=Unclear)
        for mood, text in (("calm", "小雨，雨伞的雨。"), ("shy", "你翻到第一百零三页了。")):
            with self.assertRaises(Unclear):
                voice.say(text, mood, ninth=True)
            first = voice.frames.call_args_list[:4]
            self.assertTrue(any(c.args[2] == 8521 for c in first))
            for call in first:
                self.assertEqual(re.sub(r"\W+", "", call.args[0]), re.sub(r"\W+", "", text))
            voice.frames.reset_mock()
        stop = Event()
        stop.set()
        with self.assertRaises(VoiceInterrupted):
            voice.say("小雨，雨伞的雨。", "calm", ninth=True, cancel=stop)
        voice.frames.assert_not_called()
        for line, bad in (("不是我", "是我"), ("十八页", "十八"), ("银行", "银星")):
            self.assertFalse(matches(line, bad, {}, complete=True, lexical=True))


if __name__ == "__main__":
    unittest.main()
