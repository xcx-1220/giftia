"""Read-only, view-bound pagination for ordinary chat history."""

from contextlib import closing, contextmanager
from datetime import datetime, timedelta
from hashlib import sha256
import json

from giftia.clock import MAX_OFFSET_HOURS, Clock
from giftia.conversation import Conversation, period
from giftia.presence import profiles
from giftia.source_perspective import ORIGIN_LABELS
from giftia.store import Store

PAGE_SIZE = 40


class HistoryViewChanged(Exception):
    pass


def datum(db, table, key, default=""):
    query = {"meta": "SELECT value FROM meta WHERE key=?", "state": "SELECT value FROM state WHERE key=?"}[table]
    row = db.execute(query, (key,)).fetchone()
    return row[0] if row else default


def history_identity(db, principal):
    instance = int(datum(db, "meta", "instance_no", 1))
    if instance < 1:
        raise ValueError("Invalid history instance")
    owner = principal == datum(db, "state", "handler_id") and bool(principal)
    bound = datum(db, "meta", "handler_bound_at") if owner else ""
    bound_id = int(datum(db, "meta", "handler_bound_msg_id", 0) or 0) if owner else 0
    return instance, owner, bound, bound_id


def owner_period(db, bound, watermark):
    return period(bound, watermark, datum(db, "meta", "handler_period"))


class HistoryView:
    def __init__(self, store, principal, expected_binding):
        self.store, self.db, self.principal = store, store.conn, principal
        self.instance, self.owner, self.bound, self.bound_id = history_identity(self.db, principal)
        self.period = owner_period(self.db, self.bound, self.bound_id) if self.owner else None
        self.binding = json.dumps([self.instance, "ordinary-chat", principal, self.period])
        if self.binding != expected_binding:
            raise HistoryViewChanged
        self.scope, self.subject = ("private", "") if self.owner else ("person", principal)
        self.prefix = f"i{self.instance}-m-" if self.owner else f"i{self.instance}-p{principal[:12]}-"
        self.floor = max(self.bound_id, store.history_cut(self.instance, self.scope, self.subject))
        self.timestamp_floor = self.bound if not self.bound_id else ""

    @property
    def revision(self):
        contents = [self.binding, self.floor, self.store.meta_get_int("memory_revision")]
        if self.owner:
            from giftia.studio_guard import revision
            from giftia.forms_of_address import key
            state = self.owner_state()
            contents.extend((revision(state), state.store.state_get(key(state), "")))
        return sha256(json.dumps(contents).encode()).hexdigest()[:24]

    def owner_state(self):
        return Conversation(self.store, self.instance, self.scope, self.subject,
                            json.dumps([self.principal, *self.period]))

    def allowed(self, alias, *, receipt_input=False):
        # A forget operation cuts history at its own input before committing its reply.
        lower = ">=" if receipt_input else ">"
        return (f"{alias}.instance_no=? AND {alias}.scope=? AND {alias}.subject_id=? "
                f"AND substr({alias}.session_id,1,?)=? AND {alias}.recalled=0 "
                f"AND {alias}.role IN ('user','assistant') AND {alias}.id{lower}? AND {alias}.ts>?")

    @property
    def bounds(self):
        return (self.instance, self.scope, self.subject, len(self.prefix), self.prefix,
                self.floor, self.timestamp_floor)

    def messages(self, where, params):
        select = "SELECT m.id,m.role,m.content AS text,m.ts FROM messages m WHERE "
        return self.store._rows(select + self.allowed("m") + " AND " + where, (*self.bounds, *params))

    def can_voice(self, reply, message_id=None):
        """旧文字仍可查阅。停用的称呼和已撤回的书房内容不再从旧窗口出声。"""
        if not self.owner:
            return True
        from giftia.forms_of_address import Guard
        from giftia.studio_guard import hidden
        state = self.owner_state()
        return (not message_id or not hidden(state, [message_id])) and Guard(state).filter(reply) == reply

    def ordinary(self, requested):
        if not requested:
            return {}
        marks = ",".join("?" for _ in requested)
        rows = self.store._rows(f"""SELECT t.request_id,r.id,r.content
            FROM harness_turns t JOIN messages r ON r.id=t.reply_id JOIN messages u ON u.id=t.input_id
            WHERE t.principal=? AND t.purpose='ordinary-chat' AND t.binding=? AND t.request_id IN ({marks})
            AND {self.allowed('r')} AND {self.allowed('u', receipt_input=True)}""",
            (self.principal, self.binding, *requested, *self.bounds, *self.bounds))
        sources = self.sources([row["id"] for row in rows])
        result = {row["request_id"]: {"reply": row["content"], "messageId": row["id"],
                                      "memorySources": sources.get(row["id"], [])} for row in rows}
        if self.owner and result:
            epoch = json.dumps([self.principal, *self.period])
            state = Conversation(self.store, self.instance, self.scope, self.subject, epoch)
            presentation = profiles(self.store, state.key)
            for item in result.values():
                if profile := presentation.get(item["messageId"]):
                    item["presence"] = profile.public()
        return result

    def source_rows(self, ids):
        if not self.owner or not ids or not self.db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='harness_turn_sources'").fetchone():
            return []
        marks = ",".join("?" for _ in ids)
        return self.store._rows(f"""SELECT s.reply_id,s.slot,s.memory_id,COALESCE(o.origin,'unknown') AS origin
            FROM harness_turn_sources s JOIN harness_turns t ON t.reply_id=s.reply_id
            JOIN messages r ON r.id=t.reply_id JOIN messages u ON u.id=t.input_id
            JOIN memories mem ON mem.id=s.memory_id
            LEFT JOIN memory_annotations a ON a.memory_id=mem.id
            LEFT JOIN memory_origins o ON o.memory_id=mem.id
            WHERE s.reply_id IN ({marks}) AND t.principal=? AND t.purpose='ordinary-chat' AND t.binding=?
            AND {self.allowed('r')} AND {self.allowed('u')}
            AND mem.instance_no=? AND mem.scope=? AND mem.subject_id=? AND mem.id>?
            AND mem.forgotten=0 AND mem.sealed=0 AND mem.merged_into=0 AND COALESCE(a.policy,'normal')='normal'
            AND NOT EXISTS (
                SELECT 1 FROM memory_evidence e LEFT JOIN messages m ON m.id=e.message_id
                WHERE e.memory_id=mem.id AND (m.id IS NULL OR e.role<>m.role OR NOT ({self.allowed('m')}))
            ) ORDER BY s.slot""",
            (*ids, self.principal, self.binding, *self.bounds, *self.bounds, self.instance, self.scope,
             self.subject, self.store.meta_get_int("handler_bound_mem_id"), *self.bounds))

    def sources(self, ids):
        by_reply = {}
        for row in self.source_rows(ids):
            by_reply.setdefault(row["reply_id"], []).append(row["slot"])
        return by_reply

    def source(self, reply_id, slot):
        row = next((r for r in self.source_rows([reply_id]) if r["slot"] == slot), None)
        if row is None:
            return None
        evidence = self.store._rows("""SELECT m.id,m.role,m.ts,substr(m.content,1,400) AS text,
            length(m.content)>400 AS clipped FROM memory_evidence e JOIN messages m ON m.id=e.message_id
            WHERE e.memory_id=? ORDER BY m.id LIMIT 3""", (row["memory_id"],))
        origin = ORIGIN_LABELS.get(row["origin"], ORIGIN_LABELS["unknown"]) if evidence else ORIGIN_LABELS["unknown"]
        return {"origin": origin, "messages": evidence}

    def open_items(self):
        if not self.owner:
            return []
        epoch = json.dumps([self.principal, *self.period])
        state = Conversation(self.store, self.instance, self.scope, self.subject, epoch)
        offset = self.store.meta_get_float(Clock.META_KEY)
        now = datetime.now() + timedelta(hours=offset if abs(offset) <= MAX_OFFSET_HOURS else 0)
        items = []
        for item in state.items(now, self.floor):
            if item["kind"] != "open_loop":
                continue
            ids = item["source_ids"]
            marks = ",".join("?" for _ in ids)
            rows = self.messages(f"m.id IN ({marks}) ORDER BY m.id DESC", ids)
            user = next((row for row in rows if row["role"] == "user"), None)
            if user and len(rows) == len(set(ids)):
                items.append({"kind": "open", "text": item["text"], "messageId": user["id"]})
        return sorted(items, key=lambda item: item["messageId"], reverse=True)[:2]


@contextmanager
def history_snapshot(database, principal, expected_binding):
    with closing(Store(database, read_only=True)) as store:
        store.conn.execute("BEGIN")
        yield HistoryView(store, principal, expected_binding)


def history_page(database, principal, expected_binding, before=None, *, at=None):
    with history_snapshot(database, principal, expected_binding) as view:
        if at is None:
            limit = before if before is not None else 9223372036854775807
            rows = view.messages("m.id<? ORDER BY m.id DESC LIMIT ?", (limit, PAGE_SIZE + 1))
        else:
            if not view.messages("m.id=?", (at,)):
                return None
            later = view.messages("m.id>? ORDER BY m.id LIMIT 5", (at,))
            earlier = view.messages("m.id<=? ORDER BY m.id DESC LIMIT 12", (at,))
            rows = [*reversed(later), *earlier]
        visible = rows[:PAGE_SIZE]
        sources = view.sources([row["id"] for row in visible if row["role"] == "assistant"])
        for row in visible:
            if row["id"] in sources:
                row["memorySources"] = sources[row["id"]]
        return {"messages": visible, "before": rows[PAGE_SIZE - 1]["id"] if len(rows) > PAGE_SIZE else None}
