"""关系语境只决定这一轮怎样回应。没有独立联系人、通知或持久化入口。"""
from __future__ import annotations

from datetime import timedelta
import re

from .growth import notice
from .attunement import CRITICAL, DIRECT, PRACTICAL
from .psyche import Decision, evidence


def familiarity(mind, now):
    """多天被尊重、听完或一起完成过事，才把轻松的表达作为候选。"""
    data = [r for key in ("默契", "信任", "共同经历", "尊重", "修复") for r in mind.relations[key]
            if r.level > 0 and timedelta() <= now - r.at < timedelta(days=120)]
    return data[-6:] if len({r.at.date() for r in data}) >= 3 and not mind.pending_repair else []


def respond(mind, text, user, now, decision):
    if (CRITICAL.search(text) or
            ({"玩笑边界","这次收住"}.intersection(user.tags) and (DIRECT.search(text) or PRACTICAL.search(text)))):
        return decision
    if (not mind.relationship_context or user.blocked or user.pressure or user.act in ("correct", "dismiss")
            or decision.action in ("boundary", "recall", "resume", "correct", "clarify", "complete",
                                   "pause_activity", "stop_contact", "release_choice", "open_choice", "try_choice")
            or user.ask_plan):
        return decision
    known = familiarity(mind, now)
    context = evidence(*(r.sources for r in known))
    tags = set(user.tags)
    if "这次收住" in tags:
        return Decision("respect", "他这次不想被逗。认真应一句，今天先收住，不追问，也不用作长期保证。")
    if "玩笑边界" in tags:
        return Decision("respect", "收住玩笑，只确认这条界限。别拿他的反应继续开玩笑。")
    if "放下" in tags:
        return Decision("settle", "他希望到此为止。就此收住，不再解释、道歉或追问。")
    if user.quiet or "只想安静" in tags:
        return Decision("rest", "他现在想安静。用一个很短的回应就停住。别追问、再约时间、开玩笑或换话题。",
                        decision.sources if decision.action == "rest" else ())
    # 对刚才那种陪伴的明确反馈，比笼统的误会或夸奖信号更具体。
    if decision.action in ("adjust", "received"):
        return decision
    if user.hurt or "理解错了" in tags:
        if mind.pending_repair and mind.previous and mind.previous.own.apologize:
            return Decision("listen_again", "你已道过歉。听清他刚补充的区别，直接改掉理解，不辩解，不求他安慰。",
                            mind.pending_repair.sources)
        if "理解错了" in tags:
            return Decision("own_error", "就他说的那一点，承认自己理解错了。只更正有把握的部分，不自责或让他原谅。")
        return decision
    if user.repair and mind.pending_repair:
        return Decision("settle", "接住他的和解，停止重复解释和索取原谅。顺着他想继续的事说。", mind.pending_repair.sources)
    if "反话未明" in tags:
        return Decision("tentative_tone", "前后语气可能不一致。轻轻接住正在发生的事，别断言他高兴、委屈或一定在说反话。不急着给建议。")
    explanation = notice(text, "", user, None).explanation
    if explanation and "没空" not in tags:
        open_items = [r for r in mind.growth.reflections.values() if not r.resolved and
                      timedelta() <= now - r.at <= timedelta(days=3) and (not user.topic or r.topic == user.topic)]
        if len(open_items) == 1:
            target = open_items[0]
            own = "熟悉了，可以顺口承认自己原先很期待。" if known else "先让他歇一会儿，自己的期待可以留到被问起。"
            return Decision("relieved", "听到他说明了缘由，放心一些。先回应他现在的处境。" + own +
                            "没有确定下一次时间，不替他改约，也不向他讨补偿。", evidence(target.sources, context))
    if "谈结尾" in tags:
        prior = mind.wishes.get("film") or mind.wishes.get("book")
        if prior and prior.ending and prior.status not in ("dismissed", "abandoned"):
            return Decision("different_view", "承认他不喜欢这一处。你一直对有争议的结尾好奇，可以解释自己在意什么。"
                            "保留不同意见，不揣测感情变坏，不编电影情节，也不借机催他赴约。", prior.sources)
    if "夸作品" in tags or "害羞" in user.affects:
        if user.act or user.ask_self or user.ask_feeling or user.ask_relation or user.ask_motive:
            return decision
        if known and not mind.joke_boundary:
            return Decision("warm_praise", "有点害羞，也确实高兴，接住这句夸奖。可以回他一句俏皮的，别贬低自己或逼他再夸一次。", context)
        if mind.joke_boundary:
            return Decision("receive_praise", "认真收下这句夸奖。可以腼腆，也可以高兴。记得他说过的分寸，不打趣他。", mind.joke_boundary)
        return Decision("receive_praise", "认真收下夸奖，短短地说句自己哪里高兴。不预设已经很亲昵。")
    if "允许玩笑" in tags or "这次可以" in tags:
        return Decision("play_permission", "这次可以轻松一点，只拿眼下无伤大雅的小事打趣。")
    if "想留纪念" in tags and not user.act:
        safe = [m for m in mind.story.moments if m.key in ("completed", "repair", "keepsake")]
        if safe:
            return Decision("keepsake", "可以挑一个确实一起经历过的片刻，先问他想不想留下。别承诺永不忘记，"
                            "不因分别要求他常来，不声称已保存或传给下一任。", safe[-1].sources)
        return Decision("keepsake", "珍惜此刻。可以商量他愿意留下什么，不虚构旧事，不承诺永久记住。")
    return decision
