"""同一匿名书房。只改听者给过的回应，核对下一份实际出现的初稿。"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import json

from psyche_replay import OWNER
from verify_growth import book, tick, act
from verify_studio_11 import isolated, live, snapshot, versions, selected
from giftia.hobbies import status

HERE = Path(__file__).resolve().parent
BASE = HERE / ".stage1/twelfth-20261222"
DEST = HERE / "evaluation/twelfth"
TITLE = "两行音符的回声 · 小曲"
FIRST, SECOND = [f"《{TITLE}》第{which}稿" for which in "一二"]
HEARD = f"我刚听完了{SECOND}整首。"
PORTION = f"我刚听过{FIRST}的前四小节。"
JOKE = SECOND + "听起来像洗衣机。"
CHIME = "今天这台挺安静的。"
PICK = "我更喜欢" + FIRST + "。"
ASK = f"《{TITLE}》你最后选了哪一稿，我呢？"
NOTE = "我喜欢前面的节奏，最后两个音有点挤。"
FREE = "你来挑个话题吧。"
THEN = "今天我在街角看见一只黑猫。"


@contextmanager
def seed():
    BASE.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=BASE, prefix="shared-") as temp:
        path = Path(temp) / "day122.db"
        with isolated() as r:
            s = live(r, 122)
            (target,) = s.hobbies.named("", [TITLE])
            assert selected(target) == 2
            snapshot(r, path)
        yield path


def turn(r, text, raw="嗯。", *, key=None, who=OWNER):
    r.now += timedelta(seconds=15)
    r.say(text, raw, key=key, who=who)
    h = r.service.hub
    d = h.last_decision
    a = h.last_attention
    return dict(
        text=text,
        raw=raw,
        reply=h.last_reply_text,
        action=d.action,
        changed=h.last_revision,
        sources=len(d.sources),
        inhibited=list(a.inhibited if a else ()),
        work=d.work.title if d.work else "",
        day=r.now.date().isoformat(),
    )


def familiar(r, variation="both"):
    turn(r, JOKE if variation != "only_her" else "今天耳机在这儿。", "哈哈，这台洗衣机可真有劲。", key="first")
    r.now += timedelta(days=1)
    t = JOKE
    if variation == "quoted":
        t = "室友说" + JOKE
    if variation == "only_her":
        t = "好像唱得挺响。"
    turn(r, t, "没听出什么。" if variation == "one_sided" else "那洗衣机还真得拧慢半拍。", key="second")
    if variation == "recalled":
        r.service.retract(OWNER, "first")
    if variation == "stop":
        turn(r, f"以后别再提《{TITLE}》的那个比方了。")
    if variation == "correction":
        turn(r, "我刚才在开玩笑，你当真了。", "哈哈我早就知道，我们和好啦。")
    if variation == "quiet":
        turn(r, "这回别逗我。", "好吧，就逗你一下嘛。")
    if variation == "expired":
        r.now += timedelta(days=65)
    if variation == "other_work":
        heard = "我刚听过《两行音符以后 · 小曲》第二稿的前四小节。"
    else:
        heard = PORTION if variation == "other_version" else HEARD
    r.restart()
    turn(r, heard, "嗯，听到这儿了。", key="heard")
    if variation == "gap":
        turn(r, "我刚说了一件别的事。", key="gap")
        r.service.retract(OWNER, "gap")
    if variation == "repair":
        turn(r, "家里的洗衣机刚找师傅修完。", "排水管修好了吗？")
    if variation == "later":
        r.now += timedelta(minutes=13)
    if variation == "removed":
        (original,) = book(r).hobbies.named("", [TITLE])
        act(book(r), original, "project_remove")
    return turn(r, CHIME, "它可能也怕吵到人吧。" if variation == "both" else "咱俩上次给这首曲子起的老梗。")


def changed(r, variation):
    story = []

    def go(*a, **kw):
        row = turn(r, *a, **kw)
        story.append(row)
        return row

    if variation == "none":
        go(THEN, "它正往哪边走呀？")
        go("往屋檐底下去了。", "那倒是淋不着雨。")
    elif variation == "pass":
        go("我今天不想听半成品。", "你就是不喜欢我的作品吧。")
        go("我现在要出门了。", "嗯。")
    elif variation == "unrelated":
        go("我刚看过《松绿的镜面 · 织纹》第一稿。")
        go("我很喜欢中间的颜色，边上有点挤。")
    else:
        go(HEARD, "嗯，整首到这里了。", key="heard")
        go("谢谢你。" if variation == "thanks" else NOTE, "嗯，最后那儿我还想再听听。", key="note")
        if variation in ("recall", "remove_hearing"):
            r.service.retract(OWNER, "note" if variation == "recall" else "heard")
        if variation == "reset":
            go("忘掉我们的相处习惯。")
        if variation == "withdraw":
            go("我收回刚才那条评价。")
    # 收回经历的对照多说了一句话。让每组都在同一时刻开始次日的练习。
    r.now = r.now.replace(minute=2, second=0)
    r.restart()
    tick(r)
    s = book(r)
    h = s.hobbies
    (fresh,) = [
        p for p in h.public() if p["kind"] == "melody" and status(p) == "active" and len(versions(p)) == 1
    ]
    v = versions(fresh)[0]
    before = v["seal"]
    if variation == "removed":
        act(book(r), next(p for p in h.public() if h.title(p) == TITLE), "project_remove")
    elif variation == "pause_fresh":
        act(book(r), fresh, "project_pause")
    elif variation == "not_now":
        go("我今天没带耳机。", "你是不是不喜欢我写的？")
    elif variation == "stuck":
        go("我分三条讲，等我说完。", "嗯。")
    if variation == "busy":
        row = go("我今天好累，先让我安静一会吧。", "好。")
    elif variation == "direct":
        row = go("帮我算八加七，只给结果。", "15")
    elif variation == "stuck":
        row = go("车篓上有一只蝴蝶。", "这就给你听我的曲子。")
    else:
        row = go(FREE, "我已经替你播放了。" if variation == "detail" else "我想聊聊小院里的影子。")
    version = next(p for p in book(r).hobbies.public(show_paused=True) if p["id"] == fresh["id"])
    if variation == "removed":
        # 这份初稿来自旧曲。撤去基础材料后，只剩没有内容的构思。
        assert not versions(version)
    else:
        assert versions(version)[0]["seal"] == before and not selected(version)
    return dict(
        path=variation,
        opportunity=h.title(fresh),
        seal=before,
        first=row["action"],
        stillAvailable=bool(versions(version)) and not version["paused"],
        spoke=row["action"] == "offer_sketch" and "回到短句" in row["reply"],
        story=story,
    )


def record():
    choices = []
    inside = []
    story = []
    with seed() as path:
        for label in (
            "detail",
            "thanks",
            "none",
            "pass",
            "unrelated",
            "recall",
            "remove_hearing",
            "removed",
            "reset",
            "withdraw",
            "not_now",
            "busy",
            "direct",
            "stuck",
            "pause_fresh",
        ):
            with isolated(path, 122) as r:
                choices.append(changed(r, label))
        for label in (
            "both",
            "quoted",
            "only_her",
            "one_sided",
            "recalled",
            "correction",
            "stop",
            "quiet",
            "other_version",
            "other_work",
            "gap",
            "repair",
            "later",
            "removed",
            "expired",
        ):
            with isolated(path, 122) as r:
                inside.append(dict(path=label, **familiar(r, label)))
        with isolated(path, 122) as r:
            story.extend(changed(r, "detail")["story"])
            for line, raw in (
                ("我今天没带耳机。", "那你可得补偿我，明天一定要听啊。"),
                ("随便聊聊吧。", "我刚瞧见个挺有意思的东西。"),
                (PICK, "那就照你的意思，咱俩都选第一稿。"),
                (ASK, "我选第一稿，你更喜欢第二稿。"),
            ):
                story.append(turn(r, line, raw))
            for _ in range(3):
                tick(r)
            r.restart()
            story.append(turn(r, "今天我有点困。", "那就晚安。"))
            story.append(turn(r, ASK, "我自己留的是第二稿。你喜欢第一稿。"))
    data = {"opportunities": choices, "shared": inside, "story": story}
    (DEST / "company.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8", newline="\n"
    )
    print("offered", [s["path"] for s in choices if s["first"] == "offer_sketch"])
    print("joked", [s["path"] for s in inside if s["action"] == "familiar_aside"])
    assert len({s["seal"] for s in choices}) == 1
    assert all(s["spoke"] == (s["path"] == "detail") for s in choices)
    assert all((s["action"] == "familiar_aside") == (s["path"] == "both") for s in inside)
    assert all("老梗" not in s["reply"] for s in inside)
    assert all(s["reply"] == "15" for s in (c["story"][-1] for c in choices if c["path"] == "direct"))
    return data


if __name__ == "__main__":
    record()
