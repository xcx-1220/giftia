"""本轮取舍。比较可以做的事与缓一缓的理由，只给对话模型一个方向。"""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import timedelta
import re

from .attunement import ALONE, CRITICAL, DELICATE, DIRECT, FREE, PRACTICAL, SELF_CORRECTION
from .biography import notice, review
from .character import reset_requested
from .clock import timestamp_in_view
from .continuity import INTERESTS, asks_about_other, connect, mixed, movement
from .conversation import asks_question
from .growth import quiet_context
from .identity import without_address
from .psyche import Decision, evidence
from .routine import rhythm
from . import afterglow, encounters, familiarity, questions, self_image, together

# These directions change the next move. They never label the partner or dictate a result.
ANGLES = {
    "curiosity": "顺着他带来的细节再想一层，给一个你自己的猜想。猜想要听得出是猜想，别变成采访。",
    "craft": "挑个字或一处画面，当场试改一下，或说说哪一个细节你偏不舍得改。像聊天，别写成赏析。",
    "play": "试着顺势接一手。可以替一个物件说句俏皮话，也可以接着编半句。别拿他本人开涮，不解释笑点。",
    "candor": "先讲你自己在意的地方。想到不一样的说法就直说，讲清一个理由，不为显得特别硬唱反调。",
    "patience": "只接最想回应的半句，给他留点空白。别催他继续，也不用预告你打算怎么陪。",
}
STARTERS = {
    "curiosity": "自己挑个日常现象，说出一个还没想通的小问题，再先猜一个可能的答案。",
    "craft": "第一句直接给他看你即兴写的一行小稿。然后可以说你舍不得改哪一个字。省掉铺垫，也别先问他想不想听。",
    "play": "现在就出一个能一起接下去的小游戏，或者用一句俏皮的谜面开场。直接说第一句，省去动作旁白和征求同意。",
    "candor": "先挑一件你有点不同意见的日常小事，讲清自己的看法和理由，不预设他的立场。",
    "patience": "说一个安静而具体的小念头，留在一句话里。别用问题把空隙填上。",
}
HERE = "只说此刻的念头。新编的当场说是想象。别编线下见闻、具体书名或他以前说过什么。"
OPEN = re.compile(r"刚才|忽然|突然|今天|刚刚|发现|路上|遇到|有个|原来|竟然|居然|看见|看到|听到|好像|好有意思|想起|像个|有点像|你觉得|你说呢|想听听|你的看法|你会怎么|你会选")
STOP = re.compile(r"不想说|不用回|别回答|别出主意|别给建议|不要建议|别分析|先别|算了|不想聊|想静|别问|别追问|只想吐槽|让我.{0,4}(?:骂|吐槽)|别哄|不太舒服|心烦|不想理|累死|糟透|别提|就这样吧|我先忙")
REQUEST = re.compile(r"怎么办|怎么做|怎么弄|为什么|多少|哪个|几点|答案|请教|帮忙|替我|请你|麻烦|翻译|计算|总结|解释|详细|说清楚|给建议|推荐|教程|怎么写|给个办法")
PERSONAL_PICK = re.compile(r"(?:^|[，,。 ])你(?:更喜欢|喜欢|会选|想选)哪个[呀啊呢]?[？?。！! ]*$")
GOODBYE = re.compile(r"明天见|回头见|再见|晚安|拜拜|去睡|要睡|先走啦|我先下|下线")
REVISION = re.compile(r"你又问|怎么老问|别老是问|老在反问|受不了你问|你总是反问|怎么又反问|别老反问|你好像没听懂|你是不是误会我的意思|你有点想当然")
SOFT = ("", "uncertain", "mood", "share", "light", "frank", "motive", "future", "activity", "daily", "new_topic", "no_activity")
REVIEW = ("", "uncertain", "reflect", "glimpse", "relate", "reminisce", "frank")


@dataclass(frozen=True)
class Option:
    action: str
    value: float
    reason: str
    sources: tuple[int, ...] = ()


@dataclass(frozen=True)
class Attention:
    decision: Decision
    candidates: tuple[Option, ...] = ()
    confidence: str = "situational"
    energy: float = 0
    inhibited: tuple[str, ...] = ()
    uses_projects: bool = False
    uses_habits: bool = False

    @property
    def conflict(self):
        return len(self.candidates) > 1 and self.candidates[0].value-self.candidates[1].value < .09


def giving_space(prompt, now):
    if not prompt or prompt.get("recalled"):
        return False
    try:
        gap = now - timestamp_in_view(prompt["ts"], now)
    except (KeyError, ValueError, TypeError, OverflowError):
        return False
    if not timedelta() <= gap <= timedelta(minutes=45):
        return False
    text = prompt["content"]
    return bool((ALONE.search(text) or encounters.PAUSE.search(text) and re.search(
        r"不(?:想|要)?(?:说|聊|谈|提)|别(?:聊|说|谈|再提)|换个话题|先到这|改天再[谈聊说]", text))
        and not encounters.EXTERNAL.search(text))


def choose(mind, text, u, now, base, *, recent=(), studio=None, reading=None, daily=True, life=None):
    """No writes. No new inference. Evidence is checked again by the delivery adapter."""
    body = rhythm(now, recent, mind.feelings_at(now)) if daily else None
    energy = body.energy if body else .75
    choices = []
    inhibited = []
    c = mind.character

    def add(d, value, why):
        choices.append((Option(d.action or "wait", round(value, 4), why, d.sources), d))

    def finish(d, reason="", confidence="situational", *, project=False, learned=False):
        if reason:
            add(d, 1., reason)
        ordered = sorted((o for o, _ in choices), key=lambda x: -x.value)
        return Attention(d, tuple(ordered), confidence, round(energy, 3), tuple(dict.fromkeys(inhibited)),
                         project or d.action in ("project", "reading_trial", "inquiry"),
                         learned or (d.action == "project" and c.active))

    if u.blocked or CRITICAL.search(text) or SELF_CORRECTION.search(without_address(text).strip()):
        inhibited.extend(("project", "play", "association"))
        if not u.blocked and base.action in ("share", "motive", "activity", "project", "light", "daily", "future", "new_topic"):
            base = Decision()
        return finish(base, "direct", "explicit")
    if reset_requested(text):
        return finish(Decision("reset_habits", "接受重新开始的要求。只清除新学的相处习惯，聊天记录、约定和选稿仍保留。"),
                      "reset", "explicit")
    if (base.action in SOFT + REVIEW + ("rest", "explore_alone", "project", "show_work", "recall", "preference",
                                      "clarify", "disclose", "noticed_detail", "consider", "adjust")
            and (response := familiarity.reply_now(studio,mind,text,u,base,recent,now))):
        if response.action == "just_now":
            inhibited.append("familiar_aside")
        if response.action == "audition_later":
            inhibited.extend(("offer", "project"))
        return finish(response, "work", "evidence" if response.sources else "situational", project=True, learned=True)
    if c.active and not u.pressure and not (DIRECT.search(text) or u.quiet or ALONE.search(text) or GOODBYE.search(text)):
        if response := mind.after.current(text, now):
            # The narrower immediate comfort detector already has verified sources for these two actions.
            if base.action not in ("received", "adjust") or response.action == "forget_review":
                return finish(response, "feedback", "evidence", learned=True)
        if (base.action in SOFT + ("rest",) and not u.act and not u.hurt and not mind.pending_repair
                and not STOP.search(text) and not {"玩笑边界","这次收住"}.intersection(u.tags) and not u.ask_feeling
                and (pause := mind.after.next_time(text, now))):
            return finish(pause, "feedback", "tentative", learned=True)
    pending = [w for w in mind.wishes.values() if w.active and w.own]
    if (ALONE.search(text) and not asks_question(text) and not DIRECT.search(text)
            and not re.search(r"不想(?:自己|一个人|独处)|不(?:用|要)让?我一个人|[他她]想|不是想|不想静", text)
            and base.action in SOFT + ("rest",)):
        inhibited.extend(("offer", "project", "play", "association"))
        return finish(Decision("rest", "他现在想独处。轻轻应一声就停，不邀约，也别替他安排归期。"),
                      "boundary", "explicit")
    if quiet_context(u) or STOP.search(text) or {"玩笑边界", "这次收住", "理解错了"}.intersection(u.tags):
        inhibited.extend(["offer"] if pending else [])
        inhibited.extend(["project", "play", "association"])
        if base.action in ("share", "motive", "activity", "project", "light", "daily", "future", "new_topic"):
            base = Decision("rest", "放下自己的话题，只顾他眼前说的事，别再追问。")
        return finish(base, "boundary", "explicit")
    if base.action in SOFT and not reading:
        from .ordinary import two_people
        if answer := two_people(text,u,mind,recent):
            return finish(answer,"clarification","tentative",learned=True)
    if ("《" in text and not mind.pending_repair and not (u.pressure or u.hurt or u.vulnerable
            or u.act or DIRECT.search(text) or CRITICAL.search(text))
            and base.action in SOFT + REVIEW + ("project", "show_work", "recall", "preference", "clarify", "disclose")):
        from .interests import named_comparison
        if remark := named_comparison(studio, mind, text, now):
            return finish(familiarity.bind_comparison(studio,remark,text,now), "work",
                          "unknown" if remark.missing else "evidence", project=True, learned=True)
    if base.action in SOFT + ("explore_alone","project") and not (reading and reading.kind!="glimpse"):
        if idea := familiarity.chance(studio,mind,text,u,base,recent,now,energy,body and body.resting):
            if idea.action == "room_to_talk":
                inhibited.append("offer_sketch")
            return finish(idea,"work","tentative",project=True,learned=True)
    if (c.active and base.action in SOFT + ("disclose",) and not mind.pending_repair
            and not (DIRECT.search(text) or PRACTICAL.search(text)) and (feeling := afterglow.mixed(mind, text, u, now))):
        return finish(feeling, "ambivalence", "evidence", learned=True)
    if (c.active and not (u.pressure or u.hurt or u.vulnerable or u.ask_plan or u.ask_past
                         or u.ask_relation or u.ask_feeling or u.ask_self or DELICATE.search(text))
            and u.act in ("", "resume", "accept") and base.action in SOFT + ("preference", "frank", "consider")
            and (shared := together.opportunity(mind, text, recent, now))):
        return finish(shared, "ritual", "evidence", learned=True)
    if (studio and c.active and not mind.pending_repair and not u.pressure and not u.hurt
            and not (u.act or DIRECT.search(text) or PRACTICAL.search(text))
            and base.action in SOFT + REVIEW + ("growth", "reconsider", "preference", "disclose")
            and self_image.ASK.search(text)):
        # 问一项实际进步或失败，先核对具体稿件。没有练习记录时也不能靠猜想补上。
        if (memory := review(mind, text, now, studio)) and memory.action == "practice_review":
            return finish(memory, "reflection", "evidence" if memory.sources else "unknown", project=True)
        if observed := self_image.about(studio, text, now):
            return finish(observed, "reflection", "tentative", project=True, learned=True)
    # The older layer may recognise only one of several delivered exchanges.
    # Prefer the more specific account only when it also covers the latest evidence.
    if (c.active and not mind.pending_repair and not u.pressure and not u.hurt
            and base.action in ("impression","reconsider","growth")
            and (observed := encounters.about(mind, text, now))
            and max(observed.sources, default=0) >= max(base.sources, default=0)
            and (base.action != "growth" or len(observed.sources)>len(base.sources))):
        return finish(observed, "reflection", "evidence", learned=True)
    if (c.active and not mind.pending_repair and not u.pressure and not u.hurt
            and base.action in SOFT + REVIEW + ("project", "explore_alone", "preference", "disclose")):
        if gift := questions.precious(mind, text, now, studio, life):
            return finish(gift, "keepsake", "tentative", project=bool(studio), learned=True)
        if observed := encounters.about(mind, text, now):
            return finish(observed, "reflection", "evidence", learned=True)
        if (base.action != "project" and (questions.REFER.search(text) or questions.RETURNING.search(text))
                and (direct := questions.arise(mind, text, now, studio, explicit=True))):
            d = direct[0]
            return finish(d, "thought", "unknown" if d.missing else "outline" if d.action == "later_outline"
                          else "tentative", project=bool(studio), learned=True)
        if memory := review(mind, text, now, studio):
            return finish(memory, "reflection", "evidence" if memory.sources else "outline",
                          project=memory.action == "practice_review", learned=True)
    if (c.active and base.action in SOFT and not (u.invited or u.resolved or u.joint or u.ask_opinion
            or u.ask_plan or u.ask_taste or u.ask_past or u.ask_motive or u.ask_relation or u.ask_feeling
            or u.ask_self or u.act or asks_question(text) or DIRECT.search(text) or PRACTICAL.search(text)
            or REQUEST.search(text) or FREE.search(text) or GOODBYE.search(text)
            or re.search("回来[啦了]|好点了|聊吧|继续聊|想听你|来陪我|说个笑话",text))):
        # “想自己待会儿”后的第一句闲话，不自动解读为邀请她另起一个话题。
        prompt = next((m for m in reversed(recent) if m["role"] == "user"), None)
        if (giving_space(prompt, now) and not
                re.search(r"不想(?:自己|一个人|独处)|不想静|[他她]想|[「“《]|如果",prompt["content"])
                and not (reading and reading.kind not in ("glimpse", "listen"))):
            inhibited.extend(("project", "play", "association"))
            return finish(Decision("room_again", "轻轻接住这句话本身。先陪他待一会儿，别急着开新话题或问为什么。",
                                   (prompt["id"],)), "boundary", "explicit")
    if base.action not in SOFT + REVIEW or (reading and reading.kind != "glimpse"):
        return finish(base, "reading" if reading else "commitment", "tentative" if reading else "evidence")
    if REVISION.search(text):
        return finish(Decision("check_self", "先收住自己的猜测，改说一句自己的回应。不要逼他再解释一次。"),
                      "correction", "explicit")
    if studio:
        project = studio.project_cue(text, u, base)
        if project is not base:
            return finish(project, "work", "evidence")
    if not c.active:
        return finish(base, "baseline")
    if base.action in REVIEW and not mind.pending_repair:
        if link := connect(mind, text, u, now):
            return finish(link, "association", "outline" if link.action == "outline" else
                          "unknown" if link.action == "missing_link" else "evidence", learned=True)
        if view := movement(mind, text, now):
            return finish(view, "reconsider", "evidence", learned=True)
    if base.action in ("", "mood", "uncertain") and (feeling := mixed(mind, u, now)):
        return finish(feeling, "ambivalence", "evidence")
    if base.action not in SOFT or u.ask_past or u.ask_taste or u.ask_self or u.ask_relation or u.ask_proof:
        return finish(base, "memory", "unknown" if base.action == "uncertain" else "evidence")
    if mind.pending_repair or "反证" in u.tags or "请别概括" in u.tags:
        inhibited.extend(("play", "offer"))
        return finish(base, "repair")
    free = bool(FREE.search(text))
    opinion = bool(u.ask_opinion or "分歧" in u.tags or "鼓励" in u.tags
                   or re.search(r"你.{0,5}(?:怎么选|怎么定|更在意|更想要|同意吗)|自己的看法", text))
    options = list(encounters.opportunities(mind, text, u, free=free, opinion=opinion, energy=energy,
                                            recent=recent, now=now))
    if (not (opinion or DELICATE.search(text) or REQUEST.search(text) or PRACTICAL.search(text))
            and (draft := afterglow.impulse(mind, text, u, now, energy))):
        options.append((draft, .71, "encounter"))
    if (asks_about_other(text) or DIRECT.search(text) or PRACTICAL.search(text)
            or (asks_question(text) and not (free or opinion or options))):
        return finish(base, "explicit")
    if REQUEST.search(text):
        # “你喜欢哪个”问的是她自己的偏爱。仅让已有依据的选择通过，其他请求继续优先。
        if (u.ask_opinion and not reading and PERSONAL_PICK.search(text) and REQUEST.findall(text) == ["哪个"]
                and not re.search(r"只[报答用回给要说写]|替[他她人]|[“”「」『』\"：:]|代选|作答|格式", text)):
            for candidate, _, reason in options:
                if candidate.action in ("pick_side", "weigh"):
                    return finish(candidate, reason, "tentative", learned=True)
        return finish(base, "explicit")
    if (not mind.joke_boundary and mind.later.bias("play") >= 0 and c.welcomes_play(now) and not u.act
            and not REQUEST.search(text) and not DELICATE.search(text)):
        if shared := c.custom(text, now):
            name, refs = shared
            cue = f"你们在不同日子一起用过「{name}」这个说法。它只是短语。合适就轻轻接一下，不解释来历、不强求对方接话。"
            if name in text or not any(name in x["content"] for x in recent[-6:] if x["role"] == "assistant"):
                return finish(Decision("custom", cue, refs), "ritual", "evidence", learned=True)
        elif not u.ask_opinion and (echo := c.callback(text, now)):
            name, refs = echo
            if not any(name in x["content"] for x in recent[-8:] if x["role"] == "assistant"):
                cue = (f"以前遇到相像的事，你即兴起过一个名字「{name}」，他听了喜欢。"
                       "只把这个词当旧笑点。可以顺口借半句接这一次，不讲来历，也不把两次当同一件事。")
                return finish(Decision("callback", cue, refs), "association", "outline", learned=True)
    if reading:
        return finish(base, "reading", "tentative")
    if GOODBYE.search(text) or u.act or u.ask_feeling or u.ask_motive:
        return finish(base, "explicit")
    # Avoid treating every sentence as an invitation. Repeated advice is not spontaneity.
    thought = None
    if (not (u.affects or u.joint or u.vulnerable or u.pressure or u.invited or u.ask_plan or mind.busy)
            and not (body and body.resting)):
        thought = questions.arise(mind, text, now, studio, energy=energy)
    if not (free or opinion or options or thought or OPEN.search(text)) or len(text) > 180 or (mind.busy and not u.resolved):
        return finish(base, "listen")
    if base.action and not free and base.action != "frank" and not (thought and base.action in ("daily", "activity", "light")):
        return finish(base, "specific")
    wait = .38 + max(0., .6-energy) * .5
    if base.action:
        add(base, .75 if base.action == "frank" else .65, "pending")
    else:
        add(base, wait, "room")
    if thought:
        add(*thought, "project")
    for option in options:
        add(*option)
    layers = c.layers(now)
    active_days, themes = studio.quiet_days() if studio and free else (0, 0)
    if active_days >= 4 and themes and not opinion and not (body and body.resting):
        if opening := studio.project_opening():
            # Sustained work across different interests can outweigh a routine activity.
            value = .46 + .12*min(1., active_days/28) + .10*min(1., themes/6)
            add(opening, value, "project")
    elif (not (free or opinion or base.action or u.affects or u.vulnerable or u.pressure or u.joint
               or u.ask_plan or u.invited or DELICATE.search(text) or asks_question(text)
               or (body and body.resting)) and (detail := notice(studio, text, now, recent))):
        add(*detail, "project")
    for key, layer in layers.items():
        if key == "play" and (mind.joke_boundary or mind.later.bias("play") < 0 or opinion or (body and body.resting) or DELICATE.search(text)
                              or u.vulnerable or re.search(r"想聊聊|说正事|认真|有个问题|先听|[别不]逗", text)):
            inhibited.append(key)
            continue
        if key == "candor" and mind.later.bias("opinion") < 0:
            inhibited.append(key)
            continue
        if key == "candor" and not (opinion or free or OPEN.search(text)):
            continue
        if key == "patience" and opinion:
            continue
        adverse = layer.points and layer.points[-1].value < 0
        if layer.recent < -.12 or layer.strength < .18 or adverse:
            if layer.recent < 0 or adverse:
                inhibited.append(key)
            continue
        match = bool(re.search(INTERESTS[key], text))
        value = .17 + .56*layer.strength + (.14 if match else 0.) + (.08 if free else 0.)
        if key == "candor" and opinion:
            value += .18
        if key == "patience":
            value += .14*(1-energy)
        else:
            value += .09*(energy-.5)
        cue = STARTERS[key] + HERE if free else ANGLES[key]
        if key == "candor" and not opinion and not free:
            cue = "把眼前的细节当成有两种读法的东西。直说你更信哪种，不替他决定意思，不故意和他争。"
        # Repeating the exact same move is a cost, even when it worked well yesterday.
        if recent and any(key in s.acts and s.source.pair[1] == recent[-1].get("id") for s in c.samples[-2:]):
            value -= .18
        add(Decision("angle_"+key, cue, layer.sources), min(.94, value), "experience")
    choices.sort(key=lambda x: -x[0].value)
    top, selected = choices[0]
    if len(choices) == 1:
        return finish(base)
    competing = top.value - choices[1][0].value < .055
    if competing:
        # Avoid forcing a persona when alternatives are tied. A direct request still needs a reply.
        if not free and not opinion:
            selected = base
        elif selected.cue:
            selected = replace(selected, cue=selected.cue + "还有一点犹豫也没关系，挑这一件就好。")
    if opinion and selected.action.startswith("angle_") and selected.action != "angle_candor":
        selected = replace(selected, cue="先给出你自己的选择和一个理由。" + selected.cue)
    # Revoking a losing option can change a close decision, so all contributing pairs count.
    sources = evidence(*(o.sources for o, _ in choices))
    if sources != selected.sources:
        selected = replace(selected, sources=sources)
    return finish(selected, confidence="tentative" if competing else "supported",
                  project=any(o.reason == "project" for o, d in choices), learned=True)
