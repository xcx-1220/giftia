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


def remember_turn(state, user_id: int, reply_id: int):
    if state.scope != "private" or state.subject or not 0 < user_id < reply_id:
        return
    pairs = _pairs(state, STORY_LIMIT)
    if pairs and pairs[-1][1] >= user_id:
        return
    pairs.append((user_id, reply_id))
    state.store.state_set("psyche:v1:" + state.key, json.dumps(pairs[-STORY_LIMIT:]))


class History:
    """只缓存提取后的信号。即使命中也会重读来源，核对内容和时间，再重放。"""

    def __init__(self):
        self._events = {}

    def read(self, state, now: datetime, floor: int, owner: str, since_binding, *, autobiography=False) -> Mind:
        pairs = _pairs(state, STORY_LIMIT if autobiography else LIMIT)
        mind = Mind()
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
        self._events = cache
        mind.advance(now)
        return mind
