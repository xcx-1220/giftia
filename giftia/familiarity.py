"""只属于这两个人、这件作品的熟悉感。作品、当事人的话和此刻的场合分别核对。"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import timedelta
import re

from . import together
from .attunement import CRITICAL, DELICATE, DIRECT, PRACTICAL
from .conversation import asks_question
from .provenance import fingerprint
from .psyche import Decision, evidence

ACTION = frozenset(
    (
        "heard_piece",
        "different_picks",
        "offer_sketch",
        "audition_later",
        "familiar_aside",
        "just_now",
        "take_joke",
        "room_to_talk",
    )
)
SAVE = frozenset(("heard_piece", "different_picks", "offer_sketch", "audition_later", "take_joke"))
OTHER = re.compile(
    r"朋友|同学|同事|室友|邻居|别人|[他她](?:说|讲|听|觉得|喜欢|提到)|听说|据说|转述|引用|"
    r"假如|假设|比如|要是|如果|万一|台词|照念|帮我|替我|故事里|写[一句个]|给我写|[「“『\x22\x60{}<>]|^[/!]"
)
DEFER = re.compile(
    r"没(?:有|有带|带|戴|拿|法用)耳机|耳机(?:没|忘|坏|落)|忘(?:带|拿|了带)耳机|不方便(?:听|放|播)|不能外放|在开会|在上课"
)
PASS = re.compile(
    r"(?:不想|不听|别|不要|不用|不太想|不愿意|先不).{0,8}(?:给我听|放[歌给了]|听.{0,6}(?:曲|歌|稿|旋律|小样|音乐|半成品)|"
    r"半成品|没写完的|看.{0,6}(?:稿|织纹|数织)|看你的作品)|(?:这首|初稿|草稿|半成品|小样|曲子).{0,5}(?:先不|不想|别给我|不用|不听)"
)
DONE = re.compile(r"我?(?:刚刚?|已经|刚才|才|仔细|认真|从头|也){0,4}(?:试听|听|看|试)(?:了|完|过|到)")
NOT_DONE = re.compile(
    r"没|还(?:想|要|得)|听说|不曾|尚未|不记得|打算|可以|准备|能不能|快要|差点|不是我|不想|下次|也许|好像|可能|似乎|[?？]"
)
DETAIL = {
    "melody": re.compile(
        r"开头|收尾|尾音|最后|高音|低音|音符|个音|节奏|旋律|小节|拍子|第.{1,3}段|重音|音高|停顿|转调|和弦|换气|中段|前半"
    ),
    "weave": re.compile(r"纹路|颜色|对称|边缘|格子|中间|角落|斜线|疏密|经线|纬线"),
    "nonogram": re.compile(r"提示|格子|列|拐角|中间|行|空白|边上|角落|解法"),
}
OPINION = re.compile(
    r"挤|喜欢|好听|好看|有趣|太[长短]|舒服|意外|着急|轻了|重了|小了|快了|慢了|偏[快慢]|拖|可爱|顺耳|特别|更[好难]|好解|有点难|很难|太密|太松|留白|别扭|好像|一下子|听着|有点乱"
)
RUDE = re.compile(
    r"别弄|别给我|难听死|别写|不许|必须|讨厌|别做|不准|懒得|丢掉|真烂|垃圾|没意思|糟透|快改|赶紧|你应该|恶心|烦死|闭嘴"
)
PICK = re.compile(
    r"我(?:自己|个人|倒|反倒|还是|更|偏|最|会|比较|反而|就|挺|只|想|都){0,5}(?:喜欢|中意|爱|选|想留|偏爱|投|更愿意留|偏向)"
)
PICK_BACK = re.compile(
    r"我[们俩]*.{0,10}(?:更喜欢|偏爱|最后|留|选|挑|要|选过).{0,4}(?:哪|什么)|我呢[？?]|我的选择|我们.{0,8}一样|我俩|我当时选|我当时喜欢"
)
VOTE = re.compile(
    r"(?:我(?:更|偏|最|还是|反而|倒|个人|依然|自己|会|想|要|比较){0,4}(?:喜欢|中意|爱|选|留|投|偏爱|偏向)|"
    r"(?:这次|这回)?我[投选留]).{0,5}(初稿|第\s*[一二三123]\s*[版稿])"
)
JOKE = re.compile(
    r"刚才.{0,8}(?:在开玩笑|开个玩笑|说笑|闹着玩|是个梗|逗你)|我是开玩笑的|我开个玩笑|我只是说笑|我那是开玩笑"
)
MISTAKE = re.compile(r"你.{0,6}(?:当真|当成真的|听错|听反|误会|太认真)|不是(?:真的|认真的)|别当真")
SHORT = re.compile(
    r"(?:今[天晚]|咦|诶|哎|嗯|这回|这次|好像|现在|刚才|这次的|[，, ]){0,5}"
    r"(?:这台|那台|这只|那只|这辆|那辆|这家伙|它|这位|那位)(?:今天|这回|这次|好像|怎么|倒是|还|可|倒|都|突然|看着|听着|也){0,4}"
    r".{0,6}?(?:安静|吵|响|动|转|忙|歇|累|醒|快|慢|停|抖|精神|休息|来劲|偷懒|乖|稳|温柔|着急|睡着)[的了得很多挺真啊呀嘛呢哎哦好啦哈。！!… ·]*"
)
REPAIR = re.compile(
    r"修理|报修|保修|电器|家电|漏水|维修|师傅|故障|坏了|报错|插座|断电|通电|洗衣液|家里|楼下|洗衣服|甩干|排水|管道"
)
NOT_FOR_US = re.compile(
    r"别提|我收回|收回刚才|我不认|忘[了掉]|不想听|没开玩笑|不太像|不像|不是|不好笑|不觉得|一点也不|不对|不喜欢|怎么会|别笑|我的意思|你确定|我没|当真|说不准"
)
HUMOR = re.compile(
    r"哈|嘿|笑|这台|那台|这只|那只|它|咱|这家伙|确实像|还真[像得是]|好像是|好贴切|要是|我也觉得|我都|那可得|那我"
)
INVITE = re.compile(
    r"随便聊|随意聊|你先说|起个头|想聊什么|开个头|你来开头|挑个话题|聊点什么|你先来|有什么想分享|有空.{0,4}聊|想说点什么"
)
MIXED = re.compile(
    r"只[说听讲给]|先别|别[聊说提问]|不想|不用|不要|先[不忙]|早安|晚安|拜拜|再见|走啦|算了|正事|累|困|难过|着急|害怕|生气|担心|安静|烦|失眠|建议|帮忙|先听|等我|还没|我想说|问你"
)
FAKE = re.compile(
    r"我(?:刚刚?|已经|现在|又|这就|来|马上|再)?(?:给你|替你|帮你|放给你)?(?:播放|放[了过上给]|弹[了给过]|奏[了给]|发[给送]|改[了好]|重[写做]|摆[在进]|展示|上传)|"
    r"已(?:经)?播放|播放中|开始放|听到了吗|听见了吗|一起听过|听完了吧|你[肯一]定听|这就放|现在放|按你的[话要求]|"
    r"我们.{0,6}(?:同意|说好|约定|选了|都选|都喜欢|都决定)|多亏你|因为你|听了你的|为你改|你让我|都怪你|信任|考验|不喜欢我|怪你|补偿我|证明你|别让我等|又不来"
)
NUM = "零一二三四五六七八九"


@dataclass(frozen=True)
class Link:
    target: str = ""
    title: str = ""
    version: int = 0
    mine: int = 0
    yours: int = 0
    fact: str = ""


def mark(p, v):
    return fingerprint(p["key"], v["version"], v["seal"])


def lookup(h, text, now):
    from .hobbies import versions
    from .life_journal import parse_time

    titles = re.findall("《([^《》\n]{1,44})》", text)
    if len(titles) != 1 or len(works := h.named("", titles)) != 1:
        return
    p = works[0]
    rows = [v for v in versions(p) if parse_time(v["at"], now) <= now]
    if not rows:
        return
    return p, rows


def linked(h, p, rows, n, *, mine=0, yours=0, fact=""):
    row = next((v for v in rows if v["version"] == n), None)
    return Link(mark(p, row), h.title(p), n, mine, yours, fact) if row else None


def bind_comparison(studio, remark, text, now):
    if remark.action == "hear_comparison" and studio:
        h = studio.hobbies
        if found := lookup(h, text, now):
            p, rows = found
            return replace(remark, work=linked(h, p, rows, together.number(text)))
    return remark


def report(line):
    """对已听或已看的自述，不拿偏好、邀约或播放请求冒充经历。"""
    return bool(DONE.search(line) and not (NOT_DONE.search(line) or OTHER.search(line)))


def considered(line, kind):
    no_title = re.sub("《[^《》]+》", "", line)
    return bool(
        DETAIL[kind].search(no_title)
        and OPINION.search(no_title)
        and not (RUDE.search(line) or OTHER.search(line) or re.search("猜|说不准|没听|没看|还想听", line))
    )


def later(mind, now, *, days=45):
    for key, at, text, reply in reversed(mind.later.audience):
        if timedelta() <= now - at <= timedelta(days=days):
            yield key, at, text, reply


def adjacent(studio, recent, now):
    from .turntaking import adjacent as pairs

    j = studio.journal
    return pairs(recent, now, j.state, j.owner)[:2]


def just_heard(studio, mind, now, recent):
    """只有直接相邻的自述能给下一句省略的曲名补全。"""
    if not recent or not (pairs := adjacent(studio, recent, now)):
        return
    prev, _, ids = pairs[0]
    if not report(prev):
        return
    if not (found := lookup(studio.hobbies, prev, now)):
        return
    p, rows = found
    n = together.number(prev)
    if not (link := linked(studio.hobbies, p, rows, n)):
        return
    if any(key.pair == ids and key.artifact == link.target for key, *_ in later(mind, now, days=1)):
        return p, rows, n, ids


def name_vote(line):
    line = re.sub("《[^《》]+》", "", line)
    if OTHER.search(line) or re.search(r"不(?:再|怎么|是|太)?喜欢|沒|没选|并不|不选|你[猜问]|她|朋友", line):
        return 0
    # 一个人只认一稿。前面可能写了另一个人的选择，不能拿第一个序号。
    if len(votes := VOTE.findall(line)) == 1:
        return together.number(votes[0])
    return 0


def close_enough(mind, p, row, now):
    """两次不同日子、双方都接过、没有用过期或收回的同名比方。"""
    valid = {ids for ids, at, line in mind.later.comparisons}
    choices = {}
    for key, at, text, reply in later(mind, now, days=60):
        if (JOKE.search(text) and MISTAKE.search(text)) or re.search(
            r"别再[叫说提]|忘掉|别记|你把.{0,8}玩笑.{0,8}当真", text
        ):
            break
        if key.pair not in valid or key.artifact != mark(p, row):
            continue
        if not (simile := together.comparison(text)):
            continue
        image = simile[2]
        if not 2 <= len(image) <= 8 or together.RESTRICTED.search(image) or NOT_FOR_US.search(reply):
            continue
        if (
            image not in reply
            or not HUMOR.search(reply)
            or len(reply) > 150
            or re.search(r"你说像|你觉得像|你刚才|你刚说|[「『“\x22]|[？?]$", reply)
        ):
            continue
        evidence_by_day = choices.setdefault(image, {})
        evidence_by_day.setdefault(at.date(), key.pair)
    shared = [
        (image, tuple(ids for pair in list(use.values())[:2] for ids in pair))
        for image, use in choices.items()
        if len(use) >= 2
    ]
    if len(shared) == 1:
        return shared[0]


def movement(who, text, reply):
    """只在实际提到作品的已交付轮次登记邀请，不以生成候选代替说出口。"""
    return (who.title in reply or who.title.split(" · ")[0] in reply) and re.search(
        r"想|愿意|先听|先看|听听|看看|初稿|草稿|第一稿|还没|没写完|没做完", reply
    )


def delivered(action, work, text, reply):
    if action == "different_picks":
        return work and work.target and name_vote(text) and not asks_question(text)
    if action == "offer_sketch":
        return work and movement(work, text, reply)
    return action in SAVE


def last_feedback(state, log):
    """“我收回那条评价”只找最后一条具体意见。略过试听、推迟、提议和纠正。"""
    if not log:
        return
    rows = {row["id"]: row for row in state.store.messages_by_ids([i for p in log for i in p])}
    for pair in reversed(log):
        a, b = (rows.get(i) for i in pair)
        proof = log[pair]
        if not proof.artifact or not proof.matches(state, a, b):
            continue
        line = a["content"]
        if name_vote(line) or together.comparison(line) or any(considered(line, k) for k in DETAIL):
            return pair


def votes(mind, p, rows, now):
    for key, at, text, _ in later(mind, now, days=365):
        if n := name_vote(text):
            if any(v["version"] == n and key.artifact == mark(p, v) for v in rows):
                return n, key.pair
    return 0, ()


def reply_now(studio, mind, text, u, base, recent, now):
    """只回应对方此刻正在说的对象。是否提前分享另由实际机会决定。"""
    if (
        len(text) > 146
        or u.blocked
        or u.pressure
        or u.hurt
        or asks_question(text)
        and "《" not in text
        or CRITICAL.search(text)
        or OTHER.search(text)
        or DIRECT.search(text)
        or PRACTICAL.search(text)
    ):
        return
    if (JOKE.search(text) and MISTAKE.search(text)) or re.search(r"你把.{0,8}玩笑.{0,8}当真", text):
        return Decision(
            "take_joke", "他是在打趣。把刚才听得太认真的那一点改正就停，别说早就知道，别替双方宣布和好。"
        )
    if u.quiet or u.listening or DELICATE.search(text):
        return
    if (PASS.search(text) or DEFER.search(text)) and not re.search(
        r"不是没带|不是不|不过|但是|可以听|也想听|照样听|不妨碍|没带耳机也|会不会|[？?]", text
    ):
        return Decision(
            "audition_later", "他眼下不想或不便试听。简单收住，不邀约，不播放，不把没听成理解成作品被否定。"
        )
    if not studio or studio.unverified or not mind.character.active or not studio.hobbies.available:
        return
    h = studio.hobbies
    if SHORT.fullmatch(text.strip()) and not MIXED.search(text.replace("安静", "")):
        prev = recent[-2]["content"] if len(recent) >= 2 and recent[-2].get("role") == "user" else ""
        if not (
            mind.joke_boundary
            or mind.pending_repair
            or mind.later.bias("play") < 0
            or REPAIR.search(text + prev)
        ):
            if heard := just_heard(studio, mind, now, recent):
                p, rows, n, ids = heard
                v = next(v for v in rows if v["version"] == n)
                if p["kind"] == "melody" and (shared := close_enough(mind, p, v, now)):
                    image, shared_ids = shared
                    return Decision(
                        "familiar_aside",
                        "刚听的是你的一首小曲。他像在接你们都用过的比方。顺着眼前一个小细节轻轻回一句。"
                        "可以不解释笑点，别把比方当成机器故障、你改稿的原因或他的绰号。",
                        evidence(ids, shared_ids, h.source_ids(p)),
                        comparison=image,
                        work=linked(h, p, rows, n),
                    )
        # 没有授权的旧比方不进入提示，连聊天窗口也不把上个月的比方拼到今天。
        where = (
            "只接他刚才说的家电本身，不猜故障原因。"
            if REPAIR.search(prev)
            else "只接眼下的描述，指的是什么还没说清，别替他补。"
        )
        if REPAIR.search(prev) or "这台" in text or "那台" in text or "《" in prev:
            return Decision("just_now", where)
        return
    if mind.pending_repair or u.act not in ("", "finish") or DEFER.search(text) or u.ask_plan:
        return
    named = "《" in text
    refs = ()
    if named:
        if not (DONE.search(text) or PICK.search(text) or PICK_BACK.search(text)):
            return
        if not (found := lookup(h, text, now)):
            return
        p, rows = found
        n = together.number(re.sub("《[^《》]*》", "", text))
    elif OPINION.search(text) or PICK.search(text):
        if not (heard := just_heard(studio, mind, now, recent)):
            return
        p, rows, n, refs = heard
    else:
        return
    from .hobbies import selected

    mine = selected(p)
    source = h.source_ids(p)
    request = bool(PICK_BACK.search(text) and asks_question(text))
    vote = name_vote(text)
    if (
        request
        and re.search(r"我呢|我[们俩]?[^。？]{0,7}(?:什么|哪|选过|当时|一样)|我的选择", text)
        and not vote
    ):
        other, proof = votes(mind, p, rows, now)
        if not other:
            return Decision(
                "different_picks",
                "没找到他本人对这份作品的明确选择。坦白不知道，不拿你的偏好作答。",
                source,
                work=linked(h, p, rows, mine or rows[-1]["version"], mine=mine),
            )
        link = linked(h, p, rows, other, mine=mine, yours=other)
        return Decision("different_picks", taste(link), evidence(source, proof), work=link)
    if vote and not asks_question(text) and (link := linked(h, p, rows, vote, mine=mine, yours=vote)):
        return Decision("different_picks", taste(link), evidence(source, refs), work=link)
    if not n or (not report(text) and not (refs and considered(text, p["kind"]))):
        return
    if not (link := linked(h, p, rows, n)):
        return
    cue = f"他在说你做的《{link.title}》第{NUM[n]}稿。"
    if considered(text, p["kind"]):
        cue += "具体接住他说的那一处。你可以同意一点，也可以偏爱原来的做法。别替他总结，反馈不等于要求改稿。"
    else:
        cue += "他亲口说刚接触过这一稿。只照他说的范围接一句，不考他，不声称你看到了他的播放操作。"
    return Decision("heard_piece", cue, evidence(source, refs), work=link)


def taste(link):
    actual = f"你自己保留了第{NUM[link.mine]}稿" if link.mine else "你还没选定"
    return (
        f"《{link.title}》这件作品，他喜欢第{NUM[link.yours]}稿，{actual}。"
        "只知道各自偏爱哪份。用自己的语气说回两个人的选择，没说过的理由、曲子细节和共同决定都留白。"
    )


def chance(studio, mind, text, u, base, recent, now, energy, resting):
    """在有机会聊天时，先看听的人是否方便，再看手里是否真的有草稿。"""
    if (
        not studio
        or not mind.character.active
        or studio.unverified
        or not mind.later.audience
        or not INVITE.search(text)
        or MIXED.search(text)
        or OTHER.search(text)
        or len(text) > 48
        or resting
        or energy < 0.4
        or mind.busy
        or mind.pending_repair
        or u.act
        or u.pressure
        or u.hurt
        or u.vulnerable
        or u.affects
        or u.ask_self
        or u.ask_plan
        or u.ask_feeling
        or u.ask_relation
        or u.ask_taste
        or u.ask_past
        or u.ask_proof
        or u.quiet
        or u.listening
        or DIRECT.search(text)
        or PRACTICAL.search(text)
        or DELICATE.search(text)
    ):
        return
    from .hobbies import selected, status, versions
    from .life_journal import parse_time
    from . import crafts

    h = studio.hobbies
    if not h.available or not h.duets.enabled:
        return
    pause = None
    for key, at, line, _ in later(mind, now):
        if key.artifact and report(line):
            break
        if not key.artifact and (
            DEFER.search(line)
            and at.date() == now.date()
            or PASS.search(line)
            and (
                at.date() == now.date()
                or not re.search(r"今天|这次|这回", line)
                and now - at < timedelta(days=7)
            )
        ):
            pause = key.pair
            break
    if pause:
        return Decision(
            "room_to_talk",
            "他这会儿还不方便一起看稿或听曲。说你自己此刻一个平常的小念头，别提作品、邀请或上次的推辞。",
            pause,
        )
    if not h.public() or any(
        m.get("role") == "assistant" and re.search(r"听听|给你听|听一段|初稿|半成品|小样", m["content"])
        for m in recent[-4:]
    ):
        return
    visible = h.public()
    items = [
        (p, versions(p)[0])
        for p in visible
        if status(p) == "active"
        and not selected(p)
        and len(versions(p)) == 1
        and len(h.named("", [h.title(p)])) == 1
    ]
    if not items:
        return
    # 逐项复查旧作。仅知道没有作答、口头感谢、选了一稿，不代表愿意更早听。
    index = {mark(p, v): (p, v) for p in visible for v in versions(p)}
    moments = list(later(mind, now))
    for p, v in sorted(items, key=lambda x: x[1]["at"], reverse=True):
        created = parse_time(v["at"], now)
        if not timedelta() <= now - created < timedelta(days=7):
            continue
        target = mark(p, v)
        if any(s.artifact == target for s, *_ in moments):
            continue
        for i, (key, at, line, answer) in enumerate(moments):
            if key.artifact not in index or at >= created:
                continue
            old, draft = index[key.artifact]
            if (
                old["key"] == p["key"]
                or old["kind"] != p["kind"]
                or parse_time(draft["at"], now) > at
                or not considered(line, old["kind"])
                or together.comparison(line)
            ):
                continue
            refs = key.pair
            if not report(line):
                if i + 1 >= len(moments):
                    continue
                prev, when, told, _ = moments[i + 1]
                if (
                    prev.artifact != key.artifact
                    or not report(told)
                    or at - when > timedelta(minutes=12)
                    or studio.journal.store.private_gap(
                        studio.journal.state.instance, prev.pair[1], key.pair[0]
                    )
                ):
                    continue
                refs = evidence(key.pair, prev.pair)
            fact, _ = crafts.talking_point(None, v["artifact"], kept=False)
            suggested = "先让他听开头四小节" if p["kind"] == "melody" else "先让他看一小处"
            cue = (
                f"你手里有一份还没定稿的《{h.title(p)}》。{fact}你有一点想{suggested}。"
                "这是你现在想分享的初稿。用自然的口气说出题名和想给他看或听的那一点。"
                "不用讲信任、翻旧账、请他评价，也不要宣称已经播放、发送或展示。"
            )
            return Decision(
                "offer_sketch",
                cue,
                evidence(refs, h.source_ids(p), h.source_ids(old)),
                work=Link(target, h.title(p), 1, fact=fact),
            )
    return None


def picked(link, raw):
    """保留能逐句核对的原话。两个人各自选过哪稿，不足以证明为什么。"""
    mine = f"我自己留的是第{NUM[link.mine]}稿" if link.mine else "我这边还没选定"
    if not link.yours:
        return f"{mine}。你更喜欢哪一份，我不敢乱猜。"
    yours = f"你喜欢第{NUM[link.yours]}稿"
    expected = {"你": link.yours, "我": link.mine}
    retained = []
    covered = set()
    # 不从否定句、问句、带条件的句子中抽出肯定片段。允许一问只答半句的自然衔接。
    unsafe = re.compile(
        r"如果|假如|万一|要是|假设|达成|改选|就随你|我也跟|为你改|照你|换成|和好|我听你的|那就|就按|算我们|其实不|我猜|大概|也许|可能|[？?「『“]"
    )
    if not unsafe.search(raw) and not FAKE.search(raw):
        for part in re.findall(r"[^。！？!?，,；;…—\n]+[。！？!?，,；;…—\n]*", raw):
            bare = part.strip(" \n\t。！!，,；;…—")
            if re.fullmatch(r"嗯+|啊|噢|诶|欸|哦|这个我记着呢|我还记得|记得呀", bare):
                if bare:
                    retained.append(part)
                continue
            if not bare:
                continue
            body = re.sub("《[^《》]+》", "", bare)
            # 只保留明确的所有者和喜好，不能用“你说”“你觉得”引出未记录的描述。
            if not re.fullmatch(
                r"(?:嗯|那|可是|不过|但)?[你我](?:自己|这边|当时|其实|呢|呀|啊|倒|还|是|却|就|最后|原来|个人|最|偏|反而|还是|更|比较|喜欢|偏爱|中意|想|选|留|了|的|那|份|投给|投|[一二三123]|第|稿|版|初|哎|哦|啦|吧|\s){1,20}",
                body,
            ):
                continue
            subject = re.search("[你我]", body)[0]
            if (
                len(together.EDITION.findall(body)) != 1
                or together.number(body) != expected[subject]
                or subject in covered
                or not re.search(r"喜欢|偏爱|中意|选|留|投", body)
            ):
                continue
            covered.add(subject)
            retained.append(part)
        if len(covered) == 2:
            result = "".join(retained).rstrip(" \n，,；;—")
            return result if result.endswith(("。", "！", "!", "…")) else result + "。"
    return f"{yours}呀。{mine}。"


def work_response(decision, raw):
    """模型可以自由表达，但不能扭转稿次、杜撰播放、替人同意、制造负担或编造修复。"""
    kind = decision.action
    link = decision.work
    invalid = FAKE.search(raw)
    if kind == "audition_later":
        if invalid or re.search(
            r"[？?]|耳机|嫌弃|你不喜欢|不爱听|早知道|下次|明天|回头|改天|一定|记住|记得|答应|必须|等你|没关系的|都怪|失望|难过|欠|还要|听听|听一|给你听|帮我|到时|再来",
            raw,
        ):
            return "好，先放一边。"
    if kind == "room_to_talk" and (
        invalid or re.search(r"稿|耳机|小曲|你听|半成品|曲子|织纹|再放|旋律|数织", raw)
    ):
        return "我刚想了想，今天好像挺适合发会儿呆。"
    if kind == "take_joke" and (
        invalid or re.search(r"我[就早]?知道|早就|逗你的|和好|原谅|你也|你还|你应该|别生气|[？?]|就说嘛", raw)
    ):
        return "啊，我刚才听得太认真了。"
    if kind == "just_now" and (
        invalid
        or re.search(
            r"我们|咱[俩们]|记得|还真|那[首个回]|老梗|你之前|像[一只个]|上次|果然|老朋友|小曲|曲子|[一二三]稿|节奏",
            raw,
        )
    ):
        return "今天听起来不大一样啊。"
    if kind == "familiar_aside" and (
        invalid
        or re.search(
            r"维修|真的坏|联系|好几次|天天|你这个|给你取|你[真可]|[？?].*[？?]|一辈子|还记得吗|小时候|亲耳|我们约好|答应过|那天",
            raw,
        )
    ):
        return "嗯，今天可算轻手轻脚了一回。"
    if not link:
        return raw
    if kind == "offer_sketch":
        line = link.title.split(" · ")[0]
        music = "小曲" in link.title
        v = "听" if music else "看"
        if (
            invalid
            or not movement(link, "", raw)
            or re.search(
                r"写完了|已经做好|定稿了|你得|得给|一定要|帮我|给个评价|选一|改一下|第[二三23]稿|第一版以外|我最信任|你以前|你上次",
                raw,
            )
        ):
            return (
                f"《{line}》还没写完。我有点想先给你听听开头那四小节。"
                if music
                else f"《{line}》才有个初稿。我有点想先给你{v}一眼。"
            )
    if kind == "different_picks":
        return picked(link, raw)
    if kind == "heard_piece" and (
        invalid
        or re.search(
            r"我看[见到]你|我知道你听|已经听完|你听完了|都听完|你听了全|播[了完]|我再放|你选了|按你说的|一起改|就改|一起摆|给你改|你不喜欢我",
            raw,
        )
    ):
        return "嗯。我还想留点时间，自己再琢磨琢磨。"
    return raw
