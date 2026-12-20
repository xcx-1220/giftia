"""对话与心理状态之间的适配层。只持久化成对的消息编号，读取时重新检查可见性。"""
from __future__ import annotations

from datetime import datetime
from hashlib import sha256
import json

from .appraisal import Expression, expressed, perceive
from .clock import timestamp_in_view
from .psyche import Event, Mind
from .support import observe
from .growth import Encounter, notice
from .formation import alternatives, RETRACT, mode_for
from .provenance import anchors, forget_anchors, pin
from .revisions import parse as revision

LIMIT = 256
STORY_LIMIT = 1024


def _pairs(state, limit=LIMIT):
    if state.scope != "private" or state.subject:
        return []
    try:
        saved = json.loads(state.store.state_get("psyche:v1:" + state.key, "[]"))
    except (ValueError, TypeError):
        return []
    pairs = []
    last = 0
    for pair in saved[-limit:] if isinstance(saved, list) else ():
        if (isinstance(pair, list) and len(pair) == 2 and all(type(i) is int for i in pair)
                and last < pair[0] < pair[1] <= 2**63 - 1):
            pairs.append(tuple(pair))
            last = pair[1]
    return pairs


def remember_turn(state, user_id: int, reply_id: int, *, text="", reply="", action="", reflect=False, archive=False,
                  revisions_enabled=False, now=None):
    if state.scope != "private" or state.subject or not 0 < user_id < reply_id:
        return
    pairs = _pairs(state, STORY_LIMIT)
    if pairs and pairs[-1][1] >= user_id:
        return
    pairs.append((user_id, reply_id))
    state.store.state_set("psyche:v1:" + state.key, json.dumps(pairs[-STORY_LIMIT:]))
    if not archive:
        return
    if revisions_enabled and revision(text):
        pin(state, "change", user_id, reply_id)
    if RETRACT.search(text):
        forget_anchors(state, "choice")
        forget_anchors(state, "assisted")
    elif alternatives(text):
        if reflect and mode_for(state, "active") != "off":
            pin(state, "choice" if action == "open_choice" else "assisted", user_id, reply_id)
    elif now:
        user = perceive(text, now)
        own = expressed(reply)
        if not user.blocked and (user.act in ("correct", "dismiss", "defer", "resume", "finish", "propose", "accept")
                or {"允许玩笑", "玩笑边界", "放下"}.intersection(user.tags)
                or "珍藏" in user.tags or "反证" in user.tags or "请别概括" in user.tags
                or own.taste or own.abandoned or (user.topic and (own.topic or own.refuse))):
            pin(state, "episode", user_id, reply_id)


class History:
    """只缓存提取后的信号。即使命中也会重读来源，核对内容和时间，再重放。"""

    def __init__(self):
        self._events = {}

    def read(self, state, now: datetime, floor: int, owner: str, since_binding, *, autobiography=False,
             reflection="off", reading_links=True, relationship_context=True) -> Mind:
        pairs = _pairs(state, STORY_LIMIT if autobiography else LIMIT)
        mind = Mind(reading_links=reading_links, relationship_context=relationship_context)
        mind.notebook.maximum = reflection if autobiography else "off"
        mind.notebook.mode = mode_for(state, reflection) if autobiography else "off"
        routine = set(pairs)
        episodes = anchors(state, "episode") if autobiography else {}
        selections = {}
        if autobiography:
            selections = {**anchors(state, "choice"), **anchors(state, "assisted")}
        pairs = sorted(routine | set(episodes) | set(selections))
        if not pairs or not owner:
            self._events = {}
            return mind
        ids = [i for pair in pairs for i in pair if i > floor]
        rows = []
        for offset in range(0, len(ids), 200):
            rows.extend(state.store.messages_by_ids(ids[offset:offset + 200]))
        forgotten = state.store.forgotten_sources(state.instance, "private", "")
        valid = {m["id"]: m for m in since_binding(rows)
                 if m["id"] not in forgotten and not m["recalled"] and m["content"].strip()
                 and m["instance_no"] == state.instance and m["session_id"].startswith(f"i{state.instance}-m-")
                 and m["scope"] == "private" and m["subject_id"] == ""}
        present = {m["id"] for m in rows}
        cache = {}
        for pair in pairs:
            a, b = (valid.get(i) for i in pair)
            at = None
            if (a and b and a["role"] == "user" and a["speaker_id"] == owner and b["role"] == "assistant"
                    and a["session_id"] == b["session_id"]):
                try:
                    start = timestamp_in_view(a["ts"], now)
                    end = timestamp_in_view(b["ts"], now)
                    if start <= end <= now:
                        at = start
                except (TypeError, ValueError, OverflowError):
                    pass
            if at is None:
                if pair not in routine:
                    continue
                # 本机适配器删除未送达的回复后，用户明确要求停止或更正仍然有效。
                if (a and a["role"] == "user" and a["speaker_id"] == owner
                        and pair[1] not in present and pair[1] not in forgotten):
                    try:
                        original = timestamp_in_view(a["ts"], now)
                    except (TypeError, ValueError, OverflowError):
                        original = None
                    if original and original <= now:
                        signal = perceive(a["content"], original)
                        feedback = observe(a["content"], "", signal)
                        if signal.act in ("correct", "dismiss", "defer") or feedback.clear or feedback.feedback < 0:
                            marks = notice(a["content"], "", signal, None) if autobiography else Encounter()
                            event = Event(original, (a["id"],), signal, Expression(), feedback, marks)
                            mind.apply(event)
                            if autobiography:
                                mind.story.notice(mind, event)
                # 缺掉一轮之后的“嗯”“好啊”不能接到更早的提议上。
                mind.previous = None
                mind.growth.follow = None
                mind.focus = ""
                continue
            if pair in selections or (autobiography and alternatives(a["content"])):
                if pair in selections and selections[pair].matches(state, a, b):
                    mind.notebook.add(at, selections[pair], a["content"], b["content"])
                # 稿子里的约定、告别和喜恶都不是这两个人的现实经历。
                mind.previous = None
                mind.growth.follow = None
                continue
            if pair not in routine:
                if pair not in episodes or not episodes[pair].matches(state, a, b):
                    continue
                # 跨窗口只重放可独立核验的事件，不能把中间省略的对话当成连续问答。
                mind.previous = None
                mind.growth.follow = None
                mind.focus = ""
            stamp = (pair, at, autobiography, sha256(a["content"].encode()).digest(), sha256(b["content"].encode()).digest())
            event = self._events.get(stamp)
            if event is None:
                user = perceive(a["content"], at)
                own = expressed(b["content"])
                marks = notice(a["content"], b["content"], user, own) if autobiography else Encounter()
                event = Event(at, pair, user, own, observe(a["content"], b["content"], user), marks)
            cache[stamp] = event
            mind.apply(event)
            if autobiography:
                mind.story.notice(mind, event)
            if pair not in routine:
                mind.previous = None
                mind.growth.follow = None
                mind.focus = ""
                mind.emotions.clear()
                mind.busy = False
                mind.pending_repair = None
        self._events = cache
        mind.advance(now)
        mind.notebook.refresh(now)
        return mind
