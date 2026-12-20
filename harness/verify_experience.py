"""三种检索配置对照和有来源的自传回放。只用合成资料。"""
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
import tracemalloc
import unittest

from psyche_replay import OWNER, OPENING, Replay, START
from giftia.associations import period
from giftia.config import load_settings
from giftia.retrieval import retrieve


SETTINGS = load_settings(force_mock=True, use_local=False)
STAGE = SETTINGS.stages[0]
FIXTURES = (
    ("他在社区医院挂号，拿到十六号。", "上回看大夫排在第几号来着？"),
    ("小汪在小区门口崴脚了。", "谁是那回受伤的小伙伴？"),
    ("上周收到了海城大学的入学通知。", "是哪所学校录取我呀？"),
    ("小林的大厂面试安排在周三。", "小林找新工作的日子定好没？"),
    ("早高峰那回书包拉链坏了。", "通勤的时候碰到什么糟心事？"),
    ("小雪年假还剩三天。", "小雪还能休息几天假呀？"),
    ("十一点那班动车的车厢里特别安静。", "几点坐的那班列车来着？"),
    ("去北方的机票被取消了。", "那个飞北方的航班后来怎样？"),
    ("阿真拿到了马拉松的奖牌。", "谁去跑步得奖了？"),
    ("阿冬习惯用胶片相机。", "爱好摄影的那位是哪位？"),
    ("咱们上回闹矛盾是因为我误听了名字。", "那回吵架的起因还记得不？"),
    ("院子里的小白是一条小狗。", "家中那位汪星人叫什么呀？"),
    ("奶奶爱唱歌，最近学了两句法语。", "祖母新学了什么？"),
    ("有天夜里我翻来覆去，到五点才睡。", "我睡不好的那晚折腾到了几点？"),
    ("前一次庆生吃了面条。", "过生日时端上来的是啥？"),
    ("家里的小猫把针线团藏在沙发底下。", "喵星人把东西藏哪儿了？"),
    ("鞋柜第二层放着橙色雨伞。", "橙色雨伞放哪了？"),
    ("周老师养了一株薄荷。", "养薄荷的老师姓什么？"),
    ("那间亮着灯的小店只卖无糖饮品。", "那间小店的甜度怎么样？"),
    ("我在阳台看书，随手画了朵花。", "我平时在哪儿阅读来着？"),
)
NEGATIVE = ("谁家的熊猫叫芝士", "说过量子纠缠吗", "那只猫头鹰叫什么", "我把火箭藏哪儿了", "晚安", "我不想聊车站了")


def doc(mid, text, days=0, **extra):
    stamp = (START - timedelta(days=days)).isoformat()
    return dict(id=mid, summary=text, happened_ts=stamp, created_ts=stamp, layer="normal", **extra)


DOCS = [doc(i, text) for i, (text, _) in enumerate(FIXTURES)]


def search(rows, query, mode="current", *, stage=STAGE):
    cfg = replace(SETTINGS.memory, associative_recall=mode == "current", multi_route_recall=mode != "legacy")
    return retrieve(rows, query, query, stage, cfg, START)


def compare(mode):
    elapsed, hits, missed, wrong, extra = [], 0, 0, 0, 0
    mistakes = []
    for i, (_, query) in enumerate(FIXTURES):
        t = perf_counter()
        rows = search(DOCS, query, mode)
        elapsed.append((perf_counter() - t) * 1000)
        if not rows:
            missed += 1
            mistakes.append((i, None))
        elif rows[0].memory["id"] == i:
            hits += 1
        else:
            wrong += 1
            mistakes.append((i, rows[0].memory["id"]))
    for query in NEGATIVE:
        extra += bool(search(DOCS, query, mode))
    tracemalloc.start()
    search(DOCS, FIXTURES[2][1], mode)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    print(f"{mode} top={hits} miss={missed} wrong={wrong} extra={extra} median={median(elapsed):.2f}ms"
          f" peak={peak/1024:.1f}KiB mistakes={mistakes}", flush=True)
    return hits, extra


class Retrieval(unittest.TestCase):
    def test_comparison(self):
        compare("legacy")
        old, false_positives = compare("routes")
        current, extra = compare("current")
        self.assertGreaterEqual(current, old)
        self.assertLessEqual(extra, false_positives)

    def test_time_and_link(self):
        rows = [doc(1, "去年在海边拍照。", 360), doc(2, "今年在山上拍照。", 3)]
        self.assertEqual([x.memory["id"] for x in search(rows, "去年在哪里拍照？")], [1])
        self.assertEqual(search(rows, "最近一次拍照")[0].memory["id"], 2)
        self.assertEqual(period("上个月", START)[0].month, 11)
        self.assertFalse(search(rows, "2024年在哪里拍照？"))
        rows = [doc(3, "准备去雪山取景", 6, tags="松林小队"), doc(4, "大雪封路，行程延期", 3, tags="松林小队"),
                doc(5, "按时出发", 1, tags="松林小队", subject_id="other")]
        hits = search(rows, "雪山取景后来呢？")
        self.assertIn(4, [h.memory["id"] for h in hits])
        self.assertNotIn(5, [h.memory["id"] for h in hits])

    def test_same_name(self):
        rows = [doc(1, "同事小林喜欢红茶", about="小林"), doc(2, "表妹小林喜欢拿铁", about="小林")]
        self.assertFalse(search(rows, "小林喜欢什么？"))
        self.assertEqual([x.memory["id"] for x in search(rows, "同事小林喜欢什么？")], [1])

    def test_blur(self):
        hits = search([doc(1, "阿宁彻夜未眠，第二天还是参加了校庆")], "她失眠的时候？",
                      stage=replace(STAGE, blur=.9, max_chars=6))
        self.assertEqual(len(hits), 1)
        self.assertLessEqual(len(hits[0].text), 6)
        self.assertNotEqual(hits[0].confidence, "cite")


class Story(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.r = Replay(Path(tmp.name))
        self.addCleanup(self.r.close)

    def test_first_person_and_correction(self):
        r = self.r
        r.say("我喜欢圆满的结局。", "我更喜欢开放式结局。")
        self.assertIn("只说过一次", r.say("你喜欢什么？"))
        r.now += timedelta(days=1)
        r.say("怎么选？", "我偏爱有争议的结局。")
        r.restart()
        self.assertIn("不同日子", r.say("你偏爱什么？"))
        r.say("现在呢？", "我更喜欢大团圆。")
        self.assertIn("圆满", r.say("你偏爱什么？"))
        r.service.retract(OWNER, str(r.serial - 1))
        self.assertNotIn("圆满", r.say("你偏爱什么？"))

    def test_autobiography(self):
        r = self.r
        for _ in range(2):
            r.say("我更喜欢那个结尾。", "我倒觉得可以多一点留白。")
            r.now += timedelta(days=1)
        self.assertIn("不同意见", r.say("你最近有什么变化？"))
        proof = r.say("具体说说，举个例子？")
        self.assertIn("12月19日", proof)
        self.assertIn("12月20日", proof)
        views = r.service.hub.experience_views(r.now)
        self.assertEqual(len(views), 7)
        self.assertTrue(views["自传体"])
        r.say("你又顺着我。")
        self.assertFalse(r.service.hub.experience_views(r.now)["自传体"])
        r.say("你最近有什么变化？", who="visitor")
        self.assertEqual(r.service.hub.experience_views(r.now), {})

    def test_episode(self):
        r = self.r
        r.say(*OPENING[0])
        r.say("电影挑好了。")
        r.now += timedelta(days=4)
        r.restart()
        self.assertIn("挑电影", r.say("我们一起做过什么？"))
        r.service.retract(OWNER, "1")
        self.assertNotIn("挑电影", r.say("我们一起做过什么？"))


if __name__ == "__main__":
    unittest.main()
