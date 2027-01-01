"""The optional Jiang'an game. Never write to the character, history or memory tables."""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
from uuid import uuid4

from web_history import HistoryViewChanged, history_snapshot
from campus_files import GAME
import campus_memory as memory
from campus_memory import PLACES

PREFIX = "/api/web/campus"
ROOT = Path(__file__).resolve().parents[1] / "game"
MIME = {".js": "text/javascript", ".css": "text/css", ".html": "text/html",
        ".png": "image/png", ".svg": "image/svg+xml", ".mp3": "audio/mpeg"}
SAVE_KEYS = frozenset(("auto", "save1", "save2", "save3", "save4"))
KEYS = SAVE_KEYS | {"prefs", "shelf", "reading"}
LIMIT = 1_500_000
LETTER = re.compile(r"campus_[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}")
SCHEMA = """CREATE TABLE IF NOT EXISTS campus_v1(
    view_id TEXT PRIMARY KEY, rev TEXT NOT NULL, payload TEXT NOT NULL,
    linked INTEGER NOT NULL, floor INTEGER NOT NULL)"""


class CampusError(Exception):
    def __init__(self, status, text):
        super().__init__(text)
        self.status = status


def assets(root=ROOT):
    result = {}
    for name in GAME:
        p = root / name
        if not p.is_file() or p.resolve() != p.absolute():
            raise OSError("Incomplete game")
        result["/campus/" + ("" if name == "index.html" else name)] = p
    return result


def positive(value, cap=1_000_000):
    return type(value) is int and 0 <= value <= cap


def validate(key, value):
    if not isinstance(value, dict):
        return False
    if key == "prefs":
        return (positive(value.get("volume"), 100) and positive(value.get("slow"), 2) and
                all(isinstance(value.get(k), bool) for k in ("sound", "motion", "assist")))
    if key == "reading":
        return (positive(value.get("total")) and positive(value.get("times"))
                and value.get("goal") in (1, 5, 15, 25, 45, 60) and type(value.get("spent")) in (int, float)
                and 0 <= value["spent"] <= 3600 and isinstance(value.get("task"), str) and len(value["task"]) <= 32)
    if key == "shelf":
        return (isinstance(value.get("scenes"), list) and len(value["scenes"]) <= 128
                and all(isinstance(n, str) and len(n) <= 32 for n in value["scenes"])
                and isinstance(value.get("ends"), dict) and len(value["ends"]) <= 32)
    if key not in SAVE_KEYS:
        return False
    return (value.get("version") == 1 and positive(value.get("day"), 13)
            and isinstance(value.get("name"), str) and len(value["name"]) <= 12
            and type(value.get("phase")) is str and len(value["phase"]) <= 32
            and all(isinstance(value.get(k), list) for k in ("pages", "photos", "log", "picked", "saves"))
            and len(value["pages"]) <= 800 and len(value["saves"]) <= 13
            and all(isinstance(p, dict) and isinstance(p.get("id"), str) and p["id"] in PLACES
                    for p in value["pages"])
            and positive(value.get("bloom")) and positive(value.get("leaves")))


def serve_asset(handler, file):
    data = file.read_bytes()
    handler.send_response(200)
    handler.send_header("Content-Type", MIME[file.suffix] + ("; charset=utf-8" if file.suffix in (".html", ".js", ".css") else ""))
    handler.send_header("Content-Length", str(len(data)))
    handler.send_header("Cache-Control", "private, no-store, no-transform")
    handler.send_header("X-Content-Type-Options", "nosniff")
    handler.send_header("Referrer-Policy", "no-referrer")
    handler.send_header("Cross-Origin-Resource-Policy", "same-origin")
    handler.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    handler.send_header("Content-Security-Policy",
                        "default-src 'self'; script-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                        "media-src 'self' blob:; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
    handler.end_headers()
    try:
        handler.wfile.write(data)
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
        pass


def payload(handler):
    size = int(handler.headers.get("Content-Length", 0))
    if not 0 < size <= LIMIT or handler.headers.get("Transfer-Encoding"):
        raise CampusError(413, "本次存档过大，请先导出备份。")
    raw = handler.rfile.read(size)
    if handler.headers.get_content_type() != "application/json":
        raise CampusError(415, "进度格式不对。")
    value = json.loads(raw.decode("utf-8"))
    if not isinstance(value, dict):
        raise ValueError
    return value


class Campus:
    def __init__(self, directory, root=ROOT):
        self.file = Path(directory) / "campus.db"
        self.files = assets(root)
        self.root = root

    def connect(self):
        db = sqlite3.connect(self.file, timeout=2)
        db.execute(SCHEMA)
        db.execute("""CREATE TABLE IF NOT EXISTS campus_journal (
            view_id TEXT PRIMARY KEY, floor INTEGER NOT NULL, journal TEXT NOT NULL)""")
        return db

    def load(self, db, view, floor):
        row = db.execute("SELECT rev,payload,linked,floor FROM campus_v1 WHERE view_id=?", (view,)).fetchone()
        if row is None:
            return "new", {}, False, {}
        book = None
        if row[2] and row[3] == floor:
            book = db.execute("SELECT journal FROM campus_journal WHERE view_id=? AND floor=?", (view, floor)).fetchone()
        # Old or revoked consent never silently expands to invitations or persistent history.
        return row[0], json.loads(row[1]), bool(book), json.loads(book[0]) if book else {}

    @staticmethod
    def surface(rev, linked, ledger, incoming=None):
        result = {"revision": rev, "linked": linked, "story": bool(linked and ledger.get("story"))}
        entries = memory.cards(ledger) if linked else []
        result["activity"] = [x["detail"] for x in entries if x["current"]]
        result["cards"] = entries
        if not linked:
            result.update(topics=[], prefs={}, pin=None)
        elif incoming is not None:
            result.update(incoming.ideas())
            result["pin"] = incoming.invitation(ledger.get("pin"))
        return result

    def update(self, view, history, value, authorized):
        floor = history.floor
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            rev, store, shared, ledger = self.load(db, view, floor)
            op = value.get("action")
            if rev != value.get("revision"):
                raise CampusError(409, "另一处已经保存了更新的进度。")
            keys = set(value) - {"action", "revision"}
            incoming = memory.Incoming(history) if op in ("link", "pin", "story", "unpin", "forget") else None
            if op == "save" and keys == {"changes"}:
                changes = value["changes"]
                if (not changes or not isinstance(changes, dict) or set(changes) - KEYS or
                        not all(validate(k, v) for k, v in changes.items())):
                    raise CampusError(400, "游戏进度不完整。")
                store.update(changes)
                if shared and "auto" in changes:
                    memory.sync(ledger, changes["auto"])
            elif op in ("link", "unlink", "erase") and not keys:
                shared = op == "link"
                if op == "erase":
                    store = {}
                if shared:
                    ledger.setdefault("epoch", uuid4().hex)
                    memory.sync(ledger, store.get("auto"))
                else:
                    ledger = {}
            elif not shared:
                raise CampusError(403, "请先确认你想分享的内容。")
            elif op == "story" and keys == {"enabled"} and type(value["enabled"]) is bool:
                ledger["story"] = value["enabled"]
                if not ledger["story"]:
                    ledger["epoch"] = uuid4().hex
                    ledger["cards"] = [r for r in ledger["cards"] if r["kind"] != "plot"]
                memory.sync(ledger, store.get("auto"))
            elif op == "pin" and keys == {"source", "place", "historyRevision"}:
                source = value["source"]
                if not positive(source, 2**63-1) or value["place"] not in memory.CHANNELS:
                    raise CampusError(400, "这张便条不能带去这个地点。")
                note = next((v for v in incoming.options() if v["source"] == source), None)
                if not note or value["historyRevision"] != history.revision:
                    raise CampusError(409, "这句话的来源已变化。")
                ledger["pin"] = {"source": source, "place": value["place"],
                                 "digest": sha256(note["text"].encode()).hexdigest()}
            elif op == "unpin" and not keys:
                ledger.pop("pin", None)
            elif op == "forget" and keys == {"card"}:
                code = value["card"]
                if not any(row["id"] == code for row in ledger.get("cards", [])):
                    raise CampusError(409, "这段回忆已经收起了。")
                ledger["cards"] = [r for r in ledger["cards"] if r["id"] != code]
                ledger["current"] = [v for v in ledger.get("current", []) if v != code]
                ledger.setdefault("muted", []).append(code)
            else:
                raise CampusError(400, "没有这个游戏操作。")
            data = json.dumps(store, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            if len(data.encode("utf-8")) > 5 * LIMIT:
                raise CampusError(413, "进度过大，未覆盖旧档。")
            if not authorized():
                raise CampusError(409, "会话已变化。")
            rev = uuid4().hex
            db.execute("INSERT OR REPLACE INTO campus_v1 VALUES(?,?,?,?,?)", (view, rev, data, int(shared), floor))
            if shared:
                db.execute("INSERT OR REPLACE INTO campus_journal VALUES(?,?,?)", (
                    view, floor, json.dumps(ledger, ensure_ascii=False, separators=(",", ":"))))
            else:
                db.execute("DELETE FROM campus_journal WHERE view_id=?", (view,))
            result = self.surface(rev, shared, ledger, incoming)
        return result

    @staticmethod
    def reply(worker, history, view, key):
        # Only expose the single ordinary turn sent by this client. Do not ship the full chat to the game.
        if not isinstance(key, str) or not LETTER.fullmatch(key):
            raise CampusError(400, "不能打开这封信。")
        row = worker.state.get(view, "turn", key)
        if not row or json.loads(row["input"]).get("attachmentId") is not None:
            raise CampusError(404, "这条对话不可用。")
        if row["status"] != "ready":
            return {"status": row["status"]}
        item = history.ordinary([key]).get(key)
        if not item or not history.can_voice(item["reply"], item["messageId"]):
            raise CampusError(409, "这条回复已不可用。")
        return {"status": "ready", "reply": item["reply"]}

    def read(self, worker, history, view, value):
        with closing(self.connect()) as db:
            db.execute("BEGIN")
            rev, store, linked, ledger = self.load(db, view, history.floor)
        if value and value["action"] == "reply":
            if not linked:
                raise CampusError(409, "互通已暂停。")
            return self.reply(worker, history, view, value["requestId"])
        if value and value["action"] == "send":
            if not linked or value["revision"] != rev:
                raise CampusError(409, "共用手账已变化，请重新打开。")
            key, text = value["requestId"], value["text"]
            if (not isinstance(key, str) or not LETTER.fullmatch(key) or not isinstance(text, str)
                    or not 1 <= len(text.strip()) <= 500):
                raise CampusError(400, "请写一到五百个字。")
            return {"requestId": key, "attachmentId": None, "text": "《江安慢信》里，" + text.strip()}
        incoming = memory.Incoming(history) if linked else None
        result = self.surface(rev, linked, ledger, incoming)
        if value is None:
            result["store"] = store
        elif value["action"] == "choices" and linked:
            result["choices"] = incoming.options()
            result["historyRevision"] = history.revision
        return result

    def handle(self, h, principal, view, binding):
        def current():
            return h.session_identity() == principal and h.worker.views.get(principal) == (view, binding)

        try:
            post = h.command == "POST"
            value = payload(h) if post else None
            if not json.loads(binding)[3] or (h.server.sessions and principal != h.server.sessions.owner):
                raise CampusError(403, "只有搭档可以进入江安。")
            is_api = h.path == PREFIX
            if is_api and h.headers.get("X-Campus") != "1":
                raise CampusError(403, "请从江安慢信进入。")
            if post and (not is_api or h.headers.get("X-Conversation") != view):
                raise CampusError(409, "会话已变化。")
            with history_snapshot(h.worker.lab.database, principal, binding) as history:
                if not history.owner or not current():
                    raise CampusError(403, "请用当前搭档账号进入。")
                if not is_api:
                    asset = self.files.get(h.path)
                    if asset is None:
                        raise CampusError(404, "找不到游戏文件。")
                else:
                    send = post and value.get("action") == "send" and set(value) == {"action", "requestId", "revision", "text"}
                    if (not post or send or value in ({"action": "journal"}, {"action": "choices"}) or
                            value.get("action") == "reply" and set(value) == {"action", "requestId"}):
                        result = self.read(h.worker, history, view, value)
                    else:
                        result = self.update(view, history, value, current)
                    if not send:
                        result["view"] = view
            if not current():
                raise CampusError(409, "会话已变化。")
            if is_api and send:
                # Regular queue, same idempotency, model, history and revocation as the chat composer.
                return h.submit(principal, view, result)
            if is_api:
                h.output(200, result)
            else:
                serve_asset(h, asset)
        except CampusError as exc:
            h.error(exc.status, str(exc))
        except HistoryViewChanged:
            h.error(409, "当前搭档已变化。")
        except (ValueError, TypeError, UnicodeError, RecursionError):
            h.error(400, "存档格式不对，原进度已保留。")
        except (OSError, sqlite3.Error):
            h.error(503, "江安存档暂时不能打开。")

    def recall(self, binding, floor, text):
        return self.context(binding, floor, text)[0]

    def context(self, binding, floor, text):
        # Consent identity stays out of the prompt. Even a quick unlink/relink invalidates an in-flight turn.
        if not text or memory.FORGET.search(text) or not self.file.is_file():
            return "", ""
        try:
            view = sha256(binding.encode()).hexdigest()[:32]
            with closing(sqlite3.connect(self.file.as_uri()+"?mode=ro", uri=True, timeout=.4)) as db:
                row = db.execute("""SELECT j.journal FROM campus_journal j JOIN campus_v1 s ON s.view_id=j.view_id
                    WHERE s.view_id=? AND s.linked=1 AND j.floor=? AND s.floor=?""", (view, floor, floor)).fetchone()
            if row:
                ledger = json.loads(row[0])
                return memory.recall(ledger, text), ledger["epoch"]
        except (sqlite3.Error, OSError, TypeError, ValueError, KeyError, RecursionError):
            pass
        return "", ""


def optional_game(lab):
    # Installing the complete inventory enables the game. Memory sharing stays opt-in.
    if os.environ.get("GIFTIA_CAMPUS") == "0" or not (ROOT / "index.html").is_file():
        return None
    if (lab.root / "campus.disabled").exists():
        return None
    try:
        return Campus(lab.root)
    except OSError:
        return None
