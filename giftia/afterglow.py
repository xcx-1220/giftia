"""各种余韵分别衰减。只根据正在重放的当事人事件调整，沉默没有新的证据。"""

from __future__ import annotations

import re
from datetime import timedelta

OTHER = re.compile(
    r"[他她]|朋友|同学|室友|同事|别人|(?:弟|妹|姐|哥|爸|妈){2}|如果|假设|假如|演一下|台词|"
    r"[「『“\x22]|引用|转述|听说|反话|开玩笑|才怪|谁说|你觉得|你是不是|算不上|不是很|请你|帮我"
)
SOMETHING = re.compile(
    r"(?:你|刚才你|我喜欢你|我很喜欢你).{0,13}(?:开头|大跳|节奏|尾音|结尾|尾句|那一?句|用词|比喻|停顿|留白|这段|这两行|织纹|配色|改的|写的|排的|旋律|转折|初稿|草稿)"
)
LIKED = re.compile(
    r"喜欢|很妙|真妙|真(?:的)?好|特别好|好听|好看|好漂亮|好巧|太棒|有点厉害|好有意思|很棒|好厉害|打动我|太美|很动人|很细腻|太贴切|真有意思|好温柔|我被.{0,8}打动"
)
SINCERE = re.compile(
    r"(?:认真|真心|真的|真(?:的)?很|特别|确实|尤其|印象|记得|还在想|因为|最喜欢|好喜欢|那一|那句|很喜欢)"
)
RELUCTANT = re.compile(
    r"不(?:怎么|太|大|很|够|算|算是|是|会|喜欢|觉得|好|见得|好听|满意|想|错吗)|没(?:多|有|怎么|觉得|说)|一般般|有点怪|勉强|客套|奉承|只是安慰|哪里|[?？]|吗$|得了吧|夸别人"
)
RIGHT_NOW = re.compile(
    r"你(?:刚才|终于|这次|这回|现在|这下|才|总算|真的|确实){0,3}(?:听对了|理解对了|听懂了|听明白了|明白我的意思了|弄明白了|说对了)|这(?:次|回|下)(?:总算|终于)?(?:就)?对了|对[，,。 ]*(?:这|那|我就)是?这?个?意思"
)
ARRIVED = re.compile(r"我(?:来啦|来了|回来啦|回来了|赶上了|到了|到啦|来赴约|准时来)|到点啦|来赴约啦")
MISSED = re.compile(
    r"没(?:有)?(?:忘|来|到|赶上)|还没|迟到|来晚|赶不上|不能来|来不了|不来了|不方便|没空|不想|别再|其他|等会儿|改天|取消|临时"
)


def cues(raw, line):
    """当前话的可观察信号，不把解释再写成一段共同历史。"""
    if OTHER.search(raw) or len(raw) > 140 or re.search(r"并非|没说|并不是|[?？]|吗[。！ ]*$", raw):
        return ()
    tags = []
    if SOMETHING.search(line) and LIKED.search(line) and SINCERE.search(line) and not RELUCTANT.search(raw):
        tags.append("认真肯定")
    if RIGHT_NOW.search(line) and not re.search(r"没|不对|并不|还是不|没听|根本|不是|听错", raw):
        tags.append("明确听对")
    if ARRIVED.search(line) and not MISSED.search(raw):
        tags.append("来赴约")
    if re.search(r"这(?:首|篇|一段|一页|段|个开头|幅)|那(?:一句|一拍|几句)|初稿|草稿", raw) and re.search(
        r"我(?:刚|先|试|想|写|留|排|选|编|画|才|改|把)", line
    ):
        tags.append("谈创作")
    return tuple(tags)


def arrived(mind, user, now):
    """明说到场且靠近一个已确认的约定。只有‘回来了’仍不足以解释意图。"""
    if not mind.relationship_context or "来赴约" not in user.tags or not user.topic or user.blocked:
        return
    w = mind.wishes.get(user.topic)
    if (
        w
        and w.status == "agreed"
        and w.confirmed
        and w.due
        and not w.paused
        and timedelta(minutes=-50) <= now - w.due < timedelta(hours=2)
        and user.act in ("", "resume", "accept")
    ):
        return w


def resolve(mind, event, prior):
    """事后解释可消除担心。保留的是做那件事的遗憾，不是对另一个人的评价。"""
    if not (prior and event.encounter.explanation and mind.relationship_context):
        return
    item = mind.growth.reflections.get(prior.cause)
    if not item or not item.resolved or item.settled != event.at or item.at != prior.at:
        return
    from .psyche import HALF_LIFE

    left = 0.65 * prior.strength(event.at, HALF_LIFE["失落"])
    if left > 0.12:
        mind.feel("遗憾", event.at, item.sources, item.topic, left)


def settle(mind, wish, event, *, completed=False):
    """知道事情在继续，收回对它的落空判断。和别的事有关的担忧不动。"""
    for key in ("失落", "担心", "期待", "遗憾"):
        if key in mind.emotions and mind.emotions[key].cause == wish.topic:
            mind.emotions.pop(key)
    if wish.confirmed:
        mind.growth.reflections.pop(wish.topic, None)
        if not completed:
            mind.feel("安心", event.at, wish.sources, wish.topic, 0.64)


def response(mind, event):
    """只在这一对消息成功交付后重放，羞涩退得快，下一次动笔时可能还留一点把握。"""
    if not mind.relationship_context:
        return
    u, prev = event.user, mind.recent(event.at)
    if "认真肯定" in u.tags and not (u.pressure or u.hurt or u.act or u.quiet):
        mind.feel("愉悦", event.at, event.sources, "被认可", 0.74)
        mind.feel("羞涩", event.at, event.sources, "被认可", 0.56)
        if (
            prev
            and event.at - prev.at <= timedelta(minutes=30)
            and prev.sources[-1] + 1 == event.sources[0]
            and "draft" in prev.encounter.tried
        ):
            mind.feel("自豪", event.at, prev.sources + event.sources, "分享初稿", 0.64)
    if (u.hurt or "理解错了" in u.tags) and event.own.apologize and not u.pressure:
        mind.feel("顾虑", event.at, event.sources, "误解", 0.55)
    if u.repair and not mind.pending_repair or "放下" in u.tags:
        mind.emotions.pop("顾虑", None)
    if (
        u.pressure
        or u.hurt
        or "理解错了" in u.tags
        or "收回" in u.tags
        or "放下" in u.tags
        or "draft" in event.encounter.limit
        or "draft" in event.encounter.tried
    ):
        mind.emotions.pop("自豪", None)


def impulse(mind, text, u, now, energy):
    from .encounters import OFFERING
    from .psyche import Decision

    if (
        not mind.character.active
        or u.act
        or u.hurt
        or u.pressure
        or u.quiet
        or mind.busy
        or u.ask_feeling
        or u.ask_self
        or u.ask_plan
        or u.vulnerable
        or mind.pending_repair
    ):
        return
    pride = mind.emotions.get("自豪")
    if (
        energy > 0.44
        and pride
        and mind.feelings_at(now).get("自豪", 0) > 0.28
        and mind.later.bias("draft") == 0
        and OFFERING.search(text)
        and not re.search(
            "别|不想|不要|不需要|成品|写完|原稿|哪一|求助|为什么|给建议|以前|上次|具体|帮我|请你", text
        )
    ):
        return Decision(
            "show_line",
            "这一回可以早一点让他听到没写圆的开头。就地试一句，"
            "让他听见你还拿不准哪个字，不复述上次的夸奖，不求评价，不编已有手稿。",
            pride.sources,
        )


def mixed(mind, text, u, now):
    from .appraisal import TOPICS
    from .psyche import Decision, evidence

    if not u.ask_feeling or u.ask_plan or u.quiet or u.act or u.ask_self or u.hurt or u.pressure:
        return
    values = mind.feelings_at(now)
    if "遗憾" in values and "安心" in values:
        regret, relief = mind.emotions["遗憾"], mind.emotions["安心"]
        w = mind.wishes.get(regret.cause)
        if (
            regret.cause == relief.cause
            and (not u.topic or u.topic == regret.cause)
            and w
            and w.status == "elapsed"
            and w.paused
            and w.confirmed
        ):
            return Decision(
                "lingering",
                "听明白以后已经安心了。如果还惦记"
                + TOPICS[w.topic].activity
                + "，遗憾的是那件事。只应他现在问的一句，不说他失约，不追问，不约下一次。",
                evidence(regret.sources, relief.sources),
            )
    if "自豪" in values and "羞涩" in values:
        proud, shy = mind.emotions["自豪"], mind.emotions["羞涩"]
        if proud.at == shy.at and (not u.topic or u.topic == "story"):
            return Decision(
                "lingering",
                "自己愿意拿出初稿又被他认真接住了，心里有点得意，也有点不好意思。"
                "就说自己当下的感受，不复述作品，不求他再夸。",
                proud.sources,
            )
