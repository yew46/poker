"""SQLite snapshots for active poker tables.

Only live tables are stored. Deleting a table removes its chat, ledger and hand
history together, matching the product's intentionally session-scoped history.
"""

from __future__ import annotations

import os
import pickle
import sqlite3
import threading
import time
from typing import Dict

from poker import Table


class ActiveTableStore:
    def __init__(self, path: str | None = None):
        self.path = path or os.environ.get("POKER_DB_PATH", "poker_data.db")
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(
            self.path,
            check_same_thread=False,
        )
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS active_tables (
                table_id TEXT PRIMARY KEY,
                snapshot BLOB NOT NULL,
                updated_at REAL NOT NULL
            )
            """
        )
        self._connection.commit()

    def save(self, table: Table):
        snapshot = sqlite3.Binary(pickle.dumps(table, pickle.HIGHEST_PROTOCOL))
        with self._lock:
            self._connection.execute(
                """
                INSERT INTO active_tables(table_id, snapshot, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(table_id) DO UPDATE SET
                    snapshot = excluded.snapshot,
                    updated_at = excluded.updated_at
                """,
                (table.id, snapshot, time.time()),
            )
            self._connection.commit()

    def delete(self, table_id: str):
        with self._lock:
            self._connection.execute(
                "DELETE FROM active_tables WHERE table_id = ?",
                (table_id,),
            )
            self._connection.commit()

    def load_all(self, max_age_seconds: float | None = None) -> Dict[str, Table]:
        cutoff = time.time() - max_age_seconds if max_age_seconds else None
        with self._lock:
            rows = self._connection.execute(
                "SELECT table_id, snapshot, updated_at FROM active_tables"
            ).fetchall()
        tables: Dict[str, Table] = {}
        expired_ids = []
        for table_id, snapshot, updated_at in rows:
            if cutoff is not None and updated_at < cutoff:
                expired_ids.append(table_id)
                continue
            try:
                table = pickle.loads(snapshot)
                # Old snapshots did not carry activity timestamps. The
                # database timestamp is authoritative when restoring them.
                table.last_activity_at = min(
                    getattr(table, "last_activity_at", updated_at),
                    updated_at,
                )
                table.created_at = min(
                    getattr(table, "created_at", updated_at),
                    updated_at,
                )
                for player in table.players:
                    player.connected = False
                    player.disconnected_at = None
                tables[table_id] = table
            except Exception as exc:
                print(f"[Persistence] 跳过损坏的牌桌 {table_id}: {exc}")
        if expired_ids:
            with self._lock:
                self._connection.executemany(
                    "DELETE FROM active_tables WHERE table_id = ?",
                    [(table_id,) for table_id in expired_ids],
                )
                self._connection.commit()
        return tables


store = ActiveTableStore()
