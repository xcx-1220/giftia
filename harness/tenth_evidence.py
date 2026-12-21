"""原初“最后一页”与一页新手稿。各行代表实际交付或独处时钟，无模型请求。"""

from __future__ import annotations

import json
from argparse import ArgumentParser
from datetime import timedelta
from pathlib import Path

from psyche_replay import OWNER
from verify_growth import act, add, book, tick
from verify_origins import temporary

from giftia.encounters import DIRECTED
from giftia.questions import grow, material

TITLE = "没拆开的旧日历"
OTHER_PAGE = "架子上放着薄薄一本日历。雨滴在玻璃上留了一行水印。她在短短的沉默里收起旧纸，门边留下了两把空椅子。走廊里的灯一盏一盏熄灭，只有电梯还没有来。"
HAND = "她在沉默里收起旧纸，门边的空椅子还留着两把，架子上没拆开的旧日历已经被雨点敲得起了毛边。"
OTHER = "档案室里一排玻璃柜。旧日历堆在最右边，门口的两把椅子靠在一起。雨越下越大，走廊的电灯在脚步声里亮了一次。"
PREF = "如果一本小说的结局太难过，我宁愿不看最后一页。"
REPLY = "我还是想看完。就算难过，也想知道最后一页。"
DISCUSS = "刚才那段间奏空了半拍，听着有点意外。"
ASK = "上回那本小说的结尾，你后来怎么想的？"
LAST = "我想我还是愿意读完。也可能会在那一页多停一会儿。"
CASES = (
    "together",
    "remove-book",
    "stop",
    "revoke",
    "unrelated",
    "skip",
    "links-off",
    "age",
    "solo",
    "alone",
    "guest",
    "no-seed",
    "another-sentence",
)


def scene(arm):
    with temporary() as r:
        log = []

        def view(event, private=True):
            studio = book(r)
            later = studio.mind.later
            anything = studio.living_history()
            first = later.starts[0] if later.starts else None
            thought = (
                grow(first, material(studio, r.now), later.echoes, r.now)
                if first
                else None
            )
            log.append(
                {
                    "day": (r.now - start).days,
                    "event": event,
                    "steps": [a["action"] for a in anything if a["domain"] == "reading"]
                    if private
                    else [],
                    "return_counts": [
                        len(i["reading"]["returns"]) for i in studio.view("")["items"]
                    ]
                    if private
                    else [],
                    "phase": thought.phase if thought and private else None,
                    "sources": list(thought.ids) if thought and private else [],
                    "shared": len(later.echoes) if private else 0,
                }
            )

        start = r.now
        if arm != "no-seed":
            r.say(PREF, REPLY, key="seed")
        else:
            r.say("我发现楼下开花了。", "有点像春天了。", key="seed")
        view("opening")
        r.now += timedelta(days=1)
        item = add(
            book(r),
            OTHER
            if arm == "unrelated"
            else OTHER_PAGE
            if arm == "another-sentence"
            else HAND,
            TITLE,
        )
        if arm == "links-off":
            s = book(r)
            s.change(
                {"action": "links", "version": s.version, "allow": False}, "fiction-v1"
            )
        for step in range(4):
            tick(r)
            view("day")
        r.restart()
        view("restart")
        if arm == "remove-book":
            act(book(r), item, "remove")
        elif arm == "stop":
            r.say("以后别再提结尾了。", "嗯。")
        elif arm == "revoke":
            r.service.retract(OWNER, "seed")
        elif arm == "age":
            tick(r, 76)
        if arm in (
            "together",
            "remove-book",
            "stop",
            "revoke",
            "links-off",
            "unrelated",
            "no-seed",
        ):
            for text in ("我累坏了，今天什么都不想说。", "睡了一觉，已经休息好了。"):
                r.say(text, "嗯。")
                view("rest" if "累" in text else "wake")
                log[-1]["action"] = r.service.hub.last_decision.action
        if arm == "skip":
            r.say("先不聊了。", "嗯。")
        elif arm == "alone":
            r.say("我想自己待一会。", "好。")
        else:
            r.now += timedelta(days=1)
        query = ASK if arm in ("age", "solo", "guest") else DISCUSS
        r.say(
            query,
            LAST if arm in ("solo", "together") else "嗯。",
            who="guest" if arm == "guest" else OWNER,
        )
        view("result", private=arm != "guest")
        d = r.service.hub.last_decision
        log[-1].update(query=query, action=d.action, proof=list(d.sources), cue=d.cue)
        assert TITLE not in d.cue
        assert "电梯" not in d.cue and "玻璃" not in d.cue
        if arm in ("together", "another-sentence", "solo"):
            assert d.action == ("thought" if arm == "solo" else "afterthought")
            assert log[-1]["phase"] == "reopen" and log[-1]["proof"]
            assert "读完" in d.cue and "想法不同" in d.cue and "动摇" in d.cue
        elif arm == "age":
            assert (
                d.action == "later_outline"
                and "只记得" in d.cue
                and "想法不同" not in d.cue
            )
        else:
            assert d.action not in DIRECTED and "动摇" not in d.cue, (arm, d)
        if arm in ("stop", "revoke", "no-seed"):
            assert not log[-1]["phase"] and not log[-1]["sources"]
        if arm in ("skip", "alone"):
            assert d.action == "room_again" and log[-1]["phase"] == "reopen"
        if arm in ("unrelated", "remove-book", "links-off"):
            assert log[-1]["phase"] == "start"
        if arm == "guest":
            assert not d.sources and not log[-1]["sources"]
        if arm == "together":
            assert log[-1]["return_counts"] == [1] and log[-1]["shared"] == 1
            assert log[-2]["action"] not in DIRECTED and log[-3]["action"] == "rest"
            assert (
                log[4]["steps"] == log[5]["steps"]
                and log[4]["sources"] == log[5]["sources"]
            )
            r.restart()
            r.now += timedelta(hours=2)
            r.say(DISCUSS)
            view("not repeated")
            log[-1]["action"] = r.service.hub.last_decision.action
            assert log[-1]["action"] not in DIRECTED and log[-1]["shared"] == 1
        return log


def run():
    results = {}
    for arm in CASES:
        out = scene(arm)
        results[arm] = out
        x = next(q for q in out if q["event"] == "result")
        print(arm, x["phase"], x["return_counts"], x["action"], x["cue"][:56])
    return results


def duet():
    """用已生成的乐谱及实际合稿验证“试过以后改了主意”。不预置反转，也不替她选稿。"""
    from verify_hobbies import isolated
    from verify_living import piece, sample_start

    with isolated() as r:
        _, tune, _ = sample_start(r)
        start = r.now
        line = "我喜欢曲子里有个大跳，听起来很特别。"
        reply = "我更喜欢平缓一点，音和音能连起来。"
        r.say(line, reply)
        (original,) = book(r).mind.later.starts
        assert original.side == -1 and original.separate
        history = []
        for day in range(22):
            if day:
                tick(r)
            s = book(r)
            item = grow(original, material(s, r.now), [], r.now)
            branch = piece(s, tune)["duet"]["branch"]
            record = {
                "day": (r.now - start).days,
                "phase": item.phase,
                "lean": item.direction,
                "draft": branch["version"],
                "state": branch["state"],
                "steps": [row["kind"] for row in branch["steps"]],
                "favorite": branch.get("favoriteVersion"),
                "reasons": [
                    [step.domain, step.action, step.kind, step.choice]
                    for step in item.reasons
                ],
            }
            if (
                not history
                or list(record.values())[1:] != list(history[-1].values())[1:]
            ):
                history.append(record)
        assert branch["version"] == 2 and branch["favoriteVersion"] == 1
        assert item.phase == "change" and item.direction == 1 and len(item.reasons) == 1
        assert item.reasons[0].action == "decide"
        response = "上次聊过的大跳，你后来怎么想的？"
        r.restart()
        r.say(response, "还是要跳一下。再回来，才会突然听见那一块。")
        active = r.service.hub.last_decision
        assert active.action == "thought" and "大跳" in active.cue
        assert r.service.hub.last_presence.expression == "thoughtful"
        act(book(r), tune, "project_withdraw")
        r.restart()
        r.say(response)
        withdrawn = r.service.hub.last_decision
        assert withdrawn.action == "thread" and "大跳" not in withdrawn.cue
        return {
            "synthetic": True,
            "externalCalls": 0,
            "initialDays": 96,
            "scriptedPair": [line, reply],
            "steps": history,
            "probe": response,
            "withDuet": active.cue,
            "withoutDuet": withdrawn.cue,
        }


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("record", type=Path)
    cli.add_argument("--duet", type=Path)
    args = cli.parse_args()
    args.record.write_text(
        json.dumps(run(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )
    if args.duet:
        args.duet.write_text(
            json.dumps(duet(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf8",
            newline="\n",
        )
