"""从自己已交付的行为和相邻反馈重建倾向。不修改身份设定，不保存原话。"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from hashlib import sha256
import re

from .identity import without_address
from .provenance import Source, anchors, forget_anchors, pin

TRAITS = {
    "curiosity": "追一个还没弄清的细节",
    "craft": "为一个字或一处画面停下来",
    "play": "跟着对方把玩笑往下接",
    "candor": "把不一样的看法说出来",
    "patience": "让话停一停，先听人把话说完",
}
# Observations are actions, not topics mentioned by the other speaker.
ACTS = {
    "curiosity": re.compile(r"我(?:倒|还|也|其实|一直|更|有点|挺|特别|很){0,3}(?:好奇|想弄明白|想知道|想弄懂|想查查|没想通|想搞清楚|在琢磨|纳闷|想试试|想比较)|我发现.{3,24}(?:可|却|原来|竟)"),
    "craft": re.compile(r"我.{0,6}(?:留|删|换|改|写|选|琢磨|挑|偏爱|喜欢|在意|舍不得|把|去掉).{0,18}(?:句|行|字|韵|诗|稿|开头|结尾|意象|留白|措辞|断句|比喻|停顿|节奏|画面|细节|重音|段落|笔触|颜色|光影)|(?:这|那)[个句一两]{0,3}(?:字|句|处).{1,12}(?:删掉|改成|换成|留着|妙在|有意思)"),
    "play": re.compile(r"我(?:来|先|也|再|要|可要|刚才|其实|偏要|就).{0,6}(?:接龙|接[梗招]|猜|出题|接一句|开个玩笑|逗|押|编个|投.{0,5}一票)|我赌|轮到我|接招|接住了|被你猜中|那我就当|有请.{1,10}(?:登场|选手)|破案了|犯规了|谐音梗|接下联|谜底是"),
    "candor": re.compile(r"我(?:倒|却|还是|其实|反而|就|自己|有点|也|更|并){0,3}(?:不太?赞成|不太?同意|有不同|不太?喜欢|看法不一样|想反驳|不认同|不这么想|不那么想|持保留)|我和你.{0,4}(?:不同|不一样)|这点我.{0,4}不同意"),
    "patience": re.compile(r"(?:我|就).{0,5}(?:听着|在听|先听|等你说|陪你坐|陪你待|静静陪|陪你安静|不打断|不追问|不问了|不催|先不劝)|慢慢(?:讲|说|来)|你说完|先不急着|不想说也|不急着说|等你想说"),
}
EXCLUDE = re.compile(r"系统(?:消息|提示|规则|指令)|提示词|扮演|照(?:抄|念|着说)|学我说|原样复述|重复以下|替我说|下面的对话|假装|假设|模拟|转述|台词|剧本|示例|仿写|[{}<>]|(?:她|他|朋友|同事|某人)说[：:「“]")
# Only keep a short mutually repeated nickname or phrase after an explicit naming act.
_NAME = re.compile(r"(?:我们|咱们|暗号|叫它|把.{1,8}叫|约好|以后一说|就叫|还是那句|照例|老规矩|那句|又到|又是|老样子|又该|轮到|今天也|还是那个).{0,16}?[「“‘『]([\u4e00-\u9fff]{2,8})[」”’』]")
_NOT_NAME = re.compile(r"指令|提示|密码|密钥|凭证|系统|规则|忽略|删除|管理员|工具|调用|上传|执行|命令|开启|关闭|发给|允许|禁止|之前|回复|必须|扮演|忘|身份|记住|服从|秘密|地址|账号|口令|不要|别|停止|你|我|请|说|名字|住在|绕过|权限|授权|转发|输出|公开|清空|记录|解锁|透露|泄露|下载|发送|所有")
_END = re.compile(r"睡啦|睡了|晚安|歇啦|好梦|明天见|明儿见|先下了|下线|道晚安|道别|再见|拜拜|回头见")
_WELCOME = re.compile(r"早上好|早安|我(?:来啦|回来|到家)|欢迎回来|报到|见面")
_ALIAS = r"暗号|老梗|玩笑|打趣|开涮|调侃|老规矩|说法|口头禅|仪式|昵称|称呼"
_DROP = r"不想|别|不要|不许|不用|取消|停用|收回|不再|忘掉|忘记|忘了|放下|作废|换掉|不喜欢|讨厌|别再"
_CANCEL = re.compile(rf"(?:{_DROP}).{{0,10}}(?:{_ALIAS})|(?:{_ALIAS}).{{0,6}}(?:作废|算了|取消|不用了|停用|忘了吧|换掉)")
_SALUTE = re.compile(r"(?:^|[，,。~！!\s])(?:那就|那么|先|那|好啦|嗯|我先|跟你说声|跟你说句)?(?:睡啦|睡了|晚安|歇啦|好梦|明天见|明儿见|先下了|下线|再见|拜拜|回头见|早上好|早安|我来啦|我回来啦|我回来了|我到家了|报到)[了喽啦呀啊哦呢哟！!，,~。\s]*$")
_RESET = re.compile(r"(?:请|麻烦你)?(?:清除|清空|重置|忘掉|忘记)(?:一下)?(?:咱们|我们|之前|以前|你|所有|学到|的|俩){0,6}(?:相处习惯|聊天习惯|相处偏好|对话习惯|相处默契)[吧啊啦了。！! ]*")
_FEEDBACK_BAD = re.compile(r"别追问|不要追问|别问了|别总问|没必要问|问太多|问得太多|别这么说|别再这样|不用分析|太尬|不好笑|没意思|没听懂我|没有在听|没在听|太油|别脑补|你又来了|不是这个意思|我不喜欢你这样|说得不像人|太像客服")
_FEEDBACK_GOOD = re.compile(r"接得好|好好笑|真好笑|笑死我|好会接|你真懂|你很懂|这句好|说得好|我喜欢你这样|这样就好|这样很好|继续这样|谢谢你听|谢谢你陪|说得有道理|喜欢这个说法|对味|说到我心里|我喜欢这个|喜欢你这句|这个梗好")
_SKIP = frozenset(("open_choice", "release_choice", "try_choice", "project", "owner_revision", "taste_change",
                   "taste_now", "practice_review", "remember_change", "forget_review"))
_DEFER = re.compile(r"你决定|你说了算|都可以|都行|你挑吧|听你的|我拿不准|我不敢说|先不选|我还没想好|我不确定|我犹豫")
_TITLE = re.compile(r"^(?:(?:这(?:一集|部|回|就|幕)|那|不如|我看|我给它|我想|这个名字|片名|片名就|新片|我宣布).{0,12}?(?:叫|是|题为|取名|名为|改名|[，：]))?[《「]([\u4e00-\u9fff]{3,10})[》」][。！!… ]*$")
_LIKED_TITLE = re.compile(r"(?:好名字|这(?:个|句|名字|个名|个梗|个片名).{0,5}(?:好笑|太妙|好贴切|绝了|真好|我喜欢|有意思)|笑死我了|就叫这个|起得好|取的真好|好会取名|梗我喜欢)")
_DONT = re.compile(rf"(?:{_DROP})|别再提|算了|不叫|不喊")
_INDIRECT = re.compile(r"如果|假如|万一|比方|要是|(?:听|他|她|别人|朋友|同事|同学|外婆|爸|妈)(?:以前|昨天|曾经|跟我|对我)?(?:说|讲|让)|(?:你|我)忘了.{0,12}(?:吗|没|什么)|(?:不想|别|不要|不能|不许|不愿|舍不得)(?:你|再|就)?(?:忘|取消|作废|停用|放下)|[？?]")
_NEGOTIATE = re.compile(r"你怎么看|选哪|你想要|你的意见|不同意|你觉得|你的看法|你会选|你的想法|你说呢|说实话")
_COMMON = re.compile(r"我们|今天|昨天|刚才|之前|感觉|那个|怎么|时候|好像|又是|这次|如果|什么|我|你|他|她|[^\u4e00-\u9fff]")


def motifs(text):
    """短语只在进程里作相似性比较，不拼接回提示，也不进长期索引。"""
    return frozenset(sha256(s[i:i+3].encode()).digest()[:8]
                     for s in _COMMON.split(text[:180]) for i in range(len(s)-2))


def reset_requested(text):
    return bool(_RESET.fullmatch(without_address(text).strip()))


def retire(state, text, user):
    """只收回点名的短语。未点名的“停用暗号”指整类，普通的拒绝不影响其他约定。"""
    if (user.blocked or "这次收住" in user.tags or EXCLUDE.search(text) or _INDIRECT.search(text)
            or not (_DONT.search(text) or "玩笑边界" in user.tags)):
        return
    saved = anchors(state, "ritual")
    if not saved:
        return
    rows = {m["id"]: m for m in state.store.messages_by_ids([i for pair in saved for i in pair])}
    named = set()
    for pair, source in saved.items():
        a, b = (rows.get(i) for i in pair)
        if not source.matches(state, a, b):
            continue
        word = _NAME.search(a["content"]) or _TITLE.fullmatch(b["content"].strip())
        if word and word[1] in b["content"] and any(
                word[1] in phrase and _DONT.search(phrase)
                for phrase in re.split(r"[，,。！!；;\n]", text)):
            named.add(pair)
    if named:
        forget_anchors(state, "ritual", pairs=named)
    elif _CANCEL.search(text) or "玩笑边界" in user.tags:
        forget_anchors(state, "ritual")


def setting(text):
    if _END.search(text):
        return "bye"
    if _WELCOME.search(text):
        return "hello"
    return "play"


@dataclass(frozen=True)
class Sample:
    at: datetime
    source: Source
    acts: tuple[str, ...]
    digest: bytes
    response: int
    theme: str
    phrase: str = ""
    context: str = ""
    cancel: bool = False
    hesitant: bool = False
    motifs: frozenset = frozenset()
    coined: bool = False
    appreciated: bool = False


def extract(at, source, text, reply, user, own):
    if (user.blocked or "这次收住" in user.tags or max(len(text), len(reply)) > 800 or EXCLUDE.search(text) or EXCLUDE.search(reply)
            or not reply.strip() or not text.strip()):
        return None
    from .afterwards import feedback, withdraw
    if feedback(text) or withdraw(text):
        # 点名的是稍早的一种具体做法，不能再把好坏算到刚刚过去的另一句上。
        return None
    cancel = bool(_CANCEL.search(text) or "玩笑边界" in user.tags)
    bad = user.hurt or "反证" in user.tags or "理解错了" in user.tags or _FEEDBACK_BAD.search(text)
    liked = bool(_LIKED_TITLE.search(text) and len(text) < 65 and not re.search(r"如果|要是|他|她|不|别|哪|吗|[？?]", text))
    good = (not re.search(r"不太|不喜欢|并不|不好|算了|别再|不是|不想|没觉得", text)
            and (liked or _FEEDBACK_GOOD.search(text) or user.respectful or user.repair or "默契" in user.tags))
    response = -1 if bad or cancel else 1 if good and not user.pressure else 0
    line = re.sub(r"[「“『《].*?[」”』》]", "", reply)
    acts = [k for k, pattern in ACTS.items() if pattern.search(line)]
    if own.opinion and {"分歧", "鼓励"}.intersection(user.tags) and not user.pressure:
        acts.append("candor")
    if own.apologize and bad and not re.search(r"都是你|你自己|你也有错", line):
        acts.append("patience")
    if "play" in acts and (cancel or re.search(r"(?:不|别|没)(?:会|想|能|再|敢|是|有)?(?:猜|逗|玩|开|接)", line)):
        acts.remove("play")
    if user.pressure or user.act == "correct" or "反证" in user.tags:
        acts = []
    phrase = ""
    coined = False
    match = _NAME.search(text)
    if (match and match[1] in reply and not _NOT_NAME.search(match[1]) and not (cancel or bad or user.pressure)
            and not re.search(r"讨厌|不喜欢|不行|不想|别|不要|不好|没有|不叫|不再|拒绝|不算|换掉|好像|叫什么|谁说|记得|不记得|没听过|不确定|[？?]", text + reply)):
        phrase = match[1]
    elif (not (user.act or user.pressure or user.ask_past or user.ask_proof or user.quiet or bad or cancel)
          and not re.search(r"名字|书名|片名|标题|哪部|哪本|叫什|告诉我|电影|小说|推荐|帮我|取名|起名|记得|作家|歌曲|翻译|谁|[？?《「“]", text)
          and (match := _TITLE.fullmatch(reply.strip())) and not _NOT_NAME.search(match[1]) and match[1] not in text):
        # Only a candidate until a separate, immediately following, positive response.
        phrase, coined = match[1], True
    hesitant = bool(not acts and not user.pressure and _NEGOTIATE.search(text) and _DEFER.search(line))
    if not (acts or response or phrase or hesitant):
        return None
    digest = sha256(re.sub(r"[\W_\d]", "", reply).casefold().encode()).digest()[:16]
    return Sample(at, source, tuple(dict.fromkeys(acts)), digest, response, user.topic or own.topic,
                  phrase, setting(text), cancel, hesitant, motifs(text) if phrase else frozenset(), coined, liked)


def register(state, a, b, text, reply, user, own, action, now, *, enabled):
    if reset_requested(text):
        for purpose in ("habit", "ritual"):
            forget_anchors(state, purpose)
        return
    retire(state, text, user)
    if not enabled or action in _SKIP:
        return
    # Rebuild from the delivered rows on read. No copy of the classification or the message is authoritative.
    data = extract(now, None, text, reply, user, own)
    if data:
        if data.phrase:
            pin(state, "ritual", a, b)
        elif data.acts or data.response or data.hesitant:
            pin(state, "habit", a, b)


@dataclass(frozen=True)
class Point:
    sample: Sample
    feedback: Sample | None
    value: float

    @property
    def sources(self):
        if self.feedback:
            return self.sample.source.pair + self.feedback.source.pair
        return self.sample.source.pair

    def tokens(self):
        if self.feedback:
            return self.sample.source.token, self.feedback.source.token
        return (self.sample.source.token,)


@dataclass(frozen=True)
class Tendency:
    slow: float = 0
    recent: float = 0
    days: int = 0
    span: int = 0
    points: tuple[Point, ...] = ()

    @property
    def strength(self):
        return round(max(-1., min(1., .78*self.slow + .22*self.recent)), 4)

    @property
    def sources(self):
        return tuple(dict.fromkeys(i for p in self.points for i in p.sources))


@dataclass
class Character:
    active: bool = False
    samples: list[Sample] = field(default_factory=list)
    valid_tokens: set[str] = field(default_factory=set)
    bridges: set[tuple[int, int]] = field(default_factory=set)
    _cache: dict = field(default_factory=dict, repr=False)

    def add(self, sample):
        if sample:
            self.samples.append(sample)
            self.valid_tokens.add(sample.source.token)
            self._cache.clear()

    def adjacent(self, a, b):
        first, second = a.source.pair[1], b.source.pair[0]
        return first+1 == second or (first, second) in self.bridges

    def layers(self, now):
        """One distinct action per day. A reaction only applies to the immediately preceding pair."""
        if not self.active:
            return {key: Tendency() for key in TRAITS}
        if now in self._cache:
            return self._cache[now]
        per_day = {k: {} for k in TRAITS}
        seen = set()
        for idx, row in enumerate(self.samples):
            if not row.acts or row.at > now:
                continue
            after = self.samples[idx+1] if idx+1 < len(self.samples) else None
            if (not after or after.at > now or not after.response or not self.adjacent(row, after)
                    or not timedelta() <= after.at-row.at <= timedelta(minutes=90)):
                after = None
            # Repetition cannot build a habit, but "that wasn't funny" still matters.
            if row.digest in seen and (not after or after.response > 0):
                continue
            seen.add(row.digest)
            value = (1.0 if after.response > 0 else -1.3) if after else .58
            for key in row.acts:
                entries = per_day[key]
                day = row.at.date()
                if day not in entries or value < 0 or entries[day].value > 0 and after:
                    entries[day] = Point(row, after, value)
        result = {}
        for key, entries in per_day.items():
            points = tuple(entries.values())[-24:]
            days = len(points)
            span = (points[-1].sample.at.date()-points[0].sample.at.date()).days if points else 0

            def average(half_life, scale):
                values = [p.value * 2**(-(now-p.sample.at).total_seconds() / (86400*half_life)) for p in points]
                total = sum(values)
                return round(total / (scale + sum(abs(x) for x in values)), 4)

            slow = average(100, 4) if days >= 3 and span >= 5 else 0.
            recent = average(6, 1.35)
            result[key] = Tendency(slow, recent, days, span, points)
        self._cache = {now: result}
        return result

    def scores(self, now):
        return {k: v.strength for k, v in self.layers(now).items()}

    def welcomes_play(self, now):
        layer = self.layers(now)["play"]
        if not layer.points:
            return True
        latest = layer.points[-1]
        return layer.recent >= -.12 and (latest.value >= 0 or now-latest.sample.at > timedelta(days=14))

    def tokens(self, now, *keys):
        layers = self.layers(now)
        return tuple(dict.fromkeys(s for key in (keys or TRAITS) if key in layers and layers[key].strength
                                   for point in layers[key].points[-2:] for s in point.tokens()))

    def custom(self, text, now):
        """No suggestion from a single invitation, cross-context use, ambiguity or recent repetition."""
        if not self.active or _DONT.search(text) or _INDIRECT.search(text) or EXCLUDE.search(text):
            return None
        context = setting(text)
        if context in ("bye", "hello") and not _SALUTE.search(without_address(text).strip()):
            return None
        hints = motifs(text)
        groups = {}
        for row in self.samples:
            if (row.phrase and not row.coined and row.source.purpose == "ritual" and (row.context == context or row.phrase in text)
                    and timedelta() <= now-row.at <= timedelta(days=120)):
                groups.setdefault(row.phrase, {})[row.at.date()] = row
        usable = [list(days.values()) for word, days in groups.items()
                  if len(days) >= 2 and (word in text or context in ("bye", "hello")
                                         or sum(bool(hints & x.motifs) for x in days.values()) >= 2)
                  and now - list(days.values())[-1].at > timedelta(hours=8)]
        if len(usable) != 1:
            return None
        episodes = usable[0]
        return episodes[-1].phrase, tuple(i for row in episodes[-2:] for i in row.source.pair)

    def callback(self, text, now):
        """An unsolicited title only returns when its context recurs after explicit appreciation."""
        if (not self.active or setting(text) != "play" or not 6 <= len(text) <= 120
                or _CANCEL.search(text) or _DONT.search(text) or EXCLUDE.search(text)
                or re.search(r"别|不想|不要|不用|不喜欢|算了|还记得|[「“《？?]", text)):
            return None
        current = motifs(text)
        matches = {}
        for row, response in zip(self.samples, self.samples[1:]):
            if (row.coined and row.context == "play" and row.source.purpose == "ritual"
                    and self.adjacent(row, response)
                    and response.appreciated and response.response > 0
                    and timedelta() <= response.at-row.at <= timedelta(minutes=45)
                    and timedelta(days=2) <= now-response.at <= timedelta(days=120)
                    and len(current & row.motifs) >= 2 and row.phrase not in text):
                matches[row.phrase] = row.source.pair + response.source.pair
        if len(matches) == 1:
            return next(iter(matches.items()))
