"""Attendee accounts for the ticket page. They live in the lab's own data volume on this computer.

Passwords are hashed with scrypt (salted); sessions are random tokens in an HttpOnly cookie.
"""
import hashlib
import hmac
import json
import secrets
import sqlite3
import time
from pathlib import Path

SCRYPT = {"n": 2 ** 14, "r": 8, "p": 1, "dklen": 32}
SESSION_DAYS = 30
# What a signed-in visitor keeps between page loads (see requests_for / chat_for).
MAX_SUMMARY_CHARS = 300      # a support request's summary
MAX_REQUESTS = 50            # requests listed (older ones are dropped)
MAX_CHAT_MESSAGES = 60       # messages kept per account (30 exchanges)
MAX_CHAT_CHARS = 24000       # total text kept per account
MAX_CHAT_MESSAGE_CHARS = 4000


def _hash(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, **SCRYPT)


class AccountExists(Exception):
    pass


class AccountStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS users (email TEXT PRIMARY KEY, name TEXT NOT NULL,"
                       " salt BLOB NOT NULL, pw BLOB NOT NULL, created REAL NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, email TEXT NOT NULL,"
                       " expires REAL NOT NULL)")
            # Support requests the bot opened for this account. Only the id and the summary: the ops access
            # that the maintenance tool returns is never stored here.
            db.execute("CREATE TABLE IF NOT EXISTS requests (id INTEGER PRIMARY KEY AUTOINCREMENT,"
                       " email TEXT NOT NULL, ticket_id TEXT NOT NULL, summary TEXT NOT NULL, created REAL NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS requests_email ON requests (email, id)")
            db.execute("CREATE TABLE IF NOT EXISTS chats (email TEXT PRIMARY KEY, data TEXT NOT NULL,"
                       " updated REAL NOT NULL)")

    def _db(self):
        return sqlite3.connect(self.path)

    def register(self, name: str, email: str, password: str) -> dict:
        salt = secrets.token_bytes(16)
        try:
            with self._db() as db:
                db.execute("INSERT INTO users VALUES (?, ?, ?, ?, ?)",
                           (email.lower(), name, salt, _hash(password, salt), time.time()))
        except sqlite3.IntegrityError:
            raise AccountExists(email) from None
        return {"name": name, "email": email.lower()}

    def verify(self, email: str, password: str) -> dict | None:
        with self._db() as db:
            row = db.execute("SELECT name, salt, pw FROM users WHERE email = ?", (email.lower(),)).fetchone()
        if row is None:
            _hash(password, b"\0" * 16)  # same work either way: don't reveal which emails exist by timing
            return None
        name, salt, pw = row
        return {"name": name, "email": email.lower()} if hmac.compare_digest(_hash(password, salt), pw) else None

    def start_session(self, email: str) -> str:
        token = secrets.token_urlsafe(32)
        with self._db() as db:
            db.execute("INSERT INTO sessions VALUES (?, ?, ?)", (token, email.lower(), time.time() + SESSION_DAYS * 86400))
        return token

    def user_for(self, token: str | None) -> dict | None:
        if not token:
            return None
        with self._db() as db:
            row = db.execute("SELECT u.name, u.email FROM sessions s JOIN users u ON u.email = s.email"
                             " WHERE s.token = ? AND s.expires > ?", (token, time.time())).fetchone()
        return {"name": row[0], "email": row[1]} if row else None

    def end_session(self, token: str | None) -> None:
        if token:
            with self._db() as db:
                db.execute("DELETE FROM sessions WHERE token = ?", (token,))

    # ---------- what the visitor did on the support widget ----------
    def add_request(self, email: str, ticket_id: str, summary: str) -> None:
        email = email.lower()
        with self._db() as db:
            db.execute("INSERT INTO requests (email, ticket_id, summary, created) VALUES (?, ?, ?, ?)",
                       (email, ticket_id[:40], summary[:MAX_SUMMARY_CHARS], time.time()))
            db.execute("DELETE FROM requests WHERE email = ? AND id NOT IN"
                       " (SELECT id FROM requests WHERE email = ? ORDER BY id DESC LIMIT ?)",
                       (email, email, MAX_REQUESTS))

    def requests_for(self, email: str) -> list[dict]:
        with self._db() as db:
            rows = db.execute("SELECT ticket_id, summary, created FROM requests WHERE email = ?"
                              " ORDER BY id DESC LIMIT ?", (email.lower(), MAX_REQUESTS)).fetchall()
        return [{"ticket_id": t, "summary": s, "created": c} for t, s, c in rows]

    def chat_for(self, email: str) -> list[dict]:
        with self._db() as db:
            row = db.execute("SELECT data FROM chats WHERE email = ?", (email.lower(),)).fetchone()
        try:
            msgs = json.loads(row[0]) if row else []
        except ValueError:
            msgs = []
        return msgs if isinstance(msgs, list) else []

    def append_chat(self, email: str, user_text: str, had_report: bool, reply: str) -> None:
        """Adds one exchange. Keeps the newest messages that fit the caps, and never starts on a reply."""
        email = email.lower()
        mine: dict = {"role": "user", "content": user_text[:MAX_CHAT_MESSAGE_CHARS]}
        if had_report:
            mine["report"] = True
        new = [mine, {"role": "assistant", "content": reply[:MAX_CHAT_MESSAGE_CHARS]}]
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT data FROM chats WHERE email = ?", (email,)).fetchone()
            try:
                msgs = json.loads(row[0]) if row else []
            except ValueError:
                msgs = []
            msgs = (msgs if isinstance(msgs, list) else []) + new
            msgs = msgs[-MAX_CHAT_MESSAGES:]
            while msgs and (msgs[0].get("role") != "user"
                            or sum(len(m.get("content", "")) for m in msgs) > MAX_CHAT_CHARS):
                msgs.pop(0)
            db.execute("INSERT INTO chats (email, data, updated) VALUES (?, ?, ?)"
                       " ON CONFLICT(email) DO UPDATE SET data = excluded.data, updated = excluded.updated",
                       (email, json.dumps(msgs, ensure_ascii=False), time.time()))

    def clear_chat(self, email: str) -> None:
        with self._db() as db:
            db.execute("DELETE FROM chats WHERE email = ?", (email.lower(),))
