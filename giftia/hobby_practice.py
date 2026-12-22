"""每日空闲时的一次取舍。机会、做过的尝试、眼下的需求和耗费分别记录。"""

from __future__ import annotations

from datetime import date
import re
from uuid import uuid4

from . import aesthetics, crafts, figures, interests, keepsakes
from .hobbies import (
    COST,
    MAX_INSPECTION_TRACKS,
    MAX_SOURCE_DEPTH,
    MAX_STEPS,
    WEEKLY_COST,
    WEEKLY_VISITS,
    exercise,
    reference,
    root_key,
    selected,
    status,
    versions,
)
from .library import LIBRARY
from .life_journal import parse_time
from .projects import find_step, state
from .provenance import fingerprint
from .routine import rhythm
from .workshop import project_step

RETRIEVAL_WINDOW = 64


def allowance(h, energy, *, spare):
    """日常练习、合稿和由书房便笺引出的试稿共用一份精力与日程。只做核对，不预支。"""
    if (not h.available or energy < 43 or h.data.get("tried", "") >= h.today or not h.s.journal.data["start"]):
        return None
    try:
        recent = [(day, spent) for day, spent in h.data.get("budget", [])
                  if (h.now.date() - date.fromisoformat(day)).days < 7]
        if any(type(cost) is not int or not 1 <= cost <= 3 for _, cost in recent):
            return None
    except (TypeError, ValueError):
        return None
    # 普通内置作品也要有自己的时间。搭档反馈与接力由书房提前处理。
    if len(recent) >= WEEKLY_VISITS or any(
        (h.now.date() - date.fromisoformat(day)).days < (2 if spare else 6) for day, _ in recent
    ):
        return None
    remaining = min(WEEKLY_COST - sum(c for _, c in recent), 3 if energy >= 58 else 1)
    return (recent, remaining) if remaining > 0 else None


def track_key(day, kind):
    # 只在实验摘要中作无身份的行号。实际引用仍使用绑定期内的随机 ID 和步骤校验。
    return fingerprint("hobby", day, kind)


def set_seed(h, seed, learn):
    if (
        h.quarantined
        or type(seed) not in (str, int)
        or not 1 <= len(str(seed)) <= 128
        or learn is not None
        and type(learn) is not bool
    ):
        raise ValueError
    h.data["seed"] = fingerprint("daily-opportunity-v1", seed)
    h.data.setdefault("trace", [])
    if learn is not None:
        h.data["learn"] = learn
    h.dirty = True


def chance(seed, day, kind, action):
    """同一天的同一种机会不受先前抽过几次、记录顺序、身份或模型名称影响。"""
    return int(fingerprint(seed, day, kind, action)[:8], 16) % 61


def grouping(note, anchor):
    # 同一个数字刚好出现一次还不够。新题还得提供一种把原作等分的办法。
    numbers = [int(token) for token in re.findall(r"[0-9]+", note)]
    if anchor in numbers:
        return next((v for v in numbers if 1 < v < anchor and anchor % v == 0), None)


def choices(h):
    if not h.available:
        return []
    public = {p["key"]: p for p in h.public()}
    shared = {(p["key"], row["at"][:10]) for p in public.values() if (branch := h.duets.shown(p))
              for row in branch["steps"]}
    fields = ("kind", "action", "opportunity", "practice", "need", "cost", "score", "basis")
    out = []
    for day, energy, spent, chosen, key, options in h.data.get("trace", ()):
        if key and key not in public:
            continue
        # 实验导出也只给公开过、且当下仍有授权的合稿步骤。旧候选不含具体稿号，无法验证就省去。
        if options[chosen][1].startswith("duet_") and (key, day) not in shared:
            continue
        out.append(
            dict(
                day=day,
                energy=energy,
                spent=spent,
                chosen=options[chosen][1],
                kind=options[chosen][0],
                key=key,
                options=[dict(zip(fields, row)) for i, row in enumerate(options)
                         if i == chosen or not row[1].startswith("duet_")],
            )
        )
    return out


def motivator(source, basis, kind):
    if source["type"] == "project":
        start = "数了数那份小项目里每个分句的长度。"
    elif source["type"] == "practice":
        start = "把练习里这句话按停顿拆开，记下每一段的长短。"
    elif source["type"] == "exercise":
        start = "那道数题做完了，题里的数还可以换个用法。"
    else:
        start = {
            "melody": "把那段小曲的高低和停顿排成一列。",
            "weave": "顺着织纹正中的一行和一列，依次记下颜色的编号。",
            "nonogram": "从那道数织里，抄出了每行连着的黑格数。",
        }[basis.kind]
        if basis.remaining:
            start = f"那一稿还有 {basis.remaining} 处{crafts.METRICS[basis.kind]}，想换个角度看。" + start
    return (
        start
        + {
            "melody": "想把这串数写成一个会回来的短句。",
            "weave": "想拿这些数排一块对称的花纹。",
            "nonogram": "如果用这串数挑出黑格，能做出一道解得开的题吗？",
        }[kind]
    )


class Practice:
    def __init__(self, hobbies):
        self.h, self.s, self.data = hobbies, hobbies.s, hobbies.data
        self.today, self.now = hobbies.today, hobbies.now
        self.live = hobbies.public()
        # 这里只限制选材和取法。继续未完项目、核验跨代来源、置顶与看旧稿仍使用全档。
        self.recent = self.live[-RETRIEVAL_WINDOW:]
        self.energy = round(100 * rhythm(self.now, feelings=self.s.mind.feelings_at(self.now)).energy)
        self.learn = self.data.get("learn", True) is True
        self.season = getattr(self.s.journal, "season", "settled")
        self.pool = []

    def gap(self, row):
        return (self.now.date() - parse_time(row["at"], self.now).date()).days

    def experience(self, kind):
        # 同一份作品最多算一次成功。暂停、撤回或移除的尝试不影响新机会。
        if not self.learn or not kind:
            return 0
        projects = [p for p in self.recent if p["kind"] == kind][-4:]
        improved = sum(
            any(r["kind"] == "revise" and r["before"] > r["after"] for r in p["steps"]) for p in projects
        )
        stopped = sum(status(p) == "abandoned" for p in projects)
        missed = sum(any(r["kind"] == "draft" and r["before"] == r["after"] for r in p["steps"]) for p in projects)
        return min(18, 6 * improved) - 5 * stopped - 2 * missed

    def offer(self, kind, action, need, *, project=None, source=None):
        cost = COST[action]
        if cost > self.remaining or self.h.blocked(kind):
            return
        opportunity = chance(self.seed, self.today, kind, action)
        practice = self.experience(kind)
        if self.season == "near":
            need += {"rest": 5, "finish": 8, "keep": 6, "idea": -6}.get(action, 0)
        score = opportunity + practice + need - 4 * cost
        basis = source["type"] if source else project["steps"][-1]["kind"] if project else ""
        self.pool.append(([kind, action, opportunity, practice, need, cost, score, basis], project, source))

    def sources(self):
        # 已完成的练习有持久的版本与进度。最近消息、模型稿、私人作品与搭档接句都不在候选中。
        for key, work in LIBRARY.items():
            for page in range(self.h.progress(key), 0, -1):
                yield dict(type="practice", name=key, page=page, seal=work.version), 10
        for n in range(self.h.exercises(), max(0, self.h.exercises() - 3), -1):
            yield exercise(n * 3 - 1), 5
        if self.s.links:
            known = {p["kind"] for p in self.recent if selected(p) and status(p) == "finished"}
            for p in reversed(self.s.portfolio.public()):
                if state(p) in ("paused", "abandoned") or find_step(p, "join"):
                    continue
                if row := find_step(p, "draft", "observe", "keep"):
                    ref = reference(p, row, "project")
                    original, page, note = self.s.portfolio._origin(p)
                    # 搭档交来的陌生题材，或三种练习都试过后翻回的内置作品。
                    if (self.learn and (not original.get("origin") or len(known) == len(crafts.KINDS))
                            and self.s.reading.available(original) and figures.notice(crafts.phrasing(page))):
                        yield dict(ref, phrases=note["page"]), 27
                    else:
                        yield ref, 13
        for p in reversed(self.recent):
            if status(p) == "abandoned" or self.h.bases[p["id"]][0][1].depth >= MAX_SOURCE_DEPTH:
                continue
            number = selected(p)
            if number or find_step(p, "compare"):
                choice = find_step(p, "keep" if number else "compare")
                row = versions(p)[(number or len(versions(p))) - 1]
                if p["steps"].index(choice) > p["steps"].index(row):
                    carried = number and self.learn and figures.transfer(row["artifact"], p["steps"][0].get("figure"))
                    yield reference(p, row, picked=choice), 31 if carried else 23

    def ideas(self):
        if len(self.h.index) >= MAX_INSPECTION_TRACKS:
            return
        if sum(status(p) in ("interested", "active") for p in self.live) >= 2 or any(
            self.gap(p["steps"][0]) < 12 for p in self.live
        ):
            return
        # 先做过一次独立练习再把这种办法迁回书房。没有日常记录时不凭空给空书架补作品。
        if not self.h.index and not (self.h.exercises() or any(self.h.progress(k) for k in LIBRARY)):
            return
        occupied = self.h.retired | {root_key(p["steps"][0]["source"]) for p in self.h.index.values()}
        specimens = []
        for source, weight in self.sources():
            if root_key(source) in occupied:
                continue
            basis = self.h._resolve(source)
            if basis and basis.visible:
                specimens.append((source, basis, weight))
        for kind in crafts.KINDS:
            if self.h.blocked(kind) or any(
                p["kind"] == kind and status(p) in ("interested", "active") for p in self.live
            ):
                continue
            options = []
            for source, basis, base in specimens:
                if kind == basis.kind:
                    continue
                p = basis.pattern
                # 同一材料可有多种用途。长短反差、重复、空位分别适合动机、纹样和留白。
                fit = {
                    "melody": max(p) - min(p),
                    "weave": len(p) - len(set(p)),
                    "nonogram": p.count(0) * 2 + len(set(p)),
                }[kind]
                options.append((base + min(7, fit), source))
            if options:
                value, source = max(options, key=lambda pair: pair[0])
                novelty = 6 if not any(p["kind"] == kind for p in self.recent) else 0
                self.offer(kind, "idea", 12 + value + novelty, source=source)

    def previous_method(self, p, work):
        if not self.learn:
            return None
        matches = []
        for previous in reversed(self.recent):
            if (
                previous["kind"] != p["kind"]
                or previous["steps"][0]["at"] >= p["steps"][0]["at"]
                or status(previous) == "abandoned"
                or not selected(previous)
            ):
                continue
            # 收藏的版本可以更不规整。曾亲手改善过的办法仍然能在别处再试。
            for row in versions(previous):
                if (row["kind"] != "revise" or row["after"] >= row["before"]
                        or row["technique"] not in (crafts.TECHNIQUES[p["kind"]], crafts.ALTERNATIVES[p["kind"]])):
                    continue
                # 更接近本次难点、上一次确实减少过问题的做法优先。
                distance = abs(crafts.measure(work) - row["before"])
                gain = row["before"] - row["after"]
                matches.append((gain - distance, previous, row))
        if matches:
            _, prior, sample = max(matches, key=lambda entry: entry[0])
            return reference(prior, sample), sample["technique"]

    def return_to(self, last):
        # 只用搁置以后真正做完的数题。题目里的相同数字是重开的由头，不代表两者有因果关系。
        earliest = last["exercises"]
        latest = self.h.exercises()
        for n in range(latest, max(earliest, latest - 4), -1):
            note = project_step("learn", n * 3 - 1)["note"]
            if grouping(note, last["anchor"]):
                return exercise(n * 3 - 1)

    def continue_project(self, p):
        last = p["steps"][-1]
        s = status(p)
        gap = self.gap(last)
        if gap < 1 or s in ("finished", "abandoned"):
            return
        kind = p["kind"]
        pieces = versions(p)
        if len(p["steps"]) >= MAX_STEPS - 1:
            self.offer(kind, "finish" if selected(p) else "abandon", 80, project=p)
            return
        if s == "shelved":
            active = sum(status(other) in ("active", "interested") for other in self.live)
            if gap >= 10 and (source := self.return_to(last)):
                if active < 2:
                    self.offer(kind, "rediscover", 65, project=p, source=source)
            elif gap >= 40:
                self.offer(kind, "abandon", 30 + min(gap // 2, 35), project=p)
            return
        need = min(gap, 25)
        if last.get("reprise"):
            follow = {"rediscover": "revise", "revise": "compare", "compare": "keep"}[last["kind"]]
            if gap >= 2:
                self.offer(kind, follow, 43 + need, project=p)
            return
        if not pieces:
            if gap >= 2:
                self.offer(kind, "draft", 40 + need, project=p)
            return
        if selected(p):
            if gap >= 5 and self.gap(p["steps"][0]) >= 20:
                self.offer(kind, "finish", 40 + need, project=p)
            return
        latest = pieces[-1]
        if latest["kind"] == "revise" and last is latest:
            if gap >= 2:
                self.offer(kind, "compare", 44 + need, project=p)
            return
        compared = find_step(p, "compare")
        figure = p["steps"][0].get("figure")
        lost = bool(figure and not figures.retained(latest["artifact"], figure))
        if gap >= 4 and len(pieces) < 3 and (not compared or latest["after"] > 0 or lost):
            self.offer(kind, "revise", (39 if lost else 22 if compared else 36) + need, project=p)
        if gap >= 3 and compared:
            self.offer(kind, "keep", 36 + need, project=p)
            if len(pieces) >= 3 and lost and not figures.retained(pieces[-2]["artifact"], figure):
                self.offer(kind, "abandon", 37 + need, project=p)
        if (
            gap >= 4
            and not find_step(p, "shelf")
            and latest["after"] > 0
            and sum(status(t) == "shelved" for t in self.live) < 3
        ):
            stalled = compared and latest["before"] <= latest["after"]
            self.offer(kind, "shelf", (34 if stalled else 12) + need, project=p)

    def advance(self, *, spare, joint_only=False):
        h, data = self.h, self.data
        if not (budget := allowance(h, self.energy, spare=spare)):
            return False
        recent, self.remaining = budget
        self.seed = data.get("seed") or uuid4().hex
        if not joint_only:
            self.ideas()
            interests.old_work(self)
        for p in self.live:
            if not joint_only:
                self.continue_project(p)
            h.duets.propose(self, p)
        if not self.pool:
            return False
        self.offer("", "rest", 15 + max(0, (75 - self.energy) // 2))
        index = max(range(len(self.pool)), key=lambda i: self.pool[i][0][6])
        # 只有同样值得做的两种开题机会，才借最近的猜想选一边。不能盖过休息、反馈或更有把握的事。
        best = self.pool[index][0]
        if self.learn and best[1] == "idea":
            ties = [i for i, (c, _, _) in enumerate(self.pool) if c[1] == "idea" and c[6] == best[6]]
            if len(ties) > 1:
                from .self_image import next_trial
                trial = next_trial(self.s, self.now)
                other = next((i for i in ties if aesthetics.THEME[self.pool[i][0][0]] == trial), index)
                self.pool[index], self.pool[other] = self.pool[other], self.pool[index]
        choice, project, source = self.pool[index]
        kind, action, _, _, _, spent = choice[:6]
        data.update(seed=self.seed, tried=self.today)
        h.dirty = True
        if "trace" in data:
            # 只有隔离实验显式设过种子才记录对照，不写材料、回复、模型、身份或设备信息。
            key = project["key"] if project else track_key(self.today, kind) if kind else ""
            data["trace"] = data["trace"][-399:] + [
                [self.today, self.energy, spent, index, key, [v[0] for v in self.pool]]
            ]
        if action == "rest":
            return False
        self.perform(kind, action, project, source)
        data["budget"] = recent + [(self.today, spent)]
        return True

    def perform(self, kind, action, p, source):
        h = self.h
        if action.startswith("duet_"):
            h.duets.perform(p, action)
            return
        metric = crafts.METRICS[kind]
        if action == "idea":
            basis = h.resolve(source)
            p = dict(id=uuid4().hex, key=track_key(self.today, kind), kind=kind, paused=False, steps=[])
            figure = None
            if "phrases" in source:
                figure = figures.notice(basis.pattern)
            elif self.learn and source["type"] == "piece" and "choice" in source:
                prior = h.index[source["id"]]
                row = prior["steps"][source["step"] - 1]
                if selected(prior) == row["version"]:
                    figure = figures.transfer(row["artifact"], prior["steps"][0].get("figure"))
            reason = (figures.purpose(kind, figure, basis.kind if basis.key else "") if figure
                      else motivator(source, basis, kind))
            h.record(p, "idea", reason, source=source, goal=aesthetics.goal(kind, basis.pattern),
                     study="move" if basis.key else "try", **({"figure": figure} if figure else {}))
            self.data["tracks"].append(p)
            return
        pieces = versions(p)
        figure = p["steps"][0].get("figure")
        back = p["steps"][-1].get("reprise")
        if action == "draft":
            pattern = h.bases[p["id"]][0][1].pattern
            first = crafts.draft(kind, pattern)
            note = {
                "melody": "写下八小节，开头那组音在后面又回来了一次。",
                "weave": "把小块花纹左右、上下各翻了一遍。",
                "nonogram": "先排黑格，再只看两边的提示从头推一遍，能还原原图。",
            }[kind]
            if figure:
                first, note = figures.arrange(first, figure)
            before, technique, facts = None, "", {}
            if crafts.measure(first) and (lesson := self.previous_method(p, first)):
                previous, technique = lesson
                tested = crafts.revise(first, single=True, technique=technique)
                before = crafts.measure(first)
                # 初稿先保留自己的问题。即使旧办法能让它更规整，也要分清是否弄丢了刚试出的长短。
                if figure and figures.mark(tested) != figures.mark(first):
                    note += f"也试过{technique}，可是那三下跟着变了。我把它改了回来。"
                elif crafts.measure(tested) < before:
                    first = tested
                    note += f"沿用了之前试过的办法，{technique}。{metric}从 {before} 处变成 {crafts.measure(first)} 处。"
                else:
                    note += f"上次的办法是{technique}。这回试了没能减少{metric}，初稿留着原样。"
                facts["source"] = previous
            h.record(
                p,
                action,
                note,
                artifact=first,
                version=1,
                technique=technique,
                before=before,
                after=crafts.measure(first),
                **facts,
            )
        elif action == "revise":
            if back:
                interests.rewrite(h, p, back)
                return
            last = pieces[-1]
            if regained := figures.recover([r["artifact"] for r in pieces], figure):
                edited, note = regained
                h.record(p, action, "从第二稿再试一次，先把最初的长短找回来。" + note,
                         artifact=edited, version=3, before=last["after"], after=crafts.measure(edited),
                         technique="按最初的长短重排")
                return
            group = (find_step(p, "rediscover") or {}).get("group", 0)
            edited, technique = crafts.second_look(last["artifact"], last.get("technique"), group)
            if not technique or edited == last["artifact"]:
                h.record(p, "keep", "再改没有得到不同的稿子，留住原来这一版。", number=last["version"])
                return
            how = ""
            if group:
                unit = "小节" if kind == "melody" else "格"
                how = (
                    f"每 {group} {unit}一组，"
                    if technique == crafts.ALTERNATIVES[kind]
                    else "分组改不动，我换了个办法。"
                )
            h.record(
                p,
                action,
                f"从第 {last['version']} 稿出发。{how}试试{technique}。",
                artifact=edited,
                version=last["version"] + 1,
                technique=technique,
                before=last["after"],
                after=crafts.measure(edited),
            )
        elif action == "compare":
            last = pieces[-1]
            a, b = last["before"], last["after"]
            note = (f"{metric}从 {a} 处减到 {b} 处。" if b < a else
                    f"{metric}从 {a} 处增到 {b} 处。" if b > a else f"两稿的{metric}都是 {a} 处，没能再减。")
            if back:
                note = f"把原来的第 {back['number']} 稿和第 {last['version']} 稿放在一起看。" + note
            if figure:
                base = pieces[back["number"] - 1] if back else pieces[-2]
                note += figures.compare(figure, base["artifact"], last["artifact"])
            h.record(p, action, note, before=a, after=b, technique=last["technique"], **({"reprise": back} if back else {}))
        elif action == "keep":
            target = p["steps"][0].get("goal", 0)
            works = [r["artifact"] for r in pieces]
            judged = aesthetics.choose(works, target)
            fields, lead = {}, ""
            if (not target and self.learn
                    and (hint := self.s.reading.inspiration(aesthetics.THEME[kind]))):
                direction, ref = hint
                other = aesthetics.choose(works, target, hint=direction)
                # 真正改变选择才增加依赖。读到的结构不等于搭档对这份稿子的态度。
                if other.index != judged.index:
                    judged = other
                    fields["source"] = ref
                    lead = {"melody": "那一页的转折让我想再听听这里的起伏。",
                            "weave": "想到重读时留白的地方，想给眼睛也留一点空。",
                            "nonogram": "想到开头就把事情点明的写法，想先给一个落笔的地方。"}[kind]
            number = judged.index + 1
            if back and number == back["number"]:
                lead = "这次也还是想留原来那一稿。" + lead
            elif back and number == len(pieces):
                lead = "我想改选这次重做的。" + lead
            h.record(p, action, f"我留下第 {number} 稿。{lead}{judged.reason}", number=number,
                     lean=judged.lean, protected=judged.protected, **fields)
        elif action == "finish":
            offer = keepsakes.invitation(p) if h.corner.enabled else ""
            h.record(p, action, f"第 {selected(p)} 稿收好了，之前的做法也留着。", **({"offer": offer} if offer else {}))
        elif action == "shelf":
            last = pieces[-1]
            anchor = 8 if kind == "melody" else len(last["artifact"]["rows"])
            h.record(
                p,
                action,
                f"还有 {last['after']} 处{metric}。先放一放，想换个办法。",
                anchor=anchor,
                exercises=h.exercises(),
            )
        elif action == "rediscover":
            if source is None:
                interests.turn_back(h, p)
                return
            anchor = p["steps"][-1]["anchor"]
            group = grouping(h.resolve(source).text, anchor)
            unit = "小节" if kind == "melody" else "格"
            h.record(
                p,
                action,
                f"新题里的 {anchor} 和 {group} 让我想到，那 {anchor} {unit}也能分成 "
                f"{anchor // group} 组。我想按每 {group} {unit}一组再看看。",
                source=source,
                group=group,
            )
        elif action == "abandon":
            repeated = figure and len(pieces) >= 3 and all(
                not figures.retained(r["artifact"], figure) for r in pieces[-2:])
            note = ("改了两回，那三下的长短都没排好。我想试点别的了。" if repeated else
                    "放了一阵，还是不想接着改了。就停在已经做过的地方。")
            h.record(p, action, note)
