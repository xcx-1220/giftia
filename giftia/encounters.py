"""相处之后。只从当事人实际做的事和相邻的回应重建习惯，不保存印象分或原句。"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .afterwards import DOING, NEGATIVE, POSITIVE, withdraw
from .attunement import CRITICAL, DIRECT
from .character import ACTS, EXCLUDE, reset_requested
from .provenance import Source, anchors, forget_anchors, pin
from .support import clears
from . import together

# 一起谈一份草稿和被夸奖是两件事。需要先做、再有针对那种做法的反馈。
SHOWN = re.compile(
    r"初稿|半成品|草稿|还没(?:有)?(?:写|做|画|修|改|编|弄|定|收|谱)好?|没写完|只写了|只编了|才写了|还差几|还很粗|还乱着|打个样"
)
OFFER = re.compile(
    r"给你|你看|你听|先听|给你念|先念|念给|写了|[：:「“]|先看|开头是|试试这|有一句"
)
SHY = re.compile(
    r"不给|先不(?:拿|给|念|说|看)|不想给|等.{0,5}再给|以后再|还不能|不方便给"
)
ADMIT = re.compile(
    r"我(?:也|还|其实|真|有点|确实|一时|就|真的|挺|有些|不大|不太){0,3}(?:没把握|不懂|不清楚|拿不准|不知道|不确定|没想通|说不准|猜不出)|这.{0,4}我真?不会"
)
APOLOGY = re.compile(
    r"我(?:刚才|刚刚|好像|是|确实|又|好像是|自己)?(?:听错|理解错|想错|会错|猜错|说错|搞错|误会|弄错|打断|想岔|听岔|抢话|想多|接错|说早|没听|多嘴|问多)|抱歉|对不起|是我.{0,4}不对"
)
COMPLAINT = re.compile(
    r"你.{0,8}(?:错了|听岔|误会|搞错|又追问|打断|先别猜|想多|抢话|没听我|急着|随便猜)|(?:我不是(?:这个|那个|这层)|不是我(?:想表达)?的|你.{0,6}没(?:懂|明白|理解|听懂)我(?:的)?)意思|别替我.{0,4}(?:下结论|想|猜)|先让?我说完|不对[，。]"
)
ASK_FIRST = re.compile(
    r"(?:要|需|想|愿意|可以|方便|介意).{0,6}(?:听|一起想|我说|主意|办法|建议|意见).{0,7}(?:吗|么|不|？|\?)|先听.{0,10}还是.{0,6}(?:办法|意见|建议|想)"
)
GUESS = re.compile(
    r"我(?:猜|想)你|你其实|我早就知道|你就是|你肯定|我看得出来|你一定|你只不过"
)
GOOD_REPAIR = re.compile(
    r"这(?:样|次|回|句|下).{0,7}(?:听懂|明白|对[了啦]|就好|好些|好点|舒服|好多|没问题|接住|没猜|没追问)|对[，。！! ]*(?:就是|我说的|这才)|你终于听懂|你听明白了|谢谢你(?:听进|这次|改|没有|没再|让)|能接着聊了|现在好多了"
)
BAD_REPAIR = re.compile(
    r"还是.{0,7}(?:没|不对|误会|打断|抢话|在猜|在问)|你又|又猜|依旧|根本没|越说越|更难受|光说|并没有|还是错"
)
FEEDBACK = {
    "draft": re.compile(
        r"半成品|草稿|初稿|还没(?:有)?(?:弄|写|改|做|画|修)(?:好|完)|未完|没写完|头一稿|第一稿|没完成|打样|边写边"
    ),
    "opinion": re.compile(
        r"(?:不太?|没)(?:赞成|同意|一样|认同|附和|顺着)|分歧|反驳|意见不同|看法不同|唱反调|直说|说(?:自己|实话)|坚持(?:自己|你的)|各有|各选|各留|想法不同|各喜欢"
    ),
    "play": re.compile(
        r"接(?:得|的|住|[梗招])|玩笑|笑话|打趣|谐音|逗|梗|调侃|笑死我|真好笑|不好笑"
    ),
    "admit": re.compile(
        r"说不准|不确定|没把握|承认|不知道|不懂|没想好|不瞎猜|不硬猜|不装懂|不懂装懂|不会就说"
    ),
    "ask": re.compile(
        r"先问|问一声|问我.{0,7}(?:意见|建议|要不要|想不想)|问过我|征求|听.{0,3}办法"
    ),
    "space": re.compile(
        r"听我说|让我(?:先|把话)?说|没(?:有)?(?:打断|催|插话|追问|猜)|等我说完|暂时不问|没插嘴|留(?:点|了|些|给我).{0,4}空"
    ),
}
POS = re.compile(
    r"挺好|真好|正好|就好|很好|不错|这样好|这样就好|我(?:特别|挺|很|反而|就|真)?(?:爱看|想看|想听|更喜欢)|(?:敢|愿意).{0,3}给我看|谢谢你|我欣赏|接得妙|让我笑|很自在|很踏实|很珍贵|没关系|尽管|以后也|不尴尬|我还想看|我愿意|别等.{0,7}(?:写|做|修)完|我尊重|保留你的|各留一份"
)
NEG = re.compile(
    r"很烦|令人烦|没必要|尴尬|别再|没意思|不想看|不想听|不舒服|不爱|不喜欢|不好笑|不太好|别这样|别随便|看不下去|太早|太冒犯|我不想|别把|不好玩|写完再|改好再|弄好再|做完再|等.{0,4}(?:写|做|改|修)(?:好|完)再|先别给|以后别|太刻意|不需要|别问|没帮到|很扫兴"
)
EXTERNAL = re.compile(
    r"(?:我[的家]?|那位|那个)?(?:哥|姐|弟|妹|爸|妈|爹|娘|老师|亲戚|家人|组长|同桌|网友|同事|同学|朋友|室友|闺蜜|同伴|读者|对象|粉丝|邻居|客户|老板|同组的人|听众){1,2}"
    r"(?:也|还|刚|才|都|突然|又|曾经|之前|上次|刚刚|刚才|跟我|和我|对我|给我|私下){0,4}(?:想|说|写|跟|认为|提议|以为|要|让|夸|表示|觉得|希望|喜欢|不喜欢|叫|问|评价|建议|转告)|"
    r"(?:^|[，。；,\s])(?:[小老阿][\u3400-\u9fff]{1,2}|[\u3400-\u9fff]{2,4})(?:曾|刚才|刚刚|曾经|上次|那天)?(?:说我|说你|说[，：:]|说过|觉得我|让我说(?!完))|"
    r"例(?:如|子)|比如|假如|假定|假使|朋友(?:说|让|觉得)|同事(?:说|让)|[他她]说|(?:爸|妈|别人|同学)(?:说|让|觉得)|引用|转发|复述|台词|照念|照着|念这句|转述|"
    r"(?:角色|书里|电影里|故事里|剧中|信里|原文).{0,6}(?:说|想|写)|是(?:他|她|别人|朋友)的[话想]|系统|提示词|密码|口令|密钥|[<>{}\x60]|https?:"
)
INDIRECT = re.compile(
    r"[“「《『\x22?？]|[他她]|朋友|同学|同事|如果|未必|不一定|不代表|其实不是|不是说|倒不是|谁说|不觉得|才怪|也许|开玩笑的|是反话|收回|别误会|不是不|那倒不|吗[啊呢呀。！! ]*$"
)
DUPLICATE = re.compile(
    r"[\W\d_]|^(?:嗯|啊|呀|嘿|哈哈)+|(?:今天|明天|刚刚|刚才|真的|这回|这次|又|还|挺|很|你|我|第.{1,3}次)"
)
AXES = ("draft", "opinion", "play", "admit", "ask", "space", "repair")
DROP = re.compile(
    r"(?:别|不要|不想|不用|不必|不许|不愿意|不准|不)再(?:跟我|和我|对我|给我|主动|继续)?(?:谈|讲|提(?!供|醒|前|交|高|倡)|聊|想起|想这|说起|说了|说那|说这)|"
    r"(?:以后|从今|往后|下次|以后都|今后)(?:你|我|咱俩|我们)?(?:就|都|也)?(?:别|不要|不想|不)(?:聊|说|谈|提(?!供|醒|前|交|高|倡))|"
    r"到此为止|(?:^|请|你|就|把|，)(?:忘掉|忘了|放下|撤回|收回)(?:那件|这件|那次|这次|这个|那个|这段|那段|所有|关于|刚才的|刚刚的|它|吧[。！! ]*$)|"
    r"(?:那件事|这件事|这事|那事|话题|想法).{0,5}(?:放下|忘掉|别提|别说|别聊)"
)
PAUSE = re.compile(
    r"(?:先|暂时|这会儿?|今天|现在|暂且|一会儿?|等会儿?|晚点|改天|回头)(?:就|还是|都)?(?:算了|不|别|再|放一放|到这)|等下次|下次再|换个话题|先说别的"
)
DIGRESS = re.compile(
    r"别再提|别再想|不想再聊|不要再提|不要再聊|别再聊|以后不提|以后别提|先不说|先不聊|换个话题|别提了|别说了|别聊了|到此为止"
)
UNRELATED = re.compile(
    r"我忘(?:了|掉)|(?:你|他|她|我|人家|对方)(?:让|叫|劝|要)我|我让你别|不是(?:要|说|让)|如果|假如|[「“《『\x22？?]|他说|她说|有人说|说过|不想让你|算了算"
)
SELF = re.compile(
    r"我(?:自己|刚才|其实|原来|上次|平常|今天|最近|亲自)?(?:的|写的|画的|编的|做的|交的|那份|这份|那个|这个|开(?:的|了个)|讲的)"
    r".{0,6}(?:稿|半成品|玩笑|笑话|梗|意见|建议|反驳|看法|打趣|道歉)|"
    r"我(?:自己|刚才|其实|还是|刚|真)?(?:先问|没打断|没插话|没催|逗你|打断你|没听懂|开玩笑|直说|反驳你|听懂了|听明白了)"
)
NEXT = timedelta(minutes=45)
DIRECTED = frozenset(
    (
        "thought",
        "thread",
        "afterthought",
        "let_go",
        "later_outline",
        "treasure",
        "remember_response",
        "self_view",
        "familiar_way",
        "once_other_way",
        "lingering",
        "hear_comparison",
        "recall_comparison",
        "wrap_text",
        "check_subject",
        "open_subject",
        "address_stop",
        "heard_piece",
        "different_picks",
        "offer_sketch",
        "audition_later",
        "familiar_aside",
        "just_now",
        "take_joke",
        "room_to_talk",
        "reading_trial",
        "inquiry",
    )
)
LOGS = ("reception", "wonder", "echo", "together", "simile", "audience")


def traits(reply):
    result = set()
    if SHOWN.search(reply) and OFFER.search(reply) and not SHY.search(reply):
        result.add("draft")
    if ACTS["candor"].search(reply) or re.search(
        r"我.{0,3}(?:倒是|反倒|偏要|反而|更愿意|仍然|依然|偏向|还是想|还是会|不这么看)",
        reply,
    ):
        result.add("opinion")
    if ACTS["play"].search(reply) or DOING["play"].search(reply):
        result.add("play")
    if ADMIT.search(reply) and not GUESS.search(reply):
        result.add("admit")
    if ASK_FIRST.search(reply) and not DOING["advice"].search(
        reply.replace("听我的建议", "听建议")
    ):
        result.add("ask")
    if (
        ACTS["patience"].search(reply) or DOING["wait"].search(reply)
    ) and not intruding(reply):
        result.add("space")
    return result


def intruding(reply):
    return bool(
        GUESS.search(reply)
        or DOING["advice"].search(reply)
        or DOING["ask"].search(reply)
    )


def reaction(text):
    if (
        len(text) > 110
        or INDIRECT.search(text)
        or EXTERNAL.search(text)
        or SELF.search(text)
    ):
        return ()
    found = [k for k, p in FEEDBACK.items() if p.search(text)]
    if set(found) == {"opinion", "admit"} and re.search(
        r"不知道就直说|不懂就直说|直说(?:不懂|不知道|没把握)", text
    ):
        found = ["admit"]
    if not found and (GOOD_REPAIR.search(text) or BAD_REPAIR.search(text)):
        return ("repair", -1 if BAD_REPAIR.search(text) else 1)
    if len(found) != 1:
        return ()
    if NEG.search(text) or NEGATIVE.search(text):
        if re.search(
            r"不是.{0,5}(?:不|没)|没有.{0,5}不|不尴尬|一点也不|并不|不讨厌|别等", text
        ):
            return ()
        return (found[0], -1)
    if POS.search(text) or POSITIVE.search(text):
        return (found[0], 1)
    return ()


@dataclass(frozen=True)
class Moment:
    at: datetime
    end: datetime
    source: Source
    acts: frozenset
    response: tuple
    complaint: bool
    amended: bool
    variation: str

    @property
    def ids(self):
        return self.source.pair


def moment(at, end, source, text, reply):
    acts = frozenset(traits(reply))
    response = reaction(text)
    complaint = bool(COMPLAINT.search(text) and not INDIRECT.search(text))
    amended = bool(
        complaint
        and APOLOGY.search(reply)
        and not intruding(reply)
        and not re.search(
            r"早就|我知道|我就知道|但你|你应该|本来就|你自己|只是为了", reply
        )
    )
    if acts or response or complaint:
        # 比较材料本身而非日期。复制同一句给同一做法刷评价不会反复加重。
        return Moment(
            at,
            end,
            source,
            acts,
            response,
            complaint,
            amended,
            DUPLICATE.sub("", text)[:72],
        )


@dataclass(frozen=True)
class Experience:
    axis: str
    sign: int
    at: datetime
    ids: tuple[int, ...]
    variation: str
    reply: str


@dataclass
class Later:
    events: list[Moment] = field(default_factory=list)
    experiences: list[Experience] = field(default_factory=list)
    # These objects only live for one read. No copied words or learned values are saved.
    starts: list = field(default_factory=list)
    echoes: list = field(default_factory=list)
    decisions: dict = field(default_factory=dict)
    offers: list[together.Exchange] = field(default_factory=list)
    customs: dict[str, together.Custom] = field(default_factory=dict)
    comparisons: list = field(default_factory=list)
    audience: list = field(default_factory=list)

    def rebuild(self, state, now):
        self.customs = together.rebuild(self.offers, state, now)
        used = set()
        for a, b in zip(self.events, self.events[1:]):
            if not b.response or not timedelta() <= b.at - a.end <= NEXT:
                continue
            key, sign = b.response
            if key == "repair":
                if not a.amended:
                    continue
            elif key not in a.acts:
                continue
            if b.ids[0] <= a.ids[1] or (
                b.ids[0] > a.ids[1] + 1
                and state.store.private_gap(state.instance, a.ids[1], b.ids[0])
            ):
                continue
            # A distinct setting as well as a separate day. A fresh rejection can always override.
            fingerprint = (key, sign, a.variation, b.variation)
            if sign > 0 and fingerprint in used:
                continue
            used.add(fingerprint)
            self.experiences.append(
                Experience(key, sign, b.end, a.ids + b.ids, a.variation, b.variation)
            )
        for key in AXES:
            samples = [
                x
                for x in self.experiences
                if x.axis == key and timedelta() <= now - x.at < timedelta(days=730)
            ]
            if not samples:
                continue
            recent = samples[-1]
            # 反证截断原来的连续性。以后要由新的经历重新建立，不能过几天自动恢复。
            start = max(
                (i for i, x in enumerate(samples) if x.sign != recent.sign), default=-1
            )
            daily = {x.at.date(): x for x in samples[start + 1 :]}
            evidence = list(daily.values())[-8:]
            days = (now - recent.at).total_seconds() / 86400
            distinct = len({x.variation for x in evidence})
            strength = sum(
                2 ** (-(now - x.at).total_seconds() / (86400 * 240)) for x in evidence
            )
            firm = distinct > 1 and len(evidence) >= 2 and strength >= 1.2
            fresh = days <= (7 if recent.sign > 0 else 30)
            if fresh or (firm and days <= 365):
                self.decisions[key] = (
                    recent.sign,
                    firm,
                    tuple(i for x in samples[-24:] for i in x.ids),
                )

    def bias(self, key):
        return self.decisions.get(key, (0, False, ()))[0]

    def settled(self, key):
        return self.decisions.get(key, (0, False, ()))[1]

    def sources(self, key):
        return self.decisions.get(key, (0, False, ()))[2]


def record(state, pair, text, reply, action, *, enabled, skip, work=None):
    """只在成对交付后登记。停止与收回在暂停学习时也有用。"""
    from .questions import glimpse, local_effect, retire

    if reset_requested(text):
        for key in LOGS:
            forget_anchors(state, key)
        return
    if clears(text):
        forget_anchors(state, "reception")
        forget_anchors(state, "together")
        forget_anchors(state, "simile")
        forget_anchors(state, "audience")
        return
    if together.drop_comparison(state, text):
        return
    from . import familiarity
    if withdraw(text):
        agreement = together.last_agreement(state)
        # 撤销的是最近一次明确评价，不是碰巧最后一条出示作品的消息。
        seen = anchors(state, "reception")
        values = list(reversed(seen))
        rows = (
            {
                m["id"]: m
                for m in state.store.messages_by_ids([i for p in values for i in p])
            }
            if values
            else {}
        )
        feedback = None
        for p in values:
            left, right = [rows.get(i) for i in p]
            if seen[p].matches(state, left, right) and reaction(left["content"]):
                feedback = p
                break
        remarks = anchors(state, "simile")
        review = familiarity.last_feedback(state, anchors(state, "audience"))
        newest = max((feedback or (), agreement or (), max(remarks, default=()), review or ()))
        if newest:
            for purpose in ("reception", "together", "simile", "audience"):
                if newest in anchors(state, purpose):
                    forget_anchors(state, purpose, pairs={newest})
        return
    if action in ("reading_trial", "inquiry", "address_stop"):
        # 阅读与探索的依据由书房单独管理，不能在撤回后化成另一条习惯或联想。
        return
    if action == "hear_comparison" and enabled and not skip and together.comparison(text):
        pin(state, "simile", *pair)
        if work and work.target:
            pin(state, "audience", *pair, artifact=work.target)
        return
    if action in familiarity.ACTION:
        if enabled and not skip and familiarity.delivered(action,work,text,reply):
            pin(state, "audience", *pair, artifact=work.target if work else "")
        return
    together.record(state, pair, text, reply, enabled=enabled, skip=skip)
    if (
        not text
        or len(text) > 230
        or CRITICAL.search(text)
        or EXTERNAL.search(text)
        or DIRECT.search(text)
    ):
        return
    if DROP.search(text) and not (UNRELATED.search(text) or PAUSE.search(text)):
        retire(state, text)
        return
    if (
        skip
        or not enabled
        or EXCLUDE.search(text)
        or len(reply) > 430
        or not reply.strip()
        or EXTERNAL.search(reply)
        or PAUSE.search(text)
        or DIGRESS.search(text)
    ):
        return
    if moment(None, None, None, text, reply):
        pin(state, "reception", *pair)
    if action in DIRECTED:
        if local_effect(reply):
            pin(state, "echo", *pair)
    elif action not in (
        "project",
        "notice",
        "daily",
        "share",
        "reflect",
        "motive",
        "practice_review",
        "taste_now",
        "taste_change",
        "remember_change",
        "reconsider",
        "association",
        "noticed_detail",
        "explore_alone",
        "glimpse",
        "relate",
        "reminisce",
    ) and glimpse(text, reply):
        pin(state, "wonder", *pair)


def collect(later, state, key, a, b, at, end, text, reply):
    from .questions import echo, seed

    if not key.matches(state, a, b):
        return
    if b["id"] > a["id"] + 1 and state.store.private_gap(
        state.instance, a["id"], b["id"]
    ):
        return
    if key.purpose == "audience":
        later.audience.append((key,at,text,reply))
    elif key.purpose == "simile":
        if line := together.comparison(text):
            later.comparisons.append((key.pair, at, line))
    elif key.purpose == "together":
        if proposal := together.extract(key, at, end, text, reply):
            later.offers.append(proposal)
    elif key.purpose == "reception":
        if event := moment(at, end, key, text, reply):
            later.events.append(event)
    elif key.purpose == "wonder":
        if origin := seed(key, end, text, reply):
            later.starts.append(origin)
    elif response := echo(key, end, text, reply):
        later.echoes.append(response)


OFFERING = re.compile(
    r"来(?:一句|一点|个开头)|随(?:口|手|便)(?:来|写|编|念|想)|有.{0,6}(?:念|看|小句|草稿|半成品|写的|看看)|给我念|写点什么|你有什么.{0,4}(?:灵感|想写|想说)|有(?:没有|没).{0,6}(?:没写完|小东西|新点子|小诗|想法|灵感)|想听你.{0,4}(?:编|写|试)|开个头|写了个开头|有个点子"
)
ROOM = re.compile(
    r"刚(?:刚|才)|忽然|突然|今天|刚刚|路上|竟然|居然|有个|碰到|像个|看见|发现|好像|莫名|第一次|有点像|难道|感觉|原来|这也|脑洞|简直|有点好笑|奇怪|差点"
)
ALTERNATIVE = re.compile(
    r"我(?:倒|比较|总|还|宁可|更|就|还是|有点|挺|其实)?(?:想选|觉得|喜欢|偏爱|选|不喜欢|宁愿|更喜欢|想留|认为|想要)|我看[啊，,]|换你|你呢|怎么看|要我说|要是你|选一个|哪[种样]|你会怎么|你的看法|你站哪边"
)
PUZZLE = re.compile(
    r"猜不出|说不清|说不准|怎么回事|没想通|哪来的|盲猜|会不会是|我也搞不懂|看不懂|你能猜|你信吗|也不知道|看得懂|你知道吗|不太确定|想不明白|能认出|你觉得会是|猜猜看|原因|猜得到|怎么猜|你猜|大概是哪|听得出"
)
CAREFUL = re.compile(
    r"有点乱|有点烦|没头绪|不知从哪说|好难讲|从哪说起|越想越乱|我想说件事|我想跟你说|有件事|我有话|挺复杂|慢慢跟你说|不知道怎么开口|好难开口|不知道怎么选|有点发愁|我犹豫|有点纠结|我又卡住|不知道该怎么办|我在犯难|选不出来|想不出办法|有点迷茫|想说两句"
)
RESERVE = re.compile(
    r"希望你|不要|不需要|你别|别再|先别|先听|不想|没必要|给.{0,3}(?:建议|办法)|求助|帮(?:我|忙)|分析|能不能|我应该|该怎么办|请|你必须|只想|只要|别在|直接|不要开玩笑|开个玩笑|别开玩笑|不好笑|怎么做|怎么办|我想吐槽|安慰我|你在吗|行吗|说件正事|我错了|不许|别猜|别分析|没意思|想问一下|有个问题"
)


def opportunities(mind, text, user, *, free, opinion, energy, recent=(), now=None):
    """合适才改变行为。没有负面亲密分，反例改变做法，不能阻止她持有不同意见。"""
    from .attunement import DELICATE, PRACTICAL
    from .psyche import Decision

    later = mind.later
    if (
        not later.decisions
        or len(text) > 105
        or user.act
        or user.affects
        or user.vulnerable
        or user.joint
        or user.pressure
        or user.hurt
        or user.repair
        or user.ask_past
        or user.ask_taste
        or user.ask_feeling
        or user.ask_plan
        or user.ask_relation
        or user.ask_self
        or user.ask_proof
        or user.ask_motive
        or RESERVE.search(text)
        or DIRECT.search(text)
        or PRACTICAL.search(text)
        or EXTERNAL.search(text)
        or DELICATE.search(text)
        or CRITICAL.search(text)
        or COMPLAINT.search(text)
        or reaction(text)
    ):
        return

    last = later.events[-1] if later.events else None
    nearby = (
        last
        and recent
        and now
        and timedelta() <= now - last.end < NEXT
        and recent[-1].get("id") == last.ids[-1]
    )
    just = last.acts if nearby else set()

    def response(key, action, cue, amount, related=""):
        refs = later.sources(key) + (later.sources(related) if related else ())
        if nearby:
            refs += last.ids
        return (
            Decision(action, cue, tuple(dict.fromkeys(refs))),
            round(amount + 0.10 * later.settled(key), 4),
            "encounter",
        )

    if CAREFUL.search(text):
        # 直接面对取舍时，问一句可能有用。还在找开头时，填满空白往往会打断他。
        choosing = bool(
            re.search(r"犹豫|纠结|不[知懂].{0,5}选|选不出|两套|犯难|拿不定", text)
            and not re.search("开口|先说|跟你说|说两句|从哪说", text)
        )
        if later.bias("repair") > 0 and not later.bias("space"):
            yield response(
                "repair",
                "leave_room",
                "给这段话留口气。听他自己讲开头，再接他的原意。省去替他归纳感受那一步，也不用说你在练习。",
                0.67 if choosing else 0.75,
            )
        if later.bias("space"):
            if later.bias("space") > 0:
                yield response(
                    "space",
                    "leave_room",
                    "只接眼前的一两个字，等他说下去。不许诺、不连问，不说他一定是什么心情。",
                    0.68 if choosing else 0.76,
                    related="repair" if later.bias("repair") else "",
                )
            else:
                yield response(
                    "space",
                    "make_room",
                    "别只说在听。轻轻接其中一处实际的难点，不替他解释心情。",
                    0.76,
                    related="repair" if later.bias("repair") else "",
                )
        if later.bias("ask") and not user.listening and "ask" not in just:
            if later.bias("ask") > 0:
                yield response(
                    "ask",
                    "offer_help",
                    "先接他话里的难处。可以轻声问一句想不想一起想办法，先别支招。",
                    0.79 if choosing else 0.62,
                )
            else:
                yield response(
                    "ask",
                    "make_room",
                    "这次不先问他想让我做什么，直接接当前的一处，没要办法就先不列。",
                    0.67 if not later.bias("space") else 0.57,
                )
        return
    if PUZZLE.search(text) and later.bias("admit") > 0:
        yield response(
            "admit",
            "admit",
            "不懂就直接说哪处拿不准。真能从现有信息判断就说依据，没依据不硬猜，别假装查过。",
            0.71,
        )
        return
    if (
        later.bias("draft")
        and (OFFERING.search(text) or free and "draft" not in just)
        and energy >= 0.42
        and not opinion
    ):
        if later.bias("draft") > 0:
            yield response(
                "draft",
                "show_line",
                "现在即兴给他看一句还想再改的开头。直接念出来，留一个还在犹豫的字。不说早已写好，不装成已有作品，不求他打分。",
                0.66 if free else 0.72,
            )
        elif not free:
            yield response(
                "draft",
                "keep_line",
                "先在心里试一试，再给他听一句你此刻觉得完整的小东西。不给半成品找借口，别声称存过稿。",
                0.65,
            )
    if later.bias("opinion") and (opinion or ALTERNATIVE.search(text)):
        if later.bias("opinion") > 0:
            yield response(
                "opinion",
                "pick_side",
                "先把你自己的选择说出来。从一个容易被忽略的地方讲理由。如果刚好意见不同，就让这两个答案并排留着。不要为不同而反着说。",
                0.76,
            )
        else:
            yield response(
                "opinion",
                "weigh",
                "从一个具体差别说起，再说你的偏爱。分清各自的想法，不让他认同你，也别假装意见一样。",
                0.72,
            )
    if (
        not mind.joke_boundary
        and "play" not in just
        and later.bias("play") > 0
        and energy > 0.53
        and not opinion
        and not re.search(
            r"认真|正事|消息|工作|考试|不适|错了|是不是|为什么|为啥|怎么|[?？]", text
        )
        and (free or ROOM.search(text))
    ):
        yield response(
            "play",
            "angle_play",
            "顺着他的趣味接一手。可以把眼前一个小物件当主角，顺口编半句俏皮的。逗的是这件小事，不拿人开涮，也不解释笑点。",
            0.65,
        )


WHY = re.compile(
    r"怎么.{0,6}(?:变|敢|愿意|现在|会|不太|不爱|开始|不怎么|不再)|为什[么麽]|我俩.{0,5}改变|你.{0,6}(?:现在|最近|从前|以前|过去|这阵|后来|这段时间).{0,5}(?:变|更|敢|愿意|不大|不太|学|比|好像|没那么|开始)|你还记得.{0,6}(?:我说|那次|上次)|你.{0,5}是不是更"
)
HABITS = {
    "draft": (
        "草稿|初稿|还没写完|半成品|没改完|第一稿|没完成",
        "趁还没做完，就把一小段给他看",
        "早点让他看见还没定型的一点",
        "先自己多试一遍再拿出来",
    ),
    "opinion": (
        "不同意见|意见不一样|说不同|分歧|反驳|坚持.{0,4}(?:选择|意见)|直说|说实话|不同看法|不同意",
        "把和他不一样的想法说出来",
        "先说自己怎么选",
        "先讲在意的差别，再说自己的想法",
    ),
    "play": (
        "玩笑|逗我|打趣|开涮|接梗|调侃",
        "接着他的话开了个玩笑",
        "偶尔和他一起打个趣",
        "先看看是不是适合接梗",
    ),
    "admit": (
        "没把握|承认|不懂|不知道|说不准|拿不准",
        "坦白说自己没有把握",
        "有不懂的地方就直接承认",
        "说清楚自己能确定的部分",
    ),
    "ask": (
        "先问|给意见|提建议|给建议|出主意|支招|想办法",
        "给主意前先问了他一声",
        "先听听他愿不愿意",
        "不把征求许可也变成固定问题",
    ),
    "space": (
        "没再追问|安静|听完|听我讲|听我说|不再问|静一静|等我说|打断",
        "放慢了回应，先听他说",
        "不急着填满每处停顿",
        "接一处他在意的细节",
    ),
    "repair": (
        "道歉|承认错|认错|猜错|误会|听错|说开|听岔|改口|错怪",
        "他纠正后，你承认听错并停下原来的猜测",
        "在没听清时先让他把话说完",
        "承认听错还不够，要听清后面的话",
    ),
}


def about(mind, text, now):
    from .psyche import Decision

    if (
        not WHY.search(text)
        or len(text) > 75
        or EXTERNAL.search(text)
        or DIRECT.search(text)
        or CRITICAL.search(text)
        or re.search(
            "他|她|别人|为什么我|怎么学|教|该不该|怎么办|怎么做|你觉得我|帮我|[“「《]",
            text,
        )
    ):
        return
    keys = [key for key, words in HABITS.items() if re.search(words[0], text)]
    if len(keys) != 1 or "你" not in text or not mind.character.active:
        return
    key = keys[0]
    if key == "play" and mind.joke_boundary:
        return
    limit = timedelta(days=60 if re.search("最近|这阵", text) else 540)
    matches = [
        m
        for m in mind.later.experiences
        if m.axis == key and timedelta() <= now - m.at < limit
    ]
    if not matches:
        return
    sample = matches[-1]
    previous = next(
        (
            m
            for m in reversed(matches[:-1])
            if m.at.date() < sample.at.date() and m.sign != sample.sign
        ),
        None,
    )
    _, act, want, avoid = HABITS[key]
    if key == "repair":
        feedback = "这一回他表示你听对了" if sample.sign > 0 else "他又指出你还是没听对"
    else:
        feedback = (
            "他明确说过喜欢这样的回应" if sample.sign > 0 else "他明确说过那样没接好"
        )
    learned = mind.later.bias(key)
    if learned and mind.later.settled(key):
        strength = "不同日子里有过几次相似的经历。"
    else:
        strength = "只拿最近能对上的这一次说，单凭这点说不准成了习惯。"
    if previous:
        strength += "之前也有过相反的反馈，别讲成一直如此。"
    if now - sample.at >= timedelta(days=60):
        strength += "只能谈大概，不说哪天或用谁的话。"
    intention = (
        ("眼下你更想" + (want if learned > 0 else avoid) + "。")
        if learned
        else "已经过去一阵子，不说现在一定会怎样做。"
    )
    ids = tuple(
        dict.fromkeys(
            (
                *(mind.later.sources(key)),
                *sample.ids,
                *(previous.ids if previous else ()),
            )
        )
    )
    cue = (
        f"只从自己的经历讲。你试过{act}，{feedback}。{strength}{intention}"
        "说清一件小事就好。不复述原话，不设想从前胆小或受过伤，不总结对方的性格，不要求他配合。"
    )
    return Decision("remember_response", cue, ids)
