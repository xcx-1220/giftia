"""本地事实锚。只有成对交付的消息能被登记，正文、口令和模型输出不另存副本。"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json


def fingerprint(*fields):
    return sha256(json.dumps(fields, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:32]


def stamp(row):
    return [row[k] for k in ("id", "instance_no", "session_id", "scope", "subject_id", "speaker_id",
                             "role", "ts", "content", "recalled")]


@dataclass(frozen=True)
class Source:
    """一任人物、一个绑定时期、一种用途。只在当轮内存里保留来源的身份与时刻。"""
    scope: str
    purpose: str
    pair: tuple[int, int]
    version: str
    artifact: str = ""  # 可选的稿件摘要，既不保存题名，也不凭同名作品恢复依据。

    @classmethod
    def build(cls, state, purpose, user, reply, artifact=""):
        pair = user["id"], reply["id"]
        fields = (state.key, purpose, stamp(user), stamp(reply))
        return cls(state.key, purpose, pair, fingerprint(*fields, artifact) if artifact else fingerprint(*fields), artifact)

    @property
    def token(self):
        return fingerprint(self.scope, self.purpose, self.pair, self.version)

    def matches(self, state, a, b):
        return bool(a and b and self == Source.build(state, self.purpose, a, b, self.artifact))

    def packed(self):
        return [*self.pair, self.version, self.artifact] if self.artifact else [*self.pair, self.version]


CAPACITY = {"choice": 72, "assisted": 32, "episode": 48, "change": 24, "habit": 144, "ritual": 24,
            "reception": 192, "wonder": 40, "echo": 40, "together": 112, "simile": 24, "audience": 64,
            "play_rule": 8, "play_again": 8, "play_today": 8}


def anchors(state, purpose):
    if state.scope != "private" or state.subject or purpose not in CAPACITY:
        return {}
    try:
        packed = json.loads(state.store.state_get("anchor:v1:" + purpose + ":" + state.key, "[]"))
    except (ValueError, TypeError):
        return {}
    result = {}
    for row in packed[-CAPACITY[purpose]:] if isinstance(packed, list) else ():
        if (isinstance(row, list) and (len(row) == 3 or
                (purpose == "audience" and len(row) == 4 and isinstance(row[3],str) and len(row[3]) == 32))
                and type(row[0]) is int and type(row[1]) is int
                and 0 < row[0] < row[1] <= 2**63 - 1 and isinstance(row[2], str) and len(row[2]) == 32):
            pair = row[0], row[1]
            result[pair] = Source(state.key, purpose, pair, *row[2:])
    return result


def pin(state, purpose, *ids, artifact=""):
    if state.scope != "private" or state.subject or len(ids) != 2 or not 0 < ids[0] < ids[1]:
        return
    rows = {m["id"]: m for m in state.store.messages_by_ids(ids)}
    if len(rows) != 2:
        return
    source = Source.build(state, purpose, *(rows[i] for i in ids), artifact=artifact)
    log = anchors(state, purpose)
    log.setdefault(ids, source)
    packed = [log[key].packed() for key in sorted(log)[-CAPACITY[purpose]:]]
    state.store.state_set("anchor:v1:" + purpose + ":" + state.key, json.dumps(packed, separators=(",", ":")))


def forget_anchors(state, purpose, *, pairs=None):
    if purpose in CAPACITY and state.scope == "private" and not state.subject:
        remaining = [] if pairs is None else [
            source.packed() for key, source in anchors(state, purpose).items() if key not in pairs]
        state.store.state_set("anchor:v1:" + purpose + ":" + state.key, json.dumps(remaining, separators=(",", ":")))


def turn_version(hub):
    """生成前与实际提交前都核对决定所用的消息，兼容没有心理来源的访客轮次。"""
    ids = set(hub.last_decision.sources)
    shift = getattr(hub, "last_shift", None)
    if shift:
        ids.update(shift.sources)
    if hub.current_user_message_id:
        ids.add(hub.current_user_message_id)
    keys = sorted(ids)
    rows = [m for offset in range(0, len(keys), 200)
            for m in hub.store.messages_by_ids(keys[offset:offset+200])]
    scope = hub.conversation_state()
    attention = getattr(hub, "last_attention", None)
    checks = []
    if scope.scope == "private" and not scope.subject:
        from .forms_of_address import key
        from .studio_guard import revision
        checks.append(revision(scope))
        checks.append(scope.store.state_get(key(scope), ""))
        checks.extend(scope.store.state_get("anchor:v1:" + k + ":" + scope.key, "")
                      for k in ("play_rule", "play_again", "play_today"))
    if attention and attention.uses_habits:
        checks.extend(scope.store.state_get(k + scope.key, "") for k in
                      ("formation:v1:", "anchor:v1:habit:", "anchor:v1:ritual:", "after:v1:",
                       "anchor:v1:reception:", "anchor:v1:wonder:", "anchor:v1:echo:", "anchor:v1:together:",
                       "anchor:v1:simile:", "anchor:v1:audience:"))
    if attention and attention.uses_projects:
        try:
            studio = hub.studio(hub.handler_id)
            checks.extend((studio.project_version(), getattr(studio.journal, "season", "")))
        except PermissionError:
            checks.append("unavailable")
    return fingerprint(scope.key, hub._context_evidence_floor(), [stamp(r) for r in rows], checks,
                       sorted(ids.intersection(hub.store.forgotten_sources(scope.instance, scope.scope, scope.subject))))
