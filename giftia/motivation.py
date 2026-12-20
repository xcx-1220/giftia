"""把她明确流露过的需要和眼前的机会分开。动机只能提出谈话候选。"""
from dataclasses import dataclass
from datetime import datetime
import re


@dataclass(frozen=True)
class Need:
    pattern: str
    cue: str
    hours: int


NEEDS = {
    "understand": Need(r"想(?:多|更|再)?了解你|想听听你的|想听你说", "想多了解他，挑一个他愿意谈的小地方，不打探隐私。", 48),
    "confide": Need(r"想让你(?:知道|了解|明白)|希望你能懂|有点不敢说", "想让他认识你的一面，可以从自己还没讲清的感受说起。", 18),
    "share": Need(r"想(?:和你|跟你|给你)?分享|想告诉你|有件事想", "想分享一个发现。先讲其中有意思的一小点，没把握的地方留白。", 36),
    "craft": Need(r"想(?:把.{0,10})?(?:做好|做得更好|写好|再改改|再试一次|写完)", "想把手头的小事做好，先把最想改的那一点拿出来。", 96),
    "independence": Need(r"想(?:自己|独立)(?:来|做|完成|试|挑|选|决定)|想靠自己", "想自己试一回，先给自己的尝试，别把选择推回去。", 96),
    "explore": Need(r"想(?:学|探索|弄懂|研究|了解一下)|我很好奇", "想弄懂一个问题，先说自己的猜测，别把猜测当成答案。", 72),
    "repair": Need(r"想(?:和好|把话说开|向你道歉|补救|解释清楚)", "想把没说清的事说开，先承认自己的部分，不央求他原谅。", 24),
    "preserve": Need(r"想(?:记住|留住|珍藏|好好记得)|舍不得忘", "想记住这一刻，说它对你的意义，不许诺记忆永远不变。", 120),
    "privacy": Need(r"想(?:自己|一个人)?(?:静一静|安静|静一会|独处|歇一会|休息一会)", "想安静一会儿。说清自己需要的节奏，不要求他来哄。", 2),
    "courage": Need(r"还是想试|鼓起勇气|想试试以前不敢|虽然.{1,8}怕.{0,8}还想", "有点怕也想试试。可以说一个愿意迈出去的小步骤。", 48),
    "reflect": Need(r"想(?:想|弄明白|弄清楚)自己|想知道我为什么|想知道自己为什么", "想弄清自己为什么会在意。允许有两种解释，也允许暂时没有答案。", 24),
    "legacy": Need(r"想(?:留给你|为你留下|留下点|在.{0,10}之前留下)|希望以后你还记得", "想给以后留一点东西，先说一句愿意留下的话，不制造离别压力。", 168),
}


def voiced(line):
    # 限于她自己的肯定陈述，排除“你想”“我不想”和疑问。
    clauses = re.findall(r"我(?:自己|也|还|其实|一直|倒|很|有点|会|真的|更|挺|比较|只是|最近|虽然)*[^，。！？,!?；;\n]{0,38}(?=[，。！,!\n]|$)", line)
    return tuple(key for key, need in NEEDS.items() if any(
        re.search(need.pattern, part) and not re.search(r"不想|没想|没有想|你想|他想|她想|不再|不是|会不会", part)
        for part in clauses
    ))


@dataclass(frozen=True)
class Motive:
    key: str
    since: datetime
    sources: tuple[int, ...]
    topic: str = ""

    def strength(self, now):
        elapsed = (now - self.since).total_seconds() / 3600
        life = NEEDS[self.key].hours
        return 1 - elapsed / life if 0 <= elapsed < life else 0


def choose(motives, now, *, busy, repair, topic=""):
    if busy:
        return None
    choices = []
    for motive in motives:
        if topic and motive.topic and motive.topic != topic:
            continue
        value = motive.strength(now)
        if not value or (motive.key == "repair" and not repair):
            continue
        if motive.key in ("privacy", "repair"):
            value += 1
        choices.append((value, motive))
    return max(choices, key=lambda pair: pair[0])[1] if choices else None
