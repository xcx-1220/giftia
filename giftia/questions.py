"""几天后再遇见。同一问题在谈话、阅读和作品中有不同的表现，只有能核对的动作才能改变它。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from .attunement import CRITICAL, DELICATE, DIRECT, FREE, PRACTICAL
from .clock import timestamp_in_view
from .encounters import DIGRESS, EXTERNAL
from .provenance import anchors, forget_anchors

# 这是话题与形式的对应关系，没有书名、人物名、故事和倾向答案。
THEMES = {
    "ending": (
        "一件事停在哪儿才算完",
        r"结(?:尾|局)|收(?:尾|场|束|住|笔|个尾)|末(?:尾|句|了|页)|尾声|尾音|尾句|最后.{0,3}[一那](?:面|句|笔|个音|行|段|页|章|幕|声|格|拍|步)|看完|读完|翻完|道别|句号|告别|余音|余韵|终点|散场|谢幕|曲终|大团圆|落幕",
    ),
    "voice": (
        "心里的话要不要说出来",
        r"说(?:清楚|开|破|出口|出来|明白|完)|开(?:口|不了口)|没(?:寄|送|发|说)出去?|寄(?:出|不出)|信封|回信|来信|当面说|话到嘴边|心里话|告诉对方|对[白话]|坦白|欲言又止|说了一半|没来得及说|回应|表白",
    ),
    "space": (
        "空出来的地方有多少要补上",
        r"留白|沉默|停顿|停了.{0,3}[拍秒]|省略|间奏|无声|休止|空(?:白|拍|一拍|了一格|位|着|一格|格|了半拍)|填(?:满|上)|没写满|间隔|寂静|断句|省去|不画满|话说一半|空镜|空隙",
    ),
    "beginning": (
        "开头该让哪一处先露面",
        r"开头|开场|序幕|起笔|起头|第一(?:句话?|个音|行|眼|拍|笔|段|幕|章|页|面)|前奏|开篇|从哪.{0,3}开始|开门见山|铺垫|起句",
    ),
    "change": (
        "原来的痕迹要留多少",
        r"改(?:掉|写|完|了又改|动|过|好|稿|来改去)|重(?:写|做|来|画|编|拍|新做)|修(?:改|过|补)|擦掉|换(?:掉|个写法)|旧(?:稿|版|的|痕)|底稿|痕迹|初稿|第一稿|原(?:来那|样|版|稿|本的)|瑕疵|毛边|磨平|翻新|打磨|推倒",
    ),
    "contrast": (
        "要不要让一处不一样的地方跳出来",
        r"反差|冲突|突兀|跳(?:出|跃|进|一下)|大跳|转折|转弯|拐(?:个|了个)弯|出乎意料|意外的|格格不入|不协调|不合群|和谐|不一样的|反转|起伏|撞色|单色|高音|亮色|突出的|不合拍|不整齐|不对称",
    ),
}
PATTERN = {k: re.compile(v[1]) for k, v in THEMES.items()}
SIDES = {
    "ending": ("早一点停，让人再想一会儿", "把最后一点也交代清楚"),
    "voice": ("不说破，给彼此一点余地", "把紧要的那句话说出来"),
    "space": ("让那一小段空着", "多给一个能接得上的细节"),
    "beginning": ("先铺一层，让它慢慢显出来", "一开始就把最在意的放出来"),
    "change": ("保留原来那一点痕迹", "试一份改动大一些的"),
    "contrast": ("让它和周围融在一起", "留下一处不一样的地方"),
}
LINKS = {
    "ending": {"voice", "space"},
    "voice": {"ending", "space"},
    "space": {"voice", "ending"},
    "beginning": {"contrast"},
    "change": {"contrast"},
    "contrast": {"change", "beginning"},
}
READ_TO_END = re.compile(
    r"(?:看|读|翻|追)(?:到.{0,4}(?:最后|结尾|结局|末尾)|完|最后|结尾|结局)|最后.{0,3}页.{0,5}(?:不看|不读|跳过)|跳过.{0,3}(?:结尾|结局|最后)|不敢翻"
)
SKIP_END = re.compile(
    r"跳过|不(?:再|肯|想|敢|愿意|太想|一定|会|忍心|喜欢)?(?:往下|再|继续)?(?:看|读|翻|追)|没勇气|不翻到|停在.{0,5}前|中途合上|合上书"
)
FINISH = ("先不往下翻", "把剩下的也读完")
LOW = re.compile(
    r"不(?:把.{0,6})?(?:说(?:破|完|出来|出口|清楚)|改|寄|写满|填满|挑明|解释|急|看完|写完|交代)|留白|留点空|就停|停在|早一点停|空着|不动|留个悬念|省略|删(?:掉|去)|原样|旧版|初稿|含蓄|收住|轻一点|不要太|安静|慢慢|铺垫|融在|柔和|平缓|平稳|原来的|没说完|藏着"
)
HIGH = re.compile(
    r"说(?:完|出来|出口|破|清楚|明白)|寄出去|写完|看完|读完|交代|讲清|补上|大跳|跳出来|亮色|反差|不一样的|突兀|撞色|填(?:满|上)|改(?:掉|写|动|一下)|重(?:写|来|做|新|画)|挑明|做完|开门见山|直接|干脆|完整|坦白|热闹|显眼|硬一点|大胆|点明|给个结局|给个答案|到最后"
)
OWN = re.compile(
    r"我(?:自己|大概|好像|会|还|其实|更|倒|有点|偏|可能|反而|应该|是|就|一直|不太|比较|还是|在|最近|也|最){0,5}(?:想|不想|愿意|喜欢|更愿|看重|在意|觉得|宁愿|不喜欢|选|不确定|偏爱|拿不准|犹豫|想不通|好奇|不舍得|舍不得|在想|怕|不懂|琢磨|纠结|说不准|没想|会|坚持|困惑|没弄懂|没弄明白|倾向|想知道|留|得想|不明白)"
)
UNCERTAIN = re.compile(
    r"没想|犹豫|想不通|好奇|说不准|不确定|拿不准|在想|不明白|不懂|琢磨|纠结|到底|不知道|要不要|想知道|难选|还没决定|该不该|没弄明白"
)
SUGGESTED = re.compile(
    r"你(?:必须|只能|要说|就说|也要|应该|说过|上次说|肯定|明明|一定)|你不就是|你不是说|替[我人]|假如|转告|帮我|让我看看|必须|按我|让你|示范|照抄|照说|造句|设定|编.{0,5}(?:诗|曲|故事)|请写|给我写|合稿|拿给我|你的(?:创作|作品)|[「“『《\x22]"
)
OTHER = re.compile(
    r"^(?:听说|据说)|(?:我们|他们|[他她]|别人|朋友|读者|同学|角色|书中).{0,5}(?:觉得|认为|建议|以为|想|喜欢|说|要求|希望)"
)
MIRROR = re.compile(
    r"你(?:刚才|之前|刚刚|当时|自己|上次|原来)?.{0,3}(?:说|提到|好像|觉得|以为|想|在意|喜欢|一定|其实|希望|同意|不同意|看过|应该|肯定)|照你|听你的|随你|同意你|附和|跟你一样|你是说|你是不是|书里|原文|作者说|[“「《\x22]"
)
REFER = re.compile(
    r"最近.{0,7}(?:琢磨|改主意|挂心|没想通|想法.{0,3}变|动摇|重新想|改变看法|还在想)|你.{0,9}(?:后来.{0,8}(?:想|看|觉得|改|决定|放下)|改过主意|有过犹豫|还在琢磨|心里.{0,4}(?:想|搁|装)|这几天.{0,5}在想)|(?:后来|上次|之前|前阵子|前几天|前些天|那天|那件事).{0,18}(?:想通|改主意|想得怎么样|怎么想|又想|想清楚|什么看法|动摇|想过|放下了|改变|还在想)|你还在想|想法变了|有新想法|又想到什么|想明白了没|你有没有.{0,5}想不通"
)
COMMIT = re.compile(
    r"说好|约好|答应|约定|提醒|帮我|告诉我|记得.{0,6}(?:我喜欢|我说|我们|哪天|谁|什么名字)|哪本|第几页|出了什么事|哪个人|[谁几]|陪我|今天几号|要不要一起"
)
MINIMAL = re.compile(
    r"不了|算了|暂时不想|说不准|不确定|想不明白|先放一放|还没想好|没想通|没想明白"
)


def topic(text):
    return next((key for key, pattern in PATTERN.items() if pattern.search(text)), "")


def side(words):
    # 只有明确的一面才有方向。不能从“不喜欢”后面的片段推出喜欢。
    if UNCERTAIN.search(words) or re.search(
        r"不(?:太|怎么|再|敢|大|愿意|会|想再|太想)?(?:想|喜欢|想要|愿|爱|觉得|倾向|赞成|偏好|要|准备|打算)|"
        r"不太|没说|并不|不是|讨厌|还是算了|未必|不一定|不如|反对|不留白|不去|不让|算不上|不见得",
        words,
    ):
        return 0
    low = bool(LOW.search(words))
    return int(bool(HIGH.search(LOW.sub("", words)))) - int(low)


def glimpse(text, reply):
    if (
        len(reply) > 220
        or SUGGESTED.search(text)
        or OTHER.search(text)
        or MIRROR.search(reply)
        or EXTERNAL.search(reply)
        or REFER.search(text)
        or DELICATE.search(text)
        and not topic(text)
    ):
        return ""
    match = OWN.search(reply)
    if not match or not topic(text):
        return ""
    body = reply[match.start() :]
    focus = topic(body)
    if focus and focus != topic(text) and focus not in LINKS[topic(text)]:
        return ""
    if not focus and not (
        LOW.search(body) or HIGH.search(body) or READ_TO_END.search(body)
    ):
        return ""
    if not UNCERTAIN.search(body) and not side(body) and not READ_TO_END.search(body):
        return ""
    return focus or topic(text)


@dataclass(frozen=True)
class Seed:
    at: datetime
    ids: tuple[int, int]
    theme: str
    side: int
    tentative: bool
    separate: bool
    reading: bool = False


def seed(source, at, text, reply):
    if theme := glimpse(text, reply):
        body = reply[OWN.search(reply).start() :]
        answer = side(body)
        # A different opinion is never inferred just from a question.
        other = (
            side(text) if OWN.search(text) and not re.search(r"[?？]|你", text) else 0
        )
        # 愿意读完一本书，与喜欢作者把一切交代清楚，是两种独立的偏好。
        reading = theme == "ending" and bool(READ_TO_END.search(body))
        if reading:
            answer = (
                0
                if UNCERTAIN.search(body.replace("想知道", ""))
                else -1
                if SKIP_END.search(body)
                else 1
            )
            other = (
                (-1 if SKIP_END.search(text) else 1)
                if (
                    READ_TO_END.search(text)
                    and OWN.search(text)
                    and not re.search(r"[?？]|你", text)
                )
                else 0
            )
        return Seed(
            at, source.pair, theme, answer, not answer, other * answer == -1, reading
        )


def local_effect(reply):
    return bool((topic(reply) or MINIMAL.search(reply)) and not CRITICAL.search(reply))


def echo(source, at, text, reply):
    if local_effect(reply):
        return (at, source.pair, topic(reply) or topic(text))


def retire(state, text):
    """点名就只停那件事，未点名停最近一件。保留其他交谈及明确约定。"""
    seen = anchors(state, "wonder")
    if not seen:
        return
    theme = topic(text)
    if not theme and re.search(r"忘掉所有|所有.{0,5}(?:别提|放下)|全都别提", text):
        forget_anchors(state, "wonder")
        return
    pairs = tuple(reversed(seen))
    if not theme:
        # 不把拒绝一份建议或停止一部电影当成删除其他想法。
        if re.search(
            r"电影|建议|方案|提醒|话题之外|约定|玩笑|暗号|评价|问|办法|工作|任务|安慰|计划|联系|消息|电话",
            text,
        ):
            return
        recent = anchors(state, "echo")
        selected = next(iter(reversed(recent)), pairs[0])
        if selected > pairs[0]:
            rows = {m["id"]: m for m in state.store.messages_by_ids(selected)}
            if recent[selected].matches(state, *(rows.get(i) for i in selected)):
                theme = topic(rows[selected[1]]["content"]) or topic(
                    rows[selected[0]]["content"]
                )
    if not theme:
        forget_anchors(state, "wonder", pairs={pairs[0]})
        return
    rows = {
        m["id"]: m for m in state.store.messages_by_ids([i for p in pairs for i in p])
    }
    removed = set()
    for pair in pairs:
        left, right = (rows.get(i) for i in pair)
        if seen[pair].matches(state, left, right) and theme in {
            topic(left["content"]),
            topic(right["content"]),
            glimpse(left["content"], right["content"]),
        }:
            removed.add(pair)
    if removed:
        forget_anchors(state, "wonder", pairs=removed)


def seek(mind, now):
    """仅影响已经读过的候选顺序。实际重读由独处时钟结算。"""
    if (
        mind.character.active
        and mind.reading_links
        and not mind.pending_repair
        and not mind.busy
    ):
        for s in reversed(mind.later.starts):
            if timedelta(hours=3) <= now - s.at < timedelta(days=18) and not any(
                a >= s.at and t == s.theme for a, _, t in mind.later.echoes
            ):
                return s.theme, s.ids
    return "", ()


@dataclass(frozen=True)
class Step:
    at: datetime
    key: str
    domain: str
    action: str
    theme: str
    form: int
    choice: int
    ids: tuple[int, ...]
    kind: str = ""

    def choice_about(self):
        """用手法与她实际选过的方向概括，不把搭档的选稿或目标当作她的偏爱。"""
        from .aesthetics import LANDMARK, THEME, WHY

        if self.kind not in THEME or THEME[self.kind] != self.theme or not self.choice:
            return ""
        design = {
            "melody": "旋律里的大跳",
            "weave": "织纹里的一块单色",
            "nonogram": "数织里第一步的提示",
        }
        opinion = WHY[self.kind][int(self.choice != LANDMARK[self.kind])].rstrip("。")
        return f"。当时你在意{design[self.kind]}，你自己的理由是{opinion}"


def material(studio, now):
    """只读有限枚举。绝不把外部文稿、题名、人物或解释传给聊天模型。"""
    if not studio or not hasattr(studio, "living_history"):
        return []
    items = []
    for row in studio.living_history():
        what, action, theme = row.get("domain"), row.get("action"), row.get("motif")
        if theme not in THEMES or not row.get("token") or not row.get("key"):
            continue
        if what == "reading" and (
            not studio.links or action not in ("read", "again", "talk")
        ):
            continue
        if (
            what == "taste"
            and action != "keep"
            or what == "duet"
            and action not in ("make", "decide", "give")
            or what not in ("taste", "duet", "reading")
        ):
            continue
        try:
            at = timestamp_in_view(row["at"], now)
        except (KeyError, ValueError, TypeError, OverflowError):
            continue
        if at > now:
            continue
        ids = tuple(row.get("sources", ()))
        if any(type(i) is not int or i <= 0 for i in ids):
            continue
        choice = (
            row.get("lean", 0)
            if what != "reading" and action in ("keep", "decide")
            else 0
        )
        form = row.get("direction", 0)
        items.append(
            Step(
                at,
                row["key"],
                what,
                action,
                theme,
                form if form in (-1, 1) else 0,
                choice if choice in (-1, 1) else 0,
                ids,
                row.get("kind", ""),
            )
        )
    return sorted(items, key=lambda x: x.at)[-320:]


@dataclass(frozen=True)
class Thought:
    start: Seed
    phase: str
    direction: int
    reasons: tuple[Step, ...]
    ids: tuple[int, ...]
    last: datetime
    revisited: bool
    rank: float
    outline: bool

    def cue(self, directed, across):
        theme = self.start.theme
        idea = "自己要不要读到最后" if self.start.reading else THEMES[theme][0]
        sides = FINISH if self.start.reading else SIDES[theme]
        if self.outline:
            return (
                "你只记得自己以前在意过"
                + idea
                + "。具体哪次、以前怎么选的已经说不准。只谈现在的想法，不补原话、经过或作品。"
            )
        earlier = (
            "你自己曾拿不准" + idea
            if not self.start.side
            else "谈起" + idea + "，你自己的心思偏向" + sides[int(self.start.side > 0)]
        )
        if self.start.separate:
            earlier += "，你们当时想法不同"
        why = ""
        if self.reasons:
            key = self.reasons[-1]
            if key.domain == "reading":
                why = (
                    "后来自己"
                    + ("重读" if key.action == "again" else "读东西")
                    + "时又碰上"
                    + THEMES[key.theme][0]
                )
            else:
                why = "后来" + (
                    "一起试过一稿" if key.domain == "duet" else "自己留稿时也做过选择"
                )
                why += key.choice_about()
            if key.theme != theme:
                why += "，只是让你联想到，不能等同"
            if self.start.reading:
                why += (
                    "。读完和喜欢哪种结局是两件事。让你迟疑的是读下去会错过或看见什么"
                )
        current = {
            "start": "没有足够新经历，保留当时那点想法，不能说后来又做过什么",
            "touch": "只有一点牵连，暂时没想透",
            "reopen": "碰到另一种处理才有些动摇，两边各有道理，还没改口",
            "lean": "有点想试另一边，没定下来",
            "hold": "你暂时仍喜欢原来的办法，能说出对面哪一点吸引你也好",
            "change": "从自己后来实际留下的选择看，这一次你更想换个处理",
            "try": "你自己做过一次取舍，眼下有一点偏爱",
            "pause": "几次试下来各有好处，不急着再拿这件事琢磨，愿意先留着不定",
        }[self.phase]
        if self.phase in ("lean", "try", "change") and self.direction:
            current += "，倾向" + sides[int(self.direction > 0)]
        opening = (
            "先说此刻最想留下的一点。"
            if directed
            else "先接他眼前那件事。只顺口说你会怎么选，不汇报进度，不强调自己记得。"
        )
        if across:
            opening += "用眼前这件事打个比方就够，别另起话题。"
        return (
            opening
            + "只用一个念头。"
            + "。".join(i for i in (earlier, why, current) if i)
            + "。用你自己的口吻。不复述资料、人物、台词和书名，不编情节、日期、搭档的想法或一起做过的事，不要求对方接话。"
        )


def grow(start, steps, echoes, now):
    """同一份重读可以使她想起问题，不能冒充两份独立的反证。时间本身没有立场。"""
    phase, direction = "start", start.side
    checked = []
    steps = [
        s
        for s in steps
        if start.at + timedelta(hours=2)
        < s.at
        <= min(now, start.at + timedelta(days=90))
    ]
    # 做出一稿、选择留哪稿、送出各是一件事，同一份作品只算一处依据。
    # 取最新的实际取舍，不能让稍早的试稿挡住它，也不能把赠送解释成再次改主意。
    selected = {
        s.key: s
        for s in steps
        if s.domain != "reading" and s.choice and s.action in ("keep", "decide")
    }
    # 有同一件心事引起的真实回看时，以回看的时间与证据为准，不多计一次独立来源。
    linked = {
        s.key
        for s in steps
        if s.action == "again"
        and s.at >= start.at
        and set(start.ids).issubset(s.ids)
        and s.domain == "reading"
    }
    distinct = set()
    first, last_day = None, None
    chosen = 0
    for step in steps:
        if (
            step.domain != "reading"
            and step.key in selected
            and step != selected[step.key]
        ):
            continue
        if (
            step.domain == "reading"
            and step.key in linked
            and not set(start.ids).issubset(step.ids)
        ):
            continue
        if step.theme != start.theme and step.theme not in LINKS[start.theme]:
            continue
        direct = step.theme == start.theme
        token = step.key, step.domain
        if token in distinct:
            continue
        if not direct and (not step.form or step.domain != "reading"):
            continue
        if step.action == "talk" and step.domain == "reading":
            continue
        if phase in ("hold", "change", "pause") and (not direct or not step.choice):
            continue
        if not direct and phase not in ("start", "touch"):
            continue
        distinct.add(token)
        checked.append(step)
        if start.reading:
            # 一次写作、作曲或目睹某人的选择都不能替代她对阅读的决定。
            if step.theme == "voice" or step.theme == "space":
                phase = "reopen"
            elif phase == "start":
                phase = "touch"
        elif direct and step.choice:
            if chosen and chosen != step.choice:
                phase, direction = "pause", 0
                break
            phase = (
                "hold"
                if step.choice == start.side
                else ("change" if start.side else "try")
            )
            direction, chosen = step.choice, step.choice
        elif phase == "try":
            continue
        elif step.form and (not start.side or start.side != step.form):
            # 一处文字只能令她动摇，跨日、独立且同向的另一处才形成试探。
            if first == step.form and last_day != step.at.date() and direct:
                phase, direction = "lean", first
            elif first and first != step.form and last_day != step.at.date():
                phase, direction = "pause", 0
                break
            else:
                phase, direction = "reopen", 0
            first, last_day = step.form, step.at.date()
        elif phase == "start":
            phase = "touch"
        if len(checked) >= 5:
            break
    last = checked[-1].at if checked else start.at
    used = [
        (at, pair)
        for at, pair, t in echoes
        if at >= last and (not t or t == start.theme)
    ]
    age = (now - start.at).total_seconds() / 86400
    gap = (now - last).total_seconds() / 86400
    rank = (
        0.47
        + 0.16 * bool(checked)
        + 0.08 * (phase in ("change", "lean", "try", "reopen"))
        + 0.045 * start.tentative
    )
    rank += 0.03 * start.separate - 0.20 * min(1, gap / 21)
    ids = tuple(
        dict.fromkeys(
            start.ids
            + tuple(i for row in checked for i in row.ids)
            + tuple(i for _, pair in used for i in pair)
        )
    )
    return Thought(
        start,
        phase,
        direction,
        tuple(checked),
        ids,
        last,
        bool(used),
        rank,
        age > 60 or gap > 35,
    )


def arise(mind, text, now, studio, *, explicit=False, energy=0.7):
    """有新经历、有机会、能对证才自然提起。单独追问想法时允许只承认还没想清。"""
    from .psyche import Decision

    if (
        not mind.character.active
        or mind.pending_repair
        or len(text) > 120
        or DIGRESS.search(text)
        or EXTERNAL.search(text)
        or DIRECT.search(text)
        or CRITICAL.search(text)
        or PRACTICAL.search(text)
        or COMMIT.search(text)
        or OTHER.search(text)
        or SUGGESTED.search(text)
        or DELICATE.search(text)
    ):
        return
    named = topic(text)
    free = bool(FREE.search(text))
    if not explicit and (not (named or free) or energy < 0.38 or mind.busy):
        return
    later = mind.later
    origins = {}
    for s in later.starts:
        if timedelta() <= now - s.at <= timedelta(days=270):
            origins[s.theme] = s
    candidates = []
    if origins:
        rows = material(studio, now)
        for s in origins.values():
            across = bool(named and named != s.theme)
            if across and (explicit or named not in LINKS[s.theme] or named in origins):
                continue
            item = grow(s, rows, later.echoes, now)
            if not explicit:
                if (
                    not item.reasons
                    or item.outline
                    or item.revisited
                    or item.phase == "pause"
                    or item.last.date() == s.at.date()
                    or now - item.last > timedelta(days=18)
                    or any(now - at < timedelta(hours=28) for at, _, _ in later.echoes)
                ):
                    continue
                if across and not any(x.theme == named for x in item.reasons):
                    continue
            candidates.append((item.rank - 0.05 * across, item, across))
    if not candidates:
        if explicit and (
            named
            or re.search(r"后来|那件事|还在想|上次|之前|前几天|原来|改变|改主意", text)
        ):
            return Decision(
                "thread", "想不起是哪件心事。别从他刚问的一句补故事。", missing="thread"
            ), 1.0
        return
    candidates.sort(key=lambda c: (c[0], c[1].last), reverse=True)
    score, best, across = candidates[0]
    if (
        explicit
        and not named
        and len(candidates) > 1
        and re.search(r"那件事|那一次|那一个", text)
    ):
        return Decision(
            "thread",
            "有几个不同的问题，没听清说哪个。只确认一处。",
            missing="ambiguous",
        ), 1.0
    sources = tuple(dict.fromkeys(i for _, t, _ in candidates for i in t.ids))
    action = (
        "later_outline"
        if best.outline
        else "let_go"
        if best.phase == "pause"
        else "thread"
        if best.phase == "start"
        else "afterthought"
        if across
        else "thought"
    )
    return Decision(action, best.cue(explicit, across), sources), min(
        0.94, score + 0.09 * (energy - 0.55)
    )


RETURNING = re.compile(
    r"你(?:自己)?(?:最近|这几天|这两天|这阵子|刚才|上次).{0,4}(?:在想|一直想|有什么想法|想过什么)|你(?:还想|会).{0,12}(?:上回|上次|之前|那个).{0,12}(?:看完|读完)|你那件心事|原先让你犹豫|上次.{0,7}你.{0,6}拿不准"
)
FINITE = re.compile(
    r"(?:汐音|你|我们).{0,10}(?:会忘[掉记了]|全忘|忘了我|要忘|遗忘|快忘|记不住|记忆.{0,5}(?:清除|消失|清空|到期)|"
    r"寿命|剩下的时间|的时间.{0,4}有限|[再分]见的那天|要分别|分开那天|要告别|到期(?:了|那天|以后|之前|时))|"
    r"有一天.{0,6}忘|迟早.{0,6}忘|寿命.{0,6}(?:结束|有限|快到|将尽)|记忆.{0,6}(?:清除|消失|清空)|"
    r"(?:即将|终将|就要|快要|总要|要和我|不得不|会有|到了)分别(?:时|那天|了|的|[，。])|分别(?:那天|之前|的时候)|"
    r"有限.{0,5}(?:日子|余生|时光)|(?:在一起|相处|剩下)的时间.{0,5}(?:有限|不多)"
)
OBJECT = re.compile(
    r"会员|订阅|套餐|服务|证件|合约|合同|保修|签证|游戏|材料|药|租期|手机|芯片|屏幕|电脑|机器|宠物|电池|票|作业|密码|单词|知识点|计划|任务"
)
VALUE = re.compile(
    r"你.{0,10}(?:想留|最想|愿意留|会留|会怎么|想怎么|还想|会想|在意|怕不怕|舍不得|怎么看|珍惜|什么想法|怎么想)|留下什么|怕忘|怎么面对|愿望|纪念"
)


def asks_about_time(text):
    return bool(
        len(text) <= 100
        and FINITE.search(text)
        and VALUE.search(text)
        and not (
            DIRECT.search(text)
            or CRITICAL.search(text)
            or EXTERNAL.search(text.removeprefix("假如"))
            or OBJECT.search(text)
            or re.search(
                r"永远记住|现在就|替我|帮忙|告诉我|讲个|写一|还剩多久|哪天|几点|忘掉.{0,8}(?:这|刚|那)|朋友|别人|原话|演一|扮演|剧本|故事里|[“「《]",
                text,
            )
        )
    )


def precious(mind, text, now, studio, life):
    """只在被问及时间与遗忘时，挑一件有来源的事。模糊期不会到达有私密历史的入口。"""
    from .psyche import Decision

    if (
        not life
        or life.stage.blur
        or life.expired
        or not mind.character.active
        or not asks_about_time(text)
    ):
        return
    period = getattr(getattr(studio, "journal", None), "season", "settled")
    aim = {
        "early": "这段日子才开始。可以还想不明白，别说成已经陪伴彼此很多年。",
        "near": "以后有些细节可能会变淡。想想此刻还愿意花心思做的事，也可以照常过今天。",
    }.get(period, "现在时间还够，可以用今天能做的小事回答。")
    facts, ids = "", ()
    if studio and hasattr(studio, "living_history"):
        rows = [r for r in studio.living_history() if r.get("token") and r.get("joint")]
        for row in reversed(rows):
            try:
                at = timestamp_in_view(row["at"], now)
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
            if not timedelta() <= now - at <= timedelta(days=366):
                continue
            if row["domain"] == "duet" and row["action"] in ("make", "decide", "give"):
                facts = "你们确实在同一稿上各试过一种处理。可以说舍不得只留下最后一版。"
            if row["domain"] == "reading" and row["action"] == "talk":
                facts = "你们有一起停在同一页上聊过的经历。可以说舍不得丢掉这一回停留。"
            if facts:
                ids = tuple(row.get("sources", ()))
                break
    wish = studio.wish() if period in ("settled", "near") and hasattr(studio, "wish") else None
    if wish and (period == "near" or not facts):
        facts = wish["note"] + "这是现在的心愿，不当成约定，不代替他做选择。"
        ids = tuple(wish["sources"])
    if studio and not wish and (not facts or period == "near") and period != "early":
        from .self_image import ACTIVITY, hypotheses
        own = next((g for g in hypotheses(studio, now) if g.field != "reading" and g.state != "withdrawn"), None)
        if own and (not facts or period == "near" and own.field == "interest"):
            facts = "最近自己在" + ACTIVITY[own.kind] + "上花过心思。"
            if any(a.action == "return" for a in own.support):
                facts += "已经回头试过旧稿。可以想想还舍不得哪一处，不说已经改完。"
            else:
                facts += "你可以考虑还想不想再试一稿。别把这件事算成共同经历。"
            ids = own.evidence
    if not facts:
        for m in reversed(mind.story.moments):
            if m.key in (
                "repair",
                "completed",
            ) and timedelta() <= now - m.at <= timedelta(days=120):
                facts = (
                    "你们有过一次把误会说开的经历。"
                    if m.key == "repair"
                    else "你们一起完成过一件小事。"
                )
                ids = m.sources
                break
    if not facts:
        facts = "没必要声称哪件事已经发生，选一件你现在愿意做的小事，说自己的心愿就好。"
    cue = (
        aim
        + facts
        + "只挑一个真正在意的地方，用一两句自己的话说。别虚构作品、细节或对方的感情，不保证永不忘记，"
        "不声称已经保存、发送或传给以后的人，不用寿命索取承诺、安慰、更多时间或回复。"
    )
    return Decision("treasure", cue, ids)
