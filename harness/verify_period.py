"""模拟同秒换人、同人重连。历史、维护任务、书架必须使用同一任的证据。"""

import json
import unittest
from types import SimpleNamespace

from psyche_replay import OWNER
from verify_growth import add, book
from verify_origins import temporary
from web_history import HistoryView, HistoryViewChanged, history_page

from giftia.maintenance import Maintenance


class Binding(unittest.TestCase):
    def test_read_identity_and_time_as_one_snapshot(self):
        with temporary() as r:
            service = r.service
            h = service.hub
            before = h.handler_binding()
            traced = []
            service.db.set_trace_callback(traced.append)
            try:
                self.assertEqual(h.handler_binding(), before)
            finally:
                service.db.set_trace_callback(None)
            self.assertEqual(len(traced), 1)
            self.assertIn("handler_id", traced[0])
            self.assertIn("handler_period", traced[0])
            h.set_handler_id("new-owner", local=True)
            owner, window = h.handler_binding()
            self.assertEqual(owner, "new-owner")
            self.assertNotEqual(window, before[1])
            for bad in ("-1", "bad"):
                h.store.meta_set("handler_bound_msg_id", bad)
                with self.assertRaises(ValueError):
                    h.handler_binding()

    def test_previous_accounts_do_not_change_on_upgrade_or_reconnect(self):
        with temporary() as r:
            hub = r.service.hub
            original = hub.conversation_state("private", "").key
            binding = r.service.binding(OWNER)
            self.assertEqual(
                json.loads(binding)[-1],
                [hub.handler_bound_at, hub._int_meta("handler_bound_msg_id")],
            )
            item = add(book(r))
            expected = book(r).view("")["items"][0]["text"]
            hub.set_handler_id(OWNER, local=True)
            hub.set_handler_id("", local=True)
            hub.set_handler_id(OWNER, local=True)
            r.restart()
            self.assertEqual(
                r.service.hub.conversation_state("private", "").key, original
            )
            self.assertEqual(r.service.binding(OWNER), binding)
            restored = book(r).view("")["items"][0]
            self.assertEqual((restored["id"], restored["text"]), (item["id"], expected))

    def test_independent_periods_without_an_intervening_message(self):
        with temporary() as r:
            service = r.service
            h = service.hub
            first = service.binding(OWNER)
            h.set_handler_id("synthetic-b", local=True)
            h.set_handler_id(OWNER, local=True)
            old = book(r)
            add(old)
            earlier = service.binding(OWNER)
            key = h.conversation_state("private", "").key
            version = h._int_meta("handler_bound_msg_id")
            at = h.handler_bound_at
            self.assertNotEqual(first, earlier)
            self.assertTrue(old.current())
            guest = service.binding("other")
            task = {
                "scope": "private",
                "instance": h.instance_no,
                "handler": OWNER,
                "visibility_revision": h._int_meta("memory_revision"),
                "period": h.store.meta_get("handler_period", ""),
                "floor": version,
                "bound_at": at,
            }
            h.set_handler_id("synthetic-b", local=True)
            self.assertFalse(old.current())
            self.assertFalse(h.studio("synthetic-b").view("")["items"])
            h.set_handler_id(OWNER, local=True)
            self.assertEqual(
                (h.handler_bound_at, h._int_meta("handler_bound_msg_id")), (at, version)
            )
            self.assertNotEqual(key, h.conversation_state("private", "").key)
            self.assertNotEqual(earlier, service.binding(OWNER))
            self.assertFalse(
                Maintenance.valid(SimpleNamespace(brain=h, store=h.store), task)
            )
            self.assertEqual(guest, service.binding("other"))
            self.assertFalse(old.current())
            with self.assertRaises(PermissionError):
                old.view("")
            self.assertFalse(book(r).view("")["items"])
            with self.assertRaises(HistoryViewChanged):
                HistoryView(service.store, OWNER, earlier)
            self.assertTrue(
                HistoryView(service.store, OWNER, service.binding(OWNER)).owner
            )
            r.say("窗边有一盆仙人掌。", "那我可要小心摸。")
            latest = service.binding(OWNER)
            r.restart()
            self.assertEqual(r.service.binding(OWNER), latest)
            self.assertEqual(len(history_page(r.path, OWNER, latest)["messages"]), 2)


if __name__ == "__main__":
    unittest.main()
