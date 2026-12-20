"""只用合成对话核对页边记的依据、送达和失效，不连接外部服务。"""
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from psyche_replay import OWNER, Replay, START
from giftia import margins
from giftia.experience import Moment
from giftia.library import LIBRARY
from giftia.psyche import Mind, Trace
from giftia.routine import controls
from giftia.support import Lesson


class Notes(unittest.TestCase):
    def test_proof_and_books(self):
        self.assertEqual({note.work for note in margins.NOTES.values()},
                         {k for k, book in LIBRARY.items() if book.topic == "book"})
        for key, note in margins.NOTES.items():
            with self.subTest(key=key):
                book = LIBRARY[note.work]
                page = book.pages[note.page - 1]
                mind = Mind()
                data = {"records": [], "progress": {}}
                now = START + timedelta(days=3)
                moment = Moment(START, (3, 4), "情景", "", "book", note.event)
                if note.event.endswith("_end"):
                    mind.story.tastes["ending"] = [moment]
                elif note.event == "space":
                    mind.support.lessons["委屈"] = [Lesson(START, "space", (3, 4)),
                                                    Lesson(START + timedelta(days=1), "space", (7, 8))]
                else:
                    mind.story.moments.append(moment)
                status = data["progress"][note.work] = {"version": book.version, "page": len(book.pages)-1}
                self.assertIsNone(margins.write(data, now, mind, {}))
                status["page"] += 1
                self.assertIsNone(margins.write(data, now, mind, {"book": "mute"}))
                self.assertIsNone(margins.write(data, now, mind, {"margins": "pause"}))
                self.assertIsNone(margins.write(data, now + timedelta(days=46), mind, {}))
                row = margins.write(data, now, mind, {})
                self.assertEqual(row["margin"], key)
                self.assertTrue(margins.valid(row, data, margins.evidence(mind, now)))
                self.assertFalse(margins.valid(row, data, margins.evidence(Mind(), now)))
                self.assertFalse(margins.valid({**row, "note": "想象"}, data))
                self.assertFalse(margins.valid({**row, "margin": []}, data))
                row.update(id=1, slot=now.isoformat())
                data["records"].append(row)
                chosen, _ = margins.answer(f"《{book.title}》的页边记和原文是什么？", [row], data, {}, now, {})
                self.assertIn(page.text, chosen.cue)
                self.assertIn(note.thought, chosen.cue)
                self.assertEqual(chosen.sources, tuple(row["sources"]))
                self.assertIsNone(margins.write(data, now + timedelta(days=1), mind, {}))
                if note.event in ("opinion", "repair", "open", "initiate"):
                    mind.observations[note.event] = [Trace(now, (9, 10), "反例", -1)]
                    self.assertFalse(margins.valid(row, data, margins.evidence(mind, now)))
                status["version"] = "obsolete"
                self.assertFalse(margins.valid(row, data))

    def test_opt_outs(self):
        for phrase in ("不要联系我", "不用再给我发消息", "别打扰我", "不要继续主动找我"):
            self.assertIn(("contact", "stop"), controls(phrase, START))
        self.assertIn(("contact", "allow"), controls("解除勿扰模式", START))
        self.assertNotIn(("contact", "stop"), controls("解除勿扰模式", START))
        self.assertIn(("margins", "mute"), controls("不要继续讲页边记", START))
        self.assertEqual(controls("我朋友说不要联系我", START), [])


class ReadTogether(unittest.TestCase):
    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.r = Replay(Path(root.name))
        self.addCleanup(self.r.close)

    def skip(self, days):
        records = []
        for _ in range(days):
            self.r.now += timedelta(days=1)
            records.extend(self.r.service.hub.advance_daily_life(self.r.now))
        return records

    def lamp(self):
        self.r.say("如果一本小说的结局太难过，我宁愿不看最后一页。")
        self.assertIn("还没有", self.r.say("有新页边记吗？"))
        self.skip(9)

    def share(self):
        self.assertIn("留的那一盏", self.r.say("你有哪一段读着会想起我？",
                                             "我给《换灯的人》留了一句，叫《留的那一盏》。"))

    def test_restart_follow_up_and_retraction(self):
        self.lamp()
        self.share()
        self.r.restart()
        self.assertIn(LIBRARY["lamp"].pages[-1].text, self.r.say("这段原文怎么写的？"))
        self.r.service.retract(OWNER, "1")
        self.r.restart()
        self.assertIn("还没有", self.r.say("你有新页边记吗？"))
        self.assertEqual(self.r.service.hub._journal(self.r.now).data["progress"]["lamp"]["page"], 5)

    def test_follow_only_when_delivered_and_recent(self):
        self.lamp()
        self.r.say("页边记呢？", "《换灯的人》我还没想好。")
        self.assertNotIn("第5段的原文", self.r.say("原文呢？"))
        self.share()
        self.r.service.hub.note_reply_delivery("")
        self.assertNotIn("第5段的原文", self.r.say("原文呢？"))
        self.share()
        self.r.now += timedelta(minutes=31)
        self.assertNotIn("第5段的原文", self.r.say("原文呢？"))

    def test_mute_resume_correction(self):
        self.lamp()
        self.r.say("先暂停页边记。")
        self.assertTrue(self.skip(1))
        self.assertNotIn("留的那一盏", self.r.say("有新页边记吗？"))
        self.r.say("可以继续讲页边记了。")
        self.share()
        self.r.say("我现在想看完最后一页。")
        self.assertNotIn("留的那一盏", self.r.say("你有新页边记吗？"))

    def test_appreciation_new_replay_and_which_time(self):
        self.lamp()
        self.share()
        focus = self.r.say("我很喜欢你写的这篇页边记。")
        self.assertIn("回应他对这篇感想", focus)
        self.assertNotIn("留的那一盏", focus)
        self.r.restart()
        for ask in ("有新页边记吗？", "还有别的吗？"):
            self.assertIn("还没有新的", self.r.say(ask))
        focus = self.r.say("再讲一遍刚才那篇。", "我想，少了最后那盏灯，我就一直误会站长了。")
        self.assertIn("留的那一盏", focus)
        self.assertIn("重讲", focus)
        focus = self.r.say("你说的是哪次？")
        self.assertIn(f"{START.month}月{START.day}日", focus)
        self.assertNotIn("第5段的原文", focus)
        self.share()
        self.assertNotIn("留的那一盏", self.r.say("想再听一遍那首歌。"))
        self.assertNotIn("留的那一盏", self.r.say("还有别的吗？"))

    def test_private_scope_and_priority(self):
        self.lamp()
        self.assertNotIn("留的那一盏", self.r.say("有新页边记吗？", who="guest"))
        self.assertNotIn("留的那一盏", self.r.say("我好难过，页边记写了什么？"))
        self.assertNotIn("留的那一盏", self.r.say("《页边的海》有页边记吗？"))
        self.share()

    def test_own_view_and_no_repetition_after_rotation(self):
        self.r.say("你觉得呢？", "我更喜欢圆满的结局。")
        entries = self.skip(12)
        self.assertIn("我说过喜欢圆满", self.r.say("你写的《页边的海》页边记呢？"))
        self.r.restart()
        entries.extend(self.skip(24))
        self.assertGreater(len(entries), 64)
        self.assertEqual(sum(r.get("margin") == "route" for r in entries), 1)


if __name__ == "__main__":
    unittest.main()
