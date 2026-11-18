"""Attendee accounts for the ticket page. They live in the lab's own data volume on this computer.

Passwords are hashed with scrypt (salted); sessions are random tokens in an HttpOnly cookie.
"""
import hashlib
import hmac
import secrets
import sqlite3
import time
from pathlib import Path

SCRYPT = {"n": 2 ** 14, "r": 8, "p": 1, "dklen": 32}
SESSION_DAYS = 30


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
