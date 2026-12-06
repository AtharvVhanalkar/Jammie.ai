"""In-memory + SQLite TTL cache for fetched social metadata."""

from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Optional


DEFAULT_TTL_SECONDS = 45 * 60  # 45 minutes


def _default_cache_path() -> Path:
    if os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"):
        return Path(tempfile.gettempdir()) / "rate_rost_cache.db"
    local_dir = Path(__file__).resolve().parent
    if os.access(local_dir, os.W_OK):
        return local_dir / "cache.db"
    return Path(tempfile.gettempdir()) / "rate_rost_cache.db"


class MetadataCache:
    """Thread-safe two-tier cache (memory + SQLite) with TTL expiration."""

    def __init__(
        self,
        db_path: Optional[Path] = None,
        ttl_seconds: int = DEFAULT_TTL_SECONDS,
    ) -> None:
        self.ttl_seconds = ttl_seconds
        self._lock = threading.Lock()
        self._memory: dict[str, tuple[float, dict[str, Any]]] = {}
        self._db_path = db_path or _default_cache_path()
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self._db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS metadata_cache (
                    cache_key TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    expires_at REAL NOT NULL
                )
                """
            )
            conn.commit()

    def get(self, key: str) -> Optional[dict[str, Any]]:
        now = time.time()
        with self._lock:
            mem_entry = self._memory.get(key)
            if mem_entry is not None:
                expires_at, payload = mem_entry
                if expires_at > now:
                    return payload
                self._memory.pop(key, None)

            with sqlite3.connect(self._db_path) as conn:
                row = conn.execute(
                    "SELECT payload, expires_at FROM metadata_cache WHERE cache_key = ?",
                    (key,),
                ).fetchone()
                if not row:
                    return None
                raw_payload, expires_at = row
                if expires_at <= now:
                    conn.execute(
                        "DELETE FROM metadata_cache WHERE cache_key = ?", (key,)
                    )
                    conn.commit()
                    return None
                payload = json.loads(raw_payload)
                self._memory[key] = (expires_at, payload)
                return payload

    def set(self, key: str, payload: dict[str, Any]) -> None:
        expires_at = time.time() + self.ttl_seconds
        encoded = json.dumps(payload)
        with self._lock:
            self._memory[key] = (expires_at, payload)
            with sqlite3.connect(self._db_path) as conn:
                conn.execute(
                    """
                    INSERT INTO metadata_cache (cache_key, payload, expires_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(cache_key) DO UPDATE SET
                        payload = excluded.payload,
                        expires_at = excluded.expires_at
                    """,
                    (key, encoded, expires_at),
                )
                conn.commit()
