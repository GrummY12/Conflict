from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .domain import ConflictSession


class Storage:
    def __init__(self, path: str, ttl_hours: int = 168) -> None:
        self.path = path
        self.ttl = timedelta(hours=ttl_hours)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS sessions "
                "(user_id INTEGER PRIMARY KEY, payload TEXT NOT NULL, updated_at TEXT NOT NULL)"
            )
            connection.execute(
                "CREATE TABLE IF NOT EXISTS settings "
                "(user_id INTEGER PRIMARY KEY, no_history INTEGER NOT NULL DEFAULT 0)"
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def save(self, session: ConflictSession) -> None:
        if session.no_history:
            return
        now = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO sessions(user_id, payload, updated_at) VALUES (?, ?, ?)",
                (session.user_id, json.dumps(session.to_dict(), ensure_ascii=False), now),
            )

    def get(self, user_id: int) -> ConflictSession | None:
        cutoff = (datetime.now(UTC) - self.ttl).isoformat()
        with self._connect() as connection:
            row = connection.execute(
                "SELECT payload FROM sessions WHERE user_id = ? AND updated_at >= ?",
                (user_id, cutoff),
            ).fetchone()
        if row is None:
            return None
        return ConflictSession.from_dict(json.loads(row[0]))

    def delete(self, user_id: int) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))

    def set_no_history(self, user_id: int, enabled: bool) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO settings(user_id, no_history) VALUES (?, ?)",
                (user_id, int(enabled)),
            )

    def no_history(self, user_id: int) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT no_history FROM settings WHERE user_id = ?", (user_id,)
            ).fetchone()
        return bool(row[0]) if row else False

    def purge_expired(self) -> None:
        cutoff = (datetime.now(UTC) - self.ttl).isoformat()
        with self._connect() as connection:
            connection.execute("DELETE FROM sessions WHERE updated_at < ?", (cutoff,))
