"""SQLite-backed cache for external lookups and normalized results."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any


class SQLiteCache:
    """Simple JSON cache with namespace-aware keys and optional TTL."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(self._path, check_same_thread=False)
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS cache_entries (
                namespace TEXT NOT NULL,
                cache_key TEXT NOT NULL,
                payload TEXT NOT NULL,
                expires_at REAL,
                PRIMARY KEY(namespace, cache_key)
            )
            """
        )
        self._connection.commit()

    def get_json(self, namespace: str, cache_key: str) -> dict[str, Any] | None:
        """Return a cached JSON payload if present and not expired."""

        with self._lock:
            row = self._connection.execute(
                """
                SELECT payload, expires_at
                FROM cache_entries
                WHERE namespace = ? AND cache_key = ?
                """,
                (namespace, cache_key),
            ).fetchone()

        if not row:
            return None

        payload, expires_at = row
        if expires_at is not None and expires_at < time.time():
            self.delete(namespace, cache_key)
            return None

        return json.loads(payload)

    def set_json(
        self,
        namespace: str,
        cache_key: str,
        payload: dict[str, Any],
        ttl_seconds: int | None = None,
    ) -> None:
        """Persist a JSON payload."""

        expires_at = time.time() + ttl_seconds if ttl_seconds else None
        with self._lock:
            self._connection.execute(
                """
                INSERT INTO cache_entries(namespace, cache_key, payload, expires_at)
                VALUES(?, ?, ?, ?)
                ON CONFLICT(namespace, cache_key)
                DO UPDATE SET payload = excluded.payload, expires_at = excluded.expires_at
                """,
                (namespace, cache_key, json.dumps(payload), expires_at),
            )
            self._connection.commit()

    def delete(self, namespace: str, cache_key: str) -> None:
        """Delete a cache key."""

        with self._lock:
            self._connection.execute(
                "DELETE FROM cache_entries WHERE namespace = ? AND cache_key = ?",
                (namespace, cache_key),
            )
            self._connection.commit()

    def close(self) -> None:
        """Close the underlying database connection."""

        with self._lock:
            self._connection.close()
