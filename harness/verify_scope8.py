"""Synthetic checks for private binding changes and owner-only revision replay."""
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from psyche_replay import OWNER, Replay
from giftia import revisions

NEXT = "synthetic-second-owner"
GUEST = "synthetic-visitor"


class PrivateScope(unittest.TestCase):
    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.r = Replay(Path(root.name))
        self.addCleanup(self.r.close)

    def test_former_owner_returns_after_a_different_owner(self):
        # All three bindings share one clock tick and one private session prefix.
        r = self.r
        r.say("甲的合成纸船。")
        hub = r.service.hub
        hub.set_handler_id("")
        r.service.bind(NEXT)
        r.say("乙的合成风铃。", "我来猜，是铜铃。", who=NEXT)
        self.assertNotIn("合成纸船", str(r.context))
        last = hub.last_reply_id
        stamp = hub.clock.iso()
        memory = hub.store.add_memory(instance_no=hub.instance_no, created_ts=stamp, happened_ts=stamp,
                                      summary="乙的合成风铃。", speaker_id=NEXT)
        self.assertIn(memory, [m["id"] for m in hub.visible_memories()])
        self.assertTrue(hub.studio(NEXT).mind.character.samples)
        r.service.bind(OWNER)
        r.say("回来了。")
        self.assertEqual(last, hub._context_evidence_floor())
        self.assertNotIn("风铃", str(r.context))
        self.assertNotIn("铜铃", str(hub.context_history()))
        self.assertNotIn(memory, [m["id"] for m in hub.visible_memories()])
        self.assertFalse(hub.studio(OWNER).mind.character.samples)
        with self.assertRaises(PermissionError):
            hub.studio(NEXT)

    def test_reconnect_keeps_the_same_epoch_after_restart(self):
        r = self.r
        r.say("甲的合成纸船。")
        r.service.bind(NEXT)
        r.say("乙的合成风铃。", "我来猜，是铜铃。", who=NEXT)
        epoch = r.service.binding(NEXT)
        r.service.hub.set_handler_name("乙乙")
        r.service.hub.set_handler_id("")
        r.restart()
        hub = r.service.hub
        hub.set_handler_id(NEXT)
        hub.set_handler_id(NEXT)
        self.assertEqual(epoch, r.service.binding(NEXT))
        self.assertFalse(hub.store.meta_get("handler_prev_id"))
        self.assertEqual(hub.handler_name, "乙乙")
        r.say("接着说。", who=NEXT)
        self.assertIn("合成风铃", str(r.context))
        self.assertNotIn("合成纸船", str(r.context))
        self.assertTrue(hub.studio(NEXT).mind.character.samples)

    def test_legacy_marker_and_local_switch_cannot_skip_a_live_binding(self):
        r = self.r
        hub = r.service.hub
        r.say("甲的合成纸船。")
        hub.set_handler_name("甲甲")
        hub.store.meta_set("handler_prev_id", NEXT)
        hub.set_handler_id(NEXT)
        self.assertNotEqual("甲甲", hub.handler_name)
        r.say("乙的合成风铃。", who=NEXT)
        self.assertNotIn("合成纸船", str(r.context))
        hub.set_handler_id("")
        hub.set_handler_id(OWNER, local=True)
        r.say("回来了。")
        self.assertNotIn("合成风铃", str(r.context))

    def correct_taste(self):
        r = self.r
        r.say("我喜欢红茶。", "我来猜，你喜欢阿萨姆。", key="original")
        original, = revisions.timeline(r.service.hub)
        r.now += timedelta(minutes=1)
        r.say("我现在不喜欢红茶了。", key="change")
        self.assert_correction(original)
        return original

    def assert_correction(self, original):
        mind = self.r.service.hub.studio(OWNER).mind
        self.assertEqual(set(original.ids), mind.superseded)
        self.assertNotIn(original.ids, [event.sources for event in mind.delivered])
        self.assertFalse(mind.character.samples)

    def test_guest_cannot_read_or_change_owner_replay(self):
        r = self.r
        original = self.correct_taste()
        hub = r.service.hub
        with patch.object(revisions, "anchors", side_effect=AssertionError("private read")):
            r.say("我喜欢什么饮品？", who=GUEST, key="guest")
            self.assertFalse(revisions.timeline(hub))
            self.assertFalse(hub.psyche_at(r.now).delivered)
            with self.assertRaises(PermissionError):
                hub.studio(GUEST)
        self.assertNotIn("阿萨姆", str(r.context))
        self.assertNotIn("红茶", str(r.context))
        r.service.retract(GUEST, "guest")
        self.assert_correction(original)
        self.assertFalse(revisions.timeline(hub))

    def test_restart_replays_at_requested_time_and_respects_history_cut(self):
        r = self.r
        original = self.correct_taste()
        r.restart()
        hub = r.service.hub
        self.assertFalse(revisions.timeline(hub))
        self.assert_correction(original)
        self.assertFalse(hub._owner_mind(original.at).superseded)
        r.service.retract(OWNER, "change")
        r.restart()
        mind = r.service.hub.studio(OWNER).mind
        self.assertFalse(mind.superseded or mind.character.samples or mind.delivered)

    def test_disabled_revision_history_is_respected_in_both_views(self):
        r = self.r
        self.correct_taste()
        r.cfg = replace(r.cfg, memory=replace(r.cfg.memory, revision_history=False))
        r.restart()
        self.assertFalse(r.service.hub.studio(OWNER).mind.superseded)
        r.say("你好。")
        self.assertFalse(revisions.timeline(r.service.hub))


if __name__ == "__main__":
    unittest.main()
