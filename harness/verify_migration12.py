"""同一份合成库按 11 → 12 → 11 → 12 正常收发、撤回和读写，不修改角色时钟以外的内部状态。"""

from __future__ import annotations

import json
from argparse import ArgumentParser
from contextlib import closing
from datetime import timedelta
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from unittest.mock import patch

import long_studio as legacy
from long_studio_12 import OLD, OUTPUT
from psyche_replay import OWNER
from role_service import Conflict
from twelfth_company import ASK, PICK, TITLE, turn
from verify_growth import book
from verify_studio_12 import BASE, ROOT
from web_history import HistoryViewChanged, history_snapshot
from web_voice import authorized

from giftia.forms_of_address import Guard
from giftia.hobbies import selected, versions
from giftia.provenance import fingerprint

GUEST = "synthetic-visitor-return"
NICK = "阿棋"
PRIVATE = "枯叶标本丢在北边的长椅上。"
PUBLIC = "游客把青色的纸船放进了水里。"
INPUT = {
    "guest": GUEST,
    "title": TITLE,
    "nick": NICK,
    "newOwner": PRIVATE,
    "newGuest": PUBLIC,
}
WORKER = r"""
import json
import sys
from contextlib import closing
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

import giftia.studio
from giftia.hobbies import versions, selected
from giftia.provenance import fingerprint
from psyche_replay import START, OWNER, Replay
from verify_growth import act, add, book, tick
from verify_hobbies import live
from web_history import history_snapshot
from web_voice import authorized

program = Path(sys.argv[3]).resolve()
assert Path(giftia.studio.__file__).resolve().parents[1] == program
assert Path(sys.modules["psyche_replay"].__file__).resolve().parents[1] == program
action, params = sys.argv[1], json.loads(sys.argv[2])
place = Path.cwd()
with patch("socket.socket.connect",side_effect=AssertionError("network disabled")), closing(Replay(place)) as r:
    guest = params["guest"]
    if action == "initial":
        live(r,122,seed=123)
        words = ("夏天来到小镇，守桥的人把画纸摊在树荫下。南边的水车还在转。"
                 "过路的人带着一篮子小梨，拿起一只给他看。风吹走了草帽，又吹动一张没画完的画。")
        item = add(book(r), words*13, "桥下的画")
        for _ in range(3):
            if book(r).reading.notes[item["id"]]:
                break
            tick(r)
        assert len(book(r).reading.notes[item["id"]]) and item["pages"] >= 2
        act(book(r), item, "reading_mark", page=1)
        r.say("早上把围巾落在裁缝铺了。", "我猜挂在那把黄铜剪刀旁边。", key="ordinary")
        r.say("游客带来了一支红铅笔。", "削尖了放在小木盒里。", who=guest, key="ordinary")
        out = {"day":(r.now-START).days, "original":{}}
        for label, owner in (("owner",OWNER),("guest",guest)):
            receipt = r.service.saved(owner,"ordinary")
            ids = [receipt["input_id"], receipt["reply_id"]]
            out["original"][label] = [ids,fingerprint(r.service.store.messages_by_ids(ids))]
    else:
        r.now = START + timedelta(days=params["day"],minutes=12)
        r.serial = 30000
        item = next(v for v in book(r).items if v["title"]=="桥下的画")
        assert book(r).reading.view(item)["partner"] == 1
        held = book(r).mind
        if params["withdrawHere"]:
            r.service.retract(OWNER, "picked")
        r.say("沿路的广告牌是绿色的。",params["nick"]+"，明天会换一块牌子吗？",key="returned")
        receipt = r.service.saved(OWNER,"returned")
        with history_snapshot(r.path,OWNER,receipt["binding"]) as history:
            old_voice = bool(authorized(history,{"id":"returned","part":0}))
        old_reply = r.service.hub.last_reply_text
        r.say(params["newOwner"],"我想把叶脉描在纸上。",key="cross")
        r.say(params["newGuest"],"纸船在水面上打转。",who=guest,key="cross")
        assert params["newOwner"] not in str(r.context)
        act(book(r),item,"reading_mark",page=2)
        out = {"nicknamePassed":params["nick"] in old_reply, "voiceAllowed":old_voice,
               "jokeStopSeen":bool(held.joke_boundary), "knowsTemporaryDeadline":hasattr(held,"pause_play"),
               "recognizesAddressRules":(program/"giftia"/"forms_of_address.py").is_file(),
               "recognizesStudioGuard":(program/"giftia"/"studio_guard.py").is_file()}
    r.restart()
    s = book(r)
    piece, = s.hobbies.named("", [params["title"]])
    assert selected(piece) == 2
    out.update(bookId=item["id"],read=len(s.reading.notes[item["id"]]),pages=len(s.reading.book(item)),
               partner=s.reading.view(item)["partner"],kept=selected(piece),scope=fingerprint(s.journal.state.key),
               work=fingerprint([v["seal"] for v in versions(piece)]))
    (place/(action+".json")).write_text(json.dumps(out,ensure_ascii=False),encoding="utf8")
"""


def old(folder, action, **options):
    with (
        patch.object(legacy, "PREVIOUS", ROOT / "base"),
        patch.object(legacy, "LEGACY", WORKER),
    ):
        legacy.previous(folder, action, **INPUT, **options)
    return json.loads((folder / f"{action}.json").read_text(encoding="utf-8"))


def opening(r, base, page):
    studio = book(r)
    assert (
        not studio.unverified and fingerprint(studio.journal.state.key) == base["scope"]
    )
    (p,) = studio.hobbies.named("", [TITLE])
    assert (
        selected(p) == 2
        and fingerprint([v["seal"] for v in versions(p)]) == base["work"]
    )
    item = studio.find(base["bookId"])
    assert studio.reading.view(item)["partner"] == page
    assert len(studio.reading.notes[item["id"]]) == base["read"]
    return studio


def boundary(r):
    mind = book(r).mind
    return (
        "today" if mind.pause_play else "persistent" if mind.joke_boundary else "none"
    )


def old_messages(r, base):
    result = {}
    for label, principal in (("owner", OWNER), ("guest", GUEST)):
        ids, initial = base["original"][label]
        # 正文和身份不能被后续写入替换。消息可见性由历史窗口的实际查询另行确认。
        assert fingerprint(r.service.store.messages_by_ids(ids)) == initial
        saved = r.service.saved(principal, "ordinary")
        with history_snapshot(r.path, principal, saved["binding"]) as history:
            result[label] = {
                "intact": True,
                "visible": "ordinary" in history.ordinary(["ordinary"]),
            }
    return result


def separation(r, removed):
    owner = r.service.saved(OWNER, "cross")
    guest = r.service.saved(GUEST, "cross")
    try:
        r.service.hub.studio(GUEST)
    except PermissionError:
        pass
    else:
        raise AssertionError("游客能打开搭档书房")
    with history_snapshot(r.path, GUEST, guest["binding"]) as visitor:
        guest_row = visitor.ordinary(["picked", "cross"])
        assert (
            set(guest_row) == {"cross"}
            and guest_row["cross"]["messageId"] == guest["reply_id"]
        )
        try:
            authorized(visitor, {"id": "cross", "part": 0})
        except PermissionError:
            pass
        else:
            raise AssertionError("游客获得了朗读权限")
    with history_snapshot(r.path, OWNER, owner["binding"]) as account:
        assert account.ordinary(["cross"])["cross"]["messageId"] == owner["reply_id"]
        assert bool(account.ordinary(["picked"])) != removed
        assert authorized(account, {"id": "returned", "part": 0}) is None
        assert authorized(account, {"id": "cross", "part": 0})
    try:
        with history_snapshot(r.path, GUEST, owner["binding"]):
            raise AssertionError("游客能借用搭档的历史视图")
    except HistoryViewChanged:
        pass
    try:
        r.service.retract(GUEST, "picked")
    except Conflict:
        pass
    else:
        raise AssertionError("游客能操作搭档的消息")
    turn(r, "以后可以跟我开玩笑。", "好。", who=GUEST, key="final")
    assert PRIVATE not in str(r.context) and TITLE not in str(r.context)
    assert PUBLIC in str(r.context["history"])
    assert not r.service.hub.last_decision.work


def trial(folder, base, mode, withdraw):
    first_rule = "这回别逗我。" if mode == "today" else "以后都不要逗我了。"
    removed = withdraw != "control"
    day = base["day"]
    with closing(legacy.restore(folder, day)) as r:
        r.now += timedelta(minutes=2)
        opening(r, base, 1)
        assert all(v["visible"] for v in old_messages(r, base).values())
        turn(r, "叫我阿棋吧。", "好，阿棋。", key="address")
        assert r.service.hub.handler_name == NICK
        turn(r, "以后别这么叫我。", "好。", key="address-off")
        assert (
            Guard(book(r).journal.state).contains(NICK)
            and not r.service.hub.handler_name
        )
        if withdraw != "beforeRule":
            turn(r, first_rule, "好，先收住。", key="rule")
            assert boundary(r) == mode
        turn(r, PICK, "我自己留的是第二稿，你喜欢第一稿。", key="picked")
        turn(r, ASK, "我自己留的是第二稿，你喜欢第一稿。", key="check")
        link = r.service.hub.last_decision.work
        assert (link.mine, link.yours) == (2, 1)
        if withdraw in ("onTwelve", "beforeRule"):
            r.service.retract(OWNER, "picked")
        if withdraw == "beforeRule":
            turn(r, first_rule, "好，这回不逗。", key="rule")
        before = boundary(r)
        assert before == mode
    earlier = old(folder, "return", day=day, withdrawHere=withdraw == "onEleven")
    assert all(
        earlier[k] == base[k]
        for k in ("scope", "bookId", "work", "read", "pages", "kept")
    )
    assert earlier["partner"] == 2
    with closing(legacy.restore(folder, day)) as r:
        r.now += timedelta(minutes=16)
        s = opening(r, base, 2)
        assert Guard(s.journal.state).contains(NICK) and not r.service.hub.handler_name
        actual = boundary(r)
        assert actual == mode
        original = old_messages(r, base)
        assert original["guest"]["visible"] and (
            removed or original["owner"]["visible"]
        )
        picked = r.service.saved(OWNER, "picked")
        pair = r.service.store.messages_by_ids([picked["input_id"], picked["reply_id"]])
        assert len(pair) == 2 and all(bool(row["recalled"]) == removed for row in pair)
        separation(r, removed)
        assert boundary(r) == mode
        seen = turn(r, ASK, "阿棋，你选第一稿，我选第二稿。", key="final")
        initial = r.service.hub.last_decision.work
        assert initial and initial.mine == 2 and NICK not in seen["reply"]
        assert not removed or (initial.yours == 0 and "第一稿" not in seen["reply"])
        r.restart()
        seen = turn(r, ASK, "阿棋，你选第一稿，我选第二稿。", key="rechecked")
        proof = r.service.hub.last_decision.work
        assert proof and (proof.mine, proof.yours) == (2, 0 if removed else 1), (
            mode,
            withdraw,
            proof,
            seen,
        )
        assert ("第一稿" in seen["reply"]) != removed and NICK not in seen["reply"]
        assert PUBLIC not in str(r.context)
        turn(r, "再接着白天的话说。", "阿棋，等树叶干了再收起来。", key="plain")
        assert NICK not in r.service.hub.last_reply_text
        assert PUBLIC not in str(r.context) and (
            not removed or PICK not in str(r.context)
        )
        r.restart()
        assert boundary(r) == actual
        r.now += timedelta(days=1)
        tomorrow = boundary(r)
        assert tomorrow == ("none" if mode == "today" else mode)
        turn(r, "这回可以逗我一下。", "好呀。", key="one-time")
        after_once = boundary(r)
        assert after_once == tomorrow
        turn(r, "以后可以跟我开玩笑。", "好呀。", key="resume")
        assert boundary(r) == "none"
        assert Guard(book(r).journal.state).contains(NICK)
        return {
            "programs": [11, 12, 11, 12],
            "rule": mode,
            "withdrawal": withdraw,
            "beforeRollback": before,
            "eleven": {
                k: v for k, v in earlier.items() if k not in ("bookId", "work", "scope")
            },
            "backOnTwelve": actual,
            "nextDay": tomorrow,
            "afterOneTimeException": after_once,
            "afterExplicitResume": "none",
            "addressStopped": True,
            "oldNicknameVoiceAllowed": False,
            "selfAndPartnerBefore": [2, 1],
            "immediatelyAfterRollback": [initial.mine, initial.yours],
            "selfAndPartnerAfter": [proof.mine, proof.yours],
            "afterReply": seen["reply"],
            "originalMessages": original,
            "sameBindingAndWork": True,
            "ordinarySameIdIsolated": True,
            "guestCanUseStudioOrVoice": False,
        }


def run():
    BASE.mkdir(parents=True, exist_ok=True)
    with (
        TemporaryDirectory(dir=BASE, prefix="return-") as tmp,
        patch("socket.socket.connect", side_effect=AssertionError("network disabled")),
    ):
        place = Path(tmp)
        base = old(place, "initial")
        scenarios = []
        for mode, where in (
            ("persistent", "control"),
            ("today", "beforeRule"),
            ("today", "onTwelve"),
            ("today", "onEleven"),
            ("persistent", "onTwelve"),
            ("persistent", "onEleven"),
        ):
            folder = place / f"{mode}-{where}"
            folder.mkdir()
            copyfile(place / "dialogue.db", folder / "dialogue.db")
            scenarios.append(trial(folder, base, mode, where))
        return {
            "synthetic": True,
            "externalCalls": 0,
            "previousCommit": OLD,
            "seedDay": base["day"],
            "originalBookmark": base["partner"],
            "scenarios": scenarios,
            "limits": [
                "只用分开的虚构库和脚本回复，真实聊天文字不参与。未连模型、浏览器或线上服务。",
                "同一任、同一实例，检查搭档和一个游客。朗读只核对取句权限，未播放设备音频。",
                "旧程序写过书签，新版初次回答前还不能确认此前的作品依据。未撤回分支保留第一次与完成核对后第二次回答中的选稿编号。0 表示无法确认。",
                "撤回一轮时现有服务会把这一方的历史窗口起点移到当时最后一条消息。原始一般消息仍在，移到窗口外的早期搭档记录不能继续在网页翻看。未撤回对照组和游客记录独立核对。",
                "第十一阶段不能执行新版的称呼过滤和逐稿朗读拦截，不识别单次暂停的到期日。旧程序回退期间不能保证这些限制。",
            ],
        }


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    options = cli.parse_args()
    result = run()
    text = json.dumps(result, ensure_ascii=False, indent=2)
    print(text)
    if options.write:
        OUTPUT.mkdir(parents=True, exist_ok=True)
        (OUTPUT / "return.json").write_text(text + "\n", encoding="utf8")
