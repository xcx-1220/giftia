"""把不同查询的名次合并。只接受调用者已经按身份筛过的记忆，不读取数据库。"""
from collections import Counter
import re

from .identity import CALL
from .memory import CONFIDENCE_CAUTIOUS, CONFIDENCE_CITE, memory_text, recall, tokenize_weighted
from .recall_checks import requested
from .associations import constrain, timeline, vector_hits
from .semantic import corroborates, dense_hits

# 只扩展检索词，不改写摘要。上位词只单向展开，问猫不应因为同属宠物就找到狗。
ALIASES = {
    "cat": r"喵星人|(?<!熊)猫(?!头鹰|眼|腻|熊|步|科)",
    "dog": r"狗狗|汪星人|小狗|犬只|狗(?!粮|血)",
    "sleep": r"失眠|睡不着|睡不好|难以入睡|睡眠问题|彻夜未眠",
    "job": r"跳槽|换工作|换了工作|换个工作|换份工作|换公司|换了公司",
    "overtime": r"加班|工作到深夜|工作到凌晨|忙到半夜",
    "layoff": r"被裁|裁员|丢了工作|失业|被辞退",
    "graduation": r"毕业|离开校园|告别母校",
    "move": r"搬家|搬新家|新住处|乔迁|搬到新",
    "driving": r"驾照|驾驶证|驾考|考车本",
    "interview": r"面试|面谈求职|求职面谈",
    "birthday": r"生日|生辰|出生日期",
    "grandmother_m": r"外婆|姥姥|外祖母",
    "grandfather_m": r"外公|姥爷|外祖父",
    "grandmother_p": r"奶奶|(?<!外)祖母",
    "grandfather_p": r"爷爷|(?<!外)祖父",
    "allergy": r"过敏|过敏原|不能碰的食物",
    "coffee": r"咖啡|美式咖啡|拿铁|卡布奇诺|coffee|latte",
    "commute": r"通勤|上班路上|上下班路上",
    "travel": r"旅行|旅游|出游|出门玩|出去玩",
}
_PATTERNS = {key: re.compile(pattern, re.I) for key, pattern in ALIASES.items()}
_PET = re.compile(r"毛孩子|毛小孩|宠物")
_CONTEXTUAL = re.compile(r"^(?:那件事|那次|这件事|这个呢|那个呢|然后|后来|上次|刚才|之前|接着|继续|还有|他|她|它|我们(?:刚才|上次)|那[他她它])")
_SKIP = re.compile(rf"^(?:{CALL}[，, ]*)?(?:晚安|早安|早上好|你好|再见|拜拜|嗯+|好的?|谢谢|在吗|我回来了|换个话题|先不聊了)(?:[，, ]*{CALL})?[吧啊呀呢哦啦…，。！？!? ]*$")
_DRINK = re.compile(r"喝什么|喝的|饮料|饮品")
_BEVERAGE = re.compile(r"茶|咖啡|拿铁|果汁|汽水|牛奶|可乐|饮料|饮品|气泡水|豆浆|酸奶")
_GENERIC = re.compile(r"喜欢|以前|记得|上次|事情|计划|安排|最近|什么|以前|想问|那只|口味|那天")
_FILLER = re.compile(r"你还记得|记不记得|还记得|你知道|还记不记得|之前说过|上次说过|告诉过你|我家那只|我家的|叫什么|是什么|怎么样|怎么了|那件事|那个|这个|[我你他的了啊呢吗呀吧？?，,。！!\s]")
_BRIDGE = re.compile(r"(?:那|这|哪|上|上一|前一|下一|第一)(?:回|次|个|场|天|阵|件|段|位|只|条|会儿|时候)|"
                     r"后来|说过|来着|我们|之前|以前|最近|当时|一下|怎么|什么|哪里|谁是|哪儿|是不是|家里|家中|"
                     r"还是|一起|怎样|还有|知道|现在|事情|喜欢|上来|有点|时候|真的|一直")


def concepts(text, *, query=False):
    terms = Counter({"@" + key: 2 for key, pattern in _PATTERNS.items() if pattern.search(text)})
    if _PET.search(text):
        terms.update({"@pet": 2})
        if query:
            terms.update({"@cat": 2, "@dog": 2})
    if (_DRINK if query else _BEVERAGE).search(text):
        terms["@drink"] = 2
    return terms


def skip_recall(text):
    return bool(_SKIP.fullmatch(text.strip()) or re.match(
        r"^(?:我)?(?:不想(?:再)?聊|别再提|先不聊|别再说).{0,30}(?:了|吧)?[。！!]*$", text.strip()))


def meaningful_overlap(text, doc):
    # 问句套话、孤立的常见单字不足以证明找到了相关记忆。
    query = tokenize_weighted(_FILLER.sub(" ", text))
    shared = query.keys() & tokenize_weighted(doc).keys()
    return any(len(term) > 1 for term in shared) or len(shared) >= 2 or (
        len(query) == 1 and bool(shared) and len(text.strip()) == 1)


def grounded(text, doc):
    """长问题不能只靠问句套话和几个散落的单字命中。短人名、编号仍可直接查。"""
    core = _BRIDGE.sub(" ", _FILLER.sub(" ", text)).strip()
    if len(core) <= 1:
        return bool(core and core in doc) or (not core and text.strip() in doc)
    return any(len(k) > 1 and k in doc.lower() for k in tokenize_weighted(core))


def retrieve(memories, context, current, stage, cfg, now, *, variants=()):
    """加权倒数排名融合。名次决定顺序，保留原分数供弱检索判断。"""
    if not memories or not current.strip():
        return []
    if not cfg.multi_route_recall:
        best = {}
        for query in dict.fromkeys((context, current)):
            for hit in recall(query, memories, stage, cfg, now,
                              extra_queries=variants if query == context else None):
                mid = hit.memory["id"]
                if mid not in best or hit.score > best[mid].score:
                    best[mid] = hit
        return sorted(best.values(), key=lambda hit: -hit.score)

    if skip_recall(current):
        return []
    window = detail = None
    if cfg.associative_recall:
        memories, ambiguous, window = constrain(memories, current, now)
        if ambiguous or not memories:
            return []
        detail = requested(current)

    clean = _FILLER.sub(" ", current).strip()
    direct = recall(clean, memories, stage, cfg, now)
    if cfg.associative_recall:
        direct = [h for h in direct if grounded(current, memory_text(h.memory))]
    query_terms = concepts(current, query=True)
    if query_terms:
        # 同句可能同时询问人名与事件，保留概念之外的具体命中。
        rest = _GENERIC.sub(" ", clean)
        for pattern in (*_PATTERNS.values(), _PET, _DRINK):
            rest = pattern.sub(" ", rest)
        direct = [h for h in direct if query_terms.keys() & concepts(memory_text(h.memory)).keys()
                  or clean in memory_text(h.memory)
                  or (len(rest.strip()) >= 2 and meaningful_overlap(rest, memory_text(h.memory)))]
    routes = [(1.0, direct)]
    if query_terms:
        # 字面完全命中优先，零散重字则排在明确概念之后。
        weight = .72 if direct and clean in memory_text(direct[0].memory) else 1.15
        routes.append((weight, recall(current, memories, stage, cfg, now,
                                      tokenizer=concepts, query_tokens=query_terms)))
    # 上文帮助消解指代。话题已切换时，上轮的高分不能单独把旧事带回来。
    if context != current:
        related = recall(context, memories, stage, cfg, now)
        if query_terms:
            related = [h for h in related if query_terms.keys() & concepts(memory_text(h.memory)).keys()]
        elif not _CONTEXTUAL.search(current.strip()):
            supports = grounded if cfg.associative_recall else meaningful_overlap
            related = [h for h in related if supports(current, memory_text(h.memory))]
        routes.append((.48, related))
    if variants:
        routes.append((.85, recall(variants[0], memories, stage, cfg, now, extra_queries=variants[1:])))
    chronological = []
    if cfg.associative_recall:
        semantic = vector_hits(memories, current, stage, cfg, now)
        literal = direct and clean and clean in memory_text(direct[0].memory)
        routes.append((.78 if literal else 1.08, semantic))
        # 句向量只在弱查询时补一条线索。已锁定对象、明示概念或严格原词阈值时不让近义联想改写结果。
        if not (literal or semantic or query_terms or ambiguous):
            routes.append((1.13, dense_hits(memories, current, stage, cfg, now)))
        candidates = direct or semantic or next((hits for _, hits in routes if hits), [])
        chronological = timeline(memories, current, window, candidates, stage, cfg, now)
        if chronological:
            routes.append((2.4, chronological))

    votes = Counter()
    best = {}
    for weight, hits in routes:
        for rank, hit in enumerate(hits, 1):
            mid = hit.memory["id"]
            votes[mid] += weight / (6 + rank)
            if mid not in best or hit.score > best[mid].score:
                best[mid] = hit
    selected = [h.memory["id"] for h in chronological]
    selected.extend(mid for mid, _ in votes.most_common() if mid not in selected)
    ranked = [best[mid] for mid in selected]
    if detail and detail.people:
        topic = _GENERIC.sub(" ", _BRIDGE.sub(" ", _FILLER.sub(" ", detail.without_people(current))))
        # 名字本身不是主题。只在另有内容时核对，保留能由近义检索独立支撑的线索。
        subject = re.sub(r"[\s是有那这哪和会过着多还一下去在第]+", "", topic)
        keywords = tokenize_weighted(subject).keys()
        corroborated = {h.memory["id"] for _, route in routes for h in route if h.route == "semantic"}
        ranked = [h for h in ranked if detail.same_person(str(h.memory.get("summary") or ""), str(h.memory.get("about") or ""))
                  and (len(subject) < 2 or h.memory["id"] in corroborated
                       or keywords & tokenize_weighted(detail.without_people(memory_text(h.memory))).keys())]
    if detail and detail.evidence:
        # 先做相关性判断，再核对实际可见的文字。不要给不相干的数字增加投票。
        supported = [h for h in ranked if detail.permits(h.text, str(h.memory.get("about") or ""))]
        if supported:
            ranked = supported
        else:
            # 只有问到的事件本身有确切重合才留下一个片段。不能用时间戳、标签或猜测补齐答案。
            fragment = next((h for h in ranked if h in direct and grounded(current, h.text) and not h.blurred), None)
            if fragment is None:
                return []
            fragment.route = "fragment"
            if fragment.confidence == CONFIDENCE_CITE:
                fragment.confidence = CONFIDENCE_CAUTIOUS
            return [fragment]
    return ranked[:stage.top_k]


def retry_with_hint(rows, question, hint, stage, cfg, now):
    """原问题限定人物、时间和细节。提示也必须靠正常检索找到原记录，两边都成立才关联。"""
    if not rows or not (cfg.multi_route_recall and cfg.associative_recall) or skip_recall(question) or skip_recall(hint):
        return []
    narrowed, conflict, _ = constrain(rows, hint + "？", now)
    if conflict:
        return []
    narrowed, conflict, _ = constrain(narrowed, question, now)
    if conflict or not narrowed:
        return []
    request = requested(question)
    clue = hint + "？"
    hits = retrieve(narrowed, clue, clue, stage, cfg, now)
    if not hits:
        return []
    hit = hits[0]
    if (hit.route == "fragment" or hit.blurred or not request.permits(hit.text, str(hit.memory.get("about") or ""))):
        return []
    if not grounded(request.without_people(question), hit.text) and not corroborates(narrowed, question, hit, cfg):
        return []
    hit.route = "prompted"
    if hit.confidence == CONFIDENCE_CITE:
        hit.confidence = CONFIDENCE_CAUTIOUS
    return [hit]
