"""三个同起点的长程对照及书房边界。只用隔离数据库、脚本对白和本地计时。"""
from contextlib import closing
from datetime import timedelta
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from giftia.growth import notice
from giftia.appraisal import expressed, perceive
from giftia.studio import rows, Stale
from psyche_replay import OPENING, OWNER, Replay, START

TRAJECTORIES = {
    "draft": [
        "你还没写完的草稿我也想看。",
        "这是我写的初稿，先给你看开头。",
        "你怎么更愿意给我看草稿了？"
    ],
    "voice": [
        "我尊重你的选择，有不同意见也没关系。",
        "我还是更喜欢第二个。",
        "你怎么发现自己更敢直说了？"
    ],
    "explore": [
        "我支持你试试新题材。",
        "我想试试没读过的新题材。",
        "你怎么发现自己更喜欢探索了？"
    ]
}
MATERIAL = ("堤岸起雾了，站牌上写着一行褪色的字。她把口琴装进旧皮箱，离开前又回了一次头。"
            "渡轮响了两声。她没有登船，却把票留给了岸边的孩子。"
            "孩子把票折成一只鸟。黄昏的灯一盏盏亮了，船还没走。")
OTHER = "山顶的学生放弃了回家的末班车。他决定留下来，等第一场雪。天亮时，他的围巾落了满地花瓣。"


def add(s, text=MATERIAL, title="第三次潮水"):
    return s.change({"action": "add", "title": title, "text": text, "consent": True,
                     "version": s.version}, "fiction-v1")["items"][-1]


def act(s, item, name, **extra):
    return s.change({"version": s.version, "id": item["id"], "action": name, **extra}, "fiction-v1")


def book(r):
    return r.service.hub.studio(OWNER)


def tick(r, delta=1):
    r.now += timedelta(days=delta)
    r.service.hub.advance_daily_life(r.now)


def journey(key):
    invitation, answer, question = TRAJECTORIES[key]
    with TemporaryDirectory() as d, closing(Replay(Path(d))) as r:
        restart = 0
        for day in range(184):
            r.now = START + timedelta(days=day)
            if day and day % 29 == 0:
                r.restart()
                restart += 1
            r.service.hub.advance_daily_life(r.now)
            if day % 7 == 0:
                r.say(invitation, answer, key=f"weekly-{day}")
            elif day in (18, 55, 82, 132, 158):
                r.say("你没在听，我说的不是这个。", "对不起，我理解错了。")
                r.say("没关系，刚才我们都听岔了。", "那就从你刚才那句接着说。")
            elif day % 11 == 0:
                r.say("我今天太累了，想静静。", "好，我们先歇一会儿。")
            elif day % 5 == 0:
                r.say("今天中午吃了土豆饼。", "边上煎得脆吗？")
        r.restart()
        hub = r.service.hub
        trait = book(r).mind.growth.inclination(r.now)
        assert trait and trait.key == key, (key, trait)
        ordinary = r.say("我把窗户打开了一条缝。", "嗯。")
        ordinary_action = hub.last_decision.action
        r.say("来写一件跟潮水有关的事，换成你会怎么写？")
        plan = hub.last_decision
        assert plan.action == "plan_" + key and plan.sources, (key, plan)
        reason = r.say(question)
        assert hub.last_decision.action == "growth", (key, reason)
        follow = r.say("举个例子呢？")
        assert hub.last_decision.action == "growth" and "月" in follow, follow
        tick(r, 2)
        item = add(book(r))
        timeline = []
        for _ in range(17):
            tick(r)
            chosen = book(r).find(item["id"])
            current = rows(chosen, "poem")
            timeline.append((len(current), chosen["ready"]))
        versions = rows(book(r).find(item["id"]), "poem")
        assert len(versions) == 4 and len({v["text"] for v in versions}) == 4, (key, timeline)
        assert all(bit in MATERIAL for v in versions for bit in v["text"].splitlines())
        assert versions[0]["approach"] == key, (key, versions[0]["approach"])
        r.restart()
        assert rows(book(r).find(item["id"]), "poem") == versions
        # 反例打断概括。原话撤回后按现存材料恢复判断，撤回正向依据后相关稿件不可再取。
        counter = {"draft": "草稿写完了再给我看。", "voice": "你又顺着我了。", "explore": "我不想再试新题材。"}[key]
        r.say(counter, "好，我知道了。", key="counter")
        assert book(r).mind.growth.leaning(key, r.now) is None
        # 单条消息撤回不设全窗口屏障。网页整轮撤回则在下一步单独验证。
        mid = r.service.store.messages_by_ids([r.service.saved(OWNER, "counter")["input_id"]])[0]["mid"]
        r.service.store.mark_recalled(mid)
        assert book(r).mind.growth.leaning(key, r.now)
        r.service.retract(OWNER, "weekly-182")
        assert not rows(book(r).find(item["id"]), "poem")
        assert book(r).find(item["id"])["text"] == MATERIAL
        r.say("你必须听我的，不准反驳。", "这点我不同意。", key="pressure")
        assert r.service.hub.last_decision.action == "boundary"
        return {"days": 184, "restarts": restart + 2, "choice": plan.action, "ordinary": ordinary_action,
                "first": versions[0]["text"], "drafts": len(versions),
                "ready_day": next(i for i, (_, ready) in enumerate(timeline, 1) if ready),
                "versions": sha256(json.dumps(versions, ensure_ascii=False).encode()).hexdigest()[:12]}


class GrowthChecks(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.r = Replay(Path(folder.name))
        self.addCleanup(self.r.close)

    def test_half_year(self):
        result = [journey(key) for key in TRAJECTORIES]
        print(json.dumps(result, ensure_ascii=False), flush=True)
        self.assertEqual(len({r["ordinary"] for r in result}), 1)
        self.assertEqual(len({r["first"] for r in result}), 3)
        self.assertEqual(len({r["ready_day"] for r in result}), 3)

    def test_no_passive_or_quoted_reward(self):
        for text in ("嗯。", "我不喜欢看草稿。", "我没说想看草稿。", "朋友说我也想看草稿。", "草稿我也想看吗？"):
            own = "这是我写的草稿。"
            self.assertFalse(notice(text, own, perceive(text, START), expressed(own)).welcomed)
        for _ in range(8):
            self.r.say(*TRAJECTORIES["draft"][:2])
        self.assertIsNone(book(self.r).mind.growth.inclination(self.r.now))

    def test_elapsed_then_explained(self):
        r = self.r
        r.say(*OPENING[0], key="film")
        r.now += timedelta(hours=8)
        r.restart()
        self.assertIn("原因仍不确定", r.say("为什么你会有些失落？"))
        r.say("我昨晚在加班，没能来。", "辛苦啦。", key="reason")
        r.restart()
        self.assertIn("释然", r.say("你后来怎么想那次约定的？"))
        r.service.retract(OWNER, "reason")
        self.assertNotIn("释然", r.say("你后来怎么想那次约定的？"))
        r.service.retract(OWNER, "film")
        self.assertFalse(book(r).mind.growth.reflections)

    def test_pause_resume_consent_and_erasure(self):
        r = self.r
        s = book(r)
        initial = s.version
        with self.assertRaises(ValueError):
            s.change({"action": "add", "title": "海", "text": MATERIAL, "version": initial}, "")
        item = add(s)
        with self.assertRaises(Stale):
            s.change({"action": "remove", "version": initial, "id": item["id"]}, "")
        self.assertFalse(s.commission("fiction-v1"))
        act(s, item, "pause")
        tick(r, 5)
        self.assertEqual(1, len(book(r).find(item["id"])["steps"]))
        with self.assertRaises(PermissionError):
            r.service.hub.studio("guest")
        self.assertNotIn(MATERIAL[:8], r.say("书房里的手稿怎么样？", who="guest"))
        act(book(r), item, "resume")
        tick(r)
        s = book(r)
        self.assertEqual(len(rows(s.find(item["id"]), "poem")), 1)
        act(s, item, "save", index=1)
        act(s, item, "shorten")
        tick(r)
        self.assertEqual(len(rows(book(r).find(item["id"]), "poem")), 2)
        act(book(r), item, "remove")
        r.restart()
        self.assertFalse(book(r).items)
        self.assertNotIn(MATERIAL[:8], r.service.store.state_get(s.key))

    def test_provider_neutral_job_and_weak_evidence(self):
        from dataclasses import replace
        from threading import Event
        from types import SimpleNamespace
        from web_studio import StudioRequests, bound_studio
        r = self.r
        hub = r.service.hub
        hub.settings = replace(hub.settings, model=replace(hub.settings.model, provider="fixture", name="fiction-v1"))
        s = bound_studio(r.service, OWNER)
        item = add(s)
        act(s, item, "author", allow=True, model="fiction-v1", consent=True)
        worker = SimpleNamespace(wake=Event(), stop=Event())
        calls = []

        def produce(_worker, roles, runtime, principal, job):
            calls.append(job["id"])
            self.assertFalse(roles.db.in_transaction)
            self.assertEqual(principal, OWNER)
            return json.dumps({"text": "有一片树叶总是最后一个落下。它在等风停下来。等到树上的伙伴都走完了，它终于看见，原来风也有落脚的地方。", "note": "想让树叶多等了一小会儿。"})

        for _ in range(2):
            adapter = StudioRequests()
            adapter.next_write = 0
            adapter.idle(worker, r.service, None, generate=produce)
        self.assertEqual(calls, [item["id"]])
        self.assertEqual(len(rows(book(r).find(item["id"]), "story")), 1)
        self.assertFalse(r.service.active)

    def test_conclusion_refers_to_two_books(self):
        r = self.r
        r.say("你更喜欢哪种结局？", "我自己喜欢圆满的结局。")
        first = add(book(r), OTHER)
        tick(r)
        second = add(book(r), "八月有一封信寄到森林。邮差决定留下，给每棵树都写个名字。他放弃了回家的最后一班船。", "树影")
        tick(r)
        for _ in range(5):
            tick(r)
        self.assertTrue(all(rows(book(r).find(it["id"]), "again") for it in (first, second)))
        opinion, refs = book(r).outlook()
        self.assertEqual(len(refs), 2)
        self.assertIn("决定", opinion)
        self.assertNotIn(OTHER[:8], r.say("书房里读过的作品让你改变想法了吗？"))
        act(book(r), first, "remove")
        self.assertNotIn("有两篇", book(r).outlook()[0])
        self.assertEqual(book(r).find(second["id"])["title"], "树影")

    def test_model_portability_and_budget(self):
        r = self.r
        r.say("我家楼下有一盆红色的仙人掌。")
        s = book(r)
        it = add(s)
        other = add(s, OTHER, "雪山")
        with self.assertRaises(ValueError):
            act(s, it, "author", allow=True, consent=True, model="legacy")
        act(s, it, "author", allow=True, consent=True, model="fiction-v1")
        self.assertFalse(s.commission("fiction-v2"))
        other_route = book(r).use_route("changed-backend")
        self.assertFalse(other_route.commission("fiction-v1"))
        self.assertFalse(other_route.view("fiction-v1")["items"][0]["approved"])
        job = s.commission("fiction-v1")
        self.assertNotIn("仙人掌", job["payload"])
        self.assertNotIn(other["title"], job["payload"])
        self.assertNotIn(OTHER, job["payload"])
        ok = json.dumps({"text": "山羊忘记怎样回家了。她沿着一条绣线一直往前走，走了好几天才发现，线的另一端，系在自己的围巾上。她笑了，坐下来织了一朵很小的花。", "note": "开头先留一点未知。"})
        self.assertTrue(book(r).finish(job, ok))
        r.restart()
        self.assertFalse(book(r).commission("fiction-v1"))
        tick(r, 7)
        job = book(r).commission("fiction-v1")
        self.assertTrue(job)
        act(book(r), it, "author", allow=False)
        self.assertFalse(book(r).finish(job, ok))
        self.assertEqual(1, len(rows(book(r).find(it["id"]), "story")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
