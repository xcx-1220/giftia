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
from .character import extract, register
from . import afterwards, encounters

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
                  revisions_enabled=False, relationship_context=True, now=None, work=None):
    if state.scope != "private" or state.subject or not 0 < user_id < reply_id:
        return
    pairs = _pairs(state, STORY_LIMIT)
    if pairs and pairs[-1][1] >= user_id:
        return
    pairs.append((user_id, reply_id))
    state.store.state_set("psyche:v1:" + state.key, json.dumps(pairs[-STORY_LIMIT:]))
    if action == "wrap_text":
        # 留下对话次序，不从排版材料登记习惯或作品。
        return
    enabled = archive and reflect and relationship_context and mode_for(state, "active") != "off"
    encounters.record(state, (user_id, reply_id), text, reply, action, enabled=enabled, work=work,
                      skip=action in ("open_choice", "try_choice", "release_choice", "owner_revision")
                      or bool(alternatives(text)) or bool(revision(text))
                      or bool(now and perceive(text, now).blocked))
    afterwards.record(state, (user_id, reply_id), text, reply, enabled=enabled,
                      skip=action in afterwards.SKIP or bool(alternatives(text)) or bool(revision(text))
                      or (enabled and now and perceive(text, now).blocked))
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
        register(state, user_id, reply_id, text, reply, user, own, action, now,
                 enabled=reflect and relationship_context and mode_for(state, "active") != "off")
        if relationship_context and not user.blocked:
            for tag, purpose in PLAY_RULES.items():
                if tag in user.tags:
                    pin(state, purpose, user_id, reply_id)
                    break
        if not user.blocked and (user.act in ("correct", "dismiss", "defer", "resume", "finish", "propose", "accept")
                or {"允许玩笑", "玩笑边界", "这次收住", "放下"}.intersection(user.tags)
                or "珍藏" in user.tags or "反证" in user.tags or "请别概括" in user.tags
                or own.taste or own.abandoned or (user.topic and (own.topic or own.refuse))):
            pin(state, "episode", user_id, reply_id)


PLAY_RULES = {"玩笑边界": "play_rule", "允许玩笑": "play_again", "这次收住": "play_today"}


def restore_limits(state, owner, rules, floor, now, mind):
    """撤回别的消息会截断整个对话窗口。窗口外只检查设置是否有效，不读取旧话。"""
    earlier = {pair: flag for pair, flag in rules.items() if pair[1] <= floor}
    if not earlier:
        return
    ids = [i for pair in earlier for i in pair]
    marks = ",".join("?" for _ in ids)
    rows = {i: (role, speaker, ts, session) for i, role, speaker, ts, session in state.store.conn.execute(
        f"SELECT id,role,speaker_id,ts,session_id FROM messages WHERE id IN ({marks}) "
        "AND instance_no=? AND recalled=0 AND scope='private' AND subject_id=''", (*ids, state.instance))}
    for pair in sorted(earlier):
        a,b=(rows.get(i) for i in pair)
        if not (a and b and a[:2] == ("user",owner) and b[0]=="assistant" and a[3]==b[3]):
            continue
        try:
            at, end = timestamp_in_view(a[2],now), timestamp_in_view(b[2],now)
        except (ValueError,TypeError,OverflowError):
            continue
        if not at <= end <= now:
            continue
        tag=earlier[pair]
        if tag=="这次收住":
            if not mind.joke_boundary and at.date()==now.date():
                mind.joke_boundary, mind.pause_play=pair,at
        else:
            mind.joke_boundary, mind.pause_play=(pair if tag=="玩笑边界" else ()),None


class History:
    """只缓存提取后的信号。即使命中也会重读来源，核对内容和时间，再重放。"""

    def __init__(self):
        self._events = {}
        self._habits = {}

    def read(self, state, now: datetime, floor: int, owner: str, since_binding, *, autobiography=False,
             reflection="off", reading_links=True, relationship_context=True, superseded=(), pending=0) -> Mind:
        pairs = _pairs(state, STORY_LIMIT if autobiography else LIMIT)
        mind = Mind(reading_links=reading_links, relationship_context=relationship_context)
        mind.superseded = frozenset(superseded)
        mind.notebook.maximum = reflection if autobiography else "off"
        mind.notebook.mode = mode_for(state, reflection) if autobiography else "off"
        mind.character.active = relationship_context and mind.notebook.mode == "active"
        learned = {}
        moments = {}
        if mind.character.active:
            learned = {**anchors(state, "habit"), **anchors(state, "ritual")}
            for key in encounters.LOGS:
                for pair, source in anchors(state, key).items():
                    moments.setdefault(pair, []).append(source)
        following = {prev[1]: nxt[0] for prev, nxt in zip(pairs, pairs[1:])} if learned else {}
        routine = set(pairs)
        episodes = anchors(state, "episode") if autobiography else {}
        if autobiography and relationship_context:
            rules={}
            for tag,purpose in PLAY_RULES.items():
                registered=anchors(state,purpose)
                episodes.update(registered)
                rules.update(dict.fromkeys(registered,tag))
            if owner:
                restore_limits(state,owner,rules,floor,now,mind)
        selections = {}
        if autobiography:
            selections = {**anchors(state, "choice"), **anchors(state, "assisted")}
        groups = afterwards.windows(state) if mind.character.active else ((), ())
        stitched = {s.pair for group in (*groups[0], groups[1]) for s in group}
        pairs = sorted(routine | set(episodes) | set(selections) | set(learned) | stitched | set(moments))
        if not pairs or not owner:
            self._events = {}
            self._habits = {}
            return mind
        ids = [i for pair in pairs for i in pair if i > floor]
        rows = []
        for offset in range(0, len(ids), 200):
            rows.extend(state.store.messages_by_ids(ids[offset:offset + 200]))
        forgotten = state.store.forgotten_sources(state.instance, "private", "")
        from .studio_guard import hidden
        forgotten.update(hidden(state, ids))
        valid = {m["id"]: m for m in since_binding(rows)
                 if m["id"] not in forgotten and not m["recalled"] and m["content"].strip()
                 and m["instance_no"] == state.instance and m["session_id"].startswith(f"i{state.instance}-m-")
                 and m["scope"] == "private" and m["subject_id"] == ""}
        present = {m["id"] for m in rows}
        if stitched:
            mind.after.rebuild(groups, state, valid, now, owner, pending)
        cache = {}
        habit_cache = {}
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
            for point in moments.get(pair, ()):
                encounters.collect(mind.later, state, point, a, b, at, end, a["content"], b["content"])
            source = learned.get(pair)
            if source and source.matches(state, a, b):
                key = (source, at)
                if key in self._habits:
                    habit_cache[key] = self._habits[key]
                else:
                    text, reply = a["content"], b["content"]
                    habit_cache[key] = extract(at, source, text, reply, perceive(text, at), expressed(reply))
                sample = habit_cache[key]
                character = mind.character
                if sample and sample.response and character.samples:
                    prev = character.samples[-1].source.pair[1]
                    if (prev+1 < pair[0] and following.get(prev) == pair[0]
                            and not state.store.private_gap(state.instance, prev, pair[0])):
                        character.bridges.add((prev, pair[0]))
                character.add(sample)
            if pair not in routine and pair not in episodes and pair not in selections:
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
            if pair in routine and autobiography and relationship_context and not event.user.blocked:
                mind.delivered.append(event)
                del mind.delivered[:-12]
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
        self._habits = habit_cache
        mind.advance(now)
        mind.later.rebuild(state, now)
        mind.notebook.refresh(now)
        return mind
