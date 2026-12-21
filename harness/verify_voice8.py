"""R8 controls, public clip selection, training boundaries and deterministic acoustic regression tests."""

import json
import re
import unittest
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

import web_voice as service
from voice_engine import (
    EIGHTH,
    EXCHANGE,
    PREVIEW,
    SEVENTH,
    Unclear,
    Voice,
    VoiceInterrupted,
    isolated_sound,
    short_name,
)
from voice_lab.distribute_sixth import R7, R8, signature
from voice_lab.eighth_words import SOURCE, prompts
from voice_lab.listening_eighth import (
    BANK,
    CHALLENGE,
    CONTEXT,
    FOLLOWUP,
    ORDINARY,
    PILOT,
    PUBLIC,
    trials,
)
from voice_phrasing import clean, pause_ms, phrases, spoken_mood

try:
    import numpy as np
except ImportError:
    np = None


class Permissions(unittest.TestCase):
    def setUp(self):
        self.view, self.token = "demo", "a1" * 16
        self.request = {"voice": "r8", "id": "x", "part": 0, "playback": self.token}
        self.row = {
            "reply": "我知道啦。",
            "presence": {
                "expression": "shy",
                "preview": True,
                "eighth": True,
                "playback": "forged",
                "seventh": True,
            },
        }
        self.history = SimpleNamespace(owner=True, ordinary=Mock(return_value={"x": self.row}))
        self.reader = service.Reader()
        restriction = patch.object(service, "READER", self.reader)
        restriction.start()
        self.addCleanup(restriction.stop)

    def ask(self, **kwargs):
        return service.authorized(self.history, self.request | kwargs, view=self.view)

    def test_visible_reply_supplies_style_but_never_flags(self):
        self.assertEqual(service.package("r8").name, EIGHTH)
        self.assertEqual(service.package("r7").name, SEVENTH)
        self.assertEqual(service.version("1"), "r3")
        self.assertFalse(service.available("r8/../r7"))
        line, flags, more = self.ask()
        self.assertEqual((line, flags["expression"], more), ("我知道啦。", "shy", False))
        self.assertEqual(flags["playback"], (self.view, self.token, "r8"))
        self.assertNotIn("preview", flags)
        self.assertTrue(all(flags[k] for k in ("linked", "fifth", "sixth", "seventh", "eighth")))
        self.assertNotIn("eighth", self.ask(voice="r7")[1])
        self.assertEqual(self.row["presence"]["playback"], "forged")
        self.history.ordinary.return_value = {}
        self.assertIsNone(self.ask())

    def test_no_guest_preview_free_text_or_guessed_stop(self):
        for kwargs in (
            {"part": True},
            {"text": "我知道啦。"},
            {"expression": "firm"},
            {"voice": "r8/.."},
            {"playback": "X" * 32},
            {"preview": True},
        ):
            with self.assertRaises(ValueError):
                self.ask(**kwargs)
        preview = {"voice": "r8", "preview": True}
        stop = {"voice": "r8", "stop": self.token}
        with self.assertRaises(ValueError):
            service.interrupt(self.history, stop | {"part": 0}, view=self.view)
        self.history.owner = False
        for operation in (
            self.ask,
            lambda: service.authorized(self.history, preview),
            lambda: service.interrupt(self.history, stop, view=self.view),
        ):
            with self.assertRaises(PermissionError):
                operation()
        self.history.ordinary.assert_not_called()

    def test_cancel_at_one_version_never_reaches_another(self):
        stop = {"voice": "r8", "stop": self.token}
        with patch.object(service, "monotonic", return_value=1):
            service.interrupt(self.history, stop, view="other")
            self.assertTrue(self.ask())
            service.interrupt(self.history, stop, view=self.view)
            with self.assertRaises(VoiceInterrupted):
                self.ask()
            for version in ("r6", "r7"):
                self.assertTrue(self.ask(voice=version))
            self.assertTrue(self.ask(playback="ab" * 16))
        with patch.object(service, "monotonic", return_value=32):
            self.assertTrue(self.ask())

    def test_fixed_clip_cache_is_local_and_only_for_whole_utterances(self):
        with (
            TemporaryDirectory() as tmp,
            patch.object(service, "ROOT", Path(tmp) / "r3"),
            patch.object(service, "prepare"),
        ):
            folder = service.package("r8")
            for name in [
                *("model/" + p for p in service.MODELS),
                *("python/" + p + "/__init__.py" for p in ("numpy", "onnxruntime", "sentencepiece")),
            ]:
                (folder / name).parent.mkdir(exist_ok=True, parents=True)
                (folder / name).touch()
            (folder / "short").mkdir()
            (folder / "preview.wav").write_bytes(b"demo")
            (folder / "short" / short_name("我知道啦。", eighth=True, expression="shy")).write_bytes(b"shy")
            with service.SLOT:
                self.assertEqual(service.synthesize(*self.ask()[:2]), b"shy")
                text, profile, _ = service.authorized(self.history, {"voice": "r8", "preview": True})
                self.assertEqual(text, PREVIEW)
                self.assertTrue(profile["eighth"])
                self.assertEqual(service.synthesize(text, profile), b"demo")
            self.row["reply"] = "我知道啦，你先说。"
            with patch.object(self.reader, "read", return_value=b"fresh") as read:
                self.assertEqual(service.synthesize(*self.ask()[:2]), b"fresh")
                self.assertTrue(read.call_args.args[0]["eighth"])
                self.assertNotIn("playback", read.call_args.args[0])

    def test_correction_softens_the_utterance_without_mutating_history(self):
        line = "太好了，拿到两张票啦！说真的，昨天我还挺担心的。明天就可以一起去。"
        self.row.update(reply=line, presence={"expression": "bright"})
        parts = phrases(line, eighth=True, expression="bright")
        self.assertEqual("".join(parts), clean(line, seventh=True))
        self.assertEqual(
            [self.ask(part=i)[1]["expression"] for i in range(len(parts))], ["bright", "thoughtful", "calm"]
        )
        self.assertEqual(self.row["presence"], {"expression": "bright"})
        self.assertEqual(spoken_mood(parts, 1, "quiet"), "quiet")
        self.assertEqual(spoken_mood(parts, 1, "firm"), "firm")
        self.assertGreater(pause_ms("我说错了。", {"eighth": True}), pause_ms("普通句子。", {"eighth": True}))
        self.assertEqual(phrases("好呀。我们先去看看云吧。", eighth=True), ["好呀。我们先去看看云吧。"])


class PublicBank(unittest.TestCase):
    def test_pinned_hashes_distinct_contexts_and_no_online_learning(self):
        self.assertEqual(R8.OLD, R7.NEW)
        self.assertEqual(R8.START, R7.TARGET)
        self.assertEqual(R8.NEW, EIGHTH)
        self.assertEqual(signature(SOURCE / "exchange.npz"), R8.ADAPTER)
        self.assertEqual(signature(SOURCE / "eighth_short.json"), R8.FRAMES)
        frames = json.loads((SOURCE / "eighth_short.json").read_bytes())
        self.assertEqual(set(frames), {k for k, _, _ in prompts()})
        names = set()
        for tag, text, mood in prompts():
            self.assertTrue(
                all(
                    len(row) == 16 and all(type(v) is int and 0 <= v < 1024 for v in row) for row in frames[tag]
                )
            )
            if tag == PREVIEW:
                continue
            name = short_name(text, eighth=True, expression=mood if tag != text else None)
            self.assertRegex(name, r"^[a-f0-9]{24}\.wav$")
            names.add(name)
        self.assertEqual(len(names) + 1, R8.CLIPS)
        moods = EXCHANGE["我知道啦"]
        self.assertEqual(len(moods), 8)
        self.assertEqual(len({json.dumps(frames["turn:" + k + ":我知道啦"]) for k in moods}), 8)
        self.assertIsNone(short_name("我知道啦。", seventh=True))
        self.assertIsNone(short_name("我知道啦？", eighth=True, expression="shy"))
        self.assertIsNone(short_name("我知道啦，他在。", eighth=True, expression="shy"))
        self.assertEqual(
            short_name("我知道啦！", eighth=True, expression="bright"),
            sha256("turn:bright:我知道啦".encode()).hexdigest()[:24] + ".wav",
        )

    def test_training_and_rehearsal_have_no_shared_lines(self):
        group, rows = None, []
        for line in (SOURCE / "exchange.txt").read_text("utf8").splitlines():
            if line.startswith("["):
                group = line[1:-1]
            elif line:
                self.assertRegex(line, "^[^<>]*<[一-鿿]+>[^<>]*$")
                rows.append((group, re.sub("[<>]", "", line)))
        self.assertEqual(Counter(m for m, _ in rows), dict.fromkeys((m for _, m, _ in BANK), 42))
        def clean_key(text):
            return re.sub(r"\W", "", text)

        fresh = {clean_key(t) for _, t in rows}
        self.assertEqual(len(fresh), 336)
        other = {clean_key(t) for _, t in [*trials(), *PUBLIC, *ORDINARY, *CHALLENGE, *PILOT, *FOLLOWUP]}
        for file in ("spoken.txt", "continuity.txt", "intonation.txt", "breath.txt", "focus.txt"):
            other.update(clean_key(s) for s in (SOURCE / file).read_text("utf8").splitlines())
        self.assertFalse(fresh & other)
        self.assertEqual(len(CONTEXT), 6)
        self.assertEqual(sum(line == "我知道啦。" for _, line in trials()), 6)


@unittest.skipIf(np is None, "numpy only required for the training and audio tests")
class Dynamics(unittest.TestCase):
    def test_soft_opening_retry_preserves_the_written_words_and_r7(self):
        def first_two(text, eighth):
            engine = Voice.__new__(Voice)
            engine.np = np
            engine.styles = {"mood_tender": []}
            engine.calibrated_openings = True
            engine.check = SimpleNamespace(readings={"练": ("lian",)})
            engine.overlap = False
            engine.frames = Mock(side_effect=Unclear)
            with self.assertRaises(Unclear):
                engine.say(text, "tender", seventh=True, eighth=eighth)
            return [(c.args[0], c.args[2]) for c in engine.frames.call_args_list[:2]]

        name = "宁宁说，等我一下。"
        self.assertEqual(first_two(name, True), [(name, 1225), ("…" + name, 1729)])
        self.assertEqual(first_two(name, False), [(name, 1225), (name, 1729)])
        soft = "练琴很辛苦吧。"
        self.assertEqual(first_two(soft, True), [(soft, 1225), (soft, 2807)])
        self.assertEqual(first_two(soft, False), [(soft, 1225), (soft, 1729)])

    def test_gap_requires_rereading_not_guessing_or_cutting(self):
        a = np.ones(480 * 16, dtype=np.float32) * 0.11
        pcm = np.r_[a, np.zeros(480 * 24), a]
        self.assertTrue(isolated_sound(pcm, "别担心", np))
        self.assertFalse(isolated_sound(pcm, "好，你说。", np))
        self.assertFalse(isolated_sound(pcm, "第一句话很长很长。", np))
        self.assertFalse(isolated_sound(a, "好", np))

    def test_cancelled_reply_cannot_be_restarted_by_a_fallback(self):
        from threading import Event

        stop = Event()
        engine = Voice.__new__(Voice)
        engine.styles = {"mood_tender": []}
        engine.np = np
        engine.frames = Mock()
        stop.set()
        with self.assertRaises(VoiceInterrupted):
            engine.say("宁宁说，等我一下。", "tender", eighth=True, cancel=stop)
        engine.frames.assert_not_called()

    def test_attack_target_does_not_change_timing_and_respects_marked_stress(self):
        from voice_lab.focus import pickups

        audio = np.r_[np.ones(480 * 35) * 0.1, np.zeros(480 * 18), np.ones(480 * 35) * 0.14].astype(np.float32)
        flat = np.zeros(len(audio) // 480, np.float32)
        soft, attention = pickups(audio, flat, "quiet")
        strong, _ = pickups(audio, flat + 1, "quiet")
        self.assertEqual(len(soft), len(audio))
        self.assertTrue(np.array_equal(soft == 0, audio == 0))
        self.assertGreater(float(attention[60]), 0.95)
        self.assertLess(soft[60 * 480], strong[60 * 480])
        self.assertLess(strong[60 * 480], audio[60 * 480])


if __name__ == "__main__":
    unittest.main()
