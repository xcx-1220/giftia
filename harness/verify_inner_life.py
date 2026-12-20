"""用临时数据库通过正式 RoleService 对话入口检查汐音的相处状态。"""
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import unittest

from fixtures import seed
from role_service import GenerationFailed, RoleService
from giftia.config import load_settings
from giftia.conversation import flash_reply_focus, partner_feedback
from giftia.identity import without_address
from giftia.retrieval import skip_recall
from giftia.routine import controls
from giftia.inner_life import feelings, turn_direction
from giftia.mood import tone_of
from giftia.llm import MemoryDraft
from giftia.agent_tools import _search

NOW = datetime(2026, 12, 19, 16)
OWNER = "synthetic-owner"


class Behaviour(unittest.TestCase):
    def test_new_and_familiar_addresses(self):
        for name in ("汐音", "小汐", "艾拉", "小艾"):
            self.assertIn("简短道别", flash_reply_focus(f"{name}，晚安。", []))
            self.assertTrue(skip_recall(f"早安，{name}。"))
            self.assertIn(("contact", "stop"), controls(f"{name}，以后不要再主动联系我。", NOW))
            self.assertFalse(controls(f"{name}，你记得我说过可以恢复主动联系吗？", NOW))
            self.assertEqual(without_address(f"《{name}》是本小说"), f"《{name}》是本小说")
            self.assertEqual(without_address(f"{name}的名字"), f"{name}的名字")

    def test_mixed(self):
        for text in ("我很累，但是很开心", "我被录取了，可是又有点难过", "我好开心，却很紧张"):
            self.assertIn("同时成立", turn_direction(text, [], NOW, "partner"), text)

    def test_different_reactions(self):
        for text, expected in (
            ("我失眠了", "心疼"), ("我被冤枉了", "不平"), ("明天一起看书吧", "盼望"),
            ("你真可爱", "害羞"), ("我有点想你", "柔软"), ("我陪你", "安心"),
            ("开玩笑的", "玩心"), ("我突然想到一个问题", "好奇"), ("我没有考上", "失落"),
            ("我好紧张", "着急"), ("我考上了", "雀跃"),
        ):
            self.assertIn(expected, feelings(text), text)

    def test_sources(self):
        for text in ("我不累", "我不是不开心", "她说“我好难过”", "如果我赢了", "我不想哭了",
                     "翻译一下：我很开心", "你今天开心吗", "我积累了一点经验", "你会不会也害怕被遗忘"):
            self.assertEqual(tone_of(text), 0, text)
            self.assertEqual(feelings(text), [], text)
        self.assertLess(tone_of("我不累，但我很难过"), 0)
        self.assertIn("他想听你自己", turn_direction("你今天累吗", [], NOW, "close"))

    def test_close(self):
        early, close = [turn_direction("我想你了", [], NOW, s) for s in ("stranger", "close")]
        self.assertIn("承诺", early)
        self.assertIn("珍惜", close)

    def test_temporary_and_reported_preferences(self):
        for text in ("这次短一点", "他说以后你主动一点", "假设以后别开玩笑", "“以后多讲一点”",
                     "以后这次先说短一点", "你能不能记得我以前说过以后主动一点",
                     "以后我想把头发剪短一点", "以后我要主动一点", "这次你可以问我"):
            self.assertFalse(partner_feedback(text), text)
        self.assertEqual({key for key, *_ in partner_feedback("以后你别总给建议，也别总是追问")}, {"advice", "questions"})

    def test_decay_and_reset(self):
        for hours, active in ((0, True), (2, True), (5, False), (7, False), (-1, False)):
            rows = [dict(role="user", content="我很难过", ts=(NOW - timedelta(hours=hours)).isoformat())]
            self.assertEqual("牵挂" in turn_direction("嗯", rows, NOW, "close"), active)
        rows = [dict(role="user", content=line, ts=NOW.isoformat()) for line in ("好难过", "换个话题")]
        self.assertNotIn("牵挂", turn_direction("嗯", rows, NOW, "close"))

    def test_initiative(self):
        first = turn_direction("今天你想聊什么", [], NOW, "partner")
        self.assertIn("由你先开头", first)
        rows = [dict(role="assistant", content=first, ts=NOW.isoformat())]
        self.assertNotEqual(first, turn_direction("你来挑", rows, NOW, "partner"))
        self.assertFalse(turn_direction("帮我算一下，我赢了多少钱", [], NOW, "close"))

    def test_reassurance_and_limits(self):
        rows = [dict(role="user", content="我很紧张", ts=NOW.isoformat())]
        self.assertIn("悬着", turn_direction("我不紧张了", rows, NOW, "close"))
        self.assertNotIn("悬着", turn_direction("还没解决了", rows, NOW, "close"))
        self.assertIn("界限", turn_direction("你就是个废物", [], NOW, "close"))
        self.assertIn("尊重彼此", turn_direction("你会吃醋吗", [], NOW, "close"))
        self.assertIn("舍不得", turn_direction("你会忘记我吗", [], NOW, "close"))
        self.assertIn("修正", turn_direction("你误会了", [], NOW, "partner"))


class Service(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = self.root / "giftia.db"
        seed(self.db)
        self.settings = load_settings(force_mock=True, use_local=False)
        self.serial = 0
        self.now = NOW
        self.start()
        self.addCleanup(lambda: self.service.store.close())

    def start(self):
        self.service = RoleService(self.db, self.root, settings=self.settings, rehearsal=True)
        self.service.hub.clock.now = lambda: self.now

    def turn(self, session, text, **options):
        self.context = self.service.get_context(session)
        return self.reply

    def chat(self, text, reply="嗯。", who=OWNER):
        self.serial += 1
        self.reply = reply
        self.service.chat(who, str(self.serial), text, self)
        return self.context["system"]

    def test_arc(self):
        self.chat("我现在好紧张", "那就先缓口气。")
        self.assertEqual(self.service.hub.current_mood().key, "worried")
        self.assertIsNone(self.service.hub.background_mood(self.now))
        self.assertIn("放慢一点", self.chat("嗯"))
        self.assertIn("悬着的心", self.chat("现在好多了"))
        self.assertEqual(self.service.hub.current_mood().key, "calm")
        self.assertNotIn("放慢一点", self.chat("嗯"))

    def test_reciprocity(self):
        self.chat("你觉得呢", "我有点不敢说。")
        self.assertIn("让他的安慰", self.chat("我愿意听", "听你这么说，有点难为情。"))
        self.assertIn("坦率收下", self.chat("我说真的", "要不要一起试试？"))
        self.assertIn("自然放下", self.chat("下次吧", "抱歉，我理解错了。"))
        self.assertIn("不再重复道歉", self.chat("没关系"))

    def test_expression_preference(self):
        self.chat("以后你可以偶尔加一点动作描写。")
        self.assertIn("短短的角色动作", self.chat("今天有点开心"))
        self.chat("以后不要动作旁白")
        system = self.chat("你觉得怎么样")
        self.assertIn("不加动作", system)
        self.assertNotIn("短短的角色动作", system)

    def test_accept_and_end(self):
        self.chat("你来挑", "要不要一起给这部小说起个书名？")
        self.assertIn("接着做", self.chat("好呀"))
        self.assertIn("收住", self.chat("晚安"))

    def test_ritual(self):
        self.chat("以后每次我说“晚安”，你就送我一首小诗。")
        self.assertNotIn("按你们约好", self.chat("我去买点菜"))
        self.assertNotIn("按你们约好", self.chat("晚安之前帮我算一下三乘五"))
        self.assertNotIn("按你们约好", self.chat("晚安", who="guest"))
        poem = "月光躲在折起的书角。晚安。"
        self.assertIn("作一两句新的小诗", self.chat("晚安", poem))
        self.assertEqual(self.service.hub.context_history()[-1]["content"], poem)
        self.chat("以后晚安不用写小诗了")
        self.assertNotIn("按你们约好", self.chat("晚安"))

    def test_ritual_retraction(self):
        self.chat("以后我回来了你就讲一个小故事")
        self.assertIn("原创小故事", self.chat("我回来了"))
        self.service.retract(OWNER, "1")
        self.assertNotIn("原创小故事", self.chat("我回来了"))

    def test_same_partner_after_rename(self):
        original = "艾拉，以后我回来了你就讲一个小故事"
        self.chat(original)
        self.service.store.close()
        self.start()
        system = self.chat("汐音，我回来了")
        self.assertIn("名字叫 汐音", system)
        self.assertNotIn("香月", system)
        self.assertIn("原创小故事", system)
        self.assertIn(original, [m["content"] for m in self.service.hub.context_history()])
        self.chat("小汐，以后我回来了不用讲故事了")
        self.assertNotIn("原创小故事", self.chat("艾拉，我回来了"))

    def test_own_interest(self):
        self.chat("封面是一座灯塔。", "我很想试试给那座灯塔写一个结局。")
        hub = self.service.hub
        state = hub.conversation_state()
        evidence = hub.context_history()
        draft = MemoryDraft(summary="想给灯塔写结局", kind="self_interest",
                            behavior_key="灯塔", source_ids=[evidence[-2]["id"]])
        self.assertFalse(state.update(draft, evidence, self.now))
        draft.source_ids = [evidence[-1]["id"]]
        self.assertTrue(state.update(draft, evidence, self.now))
        self.now += timedelta(days=2)
        system = self.chat("你来挑个话题")
        self.assertIn("想给灯塔写结局", system)
        self.assertIn("带来一个新的猜想", system)
        self.now += timedelta(days=15)
        self.assertNotIn("想给灯塔写结局", self.chat("你来挑个话题"))

    def test_search_recent(self):
        self.chat("我在湖边捡到一张明信片。")
        hub = self.service.hub
        hub.store.add_memory(instance_no=1, created_ts=self.now.isoformat(), happened_ts=self.now.isoformat(),
                             summary="小猫叫年糕", source_session=hub.session_id, scope="private", subject_id="")
        self.assertIn("年糕", _search(hub, {"query": "毛孩子"}))
        self.chat("你还记得吗")
        self.assertIn("湖边", _search(hub, {"query": "明信片"}))
        self.assertNotIn("湖边", _search(hub, {"query": "我在机场"}))
        self.assertNotIn("湖边", _search(hub, {"query": "明信片", "about": "别人"}))

    def test_habits(self):
        self.chat("以后你主动一点，偶尔逗逗我，别总给建议。")
        self.now += timedelta(days=3)
        self.service.store.close()
        self.start()
        system = self.chat("我回来了")
        for phrase in ("只在当前对话里主动", "互相逗趣", "等明确开口再给建议"):
            self.assertIn(phrase, system)
        self.assertNotIn("等明确开口再给建议", self.chat("以后你可以给我建议"))
        self.chat("以后别开玩笑了")
        system = self.chat("今天挺好")
        self.assertIn("不拿他打趣", system)
        self.assertNotIn("互相逗趣", system)
        self.assertNotIn("等明确开口再给建议", system)

    def test_retract(self):
        self.chat("以后你主动一点")
        self.chat("我很难过")
        self.service.retract(OWNER, "2")
        system = self.chat("嗯")
        for phrase in ("只在当前对话里主动", "还牵挂着", "你今天的心情：在担心他"):
            self.assertNotIn(phrase, system)

    def test_isolation(self):
        self.chat("以后你主动一点")
        self.chat("我很难过")
        guest = self.chat("嗯", who="guest")
        self.assertNotIn("【你自己的心思】", guest)
        self.service.bind("next")
        other = self.chat("嗯", who="next")
        for system in (guest, other):
            self.assertNotIn("只在当前对话里主动", system)
            self.assertNotIn("还牵挂着", system)

    def test_failed_turn(self):
        with self.assertRaises(GenerationFailed):
            self.chat("以后你主动一点", "")
        self.assertNotIn("只在当前对话里主动", self.chat("你好"))

    def test_switch(self):
        self.service.store.close()
        self.settings = replace(self.settings, persona=replace(self.settings.persona, inner_life=False))
        self.start()
        system = self.chat("你来挑")
        self.assertNotIn("【你自己的心思】", system)
        self.assertNotIn("由你先开头", system)


if __name__ == "__main__":
    unittest.main(verbosity=2)
