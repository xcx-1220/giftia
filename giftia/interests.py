"""同一个问题怎样走到另一份作品里。沿已验证的项目步骤读取，不另写一份回忆。"""

from __future__ import annotations

import re
from datetime import timedelta

from . import aesthetics, crafts, figures
from .hobbies import _NAMES, can_revisit, focused, period, selected, status, versions
from .keepsakes import KEY as DISPLAY
from .life_journal import parse_time
from .projects import find_step
from .psyche import Decision

FOCUS = {"melody": "起伏和停顿", "weave": "花纹的疏密", "nonogram": "第一笔落在哪儿"}
STAGE = {
    "idea": "想试一试",
    "draft": "有了初稿",
    "revise": "换个办法",
    "compare": "两稿对照",
    "keep": "挑了一稿",
    "shelf": "搁一阵",
    "rediscover": "有了新办法",
    "resume": "又拿出来了",
    "abandon": "就停在这里",
    "finish": "收好了",
}


def old_work(practice):
    """让已收尾的原稿也有再试一次的机会。不动纪念角、合稿、置顶和已明确放下的版本。"""
    if not practice.learn or practice.season == "early":
        return
    active = [p["kind"] for p in practice.live if status(p) in ("active", "interested")]
    if len(active) >= 2:
        return
    h = practice.h
    near = practice.season == "near"
    # 可翻最早的一件，选择旧作仍在一次练习的预算内。临近遗忘只改变先后，不补写缺席的日子。
    listed = h.data.get(DISPLAY) or {}
    candidates = []
    for p in practice.live:
        rows = p["steps"]
        if any(r.get("reprise") and practice.gap(r) < (21 if near else 80) for r in rows):
            return
        if (
            not can_revisit(p)
            or p.get("revisitEnabled", True) is not True
            or p["kind"] in active
            or p.get("duetV1")
            or p["id"] == listed.get("id")
            or h.pin(p)
        ):
            continue
        age = practice.gap(rows[-1])
        if age < (30 if near else 90):
            continue
        pick = find_step(p, "keep")
        # 在更早的几份里，先看是否有一处曾经愿意保住，或放下后又回来过。
        desire = 9 * bool(pick.get("protected")) + 6 * bool(find_step(p, "rediscover"))
        candidates.append((min(15, age // 15) + desire, age, p))
    if candidates:
        score, _, p = max(candidates, key=lambda item: item[:2])
        practice.offer(p["kind"], "rediscover", score + (39 if near else 17), project=p)


def turn_back(h, p):
    number = selected(p)
    work = versions(p)[number - 1]["artifact"]
    kind = p["kind"]
    if kind == "melody":
        strengths = []
        for bar in crafts.units(work):
            sounds = [tone for tone, _, _ in bar if tone]
            strengths.append(max(sounds) - min(sounds) if sounds else 0)
        detail = "的高低起伏最明显"
    elif kind == "weave":
        strengths = [len(set(row)) for row in work["rows"]]
        detail = "的颜色最丰富"
    else:
        strengths = [len(row) for row in work["across"]]
        detail = "的提示数字最多"
    spot = strengths.index(max(strengths)) + 1
    unit = crafts.label(kind, spot)
    note = f"我又翻出以前留下的第 {number} 稿。{unit}{detail}，想留着它，换一处试试。"
    h.record(p, "rediscover", note, reprise=dict(number=number, spot=spot))


def rewrite(h, p, plan):
    pieces = versions(p)
    number, spot = plan["number"], plan["spot"]
    previous = [v["artifact"] for v in pieces]
    original = previous[number - 1]
    trial = crafts.variation(original, spot, previous)
    if not trial:
        h.record(p, "finish", "保住那一小段后，我没找到合适的新写法。旧稿按原样放回去了。", unchanged=True)
        return
    changed, note = trial
    how = "保留" + crafts.label(p["kind"], spot)
    h.record(
        p,
        "revise",
        f"第 {number} 稿的{crafts.label(p['kind'], spot)}没动。{note}",
        version=len(pieces) + 1,
        technique=how,
        before=crafts.measure(original),
        after=crafts.measure(changed),
        reprise=plan,
        artifact=changed,
    )


def origin(h, p):
    """只沿开题时指明的那份原稿追溯。学过某种技巧不能把两个无关项目拼成一个。"""
    source = p["steps"][0]["source"]
    if source["type"] == "piece":
        project = h.index[source["id"]]
        return project, project["steps"][source["step"] - 1]


def course(h, p):
    while prior := origin(h, p):
        p = prior[0]
    return p["key"]


def title(p):
    first = p["steps"][0]
    if any(row.get("reprise") for row in p["steps"]):
        return {"melody": "再写一次那首小曲", "weave": "再织一次旧花样", "nonogram": "重排旧题"}[p["kind"]]
    if "figure" in first:
        return figures.name(first["figure"])
    return FOCUS[p["kind"]]


def detail(p, row):
    if row["kind"] == "finish" and not row.get("unchanged") and (pick := find_step(p, "keep")):
        return pick["note"]
    if row["kind"] != "draft" or row.get("technique"):
        return row["note"]
    if "figure" in p["steps"][0]:
        return row["note"]
    return crafts.talking_point(None, row["artifact"])[0]


def stage(p, row):
    if row.get("reprise"):
        return {"rediscover": "翻出旧稿", "revise": "重做了旧稿", "compare": "新旧两稿"}[row["kind"]]
    if row["kind"] == "draft":
        mode = p["steps"][0].get("study")
        if mode == "move":
            return "换个方向试"
    return STAGE[row["kind"]]


def progress(h, p, *, compact=False):
    first = p["steps"][0]
    if p["paused"] or not (first.get("study") or any(r.get("reprise") for r in p["steps"])):
        return
    last = p["steps"][-1]
    number = focused(p)
    summary = dict(title=title(p), stage=stage(p, last), note=detail(p, last))
    if compact:
        return dict(summary, id=p["id"], number=number)
    events = []
    if prior := origin(h, p):
        old, source = prior
        events.append(
            dict(
                id=old["id"],
                number=source["version"],
                label="从这稿出发",
                at=source["at"],
                note=f"《{h.title(old)}》的第 {source['version']} 稿。",
            )
        )
    for row in p["steps"]:
        if row["kind"] == "finish":
            continue
        n = row.get("version", row.get("number", row.get("reprise", {}).get("number", 0)))
        events.append(dict(id=p["id"], number=n, at=row["at"], label=stage(p, row), note=detail(p, row)))
    # 作品里的完整步骤仍在。轨迹只留起点和最近的变化。
    return dict(summary, steps=events if len(events) <= 6 else events[:2] + events[-4:])


def recent(h):
    items = [
        p
        for p in h.public()
        if versions(p) and (p["steps"][0].get("study") or any(r.get("reprise") for r in p["steps"]))
    ]
    if items:
        p = max(items, key=lambda item: item["steps"][-1]["at"])
        return progress(h, p, compact=True)


def wish(h):
    """供时间话题引用。只取真实在做的事或已经双向同意留下的一稿，不把愿望写成既成事实。"""
    if getattr(h.s.journal, "season", "settled") not in ("settled", "near"):
        return
    live = h.public()
    pending = [
        p
        for p in live
        if status(p) == "active"
        and versions(p)
        and h.now - parse_time(p["steps"][-1]["at"], h.now) <= timedelta(days=45)
    ]
    if pending:
        p = max(pending, key=lambda p: (bool(p["steps"][-1].get("reprise")), p["steps"][-1]["at"]))
        last, kind = p["steps"][-1], p["kind"]
        name = {"melody": "那首小曲", "weave": "那块织纹", "nonogram": "那道数织"}[kind]
        number = focused(p)
        if back := last.get("reprise"):
            unit = crafts.label(kind, back["spot"])
            if last["kind"] == "rediscover":
                note = f"我又翻出了以前的{name}。这回想留着{unit}，试着改一改别的地方。"
            else:
                note = f"我把{name}重做了一稿，{unit}留着没动。我想再看看，新旧两稿更喜欢哪一个。"
        elif last["kind"] == "keep":
            note = f"{name}我挑好了，想把第 {number} 稿收好，也留着前面试过的办法。"
        elif len(versions(p)) >= 2:
            note = f"{name}已经试了好几种做法，我想自己挑一稿留下。"
        else:
            note = {
                "melody": "我想再改一次手里那首小曲，试试换个停顿。",
                "weave": "我想把手里那块织纹再排一遍，看看哪里该留一点空。",
                "nonogram": "我想换个排法，再试一次能不能只靠提示把那道数织推完。",
            }[kind]
    elif shown := h.corner.view():
        p = h.index[shown["id"]]
        number = shown["number"]
        note = "我们都选了纪念角里的那一稿。我还想把别的试稿也留下，偶尔拿出来比一比。"
    else:
        return
    return dict(
        kind=p["kind"],
        title=h.title(p),
        number=number,
        note=note,
        sources=[i for i in h.source_ids(p) if type(i) is int and i > 0],
    )


def history(h, p):
    """遇到旧程序写入的开题，保留它自己的事实，不倒推当时有过这次尝试。"""
    mode = p["steps"][0].get("study")
    key = course(h, p)
    for n, row in enumerate(p["steps"], 1):
        if not mode and not row.get("reprise"):
            continue
        action = {"draft": mode, "revise": "return" if row.get("reprise") else "retry", "abandon": "retire"}.get(
            row["kind"]
        )
        if not action:
            continue
        kind = p["kind"]
        yield dict(
            domain="interest",
            key=p["key"],
            course=key,
            kind=kind,
            action=action,
            joint=False,
            at=row["at"],
            version=row.get("version", 0),
            token=row["seal"],
            page=0,
            motif=aesthetics.THEME[kind],
            direction=0,
            lean=0,
            note=detail(p, row),
            sources=h.source_ids(dict(p, steps=p["steps"][:n])),
        )


def cue(h, text):
    """只回答她本人正在试什么。做过、想做、已经放下，分别从当前稿子判断。"""
    titles = re.findall(r"《([^《》]+)》", text)
    text = re.sub(r"《[^《》]+》", "这份", text)
    if (
        not h.available
        or len(text) > 58
        or not re.search(r"你|汐音", text)
        or not re.search(r"什么|怎么|哪|有没|吗|呢|想试|看看|什么样|怎么样|说说|[？?]", text)
        or re.search(
            r"[「」“”《》]|如果|假如|你会不会|帮我|替我|给我写|我的|他|她|别人|"
            r"推荐|写个|教我|怎么做|不要|不想|暂停|删除|关闭|开关|撤回|重置|别再|翻译|代码|网页|程序",
            text,
        )
    ):
        return
    old = re.search(
        r"旧(?:稿|作|曲子|小曲|织纹|格子谜)|(?:重做|重拾|重新改).{0,8}(?:曲子|小曲|织纹|数织|格子谜)"
        r"|(?:曲子|小曲|织纹|数织|格子谜).{0,6}(?:重做|重拾)",
        text,
    )
    old = old or titles and re.search(r"重做|重拾|重新改", text)
    if not (old or re.search(r"新(?:的)?(?:爱好|兴趣)|兴趣.{0,6}(?:怎么来|从哪|新方向)|最近.{0,6}想试什么", text)):
        return
    try:
        when = period(text, h.now.date())
    except (ValueError, OverflowError):
        return Decision("project", "这个日期还核对不了。别用其他日期的进展回答。", missing="period")
    candidates = []
    for p in h.named(text, titles) if titles else h.public():
        first = p["steps"][0]
        if when:
            dated = [(parse_time(row["at"], h.now).date(), row) for row in p["steps"]]
            actions = ("idea", "draft")
            if old:
                actions = (
                    ("revise",)
                    if re.search(r"改了|改过|重做了|重写了|试过", text)
                    else ("rediscover", "revise", "compare")
                )
            if not any(
                when[0] <= day <= when[1] and row["kind"] in actions and (not old or row.get("reprise"))
                for day, row in dated
            ):
                continue
            p = dict(p, steps=[row for day, row in dated if day <= when[1]])
        if old:
            if not any(r.get("reprise") for r in p["steps"]):
                continue
        elif not first.get("study") or not when and h.now - parse_time(first["at"], h.now) > timedelta(days=45):
            continue
        if "最近" in text and h.now - parse_time(p["steps"][-1]["at"], h.now) > timedelta(days=45):
            continue
        if any(re.search(pattern, text) and kind != p["kind"] for kind, pattern in _NAMES.items()):
            continue
        candidates.append(p)
    if len(titles) > 1 or len(candidates) > 1 and titles and not when and not re.search(r"最近|最早|上次", text):
        return Decision("project", "有不止一份可能对上，先分清哪一份。", missing="ambiguous")
    if not candidates:
        if old:
            return Decision("project", "还没有能核对的旧作重做记录。别把日常改稿说成重做。", missing="work")
        return Decision("project", "近来没有能核对的新尝试。不拿早已收好的稿子冒充新兴趣。", missing="work")
    choose = min if "最早" in text else max
    p = choose(candidates, key=lambda item: item["steps"][-1]["at"])
    first, last = p["steps"][0], p["steps"][-1]
    fact = f"书房里自己的《{h.title(p)}》。"
    if when:
        fact += "只说截至所问日期核实到的进度。"
    if old:
        plan = next(r for r in p["steps"] if r["kind"] == "rediscover" and r.get("reprise"))
        if edited := next((r for r in p["steps"] if r["kind"] == "revise" and r.get("reprise")), None):
            change = f"{edited['at'][:10]}，" if when else ""
            fact += change + f"回头重做了第 {edited['version']} 稿。" + edited["note"]
            if last["kind"] in ("finish", "keep"):
                fact += f"比较后，留下的是第 {selected(p)} 稿。"
        elif last["kind"] == "finish":
            fact += "翻回去过，没留下新稿。"
        else:
            fact += plan["note"] + "还没改。"
    else:
        fact += "起初的想法是这样。" + first["note"]
        if last is not first:
            fact += detail(p, last)
    return Decision("project", fact + "只挑一点聊，分清打算和已经做过的事。", h.source_ids(p),
                    studio_proofs=(last["seal"],))


def named_comparison(studio, mind, text, now):
    """同一作品、同一旧稿、仍然可见的一条发言。拿走发言后旧稿仍然独立成立。"""
    from . import together

    if (
        "《" not in text
        or len(text) > 105
        or together.RESTRICTED.search(text)
        or re.search("别提|别再|收回|开关|撤回|不要|不想|算了|忘掉|别记|想静|有点累", text)
    ):
        return
    titles = re.findall("《([^《》]+)》", text)
    if len(titles) != 1:
        return
    remark = together.comparison(text)
    query = re.sub("《[^《》]+》", "", text)
    ask = (
        not remark
        and together.ASK_SIMILE.search(query)
        and re.search("什么|还记得|关系吗|为什么|因为|[?？]|[吗呢]。?$", query)
        and re.search("我|之前|记得|当时|后来|上次|那时|那句|那个|改稿|重做", query)
        and not re.search("想象|猜猜|编个|做个|来个|开个玩笑|说个玩笑|你觉得|你说像|我想问你觉得", query)
    )
    if not (ask or remark):
        return
    missing = (
        Decision(
            "recall_comparison",
            "没有仍可用的比方。想不起就直说，不猜内容，不说它影响过改稿。",
            missing="comparison",
        )
        if ask
        else None
    )
    if (
        not studio
        or not mind.character.active
        or mind.joke_boundary
        or studio.unverified
        or not studio.hobbies.available
    ):
        return missing
    h = studio.hobbies
    chosen = h.named(text, titles)
    if len(chosen) != 1:
        return missing
    work = chosen[0]
    editions = {v["version"]: v for v in versions(work)}
    n = together.number(query)
    if remark:
        if n not in editions or parse_time(editions[n]["at"], now) > now:
            return
        return Decision(
            "hear_comparison",
            f"确实有第{n}稿。这是他现在打的比方。可以顺着说一句自己的感觉，"
            "不把玩笑听成要求，不宣称已改稿、试听或有意模仿。",
            h.source_ids(work),
            studio_proofs=(editions[n]["seal"],),
        )
    valid = []
    for ids, at, (title, which, image) in mind.later.comparisons:
        if (
            title.split(" · ")[0] != titles[0].split(" · ")[0]
            or (n and n != which)
            or which not in editions
            or not timedelta() <= now - at <= timedelta(days=366)
            or parse_time(editions[which]["at"], now) > at
        ):
            continue
        if len(prior := h.named("", [title])) == 1 and prior[0]["key"] == work["key"]:
            valid.append((ids, at, which, image))
    if not valid or len({(row[2], row[3]) for row in valid}) > 1 and not re.search("最早|上次|最近|最后", query):
        return missing
    ids, at, which, image = valid[0 if "最早" in query else -1]
    change = ""
    note = f"他当时说的是第{which}稿。只用他打过的比方，不把它说成你的经历、改稿原因或当时的共识。"
    if re.search("重做|改了|重写|后来|改稿|改过|又改|保留", query):
        after = [v for v in editions.values() if v.get("reprise") and parse_time(v["at"], now) > at]
        if after:
            change = after[-1]["note"]
            note += "那之后确实回头重做过。" + change
            if work["steps"][-1]["kind"] in ("finish", "keep"):
                note += f"你最后保留了第{selected(work)}稿。"
        else:
            note += "没有在那之后回头重做的记录，不能说因为他而改了。"
    return Decision(
        "recall_comparison",
        note,
        tuple(dict.fromkeys((*ids, *h.source_ids(work)))),
        comparison=image,
        rework=change,
        studio_proofs=(editions[which]["seal"],) + ((work["steps"][-1]["seal"],) if change else ()),
    )
