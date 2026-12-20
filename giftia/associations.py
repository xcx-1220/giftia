"""仅在调用者已经授权、未退役的记忆里计算语义相似、时间和事件邻接。"""
from __future__ import annotations

from collections import Counter
from datetime import timedelta
from math import sqrt
import re

from .clock import timestamp_in_view
from .identity import ADDRESSES
from .memory import _prefilter, memory_text, ranked_memories


# 共享一个语义坐标的词可以没有相同的字。稀疏向量只保留非零坐标，
# 例如“复诊”和“看医生”同时落在“就医”，具体的科室和人名另计。
AXES = {
    "就医": r"看(?:病|医生|大夫)|医院|复诊|门诊|就诊|挂号|体检|住院|手术|出院",
    "受伤": r"摔伤|骨折|扭伤|崴脚|受伤|擦破|磕破|打石膏",
    "康复": r"病好|病愈|恢复了|康复|痊愈|退烧|拆线|不疼了|出院",
    "考试": r"考试|考场|成绩单|分数|放榜|出分|考研|考上|没考过|补考",
    "录取": r"录取|考上|拿到.{0,5}offer|入学通知|上岸|被哪所学校接收",
    "求职": r"投(?:了)?简历|找(?:新)?工作|求职|招聘|面试|面谈|拿到.{0,5}offer|应聘",
    "入职": r"报到|入职|上班第一天|第一天上班|新单位|新公司",
    "离职": r"辞职|离职|辞呈|离开公司|辞掉工作|最后一天上班",
    "居住": r"新家|搬迁|搬家|租房|房东|租约|住处|新房|乔迁|新公寓",
    "通勤": r"通勤|上班路上|上下班|地铁换乘|早高峰|挤公交|坐几站",
    "休假": r"放假|休假|请假|年假|调休|假期|休息日",
    "出行": r"出远门|旅行|旅游|出游|游玩|出门玩|度假|旅途|行程",
    "车站": r"高铁|火车|动车|列车|铁路|候车|站台",
    "航空": r"航班|飞机|登机|机场|起飞|降落|机票",
    "失眠": r"失眠|难入眠|翻来覆去|睡不着|没睡好|睡不好|难以入睡|彻夜未眠|一夜没合眼|数羊",
    "熬夜": r"通宵|熬夜|忙到凌晨|凌晨才睡|一夜没睡",
    "纪念": r"纪念日|周年|相识.{0,5}天|认识.{0,4}周年|第一次见面|初遇|初次见面",
    "庆生": r"生辰|生日|吹蜡烛|过寿|庆生",
    "告别": r"分别|告别|离别|说再见|送行|送别|分离|道别",
    "再会": r"重逢|再相见|再次见面|团聚|团圆|久别|又见面",
    "倾诉": r"倾诉|说心事|说出心里话|说出真心话|说给我听|不敢说|袒露|愿意听",
    "和解": r"吵架|闹矛盾|和好|和解|言归于好|道歉|误会|冰释前嫌|把话说开",
    "压力": r"好紧张|紧张|焦虑|心里没底|忐忑|担心|不安|压力大|发愁",
    "失意": r"难过|沮丧|失落|垂头丧气|低落|心情不好|伤心|难受",
    "快乐": r"开心|高兴|喜悦|愉快|雀跃|兴奋|好消息",
    "阅读": r"小说|翻书|读书|看书|阅读|书名|封底|书签|最后一页|读完",
    "电影": r"电影|影片|影院|挑片|银幕|选片|放映|片尾|观影|看哪部片",
    "音乐": r"音乐|歌单|旋律|听歌|曲子|那首歌|乐曲|播放列表|唱片",
    "创作": r"创作|写诗|诗句|写作|写故事|写小说|短篇|草稿|改稿|写结局",
    "茶": r"泡茶|喝茶|茶叶|冲茶|红茶|茉莉花茶|绿茶|乌龙|龙井|普洱|铁观音",
    "咖啡": r"咖啡|拿铁|卡布奇诺|美式咖啡|浓缩咖啡|摩卡|latte|coffee",
    "甜度": r"无糖|少糖|半糖|全糖|甜度|太甜|不加糖|几分糖|三分糖",
    "口味": r"口味|忌口|爱吃|喜欢吃|不吃|不爱吃|喜欢喝|不喜欢喝|不喝",
    "绘画": r"油画|绘画|水彩|画画|素描|画布|速写|画笔",
    "照片": r"摄影|拍照|照片|相机|快门|拍的那张|相册|拍下",
    "运动": r"运动|锻炼|健身|跑步|晨跑|夜跑|马拉松|慢跑",
    "猫": r"喵星人|(?<!熊)猫(?!头鹰|眼|腻|熊|步|科)|猫咪",
    "狗": r"狗狗|汪星人|小狗|犬只|狗(?!粮|血)",
}
_COORDS = re.compile("|".join(f"(?P<a{i}>{p})" for i, p in enumerate(AXES.values())), re.I)
_KEYS = tuple(AXES)
_NAMES = re.compile(r"[A-Za-z][A-Za-z0-9_]{2,}|[\u4e00-\u9fff]{2,}")
_TIME = re.compile(r"(?:(前年|去年|今年|明年)|((?:19|20)\d{2})年)(?:(1[0-2]|0?[1-9])月)?"
                   r"|前天|昨天|今天|上个月|这个月|本月|上周|这周|本周|上星期|这星期|最近(\d{1,3})天"
                   r"|((?:19|20)\d{2})[-/.](\d{1,2})(?:[-/.](\d{1,2}))?")
_SEQUENCE = re.compile(r"后来|之后|后续|接下来|之前|最早|最初|第一次|最后一次|最近一次|时间线|先后|经过|怎么发展|哪一次")
_NOISE = re.compile(r"你还记得|还记得|记不记得|发生了什么|有什么事|有哪些事情|怎么回事|怎么样|哪件事|什么|"
                    r"第一次|最早|最初|后来|之后|之前|最近一次|时间线|先后|后续|经过|[我你他她们的了呢啊吗那这次件事在时和是，。！？、\s?]")
_KIN = re.compile(r"同事|同学|朋友|邻居|表妹|表姐|堂姐|堂妹|表哥|表弟|室友|队友|老师|妹妹|姐姐|弟弟|哥哥")


def when(row, now):
    stamp = row.get("happened_ts") or row.get("created_ts")
    try:
        return timestamp_in_view(stamp, now)
    except (TypeError, ValueError, AttributeError, OverflowError):
        return None


def period(query, now):
    """返回当地日历的半开区间。只有明确的回忆请求才限制候选。"""
    match = _TIME.search(query)
    if not match:
        return None
    day = now.date()
    token = match[0]
    year_word, year, month, days, y, m, d = match.groups()
    try:
        if year_word or year or y:
            year = int(year or y or day.year + {"前年": -2, "去年": -1, "今年": 0, "明年": 1}[year_word])
            start = day.replace(year=year, month=int(month or m or 1), day=int(d or 1))
            if d:
                return start, start + timedelta(days=1)
            if not (m or month):
                return start, start.replace(year=year + 1)
            return start, (start + timedelta(days=32)).replace(day=1)
        if days:
            return day - timedelta(days=max(0, int(days) - 1)), day + timedelta(days=1)
        if token in ("前天", "昨天", "今天"):
            start = day - timedelta(days={"前天": 2, "昨天": 1, "今天": 0}[token])
            return start, start + timedelta(days=1)
        if "月" in token:
            start = day.replace(day=1)
            if token == "上个月":
                return (start - timedelta(days=1)).replace(day=1), start
            return start, (start + timedelta(days=32)).replace(day=1)
        start = day - timedelta(days=day.weekday() + (7 if token.startswith("上") else 0))
        return start, start + timedelta(days=7)
    except (OverflowError, ValueError):
        return None


def named_scope(rows, query):
    """同名但关系或归属不同且问题无法区分时，宁可请求澄清。"""
    names = {str(m.get("about") or "").strip() for m in rows}
    names = [n for n in names if 1 < len(n) <= 24 and n not in {"搭档", *ADDRESSES, "自己", "用户"} and n in query]
    if not names:
        return rows, False
    matches = [m for m in rows if m.get("about") in names]
    if len(names) != 1:
        return matches, False
    kin = _KIN.search(query)
    if kin:
        matches = [m for m in matches if kin[0] in memory_text(m)]
    people = {(m.get("scope"), m.get("subject_id"), m.get("speaker_id")) for m in matches}
    relations = {k[0] for m in matches if (k := _KIN.search(memory_text(m)))}
    if len(people) > 1 or (not kin and len(relations) > 1):
        return [], True
    return matches, False


def constrain(rows, query, now):
    rows, ambiguous = named_scope(rows, query)
    window = period(query, now)
    if window and (re.search(r"记得|曾经|说过|发生|哪|什么|[?？]|了吗|时间线|那次|那天|的事|提过", query)
                   or query.strip() == _TIME.search(query)[0]):
        rows = [r for r in rows if (t := when(r, now)) and window[0] <= t.date() < window[1]]
    else:
        window = None
    return rows, ambiguous, window


def vector(text):
    # 有限词表加上字词特征。两段文本只共享单字时不能触发语义召回。
    v = Counter()
    for match in _COORDS.finditer(text):
        v["@" + _KEYS[match.lastindex - 1]] = 2.5
    if not v:
        return v
    for word in _NAMES.findall(text.lower()):
        if word.isascii():
            v[word] = 1.0
        else:
            for i in range(len(word) - 1):
                v[word[i:i + 2]] = .32
    return v


def cosine(a, b):
    common = a.keys() & b.keys()
    if not any(k.startswith("@") for k in common):
        return 0
    norm = sqrt(sum(x*x for x in a.values()) * sum(x*x for x in b.values()))
    return sum(a[k] * b[k] for k in common) / norm if norm else 0


def vector_hits(rows, query, stage, cfg, now):
    if cfg.min_raw_score > 0:
        return []
    q = vector(_TIME.sub(" ", query))
    if not q:
        return []
    scores = []
    for row in _prefilter(rows, cfg):
        value = cosine(q, vector(memory_text(row)))
        if value >= .52:
            scores.append((value, row))
    return ranked_memories(scores, stage, cfg, now, route="semantic")


def related(anchor, other, now):
    """同一来源或同一视角下有具体共同对象的近邻，不能仅凭日期相邻。"""
    if any(anchor.get(k) != other.get(k) for k in ("instance_no", "scope", "subject_id", "speaker_id", "about")):
        return False
    if anchor.get("source_floor") and anchor["source_floor"] == other.get("source_floor"):
        return True
    a, b = when(anchor, now), when(other, now)
    if not a or not b or abs(a - b) > timedelta(days=30):
        return False
    if anchor.get("quality_key") and anchor["quality_key"] == other.get("quality_key"):
        return True
    tags = lambda m: {s for s in re.split(r"[\s,，、;；|]+", str(m.get("tags") or "")) if len(s) >= 2}
    shared = tags(anchor) & tags(other) - {"事件", "搭档", "日常", "情绪", "开心", "记忆", "偏好", "工作"}
    return bool(shared and (anchor.get("source_session") == other.get("source_session") or
                            any(len(tag) >= 3 for tag in shared)))


def timeline(rows, query, window, hits, stage, cfg, now):
    """以命中为起点做一次有界关联。时间限制不扩大授权范围。"""
    if not rows or cfg.min_raw_score > 0:
        return []
    sequence = _SEQUENCE.search(query)
    if not sequence and not window:
        return []
    dated = [(t, r) for r in rows if (t := when(r, now)) and t <= now]
    if window and not _NOISE.sub("", _TIME.sub("", query)):
        selected = dated
    elif hits and sequence:
        anchor = hits[0].memory
        ids = {h.memory["id"] for h in hits}
        selected = [(t, r) for t, r in dated if r["id"] in ids or related(anchor, r, now)]
    else:
        return []
    asc = bool(re.search(r"最初|第一次|最早|之前|先后|时间线|经过", query))
    selected.sort(key=lambda x: (x[0], x[1]["id"]), reverse=not asc)
    scores = [(1.0 / (1 + i * .25), row) for i, (_, row) in enumerate(selected[:stage.top_k])]
    return ranked_memories(scores, stage, cfg, now, route="timeline")
