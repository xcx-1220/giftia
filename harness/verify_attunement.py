"""离线核对新回应方向、误判、让位条件与短时承接。"""
from collections import Counter
from contextlib import closing
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from fit_attunement import corpus, HERE
from psyche_replay import Replay, START, OWNER
from web_history import history_snapshot
from giftia import attunement as a, semantic
from giftia.appraisal import perceive
from giftia.inner_life import feelings
from giftia.mood import tone_of

LISTEN = "我只是想找个人说说，别急着给建议。"
BOTH = "拿到了心仪的工作，我挺高兴，又舍不得离开这群人。"


def score(neural, filename="attunement_holdout.txt"):
    examples = set(t for t, _ in corpus(HERE / "attunement_examples.txt"))
    trials = list(corpus(HERE / filename))
    assert not examples.intersection(t for t, _ in trials)
    tally = Counter()
    for text, key in trials:
        reading = a.choose(text, perceive(text, START), neural)
        value = reading.kind if reading else "ordinary"
        if key == "ordinary":
            tally["false" if reading else "untouched"] += 1
        else:
            tally["match" if value == key else "wrong" if reading else "pass"] += 1
    return dict(tally)


class Appraisal(unittest.TestCase):
    def test_holdout(self):
        sparse, full = score(False), score(True)
        print("rules", sparse, "local", full)
        for report in (sparse, full):
            self.assertEqual(report.get("untouched"), 24)
            self.assertEqual(report.get("wrong", 0), 0)
        if semantic.load(semantic.root()) is not None:
            self.assertGreater(full["match"], sparse["match"])
        else:
            self.assertEqual(full, sparse)

    def test_new_situations(self):
        path = "attunement_transfer.txt"
        sparse, full = score(False, path), score(True, path)
        print("transfer rules", sparse, "local", full)
        for report in (sparse, full):
            self.assertEqual(report.get("untouched"), 24)
            self.assertEqual(report.get("wrong", 0), 0)
        if semantic.load(semantic.root()) is not None:
            self.assertGreater(full["match"], sparse["match"])

    def test_no_false_celebration(self):
        for text in ("我没通过，是小雨通过了。", "我差点就考上了。", "我不是很开心。",
                     "其实我并没有觉得那么开心。", "我姐姐通过了，我还没通过。"):
            self.assertNotIn("雀跃", feelings(text), text)
            self.assertLessEqual(tone_of(text), 0, text)
        for text in ("我没觉得累。", "我并不觉得好笑，也没有想哭。", "我没有不开心。", "我不觉得很难过。"):
            self.assertEqual(feelings(text), [], text)
            self.assertEqual(tone_of(text), 0, text)
        for line in ("我今天跑完了八百米。", "总算把这首曲子弹完了。", "终于把那个稿子改完了。"):
            self.assertNotIn("心疼", feelings(line))
        self.assertLess(tone_of("完了，我把门卡弄丢了。"), 0)
        self.assertIn("雀跃", feelings("这次我真的通过了！"))
        self.assertIn("心疼", feelings("太开心了，又要加班到凌晨。"))
        self.assertNotIn("心疼", feelings("幸好没赶上那场雨，真开心！"))

    def test_disengage(self):
        for line in ("你能帮我写一段这样的对白吗", "我朋友说她只想找个人说说。", "其实我不觉得累。",
                     "你没有误会，我刚才也有错。", "我们今天一起去挑电影吧。", "你自己想聊什么呢？",
                     "以后别再说这件事了。", "我愿意听你说。", "“太好了又要加班”是电影里的台词。"):
            self.assertIsNone(a.choose(line, perceive(line, START), True), line)

    def test_without_encoder(self):
        with patch.object(semantic, "load", return_value=None):
            self.assertIsNone(a.learned("一条完全无关的句子。"))
            self.assertEqual(a.choose(BOTH, perceive(BOTH, START), True).kind, "mixed")

    def test_one_visible_exchange(self):
        for minutes, retract, reply, echo in ((1, False, "我听着。", True), (21, False, "我听着。", False),
                                              (1, True, "我听着。", False), (1, False, "要不要休息？", False)):
            with TemporaryDirectory() as temp, closing(Replay(Path(temp))) as r:
                self.assertIn("先不分析", r.say(LISTEN, reply))
                if retract:
                    r.service.retract(OWNER, "1")
                r.now += timedelta(minutes=minutes)
                r.restart()
                self.assertEqual("不重讲缘由" in r.say("嗯。"), echo)
                self.assertNotIn("不重讲缘由", r.say("嗯。"))

    def test_presence_and_boundaries(self):
        with TemporaryDirectory() as temp, closing(Replay(Path(temp))) as r:
            self.assertIn("放不下", r.say(BOTH, "我也挺开心。"))
            with history_snapshot(r.path, OWNER, r.service.binding(OWNER)) as history:
                row = history.ordinary(["1"])["1"]
                self.assertEqual(row["presence"]["expression"], "thoughtful")
                self.assertNotIn("mixed", str(row))
            with patch("giftia.brain.hear", side_effect=AssertionError("unexpected private classifier")):
                r.say(LISTEN, who="guest")
                r.say("帮我翻译这段话。")
        for mode in ("off", "shadow"):
            with TemporaryDirectory() as temp, closing(Replay(Path(temp), mode)) as r:
                with patch("giftia.brain.hear", side_effect=AssertionError("unexpected active mode")):
                    r.say(LISTEN)


if __name__ == "__main__":
    unittest.main()
