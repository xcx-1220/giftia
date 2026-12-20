"""检索与澄清的情景回放。材料均为原创，专门保留有主题但未回答细节的反例。"""
from contextlib import closing
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from psyche_replay import OWNER, Replay
from verify_experience import doc, SETTINGS, STAGE, START
from verify_semantics import DOCS, SAMPLES
from giftia.agent_tools import _search
from giftia.memory import CONFIDENCE_CITE
from giftia.persona import render_memories
from giftia.recall_checks import follow_up, requested
from giftia.retrieval import retrieve, retry_with_hint
from giftia.semantic import load, root

OTHER = (
    ("上次停电，奶奶在厨房点起两根白蜡烛。", "家里没电的时候谁弄来了亮光？"),
    ("因为娃娃的小提琴比赛，我把出差改到了周六。", "为了听孩子拉琴我把出发推迟到了哪天？"),
    ("我用小提琴拉了首茉莉花，拉弓时有些发抖。", "上回我用琴演奏的曲子叫什么？"),
    ("分手时我在车站把她送我的戒指还了回去。", "和前任告别那天，我还给她的东西是什么？"),
    ("我给阳台上的仙人掌取名叫刺球。", "家里那盆带刺的绿植被我起了个什么外号？"),
    ("房东让我们月底之前把钥匙塞进信箱。", "交房时开门的东西让我放在哪？"),
    ("阿飞新开了家纹身工作室，名字叫白昼。", "阿飞开的那间往皮肤上画图案的店叫什么？"),
    ("姐姐准备在元旦那天去山顶看新年第一缕阳光。", "家里谁想在一月一号清晨登高？"),
    ("家里的老冰箱压缩机坏了，修理要六百。", "冷藏食物的那台电器维修报价是多少？"),
    ("小南煲汤时多放了三勺白胡椒，我连喝两杯水。", "谁把那锅汤煮得让我觉得太辣了？"),
    ("我仰卧起坐一分钟能做二十八个。", "我六十秒内能做几次腹部运动？"),
    ("我的第一个网名是听雨。", "刚开始上网那会儿我用什么昵称？"),
    ("第一次爬东岳，光登顶就用了七小时。", "我第一次徒步上泰山花了多久？"),
    ("最爱听屋檐下雨水一滴滴落进铁罐的声音。", "下雨时我最喜欢哪种响动？"),
    ("修理铺的小师傅把手表里的电池换成了新的。", "我腕上那个计时的东西后来怎么修好的？"),
    ("物业同意在地下室给我留一个车位。", "管理小区的人答应让我把汽车停在哪里？"),
    ("那张老照片是爷爷在北海公园拍的。", "家里那张旧相片的取景地在哪儿？"),
    ("去年冬天，哥哥给我寄了两罐蜂蜜。", "我哥上个冬季捎来的甜东西是什么？"),
    ("小沫和我在江边捡到了一只翅膀受伤的鸽子。", "在岸边受伤的那只鸟是什么品种？"),
    ("我们走散以后，约好在邮局门口碰头。", "找不到对方时咱们把哪里定成汇合点了？"),
)
DECOYS = ("阿冬给我送了几罐蜂蜜？", "谁曾经把怀表借给我？", "电饭锅的保修期有多长？",
          "妈妈养的多肉叫什么？", "老爸把钥匙弄丢在哪儿了？", "我家妹妹骑车上山花了多长时间？",
          "以前谁在房顶养过鸟？", "我最喜欢哪种西洋乐器？", "我家上一次停水持续了多久？",
          "那次婚礼伴娘是谁？", "上次我给师傅的修理费是几元？", "那回我们约在剧院几号门？",
          "我家哪天开始供暖的？", "家里上次停电持续了几天？", "我哥哥的第一个网名是什么？",
          "我在泰山买过哪种纪念品？", "我的车牌号是多少？", "那只鸽子养了几年？",
          "楼下那家店用什么牌子的白胡椒？", "我的小提琴是哪年买的？")
RECORDS = [doc(i, text) for i, (text, _) in enumerate(OTHER)]

CFG = replace(SETTINGS.memory, neural_recall=True)
HINTS = ((DOCS, SAMPLES[4][1], "弟弟头一次自己游到对岸那回", 4),
         (DOCS, SAMPLES[9][1], "一下坡，心脏像要飞出来的那个", 9),
         (RECORDS, OTHER[7][1], "新年第一天想去迎接太阳的那个人", 7))


def search(text, rows=RECORDS):
    return retrieve(rows, text, text, STAGE, CFG, START)


class Evidence(unittest.TestCase):
    def test_new_questions(self):
        right = miss = 0
        for i, (_, query) in enumerate(OTHER):
            results = search(query)
            if results:
                self.assertEqual(results[0].memory["id"], i, query)
                self.assertNotEqual(results[0].route, "fragment", query)
                right += 1
            else:
                miss += 1
        partial = 0
        for q in DECOYS:
            hits = search(q)
            if hits:
                self.assertEqual(len(hits), 1)
                self.assertEqual(hits[0].route, "fragment", q)
                self.assertNotEqual(hits[0].confidence, CONFIDENCE_CITE)
                self.assertIn("缺少所问细节", render_memories(hits))
                partial += 1
        if load(root()) is not None:
            self.assertGreaterEqual(right, 19)
        print(f"matched={right} missing={miss} wrong=0 partial={partial} withheld={len(DECOYS) - partial}")

    def test_hint_requires_both(self):
        for rows, question, hint, expected in HINTS:
            results = retry_with_hint(rows, question, hint, STAGE, CFG, START)
            if load(root()) is not None:
                self.assertTrue(results, question)
            if results:
                self.assertEqual(results[0].route, "prompted")
                self.assertEqual(results[0].memory["id"], expected)
                self.assertNotEqual(results[0].confidence, CONFIDENCE_CITE)
            for wrong in ("我的护照号码是多少？", "昨天发生了什么？", "阿冬买了多少本书？"):
                self.assertFalse(retry_with_hint(rows, wrong, hint, STAGE, CFG, START))
            self.assertFalse(retry_with_hint(rows, question, "别再提这件事了", STAGE, CFG, START))

    def test_details(self):
        for query, missing, exact in (
            ("上次停电持续了几天？", "小区三月停电，买了两支蜡烛。", "小区停电三天。"),
            ("我买了几本漫画书？", "我用十二元买了漫画书。", "我买了两本漫画书。"),
            ("维修要多少块钱？", "师傅换坏了两个零件。", "师傅说要六百。"),
            ("这条围巾是哪一年买的？", "买这条围巾只花了三十元。", "我在2019年买了这条围巾。"),
            ("老爸那年几岁？", "爷爷八十岁。", "爸爸刚过六十岁。"),
            ("阿宁给我寄了几罐可乐？", "阿真给我寄了八罐可乐。", "阿宁寄了两罐可乐。"),
            ("我轮候了多久？", "等到凌晨三点。", "我等了四个半小时。"),
            ("那次停电持续了多久？", "2024 年小区停电了。", "那次一共停了两个星期。"),
            ("我在那家公司工作了几年？", "我二〇二四年离开了。", "在那里工作了四年。"),
            ("上次要等多少天？", "第七天等消息。", "等了两天。"),
            ("上次考试得了几分？", "考试还有十分钟结束。", "考试得了八十分。"),
            ("上次考试在几月？", "上次考试用了三小时。", "上次三月考试。"),
        ):
            check = requested(query)
            self.assertFalse(check.permits(missing), query)
            self.assertTrue(check.permits(exact), query)
        query = "我上次买点心花了多少钱？"
        rows = [doc(1, "我上次买点心遇到了邻居。", tags="花了六十元")]
        self.assertEqual(search(query, rows)[0].route, "fragment")
        self.assertEqual(search(query, [doc(2, "我上次买点心花了三十元。")])[0].confidence, CONFIDENCE_CITE)

    def test_visible_and_recent(self):
        line = HINTS[0][1]
        dialogue = [{"role": "user", "content": line, "ts": START.isoformat()},
                    {"role": "assistant", "content": "嗯……没想起来。", "ts": START.isoformat()}]
        give = "提示一下，" + HINTS[0][2]
        self.assertEqual(follow_up(dialogue, give, START), (line, HINTS[0][2]))
        self.assertIsNone(follow_up(dialogue, give, START + timedelta(minutes=16)))
        self.assertIsNone(follow_up(dialogue[1:], give, START))
        self.assertIsNone(follow_up([dialogue[0], dict(dialogue[1], content="记得。")], give, START))
        for text in ("就是不想说了。", "给你个提示，别再提那天。", "今天不聊这个了。", "嗯。"):
            self.assertIsNone(follow_up(dialogue, text, START))

    def test_role_service(self):
        with TemporaryDirectory() as tmp, closing(Replay(Path(tmp))) as replay:
            for summary, _ in SAMPLES:
                hub = replay.service.hub
                hub.store.add_memory(instance_no=hub.instance_no, created_ts=hub.clock.iso(),
                                     happened_ts=hub.clock.iso(), summary=summary)
            replay.now += timedelta(minutes=1)
            for _, question, hint, index in HINTS[:2]:
                replay.say(question, "我没想起来，给我一点提示？")
                replay.now += timedelta(minutes=1)
                replay.restart()
                focus = replay.say("就是" + hint + "。")
                self.assertIn("原来的问题" if load(root()) else "他已经给过提示", focus)
                if load(root()):
                    system = replay.context["system"]
                    self.assertIn("凭搭档刚补的提示", system)
                    self.assertIn(SAMPLES[index][0], system)
            replay.say(HINTS[0][1], "我没想起来。")
            replay.service.retract(OWNER, str(replay.serial))
            replay.say("就是" + HINTS[0][2])
            self.assertNotIn("凭搭档刚补的提示", replay.context["system"])
            replay.say(HINTS[0][1], "我没想起来。")
            replay.say("就是" + HINTS[0][2], who="guest")
            self.assertNotIn(SAMPLES[4][0], replay.context["system"])

    def test_tool_search(self):
        with TemporaryDirectory() as tmp, closing(Replay(Path(tmp))) as replay:
            hub = replay.service.hub
            hub.store.add_memory(instance_no=hub.instance_no, created_ts=hub.clock.iso(),
                                 happened_ts=hub.clock.iso(), summary=OTHER[0][0])
            hub.current_user_text = "那次停电持续了几天？"
            self.assertIn("缺少所问细节", _search(hub, {"query": "停电"}))
            hub.current_user_text = "老爸上次停电时点了几根蜡烛？"
            self.assertNotIn("奶奶", _search(hub, {"query": "停电"}))
            hub.current_user_text = "昨天为什么停电？"
            self.assertNotIn("奶奶", _search(hub, {"query": "停电"}))


if __name__ == "__main__":
    unittest.main()
