"""Persistent exact-match answer cache (SQLite)."""
import hashlib
import json
import re
import sqlite3
import unicodedata
from pathlib import Path

_TR = str.maketrans({"İ": "i", "I": "i", "ı": "i"})
_WS = re.compile(r"\s+")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = text.translate(_TR).casefold()
    return _WS.sub(" ", text).strip()


class ResponseCache:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._hits = 0
        self._misses = 0
        with self._connect() as con:
            con.execute(
                "CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, reply TEXT NOT NULL)"
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def key(self, ring: str, message: str, history: list[dict], report_sha: str | None) -> str:
        payload = json.dumps(
            {
                "ring": ring,
                "message": normalize(message),
                "history": history,
                "report_sha": report_sha,
            },
            sort_keys=True,
            ensure_ascii=False,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def get(self, key: str) -> str | None:
        con = self._connect()
        try:
            row = con.execute("SELECT reply FROM cache WHERE key = ?", (key,)).fetchone()
        finally:
            con.close()
        if row is None:
            self._misses += 1
            return None
        self._hits += 1
        return row[0]

    def put(self, key: str, reply: str, used_tool: bool) -> None:
        if used_tool:
            return
        con = self._connect()
        try:
            with con:
                con.execute("INSERT OR REPLACE INTO cache (key, reply) VALUES (?, ?)", (key, reply))
        finally:
            con.close()

    def stats(self) -> dict:
        return {"hits": self._hits, "misses": self._misses}
