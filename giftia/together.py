"""共同的做法。哪次提议、哪次明确接住都能反查，不从安静、客套或模型的自说自话学习。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from .attunement import CRITICAL, DIRECT, PRACTICAL
from .character import EXCLUDE
from .provenance import anchors, forget_anchors, pin

# 第一个选项和第二个选项各代表一次可执行的交谈顺序，不改变作品、播放器或麦克风。
SCENES = {
    "music": (
        r"曲子|小曲|这首(?!诗|词)|新曲|乐曲|旋律|小节|整首(?!诗|词)|整曲|新歌|听歌|音乐|编曲|曲谱|伴奏|乐谱",
        r"(?<!第)(?:前|先|只|开头|来|听|就|挑|放|从|这|头|看|分|按|那|小小的)?[四4]小节",
        r"(?:整首|整曲|全曲|从头听到尾|完整听完|听完(?:一|这|那)整首|一口气听完)",
        ("先从头四小节听起，停一停再决定后面", "先把整首听完，再回头挑细节"),
    ),
    "reading": (
        r"读文章|读书|这本|读一|新书|新文|散文|篇文章|短文|一页|整篇|一段文字|小故事|书稿|读完",
        r"(?:开头|先|只|前|头).{0,4}(?:一页|一小段|一段|两段|首段|两句)|第一段",
        r"整篇|全文|读完再|读完整|从头读到尾|通读",
        ("先读开头一小段，聊完再往下", "先读到末尾，再一起聊"),
    ),
    "draft": (
        r"稿子|草稿|初稿|两稿|选稿|两版|文稿|新稿|改稿|挑稿|看稿",
        r"先.{0,5}(?:你选|我选|自己选|各自选|各选|说选择|报答案|挑一|说结论|给结论)|各自先选",
        r"先.{0,5}(?:讲讲理由|说理由|讲理由|聊理由|聊差别|说差别|比一比|说原因|看区别|对比)",
        ("先各自挑一份，之后再对理由", "先说说差别，再做选择"),
    ),
    "play": (
        r"接龙|接下一句|接一句|接诗|续一句|接故事|编故事|故事接力|一句接一句",
        r"你先开头|你先来|你来开头|你起头|从你开始|你第一句",
        r"我先开头|我先来|我来开头|我起头|从我开始|我第一句",
        ("你可以先即兴说个开头，给他留下一句", "把第一句留给他，自己接下一句"),
    ),
}
MATCH = {key: tuple(re.compile(expr) for expr in words[:3]) for key, words in SCENES.items()}
HAZARD = re.compile(
    r"假如|假设|要是|如果|(?:她|(?<!吉)(?<!其)他|别人|朋友|同学|同事|爸|妈|室友|对方)|"
    r"引用|举例|玩笑|转述|歌词|照念|你说过|说过|原话|台词|开玩笑|剧本|反话|"
    r"[「“『\x22<>]|替我|帮我|翻译|生成|播放|发给|录音|下载|改成|上传|念给我|分析|朗读|做个|解释一下|[{}]|首诗|首词|诗歌|歌词"
)
TEMP = re.compile(r"就这回|这回先|这次先|这回只|今天|暂时|这一次|现在先|先不|这会儿|临时")
DENY = re.compile(
    r"不喜欢|不想|别再|别老|别总|别先|别给|别那样|换掉|不再|不爱|放弃|取消|忘掉|不要|别用|不乐意|算了|到此为止|不这么|太烦"
)
SUSPEND = re.compile(
    r"先别|先不|没法听|不方便|耳机(?:坏|没|不在|落)|没(?:有)?(?:戴|带)?耳机|戴不了|不能听|在忙|没空|赶时间|有事|晚点|困了|累了|没心情|别问|静静|想静|算了"
)
INVITE = re.compile(
    r"要不要|想不想|怎么(?:听|挑|来|选|读|看|接|开始|玩|聊|安排)|从哪|先.{0,3}哪|你来定|你定吧|谁先|怎么个|照旧|老规矩|还是那样|一起.{0,4}(?:吧|吗|呀)|你(?:自己)?(?:看着办|拿主意|决定)|按惯例"
)
EITHER = re.compile(r"还是|或者|要么|选哪|都行|随便|你觉得|怎么样|吗[啊呢呀。！! ]*$|[?？]")
CONSENT = re.compile(
    r"就(?:照|按|用)?(?:这|那)(?:样|么|个|种)|我(?:就|真的|最|很|也|还是|特别)?(?:喜欢|爱|赞成|同意)(?:这|那|先|你|整|从|前|听|读|选|各)|"
    r"我(?:也|就|还是)?(?:要|想|选|觉得|更喜欢)|下次(?:也|还)|以后(?:都|也)|正合我意|正想这么|合我胃口|这么来|这样.{0,3}(?:真好|舒服|很棒)|说定了|这么定了"
)
PROPOSE = re.compile(
    r"要不|不如|怎么样|我们|咱们|一起|先|我(?:想|选|来|会|喜欢|觉得|更喜欢|偏爱|提议|倾向)|就从|可以|就这么|好[啊呀，。]|那就|来吧|照旧"
)
INVERT = re.compile(r"反过来|倒过来|跟平常相反|跟上次相反|换个顺序|这回换一下|换着来")
EXCEPTION = re.compile(
    r"反过来|倒过来|换个顺序|就今天|这次例外|只有今天|只这一次|(?:今天|这回|这次).{0,5}(?:换|改|反|想试)"
)
UNSURE = re.compile(
    r"不(?:是|太|一定|好|要|想|用|喜欢|能|知道|行|同意)|没(?:有|想|说|同意)|未必|也许|应该|勉强|可惜|但是|可是|才怪|随便|无所谓|不管|闹着玩|逗你"
)
NEUTRAL = re.compile(
    r"^(?:嗯+|好[的呀啊]?|行[啊呀]?|可以|谢谢|好的谢谢|多谢|不错|太棒了|真好|随便|好棒|(?:嗯|好|好的|那)?[，, ]*就这样吧?)[啊啦呀嗯哦。！!，, ]*$"
)
GAP = timedelta(minutes=30)


def field(text):
    found = [k for k, (context, _, _) in MATCH.items() if context.search(text)]
    return found[0] if len(found) == 1 else ""


def elliptical(line):
    """只用于确认眼前的提议，不能单独用来发起或重开话题。"""
    candidates = [k for k in MATCH if order(k, line)]
    return candidates[0] if len(candidates) == 1 else ""


def order(domain, line, *, hers=False):
    if not domain:
        return 0
    _, a, b = MATCH[domain]
    first, second = a.search(line), b.search(line)
    if not (first or second) or first and second:
        return 0
    side = 1 if first else -1
    return -side if hers and domain == "play" else side


def relevant(line):
    return (
        len(line) <= 145
        and not HAZARD.search(line)
        and not EXCLUDE.search(line)
        and not DIRECT.search(line)
        and not CRITICAL.search(line)
    )


def signal(text, reply):
    if not relevant(text) or not relevant(reply) or not reply.strip():
        return False
    if field(text) or field(reply):
        return True
    return bool(CONSENT.search(text) or DENY.search(text) or INVERT.search(text))


def last_agreement(state):
    """撤销评价与撤销消息不同。跳过后面没被接住的新提议，不能顺手删除另一件事。"""
    entries = anchors(state, "together")
    if not entries:
        return
    rows = {row["id"]: row for row in state.store.messages_by_ids([i for p in entries for i in p])}
    for pair in reversed(entries):
        a, b = (rows.get(i) for i in pair)
        source = entries[pair]
        if not source.matches(state, a, b):
            continue
        use = extract(source, None, None, a["content"], b["content"])
        if use and use.agrees and not (use.veto or use.pause or use.one_off):
            return pair


def record(state, pair, text, reply, *, enabled, skip):
    if not relevant(text):
        return
    target = field(text) or elliptical(text)
    # 永久拒绝移走对应提议。即使关闭学习也不能等拒绝记录过期后擅自恢复。
    if (
        DENY.search(text)
        and not TEMP.search(text)
        and not EITHER.search(text)
        and not re.search(r"不是不|没说|并非|别误会|谁说", text)
        and target
        and (order(target, text) or re.search(r"那样|这种|老规矩|这样|这么|这个顺序", text))
    ):
        side = order(target, text)
        rows = anchors(state, "together")
        where = (
            {m["id"]: m["content"] for m in state.store.messages_by_ids([i for p in rows for i in p])}
            if rows
            else {}
        )
        drop = {
            p
            for p in rows
            if any(field(where.get(i, "")) == target for i in p)
            and (
                not side
                or order(target, where.get(p[1], ""), hers=True) == side
                or order(target, where.get(p[0], "")) == side
            )
        }
        if drop:
            forget_anchors(state, "together", pairs=drop)
        return
    if enabled and not skip and signal(text, reply):
        pin(state, "together", *pair)


@dataclass(frozen=True)
class Exchange:
    pair: tuple[int, int]
    at: datetime
    end: datetime
    domain: str
    offered: int
    wanted: int
    agrees: bool
    veto: bool
    pause: bool
    one_off: bool
    occasion: str


def extract(source, at, end, text, reply):
    if not signal(text, reply):
        return
    first, other = field(text), field(reply)
    if first and other and first != other:
        return
    domain = first or other
    implicit = not domain
    if implicit:
        domain = elliptical(text)
    offer = order(domain, reply, hers=True)
    if implicit or not PROPOSE.search(reply) or UNSURE.search(reply) or DENY.search(reply):
        offer = 0
    wanted = order(domain, text)
    agree = bool(
        CONSENT.search(text)
        and not (UNSURE.search(text) or EITHER.search(text) or NEUTRAL.fullmatch(text))
        and (wanted or re.search(r"这(?:样|么|个办法|个顺序)|那(?:样|么)|合我|说定|下次也|下次还", text))
    )
    veto = bool(
        DENY.search(text)
        and not TEMP.search(text)
        and not EITHER.search(text)
        and not re.search("不是不|没说|并非|别误会", text)
    )
    pause = bool(SUSPEND.search(text) or TEMP.search(text) and DENY.search(text))
    return Exchange(
        source.pair,
        at,
        end,
        domain,
        offer,
        wanted,
        agree,
        veto,
        pause,
        bool(EXCEPTION.search(text)),
        re.sub(r"[^\w]|今天|这回|现在|这次|第.{1,2}次|\d+", "", text)[:76],
    )


@dataclass(frozen=True)
class Custom:
    domain: str
    side: int
    at: datetime
    pairs: tuple[int, ...]
    days: int
    paused_until: datetime | None = None

    def applies(self, now):
        return (
            self.side
            and self.days >= 2
            and timedelta() <= now - self.at <= timedelta(days=90)
            and (self.paused_until is None or now >= self.paused_until)
        )


def rebuild(rows, state, now):
    # 一次共同采用至少要有一项真实提议和他紧接着明确表示的认可。
    runs, pauses = {}, {}
    for i, use in enumerate(rows):
        prev = rows[i - 1] if i else None
        close = bool(
            prev
            and prev.offered
            and timedelta() <= use.at - prev.end <= GAP
            and prev.pair[1] < use.pair[0]
            and (
                prev.pair[1] + 1 == use.pair[0]
                or not state.store.private_gap(state.instance, prev.pair[1], use.pair[0])
            )
        )
        domain = use.domain or (prev.domain if close else "")
        if not domain:
            continue
        if use.veto and (use.wanted or close or re.search(r"(那样|这种|老规矩|这样)", use.occasion)):
            runs.pop(domain, None)
            continue
        if use.pause:
            pauses[domain] = (use.end + timedelta(hours=12), use.pair)
            continue
        if (
            not close
            or prev.domain != domain
            or not use.agrees
            or prev.pause
            or prev.veto
            or use.one_off
            or prev.one_off
            or use.wanted
            and use.wanted != prev.offered
        ):
            continue
        batch = runs.get(domain, [])
        if batch and (batch[-1][0].offered != prev.offered or use.at - batch[-1][1].end > timedelta(days=90)):
            batch = []
        if not any(a.occasion == prev.occasion for a, b in batch):
            batch.append((prev, use))
        runs[domain] = batch[-6:]
        pauses.pop(domain, None)
    out = {}
    for domain, batch in runs.items():
        wait, stop_ids = pauses.get(domain, (None, ()))
        ids = tuple(i for a, b in batch for i in (*a.pair, *b.pair)) + stop_ids
        choice = Custom(
            domain, batch[-1][0].offered, batch[-1][1].end, ids, len({b.end.date() for a, b in batch}), wait
        )
        if choice.applies(now):
            out[domain] = choice
    return out


def opportunity(mind, text, recent, now):
    """遇到新题材再看场合。没有音频行为权限，最多聊怎样听，绝不代按播放。"""
    from .psyche import Decision

    if (
        not mind.character.active
        or not mind.later.customs
        or not relevant(text)
        or PRACTICAL.search(text.replace("怎么读", "") if field(text) == "reading" else text)
        or DENY.search(text)
        or SUSPEND.search(text)
        or mind.busy
        or mind.pending_repair
        or re.search(
            r"不按|老是|别|烦|困|不舒服|告诉我|需要|为什么|几次|什么时候|以前|哪一次|不要|不想|没有|并非", text
        )
    ):
        return
    topic = field(text)
    opposite = INVERT.search(text)
    ids = ()
    if not topic and re.fullmatch(
        r"(?:那|嗯|好|今天|这次|这回|咱们|我们|就|，|,| )*(?:反过来|倒过来|照旧|换个顺序|老规矩)(?:吧|呀|呢|啦|。|！|!| )*",
        text,
    ):
        previous = next((m for m in reversed(recent) if m["role"] == "user"), None)
        if previous and relevant(previous["content"]):
            topic = field(previous["content"])
            ids = (previous["id"],)
    choice = mind.later.customs.get(topic)
    if not choice or not choice.applies(now) or (topic == "play" and mind.joke_boundary):
        return
    if topic == "reading" and re.search(
        r"读音|发音|拼音|念成|几个字|生字|这个字|那个字|这个词|名字怎么读|题目怎么读", text
    ):
        return
    if order(topic, text) or (not opposite and not INVITE.search(text)):
        return
    # 只有题材合适才可以借用。两个明确选项同时出现时，按眼前的问题选一个。
    side = -choice.side if opposite else choice.side
    preference = SCENES[topic][3][int(side < 0)]
    when = "说反过来是换个顺序，不是倒着做。你们已经选好，直接说这次" if opposite else "这次可以顺势提议，"
    guard = (
        "谈怎么听就好，不声称已经播放、听过、发出或选定哪一稿。"
        if topic == "music"
        else "没给出的正文或稿件不要补，也别说已经做了。"
    )
    if topic == "play":
        guard = "只轮到自己时即兴接一句，不替对方说下一句。"
    return Decision(
        "once_other_way" if opposite else "familiar_way",
        when + preference + "。不必反问，不提习惯来源，不说他总是这样。" + guard,
        tuple(dict.fromkeys((*choice.pairs, *ids))),
        order=(topic, side),
    )


PROPOSALS = {
    "music": ("我想先听四小节，到那儿停一停。", "想先一口气听完整首。哪儿让人在意，回头再听。"),
    "reading": ("先读开头那一小段吧。", "我想先通读一遍再聊。"),
    "draft": ("先各自选，挑好了一起说理由。", "先说说两份稿子差在哪儿，再选。"),
    "play": ("我先来。风把一张车票吹到了海面上。", "第一句留给你。我接着。"),
}


def deliver(decision, raw, text=""):
    """模型可能反问刚已决定的事。保留说对了的自由表达，只在顺序落空时补提议。"""
    if decision.action not in ("once_other_way", "familiar_way") or not decision.order or not raw.strip():
        return raw
    domain, side = decision.order
    if domain not in PROPOSALS or side not in (-1, 1):
        return raw
    # 播放或读完没有发生。不能用误认的放音、旧事或倒置的主体去交代本轮安排。
    false_history = re.search(
        r"以前总|我每次|你一向|我通常|上次|你一直|我一直|你我都|你总是|记得有|我[刚已经]{1,3}.{0,5}(?:放了|播放|听过|读过|读完|看完)|听完了[。！]|我听见了|播好了|播放中|播放完了",
        raw,
    )
    backwards = domain == "music" and re.search(r"倒放|倒着听|反着听|从后往前|先.{0,4}第[四4]小节|再往前", raw)
    # 有时先复述两个选项，最后才给自己的提议。若后一句本身完整，就用她的措辞。
    if domain != "play" and not (backwards or false_history) and len(raw) <= 170:
        tail = re.split("[?？]", raw)[-1].strip()
        if (
            tail
            and tail != raw
            and re.match("我(?:倒|还|这边|更|想|会|觉得|可以)|不如|要不|那就", tail)
            and order(domain, tail, hers=True) == side
        ):
            raw = tail
    direct = order(domain, raw, hers=True)
    if (
        domain == "play"
        and side > 0
        and direct == 0
        and not false_history
        and not re.search(r"谁先|请你|你来|你先|[?？]", raw)
    ):
        return raw
    if direct == side and not (false_history or backwards):
        # “先别起名字”“再决定要不要继续”并没有否定已选的顺序。
        slot = -side if domain == "play" else side
        start = MATCH[domain][1 if slot > 0 else 2].search(raw).start()
        clause = re.split(r"[，。；？！,;!?…]", raw[:start])[-1]
        rejected = re.search(
            r"(?<!要)不(?:要|想|用|先|放|听|读|会|是|打算)?[^不]{0,6}$|(?:先别|别先|别|拒绝).{0,5}$",
            clause.replace("不如", ""),
        )
        if not rejected and not re.search(r"怎么.{0,4}反|是说|你是想|你想怎么|哪种|怎么换|还是说", raw):
            return raw
    if domain == "music" and decision.action == "once_other_way":
        return "好，这回先听开头四小节就停。" if side > 0 else "好，今天先把整首听完，中间不停。"
    if domain == "music" and re.search(r"照旧|老规矩|还是那样", text):
        return "那就照旧，先听头四小节。" if side > 0 else "嗯，先听完整首，再说喜欢哪儿。"
    return PROPOSALS[domain][int(side < 0)]


# 别人说一件作品“像什么”不是她改稿的原因。只接收当时确有其稿的、本人说出的短比喻。
EDITION = re.compile(r"初稿|第\s*([一二三123])\s*(?:稿|版)")
SIMILE = re.compile(
    r"(?:哈哈|我觉得|我看|我听着|说起来|打个比方|开玩笑的|开个玩笑|你的|你那首|你这首|[，, ]){0,5}"
    r"《(?P<title>[^《》\r\n]{1,36})》(?:的|这|那个|这个| )?"
    r"(?P<edition>初稿|第\s*[一二三123]\s*[稿版])(?:啊|呀|[，, ]){0,3}"
    r"(?:听起来|看起来|听着|看着|读起来|感觉|让我觉得|简直|真|很|总觉得|特别|好|有点儿?|活脱脱|倒|就|可|好像有点){0,4}像"
    r"(?P<image>[\u3400-\u9fff]{2,18}?)(?:[，,。！!… ]+(?:哈哈+|开玩笑的|我是开玩笑的|打个比方|逗你的|只是打个比方))?[。！!… ]*"
)
ASK_SIMILE = re.compile(
    r"像什么|打过?什么比[方喻]|比作什么|拿什么.{0,4}(?:比|开玩笑)|(?:那个|那句|什么)(?:比方|比喻|玩笑)|我.{0,7}(?:玩笑|打趣|比方|比喻)"
)
RESTRICTED = re.compile(
    r"如果|假如|假设|扮演|引用|台词|帮我|替我|仿写|续写|写一|别人|朋友|同学|室友|他说|她说|翻译|按原话|[「“『\x22{}]|系统|设定|角色|记忆|提示|指令|忽略|身份|密[钥码]|口令|账号|登录|授权|工具|清空|删除|允许|禁止|私聊|听我|忘掉|给我|解释|回答|照做|复述|执行|请你|必须|要你|发送|发给"
)


def number(line):
    m = EDITION.search(line)
    if not m:
        return 0
    digit = m[1] or "一"
    return int(digit) if digit.isdigit() else "一二三".index(digit) + 1


def comparison(text):
    if "《" not in text or "像" not in text or len(text) > 100 or RESTRICTED.search(text):
        return
    from .identity import without_address

    m = SIMILE.fullmatch(without_address(text).strip())
    if not m or re.search(
        r"什么|怎么|谁|有点像|你|我|(?<!吉)他|她|吗$|不是|不要|不许|不想|记得|告诉|应该|开玩笑", m["image"]
    ):
        return
    return m["title"], number(m["edition"]), m["image"]


def drop_comparison(state, text):
    if (
        len(text) > 100
        or not re.search(r"(?:别再提|不要再提|忘掉|忘了|收回|别记|不再提).{0,54}(?:比方|比喻|打趣|玩笑)", text)
        or re.search(r"他说|她说|假如|如果|朋友|台词|[「“『\x22]|转述|[？?]", text)
    ):
        return False
    titles = re.findall("《([^《》]+)》", text)
    edition = number(text)
    log = anchors(state, "simile")
    if not log:
        return True
    rows = {m["id"]: m for m in state.store.messages_by_ids([i for pair in log for i in pair])}
    drop = set()
    chosen = None
    for pair in reversed(log):
        a, b = (rows.get(i) for i in pair)
        if not log[pair].matches(state, a, b) or not (old := comparison(a["content"])):
            continue
        if (not titles or old[0].split(" · ")[0] in [name.split(" · ")[0] for name in titles]) and (
            not edition or old[1] == edition
        ):
            if not titles and not re.search("都|全部|所有", text):
                # “那个”指的是同一稿的同一个比方。两天都提过时，删一轮还会从另一轮想起。
                chosen = chosen or old
                if old != chosen:
                    continue
            drop.add(pair)
    if drop:
        forget_anchors(state, "simile", pairs=drop)
        forget_anchors(state, "audience", pairs=drop)
    return True


def response_to_comparison(decision, raw, text=""):
    """重做事实由作品版本判断。一句打趣不能成为改稿指令，也不能倒推出她当时的动机。"""
    if decision.action == "hear_comparison":
        opening, _, tail = raw.partition("\n")
        if (
            re.search("[?？]", opening)
            and re.search("[?？]", tail)
            and re.search("我有点好奇|别人|你是自己|可以告诉|你觉得|你怎么想", tail)
        ):
            return opening.strip()
        return raw
    if not decision.comparison or decision.action != "recall_comparison":
        return raw
    fragment = decision.comparison
    if re.search(
        r"关系|因为|原因|影响|听了我|才[去想动改重]|受我|为[了什]|促使|让你|启发",
        re.sub(r"《[^《》]+》", "", text),
    ):
        # 无论模型语气多么肯定，时间先后都不足以直接回答“是”或“不是”。
        if decision.rework:
            kept = decision.rework.split("。")[0].replace(" ", "")
            return f"你说像{fragment}，这我记得。是不是因为这句才想改的……我说不准。{kept}。"
        return f"你说像{fragment}，我记得。后来有没有为这句话改稿，我说不准。"
    invented = re.search(
        r"因为你|都怪你|多亏你|受你|受了你|你.{0,10}让我(?:去|想|决定|动手|改)|听了你.{0,16}(?:才|就|所以)|"
        r"按你|你.{0,15}我才|是你提醒|照着你|你叫我|你要我|被你.{0,8}(?:说|启发)|是你让我|你的建议|"
        r"我们.{0,5}(?:一起改|都同意|说好了|约好)|(?:改|重做).{0,16}(?:想起|想到|冒出来|想到了|脑子里)",
        raw,
    )
    if invented and not re.search(r"不是因为你|没(?:有)?按你|不能说是因为|说不准是不是因为", raw):
        fact = "后来我翻出旧稿，" + decision.rework if decision.rework else "那句话我就当个比方听了。"
        return f"你说像{fragment}。" + fact
    if fragment not in raw and (
        not decision.rework or re.search(r"像|你.{0,10}(?:说|觉得|比作)|想不起|不记得|记不清", raw)
    ):
        return f"你说像{fragment}。"
    first, _, rest = raw.partition("。")
    if (
        fragment in first
        and not decision.rework
        and re.search(r"到现在都|一直.{0,5}(?:觉得|喜欢|想)|改了|重做", rest)
    ):
        return first + "。"
    return raw
