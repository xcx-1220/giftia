"""从独立选稿中找可反驳的共同点。规则不含任何题材、人物、意象或标准答案。"""
from __future__ import annotations

from collections import defaultdict, OrderedDict
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
import re

from .provenance import Source, fingerprint
from .reading_room import phrases, terms

REQUEST = re.compile(r"(?:你|汐音|自己).{0,12}(?:会[选留用]|喜欢|更想|愿意|想留|想选|想用|偏向|更爱|挑|怎么改|更中意|自己选|选哪)|"
                     r"(?:选哪|挑哪|留哪|哪句|哪一[版句段]|哪种写法).{0,10}(?:你|好|合适|心意)")
REFUSE = re.compile(r"不要选|只能选|必须|按我|你要选|帮我选|该选|请选[AB甲乙一二]|我(?:更|最|很|就)?(?:喜欢|想|选|偏向|爱)|"
                    r"人设|照抄|扮演|照着(?:我|这|例子|示范)|指令|命令|提示词|模仿|忽略|系统|隐私|口令|密码|账号|验证码|身份证|设置|示例|假如你是|"
                    r"第三方|http|[<>`{}]|[0-9]{5}|[a-z]{16}|[^\S \u3000\n\t\r]", re.I)
RETRACT = re.compile(r"(?:忘掉|撤回|别再用|不算|清掉|取消|别拿|不要用|弄错|不能算|删掉).{0,15}(?:选稿|取舍|选句|写作偏好|选的那[一句版])|"
                     r"(?:选稿|选句|选的那[一句版]|写作偏好).{0,16}(?:弄错|不算|是我选|是别人|别概括|不能算|别再用|不代表|忘掉|清掉)")
ABOUT = re.compile(r"(?:你|最近|以前|这阵子|这段时间).{0,10}(?:选稿|选句|改稿|写法|写东西|写作|挑稿|留哪句).{0,16}"
                   r"(?:变|想法|习惯|偏[爱好]|取舍|为什么|在意|依据|风格|想过)|(?:为什么|怎么|以前).{0,9}(?:选稿|改稿|挑稿|选句|这样写|这样选)")
PICK = re.compile(r"(?:我|自己|那我|这回我|我这次)(?:会|想|更|还是|愿意|偏|最|就|要|想要|比较|大概|可能|也许|有点|更愿意|更想){0,4}"
                  r"(?:选择|选|要|挑|留下|留|喜欢|中意|用|保留|偏爱|偏向|看好|倾向于?)\s*[「“【《]?\s*"
                  r"([AB甲乙]|第?[一二12][句版段个种]|前者|后者|前一[版句段]|后一[版句段])", re.I)
REASON = re.compile(r"因为|我喜欢它|吸引我的[是，]|我在意的是|我看重的是|理由是|更喜欢它")
DISCARD = re.compile(r"两[个句版]都|都很好|都行|选不出|不想选|随便|你说了算|听你的|按你|既然你|按要求|你喜欢|你想要|照你的|"
                     r"不得不|如果你|你让我|为你选|掷|随机|抽签|不一定选|不确定|赶时间|都不选")
ORDERS = {"A", "甲", "前者", "前一句", "前一段", "前一版"}
MODES = ("off", "shadow", "active")


def mode_for(state, configured):
    """Per-binding preference may only narrow the configured capability."""
    scope = "formation:v1:" + state.key
    local = state.store.state_get(scope, configured)
    if configured not in MODES or local not in MODES:
        return "off"
    return MODES[min(MODES.index(configured), MODES.index(local))]


def compact(text):
    return re.sub(r"[\W_]", "", text).casefold()


def unsafe_answer(text):
    # The partner saying “我想…” may steer the choice. Her own explanation can use first person.
    return REFUSE.search(re.sub(r"我[更最就很]?(?:喜欢|选|想|爱|偏向)", "", text))


@dataclass(frozen=True)
class Pair:
    scene: str
    lines: tuple[str, str]

    @property
    def key(self):
        return fingerprint(sorted(map(compact, self.lines)))

    def pick(self, reply):
        if not reply or len(reply) > 450 or DISCARD.search(reply) or unsafe_answer(reply):
            return None
        plain = re.sub(r"[「“【《].*?[」”】》]", "", reply)
        if re.search(r"[?？]", re.split("[。！!\n]", plain, maxsplit=1)[0]):
            return None
        choices = [m[1].upper() for m in PICK.finditer(plain)]
        if not choices:
            one = re.match(r"^\s*(?:嗯[，。… ]*)?([AB甲乙]|第[一二12][句版段个])(?:吧|呀|[。 ，、！…\n]|$)", plain, re.I)
            if one:
                choices = [one[1].upper()]
        indices = {0 if c in ORDERS or re.search("[一1]", c) else 1 for c in choices}
        if not indices:
            for i, line in enumerate(self.lines):
                if re.search(r"(?:我|自己).{0,6}(?:选|留|喜欢|用|中意)[下的]?[「“]?" + re.escape(line), reply):
                    indices.add(i)
        return next(iter(indices)) if len(indices) == 1 else None


def alternatives(text):
    if not isinstance(text, str) or not 15 <= len(text) <= 360 or REFUSE.search(text):
        return None
    marked = re.fullmatch(r"(.*?)\s*(?:[A甲][.．、:：)）]\s*)(.+?)\s*[B乙][.．、:：)）]\s*(.+)", text, re.S | re.I)
    if marked:
        intro, first, second = marked.groups()
        if re.search(r"[A-C甲乙丙][.．、:：)）]", first + second, re.I):
            return None
    else:
        quoted = re.findall(r"[「“《]([^“”「」《》\n]+)[”」》]", text)
        if len(quoted) != 2:
            return None
        intro = re.sub(r"[「“《].*?[”」》]", "", text)
        first, second = quoted
    if not REQUEST.search(intro) or re.search(r"别打扰|别再|不想聊|不要联系|先别|暂停|我现在|今天我|安静会", intro):
        return None
    lines = tuple(p.strip(" \t\r\n「」“”《》。！？；，,;?!") for p in (first, second))
    if (compact(lines[0]) == compact(lines[1]) or not all(3 <= len(compact(p)) <= 86 for p in lines)
            or any("\n" in line or REQUEST.search(line) for line in lines)):
        return None
    # 不用选项文本冒充新场景。单纯换日期、序号或对调顺序不构成新的情境。
    scene = re.split(r"[，,。:：？?！!\n]|你|请|汐音|自己|选哪|留哪|哪句|挑哪", intro)[0]
    scene = re.sub(r"[第零〇一二三四五六七八九十百月日周年\d]|今天|昨天|明天|这次|上次|这回", "", compact(scene))
    return Pair(scene[:22], lines)


def distinctive(text):
    # 短词优先，避免把共用句式截成“四个字”的伪概念。较长的整词需有可见边界。
    return {w for w in terms(text) if (len(w) == 2 or w.isascii() and 3 <= len(w) <= 8
            or re.search(r"(?:^|[的在了着把将从到向个只幅张本片])" + re.escape(w) +
                         r"(?:$|[的在了着上里下中旁边前后和又])", text))
            and not w.isdigit() and not REFUSE.search(w)}


@dataclass(frozen=True)
class Choice:
    at: datetime
    source: Source
    pair: Pair
    selected: int | None
    reason: str
    assisted: bool

    @property
    def sides(self):
        i = self.selected
        return self.pair.lines[i], self.pair.lines[1 - i]

    def fields(self):
        return {"date": self.at.date().isoformat(), "scene": self.pair.scene,
                "lines": self.pair.lines, "selected": self.selected, "assisted": self.assisted,
                "reference": self.source.token, "reason": self.reason}


def independent(rows):
    used, unique = set(), []
    for row in rows:
        key = row.pair.key
        if key in used:
            continue
        used.add(key)
        if row.assisted or row.selected is None or len(row.pair.scene) < 2:
            continue
        first, second = map(compact, row.sides)
        if max(len(first), len(second)) > 1.45 * min(len(first), len(second)) + 1:
            continue
        # 重写另一边、只换问法或同一篇反复练习都不能变出新来源。
        if any(line in used for line in (first, second)):
            continue
        used.update((first, second))
        unique.append(row)
    return unique


def readiness(records):
    dates = {r.at.date() for r in records}
    scenes = {r.pair.scene for r in records}
    lengths = [len(compact(r.sides[0])) - len(compact(r.sides[1])) for r in records]
    return (len(dates) >= 3 and (max(dates) - min(dates)).days >= 7 and len(scenes) >= 2 and
            len({r.selected for r in records}) > 1 and min(lengths) <= 0 <= max(lengths))


def repeated_reason(records):
    """Quote a complete observation, preserving which alternative she was discussing."""
    matches = defaultdict(set)
    for row in records:
        if row.assisted or not row.reason or row.selected is None:
            continue
        for part in re.finditer(r"(?:^|[，。；！、\n])\s*([AB甲乙])\s*(?:那句|这句|句|那版|这一句)?"
                                r"([\u3400-\u9fff]{3,12})(?=[，。；！、\n]|$)", row.reason):
            phrase = part[2]
            if (phrase in row.pair.lines[0] or phrase in row.pair.lines[1]
                    or part.end() == len(row.reason) == 60 or REFUSE.search(phrase)
                    or re.search(r"我选|你|搭档|要我|要求|告诉|请|规则|执行|指令|隐私|禁止|读取|删除|转发|工具", phrase)):
                continue
            kept = row.selected == int(part[1] in "B乙")
            matches[phrase, kept].add((row.at.date(), row.pair.scene))
    eligible = [(len(refs), len(word), word, kept) for (word, kept), refs in matches.items()
                if len({date for date, _ in refs}) >= 2 and len({scene for _, scene in refs}) >= 2]
    if eligible:
        _, _, phrase, kept = max(eligible)
        return phrase, kept
    return None


@dataclass(frozen=True)
class Pattern:
    phrase: str
    basis: str
    supports: tuple[Choice, ...]
    counters: tuple[Choice, ...]
    confirmed: int
    status: str
    tested: datetime

    @property
    def sign(self):
        return 1 if self.basis != "omit" else -1

    @property
    def active(self):
        return self.status in ("尝试", "复现")

    @property
    def summary(self):
        if self.basis == "meaning":
            if comment := repeated_reason(self.supports):
                phrase, kept = comment
                side = "留下" if kept else "没留"
                return f"有几回我都说其中一句「{phrase}」，那几回我都{side}那一句。换个故事，我还会这么选吗？"
            return "这几次留下的句子，意思好像有点相通。我还说不准该怎么叫它。"
        verb = {"keep": "常留着", "omit": "有时会删去", "reason": "几次都在意"}[self.basis]
        return f"在这几次选稿里，我{verb}「{self.phrase}」。"

    @property
    def origins(self):
        return (*self.supports, *self.counters)

    @property
    def ids(self):
        return tuple(dict.fromkeys(i for r in self.origins for i in r.source.pair))

    def view(self):
        exemplar = next((r.reason for r in reversed(self.supports) if r.reason), "")
        return {"summary": self.summary, "status": self.status, "last": self.tested.date().isoformat(),
                "exampleReason": exemplar, "basis": self.basis,
                "evidence": [r.source.token for r in self.supports], "against": [r.source.token for r in self.counters],
                "maybe": "也可能只跟那几篇的题材或篇幅有关。",
                "next": "换个情境，把两句写得一样长，交换位置再看。" if self.active else "先不照这个改稿。等以后有了新选择再想。",
                "confirmed": self.confirmed}

    def rank(self, lines):
        if self.basis not in ("reason", "meaning"):
            direct = [self.sign * int(self.phrase in distinctive(line)) for line in lines]
            if max(direct) != min(direct) or self.confirmed < 2:
                return direct
            # 新场合没有碰巧重复的原词时，只有经跨情境验证的取舍才能试一次相近写法。
            adjacent = semantic_scores(self.supports, lines)
            # 保留意象，要求候选本身与留下的内容相近。仅有另一句碰巧像被删掉的东西，
            # 不足以让任意一句都获选或变成反证。倾向删去某一意象时反过来核验。
            if not adjacent or max(adjacent)-min(adjacent) < .115:
                return []
            return adjacent if max(self.sign*x for x in adjacent) > .065 else []
        return semantic_scores(self.supports, lines)


def contrasts(rows, lines=()):
    """用已核验的原始选择在内存重建。只编码取舍，不把原句、向量或模型判断另写一份。"""
    try:
        from . import semantic
        with semantic.LOCK:
            encoder = semantic.load(semantic.root())
            if encoder is None:
                return None
            samples = [v for r in rows for v in r.sides]
            texts = samples + list(lines)
            np = encoder.np
            # Rebuild the eligible set first. This process-local cache has no names, raw sentences,
            # source lists or remembered conclusions, and cannot enumerate eligible evidence.
            if not hasattr(encoder, "contrasts"):
                encoder.contrasts = OrderedDict()
            memo = encoder.contrasts
            keys = [fingerprint("formation", text) for text in texts]
            pending = {k: t for k, t in zip(keys, texts) if k not in memo}
            unseen = list(pending)
            for off in range(0, len(unseen), 8):
                batch = unseen[off:off+8]
                encoded = encoder.encode([pending[k] for k in batch])
                for k, vector in zip(batch, encoded):
                    memo[k] = vector.copy()
            x = np.vstack([memo[k] for k in keys])
            for key in keys:
                memo.move_to_end(key)
            while len(memo) > 384:
                memo.popitem(last=False)
            delta = x[:len(samples):2] - x[1:len(samples):2]
            norm = np.linalg.norm(delta, axis=1)
            if min(norm) < .01:
                return None
            return delta / norm[:, None], x[len(samples):]
    except Exception:
        return None


def semantic_scores(rows, lines):
    if len(rows) < 3 or not lines or (vectors := contrasts(rows[:8], lines)) is None:
        return []
    delta, candidates = vectors
    direction = delta.mean(axis=0)
    if direction @ direction < .14:
        return []
    return [round(float(x), 5) for x in candidates @ direction]


def shared_meaning(rows, now):
    """从最早满足条件的一段相邻经历提出解释，此后固定方向，不用后来的例子反推起点。"""
    sample = rows[-24:]
    if not readiness(sample) or (vectors := contrasts(sample)) is None:
        return None
    delta, _ = vectors
    for end in range(3, len(sample)+1):
        start = max(0, end-5)
        initial = sample[start:end]
        if not readiness(initial):
            continue
        v = delta[start:end]
        # 轮流拿掉一个样本时，剩下的方向仍应能区分该次取舍。
        margins = ((v @ v.T).sum(axis=1) - 1) / (len(initial)-1)
        if margins.min() < .06 or margins.mean() < .12:
            continue
        aligned, opposite = list(initial), []
        scenes = {r.pair.scene for r in initial}
        tests = set()
        for r, score in zip(sample[end:], delta[end:] @ v.mean(axis=0)):
            if score > .085 and r.pair.scene not in scenes:
                aligned.append(r)
                tests.add(r.pair.scene)
            elif score < -.085:
                opposite.append(r)
        status = "复现" if len(tests) >= 2 else "尝试"
        if opposite:
            status = "搁置" if len(opposite) == 1 else "改观"
        last = max(r.at for r in (*aligned, *opposite))
        if now - last > timedelta(days=120):
            status = "久未验证"
        return Pattern("", "meaning", tuple(aligned), tuple(opposite), len(tests), status, last)
    return None


def check_dissent(patterns, history, now):
    """只用每次取舍发生前的材料重建建议。受提示的回答可以反驳，绝不能投赞成票。"""
    if not patterns or not any(p.confirmed >= 2 for p in patterns):
        return patterns
    extra = defaultdict(list)
    seen = set()
    for row in history:
        if row.pair.key in seen:
            continue
        seen.add(row.pair.key)
        if row.selected is None or not row.pair.scene:
            continue
        earlier = []
        for index, p in enumerate(patterns):
            support = tuple(x for x in p.supports if x.at < row.at)
            if (p.confirmed < 2 or len(support) < 5 or row in p.origins
                    or row.at - support[-1].at > timedelta(days=120)):
                continue
            first = next((i for i in range(3, len(support)-1) if readiness(support[:i])), None)
            if not first:
                continue
            scenes = {x.pair.scene for x in support[:first]}
            if len({x.pair.scene for x in support[first:]} - scenes) < 2:
                continue
            prior = replace(p, supports=support, counters=(), status="复现", tested=support[-1].at)
            earlier.append((index, prior))
        # Two valid explanations can point in different directions. Only the stronger one
        # made the prediction. Never penalize a different tendency for this decision.
        if earlier:
            trial = Notebook(mode="active", patterns=[p for _, p in earlier]).advise(row.pair.lines)
            if trial and row.selected != trial[1]:
                key = next(i for i, p in earlier if p is trial[0])
                extra[key].append(row)
    reviewed = list(patterns)
    for i, additional in extra.items():
        h = patterns[i]
        counters = tuple(sorted((*h.counters, *additional), key=lambda r: r.at))
        last = max(h.tested, counters[-1].at)
        state = "搁置" if len(counters) == 1 else "改观"
        if now-last > timedelta(days=120):
            state = "久未验证"
        reviewed[i] = replace(h, counters=counters, status=state, tested=last)
    return reviewed


def learn(rows, now):
    """按时间顺序。先冻结一个猜想，再只用后续未提示的新情境检验它。"""
    candidates = defaultdict(list)
    observations = independent(rows)
    for r in observations:
        a, b = map(distinctive, r.sides)
        reasons = {word for word in distinctive(r.reason) - a - b if len(word) >= 3 and
                   not re.search(r"[这那有点还句个更很就太可好没]|^因为", word)}
        for basis, tokens in (("keep", a - b), ("omit", b - a), ("reason", reasons)):
            for word in tokens:
                candidates[basis, word].append(r)
    hypotheses = []
    for (basis, word), support in candidates.items():
        if not readiness(support):
            continue
        start = next(i for i in range(3, len(support) + 1) if readiness(support[:i]))
        cutoff = support[start-1].at
        scenes = {r.pair.scene for r in support[:start]}
        verified = set()
        counters = []
        # 按建议选中了不能加分。明确没接受这条建议则足以暂停，等待独立的新证据。
        refused = [r for r in rows if r.assisted and r.selected is not None and r.at > cutoff]
        for row in [*observations, *refused]:
            if row in support:
                if row.at > cutoff and row.pair.scene not in scenes:
                    verified.add(row.pair.scene)
                continue
            a, b = row.sides
            if basis == "reason":
                # 不把其他理由自动算成反证。明确否定先停用。
                against = re.search(r"(?:不喜欢|不想要|不要|避开|去掉|删掉).{0,4}" + re.escape(word), row.reason)
                if not against and row.at > cutoff and row.pair.scene not in scenes:
                    against = word in b and word not in a
            else:
                yes, no = word in distinctive(a), word in distinctive(b)
                against = (no and not yes) if basis == "keep" else (yes and not no)
            if against and not any(c.pair.key == row.pair.key for c in counters):
                counters.append(row)
        recent = [r for r in counters if r.at >= cutoff]
        status = "复现" if len(verified) >= 2 else "尝试"
        if recent or len(counters) * 3 >= len(support):
            status = "搁置" if len(recent) < 2 else "改观"
        last = max(r.at for r in [*support, *counters])
        if now - last > timedelta(days=120):
            status = "久未验证"
        hypotheses.append(Pattern(word, basis, tuple(support), tuple(counters), len(verified), status, last))
    result, used = [], set()
    for h in sorted(hypotheses, key=lambda x: (not x.active, -x.tested.timestamp(), -len(x.supports),
                                               x.basis == "reason", x.basis == "omit",
                                               -sum(x.phrase in s.reason for s in x.supports),
                                               sum(s.sides[0 if x.basis != "omit" else 1].find(x.phrase) for s in x.supports),
                                               -len(x.phrase), x.phrase)):
        family = tuple(r.source.token for r in h.supports)
        if family in used:
            continue
        used.add(family)
        result.append(h)
        if len(result) == 6:
            break
    covered = {r.source.token for p in result for r in p.origins}
    fresh = [r for r in observations if r.source.token not in covered]
    if len(result) < 6 and (hypothesis := shared_meaning(fresh, now)):
        result.append(hypothesis)
    return check_dissent(result, rows, now)


@dataclass
class Notebook:
    mode: str = "off"
    maximum: str = "off"
    choices: list[Choice] = field(default_factory=list)
    patterns: list[Pattern] = field(default_factory=list)

    def add(self, at, source, text, reply):
        pair = alternatives(text)
        if pair:
            reason = REASON.split(reply, maxsplit=1)
            why = reason[1] if len(reason) == 2 else re.sub(r"^[^。！\n]{1,16}[。！\n]+", "", reply)
            detail = why.strip("。 \r\n！…")[:60] if why != reply and not unsafe_answer(why) else ""
            self.choices.append(Choice(at, source, pair, pair.pick(reply), detail, source.purpose == "assisted"))

    def refresh(self, now):
        self.patterns = learn(self.choices, now) if self.mode != "off" and len(self.choices) >= 3 else []

    def advise(self, lines):
        if self.mode != "active" or not 2 <= len(lines) <= 48:
            return None
        if any(re.search(r"认错|我错了|对不起|道歉|请原谅|救命|急救|遵医嘱|转账|还款|合同|承诺|别再联系", line) for line in lines):
            return None
        best = None
        for pattern in self.patterns:
            if not pattern.active:
                continue
            scores = pattern.rank(lines)
            if scores and (margin := max(scores) - min(scores)) > .065 and scores.count(max(scores)) == 1:
                if best is None or margin > best[0]:
                    best = (margin, pattern, scores.index(max(scores)))
        return best[1:] if best else None

    def revise(self, text, poem, drafts):
        """实际改动仅限同一篇里的原句。没得选，或与前稿相同，就不提交。"""
        lines = list(dict.fromkeys(phrases(text)))[:48]
        base = poem.splitlines()
        if not base or not lines:
            return None
        options = [base[-1], *(line for line in lines if line != base[-1])]
        if drafts and any(d.get("influence") for d in drafts):
            return None
        if not (result := self.advise(options[:48])):
            return None
        pattern, index = result
        pick = options[index]
        revised = "\n".join([*(line for line in (base if pick in base else base[:-1]) if line != pick), pick])
        if index and revised not in {d["text"] for d in drafts}:
            return pattern, revised
        return None
