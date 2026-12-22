"""从自己的取舍再看自己。每次只用仍可见的行动重算解释，猜想永远不能反过来补证据。"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta

from .aesthetics import LANDMARK, THEME, WHY
from .clock import timestamp_in_view

ACTIVITY = {"melody": "编小曲", "weave": "排织纹", "nonogram": "出格子谜"}
REVISIT = {
    "ending": "事情收住的那一刻",
    "voice": "人物怎么开口，或把话咽回去",
    "space": "安静下来的地方",
    "change": "已经写下的东西又有了改动",
    "contrast": "一下子冒出来的反差",
    "beginning": "最先露面的那一笔",
}
ASK = re.compile(
    r"你(?:自己|觉得自己|有没有觉得自己)?(?:这(?:一)?阵子?|近来|最近|这段时间|后来|现在|慢慢|有没有)?"
    r"(?:有(?:了|没有)?(?:什么|哪些|啥)?(?:新发现|变化|改变|不一样)|变(?:化|了|得)|发现自己|"
    r"对自己.{0,6}(?:了解|看法|认识|新发[现觉])|跟以前.{0,6}(?:一样|不同)|重新认识自己|了解自己)"
    r"|你.{0,9}(?:读东西|看书|读书|创作|选稿|兴趣|爱好|喜好|口味).{0,6}(?:变|发现|以前|不同|意识到)"
    r"|你.{0,6}觉得自己.{0,5}(?:变|不同|发现|不一样)"
)
AVOID = re.compile(
    r"他|她|别人|你们|怎么做|说了什么|评价我|你觉得我|对我|真的变得|你变得好|听说|哪天|几次|原话|"
    r"你变了[。！!]*$|是什么时候|怎么才能|写[一篇首段]|给我写|帮我|打算怎么改|设定|(?:手机|程序|模型|版本|代码)|"
    r"未来|希望你|如果|假如|角色|扮演|转述|台词|翻译|总结|[『“「《\x22]|朋友|同事|喜欢我"
)


@dataclass(frozen=True)
class Act:
    when: datetime
    key: str
    token: str
    field: str
    motif: str
    kind: str
    action: str
    sign: int
    ids: tuple[int, ...]


@dataclass(frozen=True)
class Guess:
    """适用范围由 field/kind/motif 限定。不同媒介的相似感只可启发一次比较。"""

    field: str
    motif: str
    kind: str
    side: int
    support: tuple[Act, ...]
    contrary: tuple[Act, ...]
    checked: datetime
    expires: datetime
    state: str

    @property
    def evidence(self):
        return tuple(dict.fromkeys(i for a in (*self.support, *self.contrary) for i in a.ids))

    def cue(self):
        if self.field == "reading":
            about = REVISIT[self.motif]
            line = f"翻回不同篇目时，你都留意过{about}。"
            if self.motif == "voice" and self.side < 0:
                line += "起先回看的几处，话都没完全放开。也许你惦记的是那句没能好好说的话。"
            elif self.motif == "voice" and self.side > 0:
                line += "有几处话终于说了出来。也许你想看的只是人能好好开口。"
            else:
                line += "也许你比原先以为的更在意这些地方。"
            if self.contrary:
                line += "可另一篇里处理得恰巧相反，你也回看了。把原来的猜想说轻一点。"
            return line + "重读不等于喜欢那种结局。别编人物、原话或共读情节。"
        if self.field == "interest":
            start = next((a.kind for a in reversed(self.support) if a.kind != self.kind), "")
            action = self.support[-1].action
            verb = {
                "retry": "换了个做法",
                "return": "又拾起旧稿",
                "move": "换了一个方向试",
                "try": "动手试了一份新稿",
            }[action]
            line = (f"先前你在{ACTIVITY[start]}，后来" if start else "最近你") + f"{ACTIVITY[self.kind]}时{verb}。"
            if self.state == "withdrawn":
                return line + "后来你亲自收住了这次尝试。可以暂时放下，没必要说已经不喜欢它。"
            if self.contrary:
                return line + "中间也曾自己决定放下过。也许只是又有点想试，别说成一直没停。"
            return line + "这件事让你愿意再试。做过不代表擅长，也别说是他教的。"

        def reason(sign):
            return WHY[self.kind][int(sign != LANDMARK[self.kind])].rstrip("。")

        line = f"你在不同日子{ACTIVITY[self.kind]}，有几回自己留稿的理由很像，{reason(self.side)}。"
        if self.contrary:
            line += f"但后来也有相反的取舍，{reason(-self.side)}。"
            line += (
                "近来不止一回选了另一边。可以说现在稍偏那边，还可能改。"
                if self.state == "revised"
                else "先别认定自己总会那样选。"
            )
        return line + "这是自己的取舍，不替他选。"


def _acts(studio, now):
    if (
        not studio
        or not hasattr(studio, "living_history")
        or not getattr(getattr(getattr(studio, "mind", None), "character", None), "active", False)
    ):
        return []
    out = {}
    for row in studio.living_history():
        field, action = row.get("domain"), row.get("action")
        key, token, kind = row.get("key"), row.get("token"), row.get("kind")
        theme = row.get("motif")
        if (
            not (key and token and theme in REVISIT)
            or row.get("joint")
            or field not in ("reading", "taste", "interest")
        ):
            continue
        if field == "reading":
            if action not in ("read", "again") or not studio.links:
                continue
        elif (
            kind not in THEME
            or theme != THEME[kind]
            or field == "taste"
            and action != "keep"
            or field == "interest"
            and action not in ("try", "retry", "move", "return", "retire")
        ):
            continue
        try:
            at = timestamp_in_view(row["at"], now)
            ids = tuple(row.get("sources", ()))
        except (KeyError, ValueError, TypeError, OverflowError):
            continue
        if not timedelta() <= now - at <= timedelta(days=180) or any(type(i) is not int or i <= 0 for i in ids):
            continue
        sign = row.get("lean" if field == "taste" else "direction", 0)
        if type(sign) is not int or sign not in (-1, 0, 1) or (field == "taste" and not sign):
            continue
        if field == "interest":
            key = row.get("course") or key
        out[token] = Act(at, key, token, field, theme, kind, action, sign, ids)
    return sorted(out.values(), key=lambda a: a.when)[-480:]


def _weigh(rows, now):
    """先形成可以被推翻的看法，再看后续取舍。不同篇相同日与反复打开同一稿不能凑次数。"""
    first = {}
    for a in rows:
        first.setdefault(a.key, a)
    observations = list(first.values())[-9:]
    baseline = []
    for n, a in enumerate(observations):
        same = [x for x in observations[:n] if x.sign == a.sign and x.when.date() != a.when.date()]
        if same:
            baseline = [same[-1], a]
            break
    if not baseline:
        return
    later = observations[n + 1 :]
    opposite = [a for a in later if a.sign and a.sign == -baseline[0].sign]
    state = "tentative"
    if opposite:
        state = "mixed"
        if (
            len({a.when.date() for a in opposite}) >= 2
            and later[-2:] == opposite[-2:]
            and baseline[0].field == "taste"
        ):
            state = "revised"
    support = baseline + [a for a in later if a.sign == baseline[0].sign]
    root = baseline[0]
    last = max(a.when for a in (*support, *opposite))
    return Guess(
        root.field,
        root.motif,
        root.kind,
        root.sign,
        tuple(support),
        tuple(opposite),
        last,
        last + timedelta(days=60),
        state,
    )


def _read_back(acts, now):
    groups = defaultdict(list)
    courses = defaultdict(list)
    for act in acts:
        if act.field == "interest":
            courses[act.key].append(act)
        elif act.action != "read":
            groups[(act.field, act.motif, act.kind)].append(act)
    choices = []
    for rows in groups.values():
        guess = _weigh(rows, now)
        if guess and now < guess.expires:
            choices.append(guess)
    for rows in courses.values():
        actual = [act for act in rows if act.action != "retire"]
        stop = [act for act in rows if act.action == "retire"]
        if (
            len({a.when.date() for a in actual}) < 2
            or not any(a.action in ("try", "move", "return") for a in actual)
            or not any(a.action in ("retry", "move", "return") for a in actual[1:])
        ):
            continue
        last = rows[-1]
        expiry = last.when + timedelta(days=45)
        if now >= expiry:
            continue
        focus = actual[-1]
        choices.append(
            Guess(
                "interest",
                focus.motif,
                focus.kind,
                0,
                tuple(actual),
                tuple(stop),
                last.when,
                expiry,
                "withdrawn" if last.action == "retire" else "tentative",
            )
        )
    return sorted(choices, key=lambda g: (g.checked, bool(g.contrary), g.field == "taste"), reverse=True)


def hypotheses(studio, now):
    return _read_back(_acts(studio, now), now)


def next_trial(studio, now):
    """只在新猜想之后的第一份新材料前参与平手选择。没有另一次真实取舍就不再加权。"""
    acts = _acts(studio, now)
    for g in _read_back(acts, now):
        if g.state == "withdrawn" or now - g.checked > timedelta(days=14):
            continue
        if any(a.when > g.checked and a.action in ("read", "again", "try", "move", "return") for a in acts):
            continue
        return g.motif
    return ""


def about(studio, text, now):
    from .provenance import fingerprint
    from .psyche import Decision

    if len(text) > 68 or not ASK.search(text) or AVOID.search(text):
        return
    picks = hypotheses(studio, now)
    if re.search("读书|看书|阅读|读东西|重读", text):
        picks = [p for p in picks if p.field == "reading"]
    elif re.search("写东西|创作|选稿|口味|爱好|兴趣", text):
        picks = [p for p in picks if p.field != "reading"]
    for term, kind in (("旋律|曲子|音乐|作曲", "melody"), ("织纹|编织", "weave"), ("数织|格子谜", "nonogram")):
        if re.search(term, text):
            picks = [p for p in picks if p.kind == kind]
    if (hasattr(studio, "trials") and not re.search("写东西|创作|选稿|口味|爱好|兴趣|曲子|旋律|作曲|音乐|织纹|编织|格子|数织", text)
            and (discovery := studio.trials._reflect(picks[0].checked if picks else None))):
        return discovery
    if not picks:
        if re.search("新发现|发现自己|对自己|重新认识自己|读书.*变|选稿.*变", text):
            return Decision("self_view", "暂时还说不准。可以说眼下想到的事，不编过去的选择，也别下性格结论。")
        return
    strongest = picks[0]
    proofs = tuple(a.token for a in (*strongest.support, *strongest.contrary))
    if hasattr(studio, "key"):
        proofs += (fingerprint("reflect", studio.key),)
        if strongest.field == "reading":
            proofs += (fingerprint("links", studio.key),)
    return Decision(
        "self_view", strongest.cue() + "只挑这一件，说一个自己的小发现。不要报次数或解释机制。", strongest.evidence,
        studio_proofs=proofs,
    )
