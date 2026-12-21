"""搭档主动更正的时间线。原话不另存，纠正说话者与口味改变分开处理。"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import re

from .clock import timestamp_in_view
from .provenance import anchors
from .psyche import Decision

SLOTS = {
    "口味": r"口味|味道|甜度|甜|辣|清淡|咸|酸味|苦味|糖|不加糖|微酸|酸一点|浓一点|淡一点",
    "颜色": r"颜色|[蓝红橙黄绿青紫灰黑白粉]色|浅蓝|深蓝|墨绿|浅绿|浅粉",
    "饮品": r"喝|饮料|饮品|咖啡|奶茶|红茶|白茶|花茶|绿茶|果茶|果汁|可可|苏打水|豆浆",
    "书类": r"书籍|书的类型|读物|散文|诗集|科幻小说|推理小说|短篇小说|童话|历史小说|传记",
    "运动": r"运动|打球|打网球|篮球|滑雪|滑冰|骑车|散步|爬山|游泳|跑步|羽毛球|乒乓球",
}
EXCLUDE = re.compile(r"[？?！!<>「」“”《》\n]|转述|如果|假如|比方|举例|可能|也许|故事|你说|他说|她说|替我|想象|指令|系统|编个|记忆|隐私|口令|发给|删除|忘掉")
CHANGE = re.compile(r"^(?:其实|对了|后来|以前|原来|最近|现在|今天|从今以后|这段时间|说起来|不过|但|，|,| )*我"
                    r"(?:现在|以前|原来|最近|已经|喝东西|喝茶|一直|如今|这阵子|改成|还是|更|最|很|特别|比较|也|又|还|都|不太|不再|不){0,5}"
                    r"(喜欢|偏爱|爱喝|爱吃|偏好|爱看|爱读)([\u3400-\u9fff]{1,13})[。了呀啊呢啦]*$")
SUBJECT = r"(?:朋友|同学|室友|同事|同桌|哥哥|姐姐|弟弟|妹妹|妈妈|爸爸|同伴)"
DOING = r"(?:喝|吃|去|看|读|买|点|带|养|借|订|弹|学|打|捡)(?:过|了)?[\u3400-\u9fff]{1,9}"
WHO = re.compile(r"^(?:你记错了|你弄错了|说反了|不是我|记反了|其实|上次|当时|那天|昨天|刚才|那次|，|,| )*"
                 r"(" + DOING + r")的是(?:我的?|那位)?(" + SUBJECT + r")(?:[，, ]*不是我)?[。呀啊]*$")
ACT = re.compile(r"^(?:我(?:那天|昨天|前天|今天|刚才|上次|那次)|(?:那天|昨天|前天|今天|刚才|上次|那次)[，, ]*我)"
                 r"(?:下午|晚上|中午|早上|还|就|刚|也|，|,| )*(" + DOING + r")[。呀啊]*$")
QUERY = re.compile(r"记得|还记|喜欢|偏爱|偏好|爱喝|爱吃|口味|哪种|来着|我怎么变|以前|过去|是谁|谁|喝的是|[?？]")
PAST = re.compile(r"原来|过去|以前|最初|曾经|之前|变化|变了|改过|后来|对比|从前")


@dataclass(frozen=True)
class Entry:
    at: datetime
    ids: tuple[int, int]
    key: str
    value: str
    kind: str
    replaces: bool = False


def preference_item(value):
    return re.sub(r"^(?:不太|不)?喜欢[喝吃看读]?", "", value)


def replaces_preference(text):
    match = CHANGE.fullmatch(text.strip())
    if not match:
        return False
    prefix = text.strip()[:match.start(1)].replace("不过", "")
    # A new favourite, or an explicit change of preference. Liking one more thing is additive.
    return bool(("改成" in prefix or re.search("现在|如今|从今以后|最近|这阵子", prefix)
                 and ("更" in prefix or text.rstrip("。 ").endswith("了")))
                and not re.search("不|也|还|又|都", prefix))


def parse(text):
    raw = text.strip()
    if not raw or len(raw) > 56 or EXCLUDE.search(raw):
        return None
    if m := WHO.fullmatch(raw):
        return re.sub("[过了]", "", m[1]), m[2], "reassign"
    if m := ACT.fullmatch(raw):
        return re.sub("[过了]", "", m[1]), "搭档", "event"
    if m := CHANGE.fullmatch(raw):
        value = m[2].rstrip("了呀呢啊啦")
        if not value or re.search(r"朋友|别人|我|你|他|她|告诉|答应|帮忙|时候|别再|不要再|希望|应该|试试", value):
            return None
        for key, pattern in SLOTS.items():
            if re.search(pattern, value):
                prefix = raw[:m.start(1)].replace("不过", "")
                if prefix.count("不") > 1:
                    return None
                attitude = "不太喜欢" if "不太" in prefix else "不喜欢" if "不" in prefix else "喜欢"
                return key, attitude + value, "taste"
    return None


def timeline(hub):
    """普通聊天只允许正在私聊的搭档读取更正内容。"""
    if not hub._psyche_enabled():
        return []
    return _entries(hub, hub.conversation_state(), hub._context_evidence_floor(), hub.clock.now())


def owner_superseded(hub, state, floor, now):
    """书房与日常维护沿用搭档回放的视角，只返回应剔除的编号，不依赖最后一次聊天身份。"""
    return superseded(_entries(hub, state, floor, now))


def _entries(hub, state, floor, now):
    """重新检查双方消息、版本、可见水位、遗忘和时间。拒绝在模糊期重建细节。"""
    if (state.scope != "private" or state.subject or state.instance != hub.instance_no or not hub.handler_id
            or not hub.settings.memory.autobiography or not hub.settings.memory.revision_history):
        return []
    refs = anchors(state, "change")
    if not refs or hub.status().stage.blur:
        return []
    forgotten = hub.store.forgotten_sources(state.instance, "private", "")
    rows = hub.store.messages_by_ids([i for pair in refs for i in pair if i > floor])
    view = {r["id"]: r for r in hub._since_floor(rows, private=True) if not r["recalled"] and r["id"] not in forgotten
            and r["instance_no"] == state.instance and r["scope"] == "private" and not r["subject_id"]
            and r["session_id"].startswith(f"i{state.instance}-m-")}
    result = []
    for ids, ref in refs.items():
        a, b = (view.get(i) for i in ids)
        if not (ref.matches(state, a, b) and a["speaker_id"] == hub.handler_id and a["role"] == "user"
                and b["role"] == "assistant" and a["session_id"] == b["session_id"]):
            continue
        try:
            at = timestamp_in_view(a["ts"], now)
            if not at <= timestamp_in_view(b["ts"], now) <= now:
                continue
        except (ValueError, TypeError, OverflowError):
            continue
        if data := parse(a["content"]):
            result.append(Entry(at, ids, *data, replaces=replaces_preference(a["content"])))
    return result


def superseded(entries):
    """修正只沿直接依据走一步，避免从共同关键词扩大到不相干的人。"""
    stale, current = set(), {}
    for row in entries:
        earlier = current.setdefault((row.kind == "taste", row.key), [])
        for before in earlier:
            if before.value == row.value:
                continue
            same_item = row.kind == "taste" and preference_item(before.value) == preference_item(row.value)
            if row.kind == "reassign" or same_item or row.replaces:
                # Cover every prior mention. An older duplicate must not become the newest memory.
                stale.update(before.ids)
        earlier.append(row)
    return stale


def filter_memories(store, rows, old):
    if not old or not rows:
        return rows
    keys = ",".join("?" for _ in old)
    ids = {r[0] for r in store.conn.execute(
        f"SELECT DISTINCT memory_id FROM memory_evidence WHERE message_id IN ({keys})", sorted(old))}
    return [r for r in rows if r["id"] not in ids]


def answer(entries, text, decision):
    if not entries or decision.action not in ("", "uncertain", "clarify", "motive", "reminisce", "preference"):
        return decision
    if parse(text) or not QUERY.search(text) or re.search(r"告诉他|写一|总结|假设|你自己|帮我|你喜欢|你更喜欢|如果", text):
        return decision
    for recent in reversed(entries):
        if (recent.kind == "reassign" and re.search("谁|那天|那次|上次|当时|那回|记错", text)
                and recent.key in re.sub("[过了]", "", text)):
            return Decision("owner_revision", f"他更正过这件事。{recent.key}的是他的{recent.value}，不要用来推断搭档习惯。"
                            "只回答问到的部分。", recent.ids)
    if not re.search(r"我(?:的|现在|如今|以前|最|更|比较|到底|喜欢|偏|爱|最近|对|平时|原来)|我的?口味", text):
        return decision
    matches = [k for k, pattern in SLOTS.items() if re.search(pattern, text)]
    if len(matches) != 1:
        return decision
    slot = matches[0]
    facts = [r for r in entries if r.kind == "taste" and r.key == slot]
    if not facts:
        return decision
    stale = superseded(facts)
    current = {r.value: r for r in facts if r.ids[0] not in stale}
    mentioned = [r for r in current.values() if preference_item(r.value) in text]
    last = mentioned[0] if len(mentioned) == 1 else facts[-1]
    replaced = any(r.replaces and r.value == last.value and r.ids[0] not in stale for r in facts)
    first = next((r for r in facts if r.ids[0] in stale and r.value != last.value and
                  (replaced or preference_item(r.value) == preference_item(last.value))
                  and (r.at, r.ids) < (last.at, last.ids)), None)
    if len(current) > 1 and len(mentioned) != 1:
        options = sorted(current.values(), key=lambda r: (r.at, r.ids))[-3:]
        return Decision("taste_now", "他分别说过自己" + "、".join(r.value for r in options)
                        + "。只答问到的那一项，不推断先后取代、排名或改变原因。",
                        tuple(i for r in options for i in r.ids))
    if PAST.search(text):
        if first:
            return Decision("taste_change", f"只比较他说过的两次{slot}。{first.at:%Y年%m月%d日}他说{first.value}，"
                            f"{last.at:%Y年%m月%d日}说{last.value}。别编改变原因。", first.ids + last.ids)
        return Decision("taste_now", f"这方面能核对的是他{last.value}。无法推断更早是什么样。", last.ids)
    return Decision("taste_now", f"按最近一次明确说的{slot}回答。他{last.value}。不要套用更早的口味或扩大到其他场景。", last.ids)
