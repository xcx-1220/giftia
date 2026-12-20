"""Partner-only reading, correction and relationship regressions on disposable SQLite instances."""
from dataclasses import replace
from datetime import timedelta
import unittest

from giftia import revisions
from giftia.reading_room import pages
from giftia.studio import rows
from psyche_replay import OPENING, OWNER, START
from verify_origins import temporary, book, tick, add, act

A = "水塘里的睡莲为什么天黑就合上？院子里的睡莲悄悄收好花瓣。窗外响起了虫鸣。整座城都安静了。"
B = "睡莲的开合受到光线变化影响。睡莲的花瓣随着光亮和温度的改变而张开或闭合。实验还需要重复。"
C = "睡莲并非每天都按同一个时间打开花瓣。阴雨天和晴天的光线不同。还应比较更多样本。"


def detail(r, key):
    return next(i for i in book(r).view("")["items"] if i["id"] == key)


class DailyCases(unittest.TestCase):
    def test_pause_reboot_wait_explore_and_forget(self):
        with temporary() as r:
            a = add(book(r), A, "小院")
            b = add(book(r), B, "图鉴")
            k = a["id"]
            self.assertIn("为什么", detail(r, k)["path"]["question"])
            act(book(r), a, "pause")
            for _ in range(3):
                tick(r)
                self.assertEqual(detail(r, k)["path"]["label"], "已暂停")
                self.assertFalse(detail(r, k)["path"]["checks"])
            r.restart()
            act(book(r), a, "resume")
            tick(r, 14)
            after_gap = book(r)
            self.assertLessEqual(len([n for n in after_gap.journal.data["records"]
                                      if n["slot"][:10] > (r.now - timedelta(days=14)).date().isoformat()]), 1)
            for _ in range(9):
                if detail(r, k)["path"]["checks"]:
                    break
                tick(r)
            trail = detail(r, k)["path"]
            self.assertTrue(trail["checks"], trail)
            clue = trail["checks"][0]
            self.assertEqual((clue["id"], clue["status"]), (b["id"], "clue"))
            self.assertIn(clue["quote"], pages(B)[clue["page"]-1])
            self.assertIn("睡莲", clue["bridge"])
            previous = book(r).version
            for _ in range(2):
                self.assertFalse(r.service.hub.advance_daily_life(r.now))
                r.restart()
                self.assertEqual(book(r).version, previous)
            focus = r.say("小院那本书有什么新线索？")
            self.assertNotIn("睡莲", focus)
            self.assertNotIn("光亮", focus)
            self.assertIn("对照", focus)
            act(book(r), b, "remove")
            r.restart()
            self.assertFalse(detail(r, k)["path"]["checks"])
            self.assertNotIn("对照的段落", r.say("小院那本书后来查到什么了？"))
            self.assertNotIn("光亮", str(book(r).view("")))
            c = add(book(r), C, "核对记录")
            for _ in range(9):
                tick(r)
                if any(t["status"] == "contrast" for t in detail(r, k)["path"]["checks"]):
                    break
            self.assertTrue(any(t.get("id") == c["id"] for t in detail(r, k)["path"]["checks"]))
            s = book(r)
            s.change({"action": "links", "allow": False, "version": s.version}, "")
            r.restart()
            self.assertNotIn("path", detail(r, k))

    def test_unresolved_can_be_abandoned(self):
        with temporary() as r:
            a = add(book(r), A, "小院")
            for _ in range(30):
                tick(r)
            trail = detail(r, a["id"])["path"]
            self.assertEqual(trail["state"], "rest")
            self.assertLessEqual(len(trail["checks"]), 4)
            self.assertFalse(any(s.get("id") for s in trail["checks"]))
            self.assertEqual(0, book(r).find(a["id"])["shared"])
            self.assertEqual(0, r.calls)
            act(book(r), a, "abandon")
            self.assertNotIn("path", detail(r, a["id"]))

    def test_specific_then_corrected(self):
        with temporary() as r:
            r.say("我喜欢清淡一点。", key="before")
            r.now += timedelta(days=36)
            r.say("我现在喜欢甜一点了。", key="new")
            r.restart()
            current = r.say("我现在的口味是什么？")
            self.assertIn("甜一点", current)
            self.assertNotIn("清淡", current)
            past = r.say("我的口味有变化吗？")
            self.assertIn("清淡", past)
            self.assertIn("甜一点", past)
            r.say("我那天喝了茶。", key="error")
            r.say("你记错了，那天喝茶的是朋友。", key="fix")
            r.restart()
            self.assertIn("朋友", r.say("那天喝茶的是谁？"))
            hub = r.service.hub
            self.assertFalse(any(m["content"] == "我那天喝了茶。" for m in hub.context_history()))
            self.assertNotIn("朋友", r.say("那天喝茶的是谁？", who="synthetic-guest"))
            r.service.retract(OWNER, "fix")
            r.restart()
            self.assertNotIn("朋友", r.say("你记得那天喝茶的是谁吗？"))
            self.assertFalse(revisions.timeline(r.service.hub))
            self.assertNotIn("清淡", r.say("我的口味有变化吗？"))

    def test_coexisting_likes_and_repeated_old_values(self):
        self.assertEqual(("饮品", "喜欢红茶", "taste"), revisions.parse("不过，我喜欢红茶。"))
        self.assertEqual(("饮品", "不太喜欢红茶", "taste"), revisions.parse("我不太喜欢红茶了。"))
        self.assertIsNone(revisions.parse("我不是不喜欢红茶。"))
        self.assertEqual(revisions.parse("那天，我喝了茶。"), revisions.parse("我那天喝了茶。"))
        with temporary() as r:
            r.say("我喜欢红茶。")
            r.say("不过我喜欢红茶。")
            r.say("我现在也喜欢咖啡了。")
            history = revisions.timeline(r.service.hub)
            self.assertEqual(3, len(history))
            self.assertFalse(revisions.superseded(history))
            both = r.say("你还记得我喜欢哪种饮品吗？")
            self.assertIn("红茶", both)
            self.assertIn("咖啡", both)
            r.say("我不再喜欢红茶了。")
            r.restart()
            self.assertIn("不喜欢红茶", r.say("你记得我喜欢红茶吗？"))
            old = revisions.superseded(revisions.timeline(r.service.hub))
            self.assertEqual({*history[0].ids, *history[1].ids}, old)
            self.assertIn("喜欢咖啡", r.say("你记得我喜欢咖啡吗？"))
            self.assertFalse(old.intersection(row["id"] for row in r.service.hub.context_history()))

    def test_ambiguity_and_boundaries(self):
        with temporary() as r:
            r.say("太好了，又加班。")
            self.assertEqual(r.service.hub.last_decision.action, "tentative_tone")
            self.assertIn("收下", r.say("你真可爱呀。"))
            self.assertTrue({"愉悦", "羞涩"}.issubset(book(r).mind.feelings_at(r.now)))
            for _ in range(4):
                r.now += timedelta(days=1)
                r.say("我尊重你的意见，不必顺着我。", "我倒是喜欢不把结尾讲完。")
            self.assertIn("俏皮", r.say("你真可爱呀。"))
            r.say(*OPENING[0])
            r.say("以后别拿这个逗我。")
            self.assertTrue(book(r).mind.wishes["film"].confirmed)
            r.restart()
            self.assertNotIn("俏皮", r.say("你真可爱呀。"))
            r.say("你刚才理解错了，跟工作没关系。", "抱歉，我误解你了。")
            r.say("好啦，翻篇吧。")
            self.assertFalse(book(r).mind.pending_repair)
            self.assertNotIn("原谅", r.say("小猫在睡觉。"))

    def test_five_branches_twice(self):
        for familiar in (False, True):
            for text, act_name in (("临时加班了，刚到家。", "relieved"), ("我只想安静会儿。", "rest"),
                                   ("咱们约的是明天呀。", "correct"), ("我还是不喜欢那个结尾。", "different_view"), ("", "")):
                with self.subTest(familiar=familiar, text=text), temporary() as r:
                    if familiar:
                        for _ in range(4):
                            r.say("我尊重你的选择。", "我想自己试试。")
                            r.now += timedelta(days=1)
                    r.say(*OPENING[0])
                    r.now += timedelta(hours=8)
                    self.assertTrue({"失落", "担心"}.issubset(book(r).mind.feelings_at(r.now)))
                    if text:
                        cue = r.say(text)
                        self.assertEqual(r.service.hub.last_decision.action, act_name)
                        if act_name == "relieved":
                            self.assertEqual(familiar, "熟悉了" in cue)
                    r.restart()
                    mind = book(r).mind
                    if act_name in ("relieved", "correct"):
                        self.assertFalse({"失落", "担心"}.intersection(mind.feelings_at(r.now)))
                    if act_name == "correct":
                        self.assertNotIn("film", mind.growth.reflections)
                        self.assertIsNone(mind.wishes["film"].due)
                        self.assertTrue(mind.wishes["film"].day_only)
                    if act_name == "rest":
                        self.assertTrue(mind.wishes["film"].paused)
                    r.now += timedelta(hours=15)
                    self.assertNotIn("电影", r.say("我正准备煮面。"))
                    if act_name == "correct":
                        self.assertIn("具体时刻未定", r.say("还记得我们约好挑电影的时间吗？"))
                    if not text:
                        self.assertEqual(book(r).mind.wishes["film"].status, "elapsed")
                        self.assertFalse(book(r).mind.pending_repair)


if __name__ == "__main__":
    unittest.main(verbosity=2)
