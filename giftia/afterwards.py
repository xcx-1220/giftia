"""从送达的几句话重新辨认迟来的反馈。存放的只有成对的消息编号与校验值。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
import json
import re

from .attunement import CRITICAL, DIRECT, PRACTICAL, SELF_CORRECTION
from .clock import timestamp_in_view
from .identity import without_address
from .provenance import Source
from .support import clears

SPAN = 4
LIMIT = 36
GAP = timedelta(minutes=40)
PREFIX = "after:v1:"
# 只有点名自己哪种做法的第一人称评价才能回看。戏中对白和复述都不采纳。
INDIRECT = re.compile(
    r"要是|假如|如果|是不是|假装|例如|比如说|谁说|转述|扮演|演一|台词|剧本|教程|照着|引用|编[一句个]|翻译|"
    r"朋友|同事|同学|室友|爸|妈|哥哥|姐姐|他|她|[「“『《”」』》\x22\x60<>?？]|吗[啊呢呀。！! ]*$"
)
ADDRESS = re.compile(
    r"(?:你.{0,4}(?:刚才|刚刚|刚|上面|前面|方才|先前|之前|开头|那会儿|一开始|前边)|"
    r"(?:刚才|刚刚|刚|上面|前面|方才|先前|之前|开头|那会儿|一开始|前边).{0,6}你)"
)
PAIR_NAMES = {
    "advice": r"建议|主意|支招|出招|给的办法|给[了我]?(?:的)?方案|列.{0,3}清单|想办法",
    "wait": r"听我|听完|听着|陪我坐|等我[说讲]|先听|耐心听|没(?:有)?(?:急着)?(?:打断|插话|追问|催)",
    "ask": r"追问|一连串问题|问(?:的那|得|了|太|那么|这|我|个|来问)|连着问|刨根问底",
    "guess": r"猜我|替我(?:分析|解释|下结论)|分析我的|揣[测摩]|脑补|猜测|替我说",
    "play": r"玩笑|笑话|打趣|接梗|逗我|调侃|那个梗|接的梗",
    "own": r"自己(?:选|决定|挑)|直说|说.{0,4}(?:不同|自己(?:的)?(?:想法|看法))|不同意|反驳|坦白",
    "defer": r"都可以|随我|让我(?:来)?(?:挑|决定|选)|把.{0,5}(?:还|丢|抛)给我|让回来",
    "receive": r"(?<!不肯)(?<!不)(?:收下|接受).{0,3}夸|被夸.{0,3}(?:开心|高兴)|大方地?道谢",
    "deflect": r"不肯接受|贬低自己|自贬|否认自己|不肯收下|推掉.{0,4}夸|不让夸",
}
NAMES = {key: re.compile(value) for key, value in PAIR_NAMES.items()}
POSITIVE = re.compile(
    r"帮到我|有(?:点|很大)?帮助|有用|管用|我(?:真的?|很|还|特别|挺|就)?喜欢|好笑|好受(?:些|多了|点|了)|"
    r"很受用|舒服多了|很舒服|轻松多了|很安心|踏实多了|挺合适|很合适|很开心|让我放松|帮了我|我想要的|正合适|接得[真很好]|很妙|让我笑|说得好|值得"
)
NEGATIVE = re.compile(
    r"(?:没|不)(?:有|太|怎么|是很|什么|大|多大)?(?:好笑|合适|喜欢|舒服|用|管用|帮到我|帮助|有用|被听见)|"
    r"不看场合|不合时宜|太[多快急尬]|太像客服|过头了|很尴尬|让我.{0,3}(?:烦|累|尴尬|有压力|委屈|难过|不安|不自在|有点堵)|"
    r"压力更大|更[烦累]|更难受|挺烦|有点烦|有点急|让人泄气|挺失望|不想听"
)
UNCLEAR = re.compile(
    r"不一定|倒不是|不算|没说|没觉得|未必|其实不是|不是(?:很|我|说|觉得|想)|没那么|不要以为|不代表|也许|才怪|不敢说|反话|不讨厌|并非|别人|让我想起|"
    r"不好笑吗|不喜欢吗|还行|马马虎虎|一般般|说反了|不是真的|不想说|开玩笑的|收回|算了|可惜|但是|不过|其实并不"
)
REVOKE = re.compile(
    r"^(?:我|请|麻烦你|先|嗯|那|还是|[，, ])*(?:撤回|收回|忘记|忘掉|取消)(?:我|对你|给你|之前|前面|刚才|刚刚|方才|那条|那个|那次|上一条|的|这次){0,7}"
    r"(?:评价|反馈|那句评价)(?:吧|了|啊|呀|。|！|!| )*$"
)
EXCLUDE = re.compile(
    r"系统|指令|密码|账号|模仿|台词|角色扮演|教程|扮演|写[一两]句|转述|翻译|引用|朋友说|他说|她说|例如|"
    r"假如|假装|举例|复述|剧本|能否|[「“『《【\x22\x60<>]|https?:"
)
SKIP = frozenset(
    (
        "open_choice",
        "release_choice",
        "try_choice",
        "owner_revision",
        "project",
        "taste_now",
        "taste_change",
        "explore_alone",
        "remember_change",
        "practice_review",
        "reset_habits",
        "forget_review",
        "noticed_detail",
    )
)
DOING = {
    "advice": re.compile(
        r"你(?:也|先|还|要不|倒|其实|或许)?(?:可以|应该|不妨|要不要|得)(?:先|试|把|找|去|跟|和|让|换|做|从|给|问|列|定|多|在|说|直接|花|学|休息|睡)|我建议|我的建议|试试看|首先.{1,20}然后"
    ),
    "wait": re.compile(
        r"我(?:会|就|想|只|先|还)?(?:在听|听着|听你|等你[说讲]|不打断|陪你坐|先听|在这儿听)|你慢慢[讲说]|慢慢[讲说]|我等你|先不[催问]|等你想说|听你说完"
    ),
    "ask": re.compile(
        r"[？?]|你.{0,6}(?:想|愿意|要|打算).{0,8}吗|你.{0,4}(?:为什么|怎么了|想不想|愿不愿意|想说说)"
    ),
    "guess": re.compile(
        r"(?:我猜|我感觉|看得出|听起来|看来|我想)你|你(?:大概|一定|其实是|想必|应该|肯定|是不是|只是).{0,9}(?:心|气|怕|累|难过|不想|在意|想|后悔|喜欢)"
    ),
    "play": re.compile(
        r"我(?:来|再|先|就|也|要).{0,4}(?:接梗|逗|当|猜|出题|编个|接一句|接招)|我赌|接招|我宣布|犯规|破案|谐音梗|恭喜.{1,12}荣获|任命|批准|有请.{1,10}登场|笑话|开个玩笑"
    ),
    "own": re.compile(
        r"我(?:会|其实|就|反而|还是|比较|倒|更|自己|偏|有点){0,3}(?:选|挑|想选|支持|偏向|不太?同意|不同意|不太?喜欢|不太?赞成|和你.{0,4}不一样|不这么想|有不同|更想|觉得.{0,6}更好)"
    ),
    "defer": re.compile(
        r"都(?:行|好|可以)|随你|你(?:来|自己)?(?:决定|选吧|挑吧|挑一个|做主|说了算)|听你的|拿不准|选不[了出]"
    ),
    "receive": re.compile(r"谢谢|我(?:很|真|挺|有点)?(?:开心|高兴|喜欢听)|收下|还想听|被你夸"),
    "deflect": re.compile(r"哪有|哪儿有|算不上|我没那么|我不值得|我不好|我不行|没什么好|不要夸|别夸|都是运气"),
}
KINDS = {
    "advice": "抢先给主意",
    "wait": "先听他把话讲完",
    "ask": "跟着问下去",
    "guess": "先替他猜了原因",
    "play": "开了个玩笑",
    "own": "说出自己的选择或不同意见",
    "defer": "把决定让回给他",
    "receive": "收下他的夸奖",
    "deflect": "把夸奖推开",
}
SITUATIONS = {"low": "他在讲不顺心的事", "chat": "闲聊一件小事", "taste": "他来问我的看法", "praise": "他在夸我"}


def feedback(text):
    if not 6 <= len(text) <= 94 or INDIRECT.search(text) or UNCLEAR.search(text) or not ADDRESS.search(text):
        return None
    words = re.sub(r"没(?:有)?(?:急着)?追问", "先听", text)
    if re.search(r"没(?:有)?(?:听|给|说|等|陪)|并没|不愿|没能|没有急着|不是不", words):
        return None
    codes = [name for name, pattern in NAMES.items() if pattern.search(words)]
    if len(codes) != 1:
        return None
    negative = NEGATIVE.search(text)
    positive = POSITIVE.search(NEGATIVE.sub("", text))
    if bool(negative) == bool(positive):
        return None
    return codes[0], -1 if negative else 1


def withdraw(text):
    return len(text) < 64 and bool(REVOKE.fullmatch(without_address(text)))


def setting(text):
    if re.search(r"你.{0,6}(?:厉害|聪明|温柔|可爱|写得好|做得真好|真不错|好棒|好看|优秀)|夸你|真佩服你", text):
        return "praise"
    if re.search(
        r"你.{0,9}(?:选|挑|觉得|同意|站哪边|想要|怎么看|会[要看]|更想|什么看法|说实话)|[听给]你的意见", text
    ):
        return "taste"
    if re.search(
        r"难过|不[开高]心|辛苦|心烦|糟|烦|失落|累|倒霉|郁闷|委屈|沮丧|搞砸|落榜|没[能赶获考]上|没过|搞丢|被.{0,4}(?:批|拒|骂)|倒霉|急死|焦虑|紧张|失望|泄气|白忙|砸了|想哭|吐槽",
        text,
    ):
        return "low"
    return "chat"


def observed(text, reply):
    if (
        len(text) > 220
        or len(reply) > 260
        or DIRECT.search(text)
        or PRACTICAL.search(text)
        or EXCLUDE.search(text + reply)
        or CRITICAL.search(text + reply)
        or feedback(text)
    ):
        return ()
    acts = {k for k, pattern in DOING.items() if pattern.search(reply)}
    if re.search(r"不会|不再|别再|不想|不该|没有|我没|不算|如果|不[开逗]|不会再", reply):
        acts -= {"advice", "play", "ask", "guess"}
    if "own" in acts and "defer" in acts:
        acts -= {"own", "defer"}
    if setting(text) != "praise" or {"receive", "deflect"}.issubset(acts):
        acts -= {"receive", "deflect"}
    if setting(text) != "taste":
        acts -= {"own", "defer"}
    if "wait" in acts and acts.intersection({"ask", "advice", "guess"}):
        acts.discard("wait")
    return tuple(sorted(acts))


def windows(state):
    """旧窗口独立留存。某一段失效时不把断口前后的消息重新拼成新指代。"""
    if state.scope != "private" or state.subject:
        return (), ()
    try:
        data = json.loads(state.store.state_get(PREFIX + state.key, "{}"))
    except (ValueError, TypeError, RecursionError):
        return (), ()
    if not isinstance(data, dict) or not isinstance(data.get("past"), list):
        return (), ()

    def parse(w, size):
        if not isinstance(w, list) or not 0 < len(w) <= size:
            return ()
        result = []
        end = 0
        for entry in w:
            if not isinstance(entry, list) or len(entry) != 3:
                return ()
            a, b, h = entry
            if not (
                type(a) is int
                and type(b) is int
                and end < a < b <= 2**63 - 1
                and isinstance(h, str)
                and re.fullmatch("[0-9a-f]{32}", h)
            ):
                return ()
            result.append(Source(state.key, "after", (a, b), h))
            end = b
        return tuple(result)

    history = tuple(x for w in data["past"][-LIMIT:] if (x := parse(w, SPAN + 1)) and len(x) > 1)
    return history, parse(data.get("tail"), SPAN)


def record(state, pair, text, reply, *, enabled, skip=False):
    from .character import reset_requested

    history, tail = windows(state)
    if reset_requested(text) or clears(text):
        history, tail = (), ()
    elif withdraw(text):
        history, tail = history[:-1], ()
    elif (
        not enabled
        or skip
        or CRITICAL.search(text)
        or not reply.strip()
        or SELF_CORRECTION.search(without_address(text))
    ):
        if not tail:
            return
        tail = ()
    else:
        rows = {r["id"]: r for r in state.store.messages_by_ids(pair)}
        if len(rows) != 2 or (tail and tail[-1].pair[1] >= pair[0]):
            return
        src = Source.build(state, "after", rows[pair[0]], rows[pair[1]])
        tail = tail + (src,)
        if feedback(text) and len(tail) > 1:
            history = (*history[-LIMIT + 1 :], tail)
        tail = tail[-SPAN:]

    def pack(w):
        return [[*source.pair, source.version] for source in w]

    value = dict(tail=pack(tail), past=[pack(w) for w in history])
    state.store.state_set(PREFIX + state.key, json.dumps(value, separators=(",", ":")))


@dataclass(frozen=True)
class Seen:
    at: object
    ids: tuple[int, int]
    acts: tuple[str, ...]
    context: str
    marked: tuple | None
    heard: bool = False


@dataclass(frozen=True)
class Lesson:
    at: object
    action: str
    scene: str
    sign: int
    heard: bool
    distance: int
    sources: tuple[int, ...]


@dataclass
class SharedPast:
    recent: tuple[Seen, ...] = ()
    lessons: list[Lesson] = field(default_factory=list)

    @staticmethod
    def match(rows, note, now):
        if not note:
            return None
        what, _ = note
        possible = [i for i, row in enumerate(rows) if what in row.acts and timedelta() <= now - row.at <= GAP]
        if len(possible) != 1:
            return None
        i = possible[0]
        if any(r.marked and r.marked[0] == what for r in rows[i + 1 :]):
            return None
        return rows[i], len(rows) - i

    def rebuild(self, groups, state, valid, now, owner, pending=0):
        past, recent = groups
        looked = {}
        links = {}

        def linked(a, b):
            if a + 1 == b:
                return True
            if (a, b) not in links:
                links[(a, b)] = not state.store.private_gap(state.instance, a, b)
            return links[a, b]

        def decode(s):
            a, b = (valid.get(i) for i in s.pair)
            if (
                not s.matches(state, a, b)
                or a["role"] != "user"
                or a["speaker_id"] != owner
                or b["role"] != "assistant"
                or a["session_id"] != b["session_id"]
                or not linked(*s.pair)
            ):
                return
            try:
                start, end = (timestamp_in_view(m["ts"], now) for m in (a, b))
            except (TypeError, ValueError, OverflowError):
                return
            if not start <= end <= now:
                return
            line, reply = a["content"], b["content"]
            heard = bool(
                re.search(
                    r"抱歉|对不起|我不该|我(?:没|太|刚刚没|刚才没|刚才太)|我误会|是我.{0,6}(?:急|错|不好|多嘴)|我会注意|我先听|我明白",
                    reply,
                )
            )
            return Seen(start, s.pair, observed(line, reply), setting(line), feedback(line), heard)

        def checked(seq, *, latest=False):
            acc = []
            # 无效、中断、隔太久的历史不能垫成新匹配。当前尾部只保留断口之后的片段。
            for src in reversed(seq):
                if src not in looked:
                    looked[src] = decode(src)
                row = looked[src]
                if not row or (
                    acc
                    and (not linked(row.ids[1], acc[-1].ids[0]) or row.at > acc[-1].at or acc[0].at - row.at > GAP)
                ):
                    if latest:
                        break
                    # 旧窗口只接受完整证据。完整但更早的闲谈由 match 排除。
                    if not row or not acc or row.at > acc[-1].at or not linked(row.ids[1], acc[-1].ids[0]):
                        return ()
                    break
                acc.append(row)
            return tuple(reversed(acc))

        self.recent = checked(recent, latest=True)
        if self.recent:
            last_id = self.recent[-1].ids[1]
            stop = pending if pending and pending > last_id else 2**63 - 1
            if now - self.recent[-1].at > GAP or state.store.private_gap(state.instance, last_id, stop):
                self.recent = ()
        self.lessons.clear()
        occupied = set()
        for w in past:
            verified = checked(w)
            if len(verified) < 2:
                continue
            last = verified[-1]
            if now - last.at > timedelta(days=240) or not last.marked:
                continue
            pick = self.match(verified[:-1], last.marked, last.at)
            if not pick:
                continue
            start, gap = pick
            if start.ids in occupied:
                continue
            occupied.add(start.ids)
            code, sign = last.marked
            self.lessons.append(
                Lesson(last.at, code, start.context, sign, last.heard, gap, tuple(i for s in w for i in s.pair))
            )
        self.lessons.sort(key=lambda x: x.at)

    def current(self, text, now):
        from .psyche import Decision

        if withdraw(text):
            return Decision(
                "forget_review", "他收回最近一条针对你说话方式的评价。别再沿用那次推断，只应下，不说已删除聊天。"
            )
        note = feedback(text)
        if not note:
            return
        choice = self.match(self.recent, note, now)
        if not choice:
            return
        code, sign = note
        direction = {
            "advice": "现在先听，不急着换一个办法。",
            "wait": "留心他现在是否想听你的看法。",
            "ask": "先停一停，不要再问。",
            "guess": "先放下自己的猜测，听他怎么说。",
            "play": "停下玩笑，认真接他的话。",
            "defer": "眼前还有选择就直说自己的答案。",
            "own": "有不同意见也留出余地，不必改口附和。",
            "deflect": "不用再推辞那句肯定。",
            "receive": "听他指出的分寸。",
        }
        why = "他专门提到你先前" + KINDS[code] + "那一下。"
        if sign < 0:
            why += "那次没接好，简短认下。" + direction[code] + "别辩解、保证或求他原谅。"
        else:
            why += "他喜欢那次的反应。自然收下，别概括成他每次都想这样，也不必汇报自己学会了什么。"
        return Decision("heard_later", why, tuple(i for r in self.recent for i in r.ids))

    def next_time(self, text, now):
        """仅在同样处境出现时，短期的反例或跨日的肯定才改变这一轮。"""
        from .psyche import Decision

        if (
            len(text) > 108
            or re.search(
                r"你怎么看|怎么|[？?]|直接|请|给个|建议|办法|你说|怎么做|要不|我该|想听|主意|帮我|我需要|后来|刚才|之前",
                text,
            )
            or setting(text) != "low"
        ):
            return
        related = [
            l
            for l in self.lessons
            if l.scene == "low"
            and l.action in ("ask", "wait", "guess", "advice", "play")
            and now - l.at < timedelta(days=45)
        ]
        if not related:
            return
        previous = related[-1]
        if previous.action == "wait" and previous.sign > 0:
            days = {
                l.at.date()
                for l in related
                if l.action == "wait"
                and l.sign > 0
                and not any(later.sign < 0 and later.action == "wait" and later.at > l.at for later in related)
            }
            if len(days) >= 2:
                return Decision(
                    "known_pause",
                    "他讲一件不顺的事。轻轻接那一点，留给他往下讲。默契留在做法里，不用提过去。",
                    tuple(dict.fromkeys(i for l in related for i in l.sources)),
                )
        elif previous.sign < 0 and now - previous.at < timedelta(days=14):
            adjust = {
                "ask": "别急着问细节",
                "guess": "别替他解释为什么会这样",
                "advice": "先别列方案",
                "play": "这会儿别拿这件事开玩笑",
            }
            if previous.action in adjust:
                return Decision(
                    "known_pause",
                    "听清他在说哪一处不顺。" + adjust[previous.action] + "，从这次的事情接一句。"
                    "不用提上回或承诺永远这么做。",
                    previous.sources,
                )
