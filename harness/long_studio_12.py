"""书房第十二阶段对照。只读导出的旧程序、合成演练库和原创材料，禁用外连。"""

from __future__ import annotations

import json
from argparse import ArgumentParser
from collections import Counter
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

import audit_studio_11 as audit
import long_studio as legacy
from verify_growth import act, add, book, tick
from verify_hobbies import SAY, live
from verify_studio_11 import replace_season, snapshot
from verify_studio_12 import (
    BASE,
    CARGO,
    GALLERY,
    GRID,
    MUSIC,
    OTHER,
    ROOT,
    SKY,
    STAR,
    TALE,
    WEAVE,
    ask,
    change_writer,
    choices,
    first_story,
    fork_reading,
    isolated,
    mystery,
    permitted,
    playback,
    receipt,
    study,
    until,
    withdraw_case,
)
from web_studio import compact_view

from giftia import crafts, inquiries
from giftia.hobbies import WEEKLY_COST, WEEKLY_VISITS
from giftia.provenance import fingerprint
from giftia.studio import LIMIT

SEED = 123
OLD = "2f78d29ce09c"
OUTPUT = Path(__file__).resolve().parent / "evaluation" / "twelfth"
DELAY = "孩子站在河堤上，先看见剧场的窗户亮起来，过了好久才听见钟声。桥下的船夫也听见钟声，抬头看了看天。"
BELLS = "钟楼的钟声有很长的回音。排练的人把钟声记进谱子，停一拍，再用两个短音符回答它。"
PAPER = "巷口的风筝明明是同一种颜色，远看却有两种深浅。风筝底下站了一排拍手的小孩子。"
LIGHT = "风筝的纸面朝向不同，反射的光也不同。扎风筝的人会把纸举起来朝着太阳看。"
EVENING = """
import json
import sys
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from psyche_replay import Replay
from verify_growth import act, add, book, tick
import giftia.studio

assert Path(giftia.studio.__file__).resolve().parents[1] == Path(sys.argv[3]).resolve()
options = json.loads(sys.argv[2])
root = Path.cwd()
with patch("socket.socket.connect", side_effect=AssertionError("network disabled")), closing(Replay(root)) as r:
    book(r).set_decision_seed(options["seed"])
    for name, material in options["items"]:
        item = add(book(r), material, name)
        if options["grant"]:
            act(book(r), item, "reading_browse", allow=True)
    for _ in range(6):
        tick(r)
    s = book(r)
    view = s.view("")
    result = {"progress": [
        {"title": it["title"], "read": it["read"], "partner": it["reading"]["partner"],
         "discussed": it["reading"]["together"], "personal": it["reading"].get("visits", [])}
        for it in view["items"] if not s.find(it["id"]).get("origin")], "lines": []}
    for line in options["prompts"]:
        r.say(line, "嗯。")
        hub = r.service.hub
        d = hub.last_decision
        result["lines"].append({"prompt": line, "action": d.action, "cue": d.cue,
                                "delivered": hub.context_history()[-1]["content"]})
    (root/"evening.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
"""


def baseline():
    """相同合成使用者与材料。旧版无提前翻页开关，候选分别按默认和逐本授权演练。"""
    outputs = {}
    for label, source, grant in (
        ("eleven", ROOT / "base", False),
        ("twelveDefault", Path(__file__).resolve().parents[1], False),
        ("twelveWithGrant", Path(__file__).resolve().parents[1], True),
    ):
        with (
            TemporaryDirectory(dir=BASE, prefix="evening-") as temp,
            patch.object(legacy, "PREVIOUS", source),
            patch.object(legacy, "LEGACY", EVENING),
        ):
            folder = Path(temp)
            legacy.previous(
                folder,
                "evening",
                seed=SEED,
                grant=grant,
                items=[("月台的怀表", mystery()), ("旧货铺", GALLERY)],
                prompts=[
                    "我回来啦。",
                    "今天的事忙完啦，咱们随便聊聊。",
                    "你喜欢推理小说吗？",
                    "那是你没有耐心吧。",
                    "好困，晚安。",
                ],
            )
            outputs[label] = json.loads(
                (folder / "evening.json").read_text(encoding="utf-8")
            )
    assert outputs["eleven"]["progress"] == outputs["twelveDefault"]["progress"]
    assert all(len(b["personal"]) == 2 for b in outputs["twelveWithGrant"]["progress"])
    assert outputs["twelveWithGrant"]["lines"][1]["action"] == "reading_trial"
    assert all(
        record["lines"][-1]["action"] != "reading_trial" for record in outputs.values()
    )
    return outputs


def capacity():
    """沿用第十一阶段原探针。相同输入、同机、同一份满架与空架快照，原始计时也保留。"""
    with patch.object(audit, "ROOT", ROOT), patch.object(audit, "COMMIT", OLD):
        data = audit.compare()
    rename = {"ten": "eleven", "eleven": "twelve"}
    data["order"] = [[rename[v] for v in pair] for pair in data["order"]]
    for size in ("empty", "full"):
        data[size] = {rename[k]: values for k, values in data[size].items()}
    return data


def upgrade():
    """在两版上实际启动、读取和写入同一个合成库。保留旧班次、稿件、新消息、撤回和暂停。"""
    if not (ROOT / "base" / "giftia" / "studio.py").exists():
        raise SystemExit(
            f"请把 {OLD} 的 giftia、config、harness 和 web 只读导出到 {ROOT / 'base'}"
        )
    with (
        TemporaryDirectory(dir=BASE, prefix="restore-") as temp,
        patch.object(legacy, "PREVIOUS", ROOT / "base"),
    ):
        folder = Path(temp)
        day = 128
        legacy.previous(folder, "create", days=day, seed=SEED)
        before = json.loads((folder / "previous.json").read_text(encoding="utf-8"))
        with closing(legacy.restore(folder, day)) as r:
            s = book(r)
            before["view"].pop("version")
            assert legacy.compatible(before["view"], s.view(""))
            assert s.hobby_choices() == before["choices"]
            assert json.loads(json.dumps(s.hobby_history())) == before["history"]
            assert not s.view("")["inquiries"] and not s.trials.question()
            scope = s.journal.state.key
            start = r.now
            cached = {
                p["id"]: [step["seal"] for step in p["steps"]]
                for p in s.hobbies.public()
            }
            assert cached
            r.say("先暂停数织吧。", "好呀，先收起来。")
            exchange = [
                (m["id"], m["role"], m["content"])
                for m in r.service.hub.context_history()[-2:]
            ]
            assert exchange[0][2] == "先暂停数织吧。"
            item = permitted(r)
            s = until(r, lambda state: len(choices(state, item)) == 2)
            original = choices(s, item)
            assert ask(r, "你喜欢推理小说吗？")[0].action == "reading_trial"
            trial = receipt(r)
            root, second, _ = study(r)
            s = book(r)
            work = s.view("")["inquiries"][0]
            assert len(work["refs"]) == 3
            original_rule = s.rules.get("nonogram")
            assert original_rule == "pause"
            assert ask(r, "你书房里那张便笺写了什么？")[0].action == "inquiry"
            inquiry = receipt(r)
            assert playback(r, trial)["first"] and playback(r, inquiry)["first"]
            day += (r.now - start).days
            assert r.calls == 3
        # 旧版保留未知字段。普通编辑要生效，不能把早先的书签或稿件副本覆盖回来。
        legacy.previous(
            folder,
            "edit",
            day=day,
            hide="wander12",
            add="旧版新收的信",
            actions=[
                ("reading_toggle", second["id"], {"allow": False}),
                ("reading_mark", item["id"], {"page": 2}),
            ],
        )
        with closing(legacy.restore(folder, day)) as r:
            s = book(r)
            assert s.journal.state.key == scope and not s.unverified
            assert s.rules["nonogram"] == original_rule and not s.view("")["inquiries"]
            assert any(t["title"] == "旧版新收的信" for t in s.items)
            assert (
                s.reading.bookmark(s.find(item["id"])) == 2
                and choices(s, item) == original
            )
            assert not playback(r, inquiry)["first"]
            act(s, second, "reading_toggle", allow=True)
            s = book(r)
            assert s.view("")["inquiries"][0] == work
            assert playback(r, trial)["first"] and not playback(r, inquiry)["first"]
            act(s, item, "reading_browse", allow=False)
            assert "wander12" not in book(r).snapshot
            assert not playback(r, trial)["first"]
        # 旧版放下并重新打开同一篇。正文保留，已失效的便笺不许复活。
        legacy.previous(
            folder,
            "edit",
            day=day,
            hide="inquiry12",
            advance=True,
            actions=[("abandon", second["id"]), ("resume", second["id"])],
        )
        day += 1
        with closing(legacy.restore(folder, day)) as r:
            s = book(r)
            assert (
                not s.unverified
                and not s.hobbies.quarantined
                and s.journal.state.key == scope
            )
            assert s.rules["nonogram"] == original_rule
            assert s.find(second["id"])["text"] == SKY and not choices(s, item)
            assert s.reading.view(item)["partner"] == 2
            remaining = next(
                q for q in s.view("")["inquiries"] if q["id"] == root["id"]
            )
            assert remaining["stage"] == "想查一查" and not remaining["work"]
            # 旧程序已跨日，当前聊天窗口未必含有这两条。按演练库里原编号复核双方消息。
            log = s.journal.store.messages_by_ids([x[0] for x in exchange])
            assert sorted((m["id"], m["role"], m["content"]) for m in log) == exchange
            for key, expected in cached.items():
                assert expected == [
                    step["seal"]
                    for step in s.hobbies.index[key]["steps"][: len(expected)]
                ]
            s.save()
            r.restart()
            s = book(r)
            assert (
                work["work"].splitlines()[0] not in s.snapshot
                and "wander12" not in s.snapshot
            )
            assert not playback(r, inquiry)["first"] and not playback(r, trial)["first"]
            assert not r.calls
        return {
            "baseline": OLD,
            "programs": [11, 12, 11, 12, 11, 12],
            "initialDays": 128,
            "finalDay": day,
            "priorSteps": len(before["history"]),
            "priorHistory": fingerprint(before["history"]),
            "preservedHobbies": len(cached),
            "sameScope": True,
            "preservedNewMessage": True,
            "stopRule": {"nonogram": original_rule},
            "v11Edit": {"bookmark": 2, "newBook": True, "disabledSourceHidWork": True},
            "restoredWhenAllowed": True,
            "v12GrantStayedRevoked": True,
            "spokenAfterRevoke": {"trial": False, "inquiry": False},
            "afterV11AbandonResume": {
                "originalBook": True,
                "stage": remaining["stage"],
                "work": remaining["work"],
            },
        }


def seasons():
    """同一份第九十六天的书架。在真实日程之外只替换寿命读数。"""
    with TemporaryDirectory(dir=BASE, prefix="season-") as temp:
        check = Path(temp) / "day96.db"
        with isolated() as r:
            live(r, 96, seed=SEED)
            item = permitted(r)
            add(book(r), STAR, "小舟")
            add(book(r), SKY, "远近")
            add(book(r), TALE, "想象")
            snapshot(r, check)
        result = {}
        for name in ("early", "settled", "near", "closed", "expired"):
            with isolated(check, 96) as r:
                old = book(r)
                with replace_season(r, name):
                    if name != "settled":
                        for call in (
                            old.room,
                            old.trials.question,
                            old.project_version,
                        ):
                            try:
                                call()
                            except PermissionError:
                                continue
                            raise AssertionError("材料跨寿命阶段可读")
                    if name in {"closed", "expired"}:
                        try:
                            book(r)
                        except PermissionError:
                            result[name] = {"visible": False, "oldViewsRejected": True}
                            continue
                        raise AssertionError("关停期仍打开书房")
                    start = r.now
                    for _ in range(75):
                        tick(r)
                    s = book(r)
                    assert s.journal.season == name and not r.calls
                    made = [
                        e
                        for e in s.hobby_history()
                        if e["at"][:10] > start.date().isoformat()
                    ]
                    result[name] = {
                        "visible": True,
                        "oldViewsRejected": name != "settled",
                        "visits": choices(s, item),
                        "questions": [
                            report_track(s, key) for key in s.inquiries.tracks
                        ],
                        "newSteps": len(made),
                        "actions": Counter(e["action"] for e in made),
                        "chronology": fingerprint(
                            [(e["at"], e["kind"], e["action"]) for e in made]
                        ),
                    }
                    assert len(choices(s, item)) == 2 and s.view("")["inquiries"]
        return {"snapshotDay": 96, "days": 75, "conditions": result}


def report_track(s, key):
    """只保留可复核的时间、来源页、方法、文字和试错结果，舍弃随机书号。"""
    out = []
    for step in s.inquiries.tracks[key]:
        row = {
            k: step[k]
            for k in ("at", "kind", "role", "angle", "reason", "before")
            if k in step
        }
        if ref := step.get("ref"):
            row.update(
                book=s.find(ref["id"])["title"],
                page=ref["page"],
                passage=ref["line"] + 1,
            )
        if art := step.get("art"):
            assert crafts.valid(art, art["type"])
            row.update(
                artifact=art["type"],
                signature=fingerprint(art),
                after=crafts.measure(art),
            )
        if origin := step.get("piece"):
            row["methodFrom"] = s.hobbies._resolve(origin).kind
        if "scene" in step:
            row["artifact"] = "scene"
        out.append(row)
    end = next(q for q in s.view("")["inquiries"] if q["id"] == key)
    return {
        "steps": out,
        "question": end["question"],
        "work": end["work"],
        "note": end["note"],
    }


def alternatives():
    """先换能遇到的材料，再只换以前留下的稿件。至少一种差别须落实在成品。"""
    results = {}
    for name, source, second, third in (
        ("tale", STAR, SKY, TALE),
        ("music", STAR, SKY, MUSIC),
        ("loom", STAR, SKY, WEAVE),
        ("puzzle", STAR, SKY, GRID),
        ("other", STAR, OTHER, None),
        ("timing", DELAY, BELLS, None),
        ("newSubject", PAPER, LIGHT, None),
    ):
        with isolated() as r:
            book(r).set_decision_seed(SEED)
            root = add(book(r), source, "见到的事")
            add(book(r), second, "另一页")
            if third:
                add(book(r), third, "第三份资料")
            s = until(
                r,
                lambda state, key=root["id"]: (
                    bool(state.inquiries.tracks.get(key))
                    and state.inquiries.tracks[key][-1]["kind"] in {"finish", "rest"}
                ),
            )
            results[name] = report_track(s, root["id"])
            assert not r.calls
    assert (
        len(
            {
                results[name]["work"]
                for name in ("tale", "music", "loom", "puzzle", "other")
            }
        )
        == 5
    )
    assert not results["other"]["work"]
    assert len({row["question"] for row in results.values()}) >= 3
    assert all(results[name]["work"] for name in ("newSubject", "timing"))
    # 保留初版漏掉隔句复现的真实失败条件。材料、时钟与选择不变，只撤掉原页内的词频。
    lookup = inquiries._vocabulary
    with (
        isolated() as r,
        patch.object(inquiries, "_vocabulary", lambda line, _: lookup(line, line)),
    ):
        book(r).set_decision_seed(SEED)
        root = add(book(r), PAPER, "见到的事")
        add(book(r), LIGHT, "另一页")
        s = until(
            r,
            lambda state: (
                bool(state.inquiries.tracks.get(root["id"]))
                and state.inquiries.tracks[root["id"]][-1]["kind"] in {"finish", "rest"}
            ),
        )
        results["sentenceOnlyFailure"] = report_track(s, root["id"])
        assert not results["sentenceOnlyFailure"]["work"]
    return results


def earlier_work():
    with TemporaryDirectory(dir=BASE, prefix="history-") as temp:
        saved = Path(temp) / "history.db"
        with isolated() as r:
            s = live(r, 100, seed=SEED)
            kept = [
                p
                for p in s.hobbies.public()
                if p["kind"] in ("nonogram", "weave")
                and any(step["kind"] == "keep" for step in p["steps"])
            ]
            assert kept
            snapshot(r, saved)
        out = {}
        for branch in ("kept", "without_previous"):
            with isolated(saved, 100) as r:
                if branch == "without_previous":
                    for previous in kept:
                        if any(
                            p["id"] == previous["id"] for p in book(r).hobbies.public()
                        ):
                            act(book(r), previous, "project_remove")
                root = add(book(r), STAR, "小舟")
                add(book(r), SKY, "方向")
                s = until(
                    r,
                    lambda room, key=root["id"]: any(
                        q["work"] for q in room.view("")["inquiries"] if q["id"] == key
                    ),
                )
                out[branch] = report_track(s, root["id"])
                final = s.inquiries.tracks[root["id"]][-1]
                if branch == "kept":
                    assert "piece" in final
                    piece = s.hobbies.index[final["piece"]["id"]]
                    act(s, piece, "project_remove")
                    r.restart()
                    ss = book(r)
                    assert not next(
                        t["work"]
                        for t in ss.view("")["inquiries"]
                        if t["id"] == root["id"]
                    )
                    out["removalClearedDependentWork"] = True
                assert not r.calls
        assert out["kept"]["work"] != out["without_previous"]["work"]
        return out


def delivered():
    return [
        withdraw_case(domain, action)
        for domain, action in (
            ("reading_trial", "remove"),
            ("reading_trial", "pause"),
            ("reading_trial", "reading_browse"),
            ("inquiry", "remove"),
            ("inquiry", "pause"),
            ("inquiry", "reading_toggle"),
            ("inquiry", "links"),
        )
    ]


def packed_shelf():
    """满架时从零开始读，容量对照里预填的进度不能代替这里的任何一天。"""
    with isolated() as r:
        book(r).set_decision_seed(SEED)
        items = []
        for i in range(LIMIT):
            opening = {0: mystery()[:620] + "。", 1: STAR, 2: SKY, 3: WEAVE}.get(
                i, OTHER
            )
            end = (
                "直到那只铜铃铛响起，真正取走表的人原来叫灰湖七号。"
                if i == 0
                else "今天的手记就写到这里。"
            )
            filler = (
                f"第{i + 1}册。今天从屋里搬来一把木椅，先给椅背补上昨天漏刷的半圈漆。\n"
            )
            text = opening + (filler * 2000)[: 60_000 - len(opening + end)] + end
            assert len(text) == 60_000
            title = f"手记第{i + 1}册"
            items.append(
                permitted(r, text, title) if not i else add(book(r), text, title)
            )
        try:
            add(book(r), SKY, "架外的一本")
        except ValueError:
            pass
        else:
            raise AssertionError("超过既有书房容量。")
        elapsed = []
        for day in range(1, 42):
            started = perf_counter()
            tick(r)
            elapsed.append(round((perf_counter() - started) * 1000, 2))
            s = book(r)
            assert not s.unverified and len(s.items) == LIMIT
            if len(choices(s, items[0])) == 2 and any(
                row.get("art") for row in s.inquiries.tracks.get(items[1]["id"], [])
            ):
                break
        view = compact_view(s.view(""))
        reading = view["items"][0]["reading"]
        visits = reading["visits"]
        assert (
            visits
            and visits[0]["kind"] == "peek"
            and visits[0]["page"] == items[0]["pages"]
        )
        assert (
            reading["partner"] == reading["together"] == 0
            and view["items"][0]["read"] < visits[0]["page"]
        )
        note = next(row for row in view["inquiries"] if row["id"] == items[1]["id"])
        assert note["artifact"]["type"] == "weave" and len(note["refs"]) >= 2
        assert "灰湖" not in str(s.room()) + str(view["inquiries"]) + str(visits)
        sample = {
            "days": day,
            "volumes": len(s.items),
            "characters": sum(len(item["text"]) for item in s.items),
            "read": [item["read"] for item in view["items"]],
            "visits": visits,
            "art": note["artifact"]["type"],
            "readFrom": [[ref["title"], ref["page"]] for ref in note["refs"]],
            "dailyMs": elapsed,
            "bytes": {
                "stored": len(s.snapshot.encode()),
                "compact": legacy.wire(view),
                "room": legacy.wire(s.room()),
            },
        }
        r.restart()
        s = book(r)
        assert compact_view(s.view("")) == view and not s.advance()
        act(s, items[0], "reading_browse", allow=False)
        s = book(r)
        assert not choices(s, items[0]) and note in s.view("")["inquiries"]
        act(s, items[2], "remove")
        s = book(r)
        assert (
            note not in s.view("")["inquiries"]
            and len(s.items) == LIMIT - 1
            and r.calls == 0
        )
        return sample


def calendar():
    """三年间只按预定日期提供材料。兴趣、是否回头、是否收笔都交给书房。"""
    deliveries = {
        0: ("月台的怀表", mystery("铜铃铛"), True),
        4: ("旧货铺", GALLERY, True),
        10: ("渡口领物处", CARGO, True),
        42: ("小舟", STAR, False),
        54: ("天文观测课", SKY, False),
        70: ("小小的故事", TALE, False),
        108: ("星图上的乐句", MUSIC, False),
        196: ("运河巡检", legacy.logbook(60_000, weather=True), False),
        393: ("河堤", DELAY, False),
        425: ("窗外的钟", BELLS, False),
        762: ("风筝", PAPER, False),
        826: ("朝着太阳", LIGHT, False),
    }
    removals = {392: 0, 424: 4, 761: 10, 825: 196}
    years, durations, periods = [], [], []
    spent, books, logs, full_reads = {}, {}, {}, {}
    observed = {}

    def capture(studio):
        # 先在演练时记录已做的动作。移除原书以后，不能拿留存量代替当时的产出。
        for event in studio.hobby_history():
            signature = event["at"][:10]
            action = (event["action"], bool(event["artifact"]))
            assert observed.setdefault(signature, action) == action

    restarts = visits = 0
    with isolated() as r:
        book(r).set_decision_seed(SEED)
        r.say(SAY)
        for day in range(1096):
            if day:
                start = perf_counter()
                tick(r)
                durations.append((perf_counter() - start) * 1000)
            if day in removals:
                remove = books[removals[day]]
                s = book(r)
                capture(s)
                full_reads[remove["title"]] = [
                    len(s.reading.notes[remove["id"]]),
                    remove["pages"],
                ]
                act(s, remove, "remove")
            if day in deliveries:
                title, text, browse = deliveries[day]
                books[day] = (
                    permitted(r, text, title) if browse else add(book(r), text, title)
                )
            if day % 5 and day % 61:
                continue
            s = book(r)
            assert (
                not s.unverified and not s.hobbies.quarantined and len(s.items) <= LIMIT
            )
            for when, cost in s.hobbies.data.get("budget", []):
                assert spent.setdefault(when, cost) == cost
            if day and day % 61 == 0:
                proof = fingerprint(
                    s.view(""), s.room(), s.hobby_history(), s.hobby_choices()
                )
                r.restart()
                restarts += 1
                s = book(r)
                assert (
                    fingerprint(
                        s.view(""), s.room(), s.hobby_history(), s.hobby_choices()
                    )
                    == proof
                )
                assert not s.advance()
            if not day or day % 30 and day != 1095:
                continue
            capture(s)
            cutoff = (
                r.now.date() - timedelta(days=30 if day != 1095 else 15)
            ).isoformat()
            craft = Counter(
                event[0] for when, event in observed.items() if when > cutoff
            )
            new = Counter(
                v["kind"]
                for item in s.items
                for v in choices(s, item)
                if v["at"][:10] > cutoff
            )
            visits += sum(new.values())
            new.update(
                step["kind"]
                for rows in s.inquiries.tracks.values()
                for step in rows
                if step["at"][:10] > cutoff
            )
            for key in s.inquiries.tracks:
                logs[s.find(key)["title"]] = report_track(s, key)
            periods.append({"day": day, "actions": new, "hobbies": craft})
        # 三年仍是同一段人生，未将月度片段当作独立样本。
        for year in range(1, 4):
            end = r.now.date() - timedelta(days=1095 - 365 * year)
            begin = (end - timedelta(days=365)).isoformat()
            seen = [
                v for when, v in observed.items() if begin < when <= end.isoformat()
            ]
            retained = [
                a for a in s.hobby_history() if begin < a["at"][:10] <= end.isoformat()
            ]
            years.append(
                {
                    "year": year,
                    "newVersions": sum(made for _, made in seen),
                    "completed": sum(event == "finish" for event, _ in seen),
                    "versionsStillAvailableAtEnd": sum(
                        bool(a["artifact"]) for a in retained
                    ),
                }
            )
        for record in books.values():
            if record["id"] in s.reading.notes:
                full_reads[record["title"]] = [
                    len(s.reading.notes[record["id"]]),
                    record["pages"],
                ]
        assert r.calls == 1 and all(a == b for a, b in full_reads.values())
        assert len(logs) >= 3 and visits >= 5
        peak_days = peak_cost = 0
        for when in spent:
            costs = [
                spent.get((date.fromisoformat(when) - timedelta(days=i)).isoformat(), 0)
                for i in range(7)
            ]
            peak_days = max(peak_days, sum(bool(n) for n in costs))
            peak_cost = max(peak_cost, sum(costs))
        assert peak_days <= WEEKLY_VISITS and peak_cost <= WEEKLY_COST
        return {
            "days": 1095,
            "restarts": restarts,
            "provided": len(deliveries),
            "removedOn": list(removals),
            "books": full_reads,
            "visits": visits,
            "questions": logs,
            "periods": periods,
            "years": years,
            "daysCharged": len(spent),
            "weeklyPeak": {"days": peak_days, "units": peak_cost},
            "bytes": {
                "stored": len(s.snapshot.encode()),
                "compact": legacy.wire(compact_view(s.view(""))),
                "room": legacy.wire(s.room()),
            },
            "tickMs": {
                "median": round(median(durations), 2),
                "p95": round(sorted(durations)[1040], 2),
                "max": round(max(durations), 2),
            },
        }


def main():
    tests = {
        "upgrade": upgrade,
        "baseline": baseline,
        "story": first_story,
        "fork": fork_reading,
        "modelNames": change_writer,
        "alternatives": alternatives,
        "earlier": earlier_work,
        "seasons": seasons,
        "delivered": delivered,
        "packed": packed_shelf,
        "calendar": calendar,
    }
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--only", choices=tests)
    cli.add_argument(
        "--capacity", action="store_true", help="独立运行上一阶段的同机容量对照"
    )
    cli.add_argument("--write", action="store_true")
    options = cli.parse_args()
    if options.only and (options.write or options.capacity):
        cli.error("单项复核不覆盖完整报告。")
    BASE.mkdir(exist_ok=True, parents=True)
    with patch("socket.socket.connect", side_effect=AssertionError("network disabled")):
        if options.capacity:
            report = capacity()
            output = OUTPUT / "studio_capacity.json"
        else:
            output = OUTPUT / "studio.json"
            report = {"seed": SEED, "synthetic": True, "externalCalls": 0}
            for key, probe in tests.items():
                if options.only and options.only != key:
                    continue
                report[key] = probe()
                print(
                    key,
                    report[key] if key != "calendar" else report[key]["years"],
                    flush=True,
                )
    if options.write:
        OUTPUT.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    main()
