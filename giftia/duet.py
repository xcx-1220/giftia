"""把搭档点选的真实小节或横行留在一条可撤回的支线上。

她自己的版本、收藏、学过的方法不被覆盖。合稿经单独授权和跨日制作，
不反过来作为她独自练习的材料。撤回时移走这条支线及其上的整份心意。
"""

from __future__ import annotations

import re
from copy import deepcopy
from datetime import timedelta

from . import aesthetics, crafts
from .hobbies import period, status, versions
from .life_journal import parse_time
from .provenance import fingerprint
from .psyche import Decision

MAX_PENDING = 4
WINDOW = timedelta(days=30)
LABELS = {"make": "一起试的一稿", "decide": "放在一起看", "give": "留给你的心意", "stop": "停在这里"}
STATE = {
    "waiting": ("等她有空试试", "这次只约好保留选中的地方。还没有可看的新稿。"),
    "tried": ("有一份试稿", "想隔一天再比对，还没有选定。"),
    "chosen": ("已经比过了", "两个人试的这一稿和原稿都在这里。"),
    "expired": ("这次先到这里", "这次已经过了三十天，暂不再动笔。"),
    "stopped": ("先收起来", "保留这次尝试，不再往下改。"),
}
_SUBJECTS = {
    "melody": r"曲子|小曲|乐曲|旋律|小节",
    "weave": r"毛线|编织|织纹|花纹",
    "nonogram": r"数织|格子谜|填格题",
}
_DUET = re.compile(
    r"合稿|一起试的.{0,6}稿|共同创作|共创|"
    r"(?:合写的|合编的|一起改的|共同改的|我选的|我挑的).{0,6}(?:小曲|曲子|织纹|数织|旋律)|"
    r"我们(?:俩|一起|上次|之前|合|改|写|挑|留|做|的|编|织|过){0,5}(?:小曲|曲子|织纹|数织|旋律)|"
    r"(?:书房|留给我|给我的|你留的|一起.{0,6}做|桌上).{0,10}(?:心意|纪念|小礼物)"
)
_SKIP = re.compile(
    r"帮我|教我|替我|代码|翻译|推荐|写一[首份篇段]|制作一个|如果|假如|假设|举例|"
    r"版权|稿费|著作权|合同|署名|什么是共同创作|共同创作(?:是什么|的定义)|"
    r"暂停|停下|恢复|关闭|取消|撤[回销]|删除|移除|放弃|算了|别再|不想|不要|不用|[「」“”]"
)
_ASK = re.compile(r"你|最近|进度|哪|第|还有|了吗|吗|呢|怎样|怎么样|之后|完了|想看看|想听听|什么|[？?]")


def requested(text):
    return bool(_DUET.search(text) and _ASK.search(text) and not _SKIP.search(text))


def row_of(branch, kind):
    return next((r for r in branch["steps"] if r["kind"] == kind), None)


class Duets:
    def __init__(self, hobbies):
        self.h, self.s = hobbies, hobbies.s
        self.now = self.h.now

    @property
    def enabled(self):
        return self.h.available and not self.h.blocked("duet")

    def active(self, p):
        return (
            self.enabled
            and status(p) in ("active", "finished")
            and self.h.disclose(p)
            and (not p.get("duetV1") or parse_time(p["duetV1"]["at"], self.now) <= self.now)
        )

    def until(self, branch):
        return parse_time(branch["at"], self.now) + WINDOW

    def remaining(self, p):
        b = p.get("duetV1")
        if not b or status(p) == "abandoned" or self.now >= self.until(b):
            return ""
        last = b["steps"][-1] if b["steps"] else b
        kind = last.get("kind")
        if kind == "decide" and last["favorite"] != "joint":
            return ""
        return {None: "duet_make", "make": "duet_decide", "decide": "duet_give"}.get(kind, "")

    def pending(self, p):
        return self.remaining(p) if p.get("duetV1") and self.active(p) else ""

    def occupied(self):
        # 暂停留着原选择，恢复时不能挤出第五个进行中的项目。过期或撤回才释放这个位置。
        return sum(bool(self.remaining(p)) for p in self.h.index.values())

    def can_start(self, p, pending=None):
        if pending is None:
            pending = self.occupied()
        return bool(not p.get("duetV1") and self.active(p) and versions(p) and pending < MAX_PENDING)

    def offer_stamp(self, p, branch):
        return fingerprint(
            "duet",
            self.s.key,
            p["id"],
            p["kind"],
            p["key"],
            branch["source"],
            branch["version"],
            branch["spot"],
            branch["at"],
        )

    def signature(self, previous, row):
        return fingerprint("duet-step", previous, {k: v for k, v in row.items() if k != "seal"})

    def validate(self, p):
        """逐稿核对来源。没有原选择，不能还原合稿；比较的依据坏了，只退回试做阶段。"""
        if "duetV1" not in p:
            return
        try:
            b = p["duetV1"]
            drafts, n, spot = versions(p), b["version"], b["spot"]
            if (
                type(n) is not int
                or not 1 <= n <= len(drafts)
                or b["source"] != drafts[n - 1]["seal"]
                or type(spot) is not int
                or not 1 <= spot <= len(crafts.units(drafts[n - 1]["artifact"]))
                or not (offer := parse_time(b["at"], self.now))
                or b["seal"] != self.offer_stamp(p, b)
                or offer < parse_time(drafts[n - 1]["at"], self.now)
                or not isinstance(b["steps"], list)
                or len(b["steps"]) > 3
            ):
                raise ValueError
        except (TypeError, ValueError, KeyError, IndexError, OverflowError):
            p.pop("duetV1", None)
            return
        previous, original, at = b["seal"], drafts[n - 1]["artifact"], offer
        valid = []
        for number, row in enumerate(b["steps"]):
            try:
                if (
                    not isinstance(row, dict)
                    or row.get("kind") not in (("make", "stop"), ("decide",), ("give", "stop"))[number]
                    or row["seal"] != self.signature(previous, row)
                    or not (moment := parse_time(row["at"], self.now))
                    or moment.date() <= at.date()
                    or moment >= offer + WINDOW
                ):
                    break
                if row["kind"] in ("make", "give"):
                    work = row["artifact"]
                    if (
                        not crafts.valid(work, p["kind"])
                        or work == original
                        or crafts.units(work)[spot - 1] != crafts.units(original)[spot - 1]
                        or number == 2
                        and (valid[1]["favorite"] != "joint" or work == valid[0]["artifact"])
                    ):
                        break
                elif row["kind"] == "decide":
                    basis = row["compared"]
                    if (
                        not isinstance(basis, list)
                        or not n <= len(basis) <= len(drafts)
                        or basis != [r["seal"] for r in drafts[: len(basis)]]
                        or row["favorite"] not in ("original", "other", "joint")
                        or type(row["number"]) is not int
                        or not 0 <= row["number"] <= len(basis)
                        or (row["favorite"] == "joint") != (row["number"] == 0)
                        or (row["favorite"] == "original") != (row["number"] == n)
                    ):
                        break
                    if (token := row.get("personal")) and not any(
                        r["kind"] == "keep" and r["seal"] == token for r in p["steps"]
                    ):
                        break
                elif "artifact" in row:
                    break
                valid.append(row)
                previous, at = row["seal"], moment
                if row["kind"] == "stop":
                    break
            except (KeyError, TypeError, IndexError, ValueError, OverflowError):
                break
        b["steps"] = valid

    def change(self, p, payload):
        action = payload["action"]
        fields = {"action", "version", "id"}
        if action == "project_withdraw":
            if set(payload) != fields or not p.get("duetV1"):
                raise ValueError
            del p["duetV1"]
            return
        if (
            action != "project_duet"
            or set(payload) != fields | {"number", "spot", "consent"}
            or payload.get("consent") is not True
            or not self.can_start(p)
        ):
            raise ValueError
        drafts, n, spot = versions(p), payload.get("number"), payload.get("spot")
        if (
            type(n) is not int
            or not 1 <= n <= len(drafts)
            or type(spot) is not int
            or not 1 <= spot <= len(crafts.units(drafts[n - 1]["artifact"]))
        ):
            raise ValueError
        b = {"version": n, "spot": spot, "at": self.now.isoformat(), "source": drafts[n - 1]["seal"], "steps": []}
        b["seal"] = self.offer_stamp(p, b)
        p["duetV1"] = b

    def propose(self, practice, p):
        if not (action := self.pending(p)):
            return
        branch = p["duetV1"]
        prior = branch["steps"][-1] if branch["steps"] else branch
        gap = practice.gap(prior)
        if gap < (2 if action == "duet_give" else 1):
            return
        # 参与是一个新机会，不是一条催促或一个无限预算的立即执行指令。
        desire = {"duet_make": 62, "duet_decide": 54, "duet_give": 32}[action]
        practice.offer(p["kind"], action, desire + min(24, 2 * gap), project=p)

    def record(self, branch, kind, note, **details):
        row = dict(at=self.now.isoformat(), kind=kind, note=note, **details)
        prev = branch["steps"][-1] if branch["steps"] else branch
        row["seal"] = self.signature(prev["seal"], row)
        branch["steps"].append(row)

    def perform(self, p, action):
        b = p["duetV1"]
        kind, n, spot = p["kind"], b["version"], b["spot"]
        name, drafts = crafts.label(kind, spot), versions(p)
        original = drafts[n - 1]["artifact"]
        if action == "duet_make":
            trial = crafts.answer(original, spot)
            if not trial or any(trial[0] == r["artifact"] for r in drafts):
                self.record(b, "stop", f"我想过几种改法，没找到能留住{name}又跟原来不同的。先收到这里。")
                return
            work, note = trial
            self.record(b, "make", f"照你选的，留住第 {n} 稿的{name}。{note}", artifact=work)
            return
        made = b["steps"][0]["artifact"]
        if action == "duet_decide":
            originals = [r["artifact"] for r in drafts]
            aim = p["steps"][0].get("goal", 0)
            own = next((r for r in p["steps"] if r["kind"] == "keep"), {})
            hint = own.get("lean", 0) if own.get("protected") else 0
            choice = aesthetics.choose([*originals, made], aim, hint=hint, joint=True)
            if choice.index == len(originals):
                favorite, number, lead = "joint", 0, "放在一起比过，我更喜欢这份合稿。"
            else:
                number = choice.index + 1
                favorite = "original" if number == n else "other"
                lead = (
                    f"你挑的{name}还在。比过以后，我自己更喜欢原来的第 {number} 稿。"
                    if number != n
                    else f"一起试过以后，我还是更喜欢你挑的第 {n} 稿。"
                )
            self.record(
                b,
                "decide",
                lead + choice.reason,
                favorite=favorite,
                number=number,
                compared=[r["seal"] for r in drafts],
                lean=choice.lean,
                personal=own.get("seal", "") if hint else "",
            )
            return
        if action != "duet_give":
            raise ValueError
        # 在已经挑中的合稿上再做一次真实变奏。不发消息，不声称对方已经看过。
        variation = crafts.answer(made, spot, gift=True)
        if not variation or any(variation[0] == r["artifact"] for r in drafts):
            self.record(b, "stop", f"又试了试，很难照顾到你挑的{name}。这份合稿我想先留原样。")
            return
        work, detail = variation
        title = {"melody": "另一句回答", "weave": "另一边的颜色", "nonogram": "给你的下一格"}[kind]
        note = f"给你留了一份。{name}还是你挑的那样。" + detail
        self.record(b, "give", note, title=title, artifact=work)

    def bias(self, axis):
        if self.s.mind.relationship_context and self.s.mind.character.active:
            return self.s.mind.later.bias(axis)
        return 0

    def shown(self, p):
        """鼓励可以让人早些看到试稿，不能替她选稿。没有公开时也不暗示私下做过什么。"""
        if not p.get("duetV1") or not self.active(p):
            return None
        b = p["duetV1"]
        rows = [r for r in b["steps"] if parse_time(r["at"], self.now) <= self.now]
        if len(rows) == 1 and rows[0]["kind"] == "make" and (self.now >= self.until(b) or self.bias("draft") <= 0):
            rows = []
        return dict(b, steps=rows)

    def phase(self, b):
        if b["steps"] and b["steps"][-1]["kind"] == "stop":
            return "stopped"
        if row_of(b, "decide"):
            return "chosen"
        if self.now >= self.until(b):
            return "expired"
        return "tried" if b["steps"] else "waiting"

    def view(self, p, pending):
        options = []
        can_start = self.can_start(p, pending)
        if can_start:
            options = [{"version": r["version"], "spots": crafts.choices(r["artifact"])} for r in versions(p)]
        view = {"canStart": can_start, "canWithdraw": bool(p.get("duetV1")), "choices": options, "branch": None}
        if not (b := self.shown(p)):
            return view
        current = self.phase(b)
        decision = row_of(b, "decide") or {}
        gift = row_of(b, "give")
        steps = []
        for row in b["steps"]:
            info = {"at": row["at"], "kind": row["kind"], "label": LABELS[row["kind"]], "note": row["note"]}
            if "artifact" in row:
                info.update(artifact=deepcopy(row["artifact"]), metric=crafts.describe(row["artifact"]))
            steps.append(info)
        view["branch"] = {
            "version": b["version"],
            "spot": b["spot"],
            "label": crafts.label(p["kind"], b["spot"]),
            "at": b["at"],
            "until": self.until(b).isoformat(),
            "state": current,
            "status": STATE[current][0],
            "next": STATE[current][1],
            "steps": steps,
            "favorite": decision.get("favorite", ""),
            "favoriteVersion": decision.get("number", 0),
            "keepsake": (
                {
                    "at": gift["at"],
                    "title": gift["title"],
                    "note": gift["note"],
                    "artifact": deepcopy(gift["artifact"]),
                }
                if gift
                else None
            ),
        }
        return view

    def version(self, p):
        if not (b := self.shown(p)):
            return None
        return b["seal"], [r["seal"] for r in b["steps"]], self.phase(b)

    def sources(self, p, branch):
        source = branch["source"]
        if compared := row_of(branch, "decide"):
            source = compared.get("personal") or compared["compared"][-1]
        end = next(i + 1 for i, row in enumerate(p["steps"]) if row["seal"] == source)
        ids = self.h.source_ids(dict(p, steps=p["steps"][:end]))
        if self.phase(branch) == "tried":
            ids = tuple(dict.fromkeys((*ids, *self.s.mind.later.sources("draft"))))
        return ids

    def openings(self, *, with_proof=False):
        """关系只影响主动拿出来的时机。是否认同对方、保留哪一稿，已经在实际比较时决定。"""
        for p in self.h.public():
            if not (b := self.shown(p)) or not b["steps"]:
                continue
            latest = b["steps"][-1]
            if self.now - parse_time(latest["at"], self.now) > timedelta(days=7):
                continue
            axis = ""
            if latest["kind"] == "give":
                question = "一起留下的地方，换一处来呼应它会是什么样？"
                lead = "书房里给他留了一份心意，提到也不用问他有没有看过。"
            elif latest["kind"] == "decide" and latest["favorite"] == "other" and self.bias("opinion") > 0:
                axis = "opinion"
                question = "两个人各想留一稿，是哪一处让我改不了主意？"
                lead = "你愿意提起这次不同的选择。各有偏好，不要求他也认同。"
            elif latest["kind"] == "make" and self.phase(b) == "tried":
                question = "还没定稿，想先说说刚刚试过的这一处吗？"
                lead = "你愿意先把这一处半成品拿出来，别提前认定最后选了它。"
            else:
                continue
            ids = self.sources(p, b)
            if axis:
                ids = tuple(dict.fromkeys((*ids, *self.s.mind.later.sources(axis))))
            cue = f"你们一起试过「{self.h.title(p)}」。{latest['note']}{lead}只谈实际做过的这一处。"
            option = (latest["at"], cue, question, ids)
            yield (*option, latest["seal"]) if with_proof else option

    def history(self, p):
        if not (b := self.shown(p)):
            return
        common = {
            "domain": "duet",
            "key": p["key"],
            "kind": p["kind"],
            "page": 0,
            "version": b["version"],
            "motif": aesthetics.THEME[p["kind"]],
        }
        label = crafts.label(p["kind"], b["spot"])
        yield dict(
            **common,
            at=b["at"],
            action="offer",
            joint=False,
            note=f"搭档选了第 {b['version']} 稿的{label}。",
            direction=0,
            lean=0,
            token=b["seal"],
            sources=self.sources(p, dict(b, steps=[])),
        )
        for i, row in enumerate(b["steps"]):
            prefix = dict(b, steps=b["steps"][: i + 1])
            ids = self.sources(p, prefix if row["kind"] != "make" or len(b["steps"]) == 1 else dict(b, steps=[]))
            lean = row.get("lean", 0)
            yield dict(
                **common,
                joint=True,
                action=row["kind"],
                at=row["at"],
                note=row["note"],
                direction=lean,
                lean=lean,
                token=row["seal"],
                sources=ids,
            )

    def latest(self, p):
        b = self.shown(p)
        if b and b["steps"] and self.phase(b) not in ("expired", "stopped"):
            return b["steps"][-1]
        return None

    def cue(self, text):
        if not self.enabled or not requested(text):
            return None
        kinds = [k for k, pattern in _SUBJECTS.items() if re.search(pattern, text)]
        if any(self.h.blocked(k) for k in kinds):
            return None
        try:
            when = period(text, self.now.date())
        except (ValueError, OverflowError):
            return Decision("project", "这次合稿的具体时间没对上，不借用近况。", missing="period")
        candidates = []
        title = re.findall(r"《([^《》]+)》", text)
        if len(title) > 1:
            return Decision("project", "有几次共同创作，先确认说的是哪份合稿。", missing="ambiguous")
        named = self.h.named(text, title)
        for p in named if title or named else self.h.public():
            if kinds and p["kind"] not in kinds or not (b := self.shown(p)):
                continue
            if when:
                visible = [r for r in [b, *b["steps"]] if when[0] <= parse_time(r["at"], self.now).date() <= when[1]]
                if not visible:
                    continue
                cutoff = visible[-1]["at"]
                b = dict(b, steps=[r for r in b["steps"] if r["at"] <= cutoff])
            if re.search(r"纪念|心意|礼物", text) and not row_of(b, "give"):
                continue
            candidates.append((p, b))
        if not candidates:
            return Decision("project", "没有可核对的这次共创进展。不借用独自做的作品。", missing="work")
        if len(candidates) > 1 and not re.search(r"上次|最近|最新|最后|刚刚|刚才|第一次|最早", text):
            return Decision("project", "手里有好几份。先确认说的是哪一份合稿，不混用稿次。")
        pick = min if re.search(r"最早|第一次", text) else max
        p, b = pick(candidates, key=lambda x: (x[1]["steps"] or [x[1]])[-1]["at"])
        spot = crafts.label(p["kind"], b["spot"])
        fact = f"在书房「{self.h.title(p)}」里，搭档选了第 {b['version']} 稿的{spot}。"
        if not b["steps"]:
            fact += "还没有拿出来的合稿。" if when or self.phase(b) != "expired" else "这一次已过了三十天。"
        else:
            last = b["steps"][-1]
            choice = row_of(b, "decide")
            if choice and not when and re.search(r"喜欢|偏爱|选|意见|看法|为什么|分歧|哪一稿|留下", text):
                last = choice
            fact += f"{last['at'][:10]}，" + last["note"]
        return Decision(
            "project", fact + "分清搭档的选择、自己的偏爱和两个人试过的版本。没有对外发送。", self.sources(p, b),
            studio_proofs=((last if b["steps"] else b)["seal"],)
        )
