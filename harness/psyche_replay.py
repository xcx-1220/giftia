"""Replay the same synthetic opening from an isolated DB. Scripted replies, no model requests."""
from contextlib import closing
from dataclasses import replace
from datetime import datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from fixtures import seed
from role_service import RoleService
from giftia.config import load_settings

START = datetime(2026, 12, 19, 15)
OWNER = "synthetic-owner"
OPENING = (
    ("我们今晚八点一起挑一部电影吧，约好了。", "好，晚上八点。我有点想选那部结局有争议的电影。"),
    ("突然有事，我得去忙了。", "嗯，先忙你的。"),
)
BRANCHES = {
    "resume": "忙完啦，电影还挑不挑？",
    "rest": "今天真累，什么都不想做。",
    "correct": "其实昨天没约好，我说的是有空再看。",
    "disclose": "我知道你挺期待的。你想说什么？",
    "dismiss": "以后别再提这部了。",
}


class Replay:
    def __init__(self, root, mode=None):
        self.path = root / "dialogue.db"
        seed(self.path)
        self.now, self.calls, self.serial = START, 0, 0
        self.cfg = load_settings(force_mock=True, use_local=False)
        if mode is not None:
            self.cfg = replace(self.cfg, persona=replace(self.cfg.persona, psyche_mode=mode))
        self.start()

    def start(self):
        self.service = RoleService(self.path, self.path.parent, settings=self.cfg, rehearsal=True)
        self.service.hub.clock.now = lambda: self.now

    def restart(self):
        self.close()
        self.start()

    def close(self):
        self.service.store.close()

    def turn(self, session, text, **options):
        self.calls += 1
        self.context = self.service.get_context(session)
        return self.answer

    def say(self, text, answer="嗯。", *, who=OWNER, key=None):
        self.serial += 1
        self.answer = answer
        self.service.chat(who, key or str(self.serial), text, self)
        return self.context["system"].rsplit("【这一轮留意】\n", 1)[-1]

    def opening(self):
        self.say(*OPENING[0])
        self.now += timedelta(hours=4)
        self.say(*OPENING[1])
        self.now = START + timedelta(hours=18)
        self.restart()


def samples(mode=None):
    results = {}
    for name, text in BRANCHES.items():
        with TemporaryDirectory() as d, closing(Replay(Path(d), mode)) as replay:
            replay.opening()
            results[name] = {"text": text, "focus": replay.say(text), "calls": replay.calls}
    return results


if __name__ == "__main__":
    print(json.dumps(samples(), ensure_ascii=False, indent=2))
