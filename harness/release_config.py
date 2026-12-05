"""Configuration and browser sessions for the HTTPS Harness gateway."""

from contextlib import closing
from dataclasses import dataclass
from hashlib import scrypt, sha256
import json
import os
from pathlib import Path
import re
from secrets import compare_digest, token_bytes, token_hex, token_urlsafe
import sqlite3
from threading import BoundedSemaphore, Lock
from time import monotonic, time
from urllib.parse import urlsplit

from giftia.config import load_settings

COOKIE = "__Host-isla_session"
SESSION_AGE = 7 * 24 * 60 * 60
TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")
DIGEST = re.compile(r"[a-f0-9]{64}")
PASSWORD_MIN = 16
PASSWORD_MAX = 128


def valid_password(value):
    return (isinstance(value, str) and PASSWORD_MIN <= len(value) <= PASSWORD_MAX
            and value.isprintable() and value == value.strip())


class PasswordBusy(Exception):
    pass


class InvalidPassword(Exception):
    pass


class PasswordChecks:
    def __init__(self):
        self.lock = Lock()
        self.slots = BoundedSemaphore(2)
        self.attempts = {}

    def verify(self, value, salt, address):
        now = monotonic()
        with self.lock:
            started, count = self.attempts.get(address, (now, 0))
            if now - started >= 60:
                started, count = now, 0
            if address not in self.attempts and len(self.attempts) >= 1024:
                self.attempts = {key: item for key, item in self.attempts.items() if now - item[0] < 60}
            if (len(self.attempts) >= 1024 and address not in self.attempts) or count >= 8:
                raise PasswordBusy
            self.attempts[address] = started, count + 1
        return self.hash(value, salt)

    def hash(self, value, salt):
        if not self.slots.acquire(blocking=False):
            raise PasswordBusy
        try:
            return scrypt(value.encode("utf-8"), salt=salt, n=2**16, r=8, p=2, maxmem=80 * 1024**2)
        finally:
            self.slots.release()


def digest(value):
    return sha256(value.encode("ascii")).hexdigest()


@dataclass(frozen=True)
class WebRelease:
    origin: str
    owner: str
    accounts: dict[str, str]
    settings_file: Path
    persona_file: Path
    legacy: dict | None = None

    @property
    def host(self):
        return urlsplit(self.origin).netloc

    @classmethod
    def load(cls, path):
        if os.name != "nt" and path.stat().st_mode & 0o077:
            raise ValueError("Protect the release manifest with mode 0600")
        release = cls(**json.loads(path.read_text(encoding="utf-8")))
        origin = urlsplit(release.origin)
        if (origin.scheme != "https" or not origin.hostname or not origin.hostname.isascii()
                or origin.username is not None or release.origin != f"https://{origin.netloc}"):
            raise ValueError("Expected a single HTTPS origin")
        if (not release.owner or release.owner not in release.accounts or
                not all(isinstance(name, str) and name and name != "web-guest" and DIGEST.fullmatch(value)
                        for name, value in release.accounts.items()) or
                len(set(release.accounts.values())) != len(release.accounts)):
            raise ValueError("Expected distinct per-account credential digests, including the bound owner")
        files = [Path(value) for value in (release.settings_file, release.persona_file)]
        if not all(path.is_absolute() and path.is_file() for path in files):
            raise ValueError("Specify absolute paths to the Giftia settings and persona files")
        return cls(release.origin, release.owner, release.accounts, *files, release.legacy)

    def settings(self, *, rehearsal):
        settings = load_settings(self.settings_file, self.persona_file, force_mock=rehearsal)
        if not rehearsal:
            messages_base_url(settings.model)
        return settings


def messages_base_url(model):
    if not model.name or model.thinking:
        raise ValueError("The release gateway requires a model ID and disabled Harness thinking")
    base = model.base_url.rstrip("/")
    if model.provider == "deepseek" and base == "https://api.deepseek.com":
        return base + "/anthropic"
    url = urlsplit(base)
    if (model.provider == "openai-compatible" and url.scheme == "https" and url.hostname
            and url.username is None and not url.query and not url.fragment and url.path.endswith("/v1")):
        return base.removesuffix("/v1")
    raise ValueError("Configure official DeepSeek or a verified HTTPS gateway serving both /v1 protocols")


def session_cookie(value, age):
    return f"{COOKIE}={value}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age={age}"


class Sessions:
    def __init__(self, database, accounts, owner):
        self.database = database
        self.accounts = accounts
        self.owner = owner
        self.base_credential = accounts[owner]
        self.passwords = PasswordChecks()
        with closing(sqlite3.connect(database)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY, principal TEXT NOT NULL, credential TEXT NOT NULL, expires INTEGER NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS owner_password (
                base_credential TEXT PRIMARY KEY, version TEXT NOT NULL, salt BLOB NOT NULL, verifier BLOB NOT NULL
            )""")
            db.execute("DELETE FROM owner_password WHERE base_credential!=?", (self.base_credential,))

    def owner_password(self, db):
        return db.execute("SELECT version, salt, verifier FROM owner_password WHERE base_credential=?",
                          (self.base_credential,)).fetchone()

    def owner_version(self, password):
        return password[0] if password else self.base_credential

    def matches_owner(self, token, password, address):
        if password is None:
            return bool(isinstance(token, str) and TOKEN.fullmatch(token)
                        and compare_digest(digest(token), self.base_credential))
        return valid_password(token) and compare_digest(self.passwords.verify(token, password[1], address), password[2])

    def login(self, token, address):
        if not isinstance(token, str):
            return None
        credential = digest(token) if TOKEN.fullmatch(token) else ""
        visitor = next((key for key, value in self.accounts.items()
                        if key != self.owner and compare_digest(value, credential)), None)
        with closing(sqlite3.connect(self.database)) as db, db:
            if visitor:
                return self.create_session(db, visitor, credential)
            password = self.owner_password(db)
            if not self.matches_owner(token, password, address):
                return None
            db.execute("BEGIN IMMEDIATE")
            if password == self.owner_password(db):
                return self.create_session(db, self.owner, self.owner_version(password))
        return None

    @staticmethod
    def create_session(db, principal, credential):
        session = token_urlsafe(32)
        now = int(time())
        db.execute("DELETE FROM sessions WHERE expires <= ?", (now,))
        db.execute("INSERT INTO sessions VALUES (?,?,?,?)", (digest(session), principal, credential, now + SESSION_AGE))
        return session

    @staticmethod
    def read_session(db, session):
        if not TOKEN.fullmatch(session):
            return None
        return db.execute("SELECT principal, credential FROM sessions WHERE id=? AND expires>?",
                          (digest(session), int(time()))).fetchone()

    def change_password(self, session, current, new, address):
        if not valid_password(new):
            raise InvalidPassword("新口令须为 16～128 个可见字符，首尾不能有空格。")
        if current == new:
            raise InvalidPassword("新口令须与当前口令不同。")
        if TOKEN.fullmatch(new) and any(compare_digest(digest(new), value) for value in self.accounts.values()):
            raise InvalidPassword("新口令与已有凭据重复。")
        with closing(sqlite3.connect(self.database)) as db, db:
            password = self.owner_password(db)
            expected = self.owner, self.owner_version(password)
            if self.read_session(db, session) != expected or not self.matches_owner(current, password, address):
                return None
            salt = token_bytes(16)
            verifier = self.passwords.hash(new, salt)
            db.execute("BEGIN IMMEDIATE")
            if password != self.owner_password(db) or self.read_session(db, session) != expected:
                return None
            version = token_hex(32)
            db.execute("""INSERT INTO owner_password VALUES (?,?,?,?)
                ON CONFLICT(base_credential) DO UPDATE SET
                    version=excluded.version, salt=excluded.salt, verifier=excluded.verifier""",
                       (self.base_credential, version, salt, verifier))
            db.execute("DELETE FROM sessions WHERE principal=?", (self.owner,))
            return self.create_session(db, self.owner, version)

    def identity(self, session):
        if not TOKEN.fullmatch(session):
            return None
        with closing(sqlite3.connect(self.database)) as db, db:
            row = self.read_session(db, session)
            if row:
                principal, version = row
                credential = (self.owner_version(self.owner_password(db)) if principal == self.owner
                              else self.accounts.get(principal, ""))
                if compare_digest(credential, version):
                    return principal
        return None

    def logout(self, session):
        if TOKEN.fullmatch(session):
            with closing(sqlite3.connect(self.database)) as db, db:
                db.execute("DELETE FROM sessions WHERE id=?", (digest(session),))
