"""比较同一组合成记忆上新旧检索的首位命中，覆盖换题、弱证据及模糊化。"""
from dataclasses import replace
from datetime import datetime
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from giftia.config import load_settings
from giftia.memory import tokenize
from giftia.retrieval import retrieve

NOW = datetime(2026, 12, 19, 10)
SETTINGS = load_settings(force_mock=True, use_local=False)
STAGE = SETTINGS.stages[0]
DOCS = [dict(id=i, summary=text, layer="normal", created_ts=NOW.isoformat())
        for i, text in enumerate((
            "小猫叫年糕，最爱晒太阳。", "外婆做的红糖糍粑。", "爷爷养了一盆水仙。",
            "最近总是失眠。", "下周预约了驾照考试。", "准备换工作，已发简历。",
            "搬家那天丢了钥匙。", "喜欢冰拿铁，少糖。", "五月十六是生日。",
            "通勤要坐两趟公交。", "入职前面试过三轮。", "第一次旅行去了泉州。",
            "上次加班到零点。", "最爱看推理小说。", "我家的蓝色窗帘是自己选的。",
            "还记得那个叫星星的玩偶。", "午饭吃了番茄鸡蛋。", "奶奶喜欢唱歌。",
            "外公常去钓鱼。",
        ))]
CASES = (
    ("我家那只毛孩子叫什么", 0), ("姥姥做的点心", 1), ("祖父养的花", 2),
    ("夜里睡不着", 3), ("驾驶证的安排", 4), ("跳槽的计划", 5), ("乔迁", 6),
    ("咖啡口味", 7), ("生辰", 8), ("上班路上", 9), ("求职面谈", 10), ("旅游", 11),
    ("工作到深夜", 12), ("推理小说", 13), ("蓝色窗帘", 14), ("星星玩偶", 15),
    ("午饭", 16), ("祖母", 17), ("外祖母", 1), ("外祖父", 18),
)


def search(query, *, context="", docs=DOCS, enabled=True, stage=STAGE, variants=()):
    cfg = replace(SETTINGS.memory, multi_route_recall=enabled)
    return retrieve(docs, (context + " " + query).strip(), query, stage, cfg, NOW, variants=variants)


class Ranking(unittest.TestCase):
    def test_comparison(self):
        for enabled in (False, True):
            misses = []
            for query, target in CASES:
                hits = search(query, enabled=enabled)
                if not hits or hits[0].memory["id"] != target:
                    misses.append((query, hits[0].text if hits else "无"))
            print(f"multi_route_recall={enabled} 首位命中 {len(CASES) - len(misses)}/{len(CASES)}", misses)
            if enabled:
                self.assertEqual(misses, [])

    def test_switch_and_reference(self):
        self.assertEqual(search("后来呢", context="推理小说")[0].memory["id"], 13)
        hits = search("我想问驾驶证的安排", context="推理小说 推理小说")
        self.assertEqual(hits[0].memory["id"], 4)
        self.assertNotIn(13, [hit.memory["id"] for hit in hits])
        for text in ("爷爷", "我好困", "晚安", "我不想聊小说了", "那我的外祖父呢"):
            self.assertNotIn(13, [h.memory["id"] for h in search(text, context="我喜欢推理小说")], text)
        self.assertEqual(search("你还记得我喜欢喝什么吗")[0].memory["id"], 7)

    def test_unrelated(self):
        for query in ("我家的火箭叫什么", "你还记得量子隧穿吗", "那只猫头鹰", "熊猫", "热气球"):
            self.assertFalse(search(query), query)

    def test_no_disclosure(self):
        self.assertFalse(search("姥姥", docs=DOCS[2:]))
        self.assertFalse(search("爷爷", docs=DOCS[3:]))
        self.assertEqual(search("证件", variants=["驾照"])[0].memory["id"], 4)
        stage = replace(STAGE, blur=.92, top_k=1, max_chars=6)
        hits = search("姥姥", stage=stage)
        self.assertEqual(len(hits), 1)
        self.assertNotEqual(hits[0].confidence, "cite")
        self.assertLessEqual(len(hits[0].text), 6)

    def test_debug_tokens(self):
        self.assertEqual(tokenize("小说").count("小说"), 2)


if __name__ == "__main__":
    unittest.main()
