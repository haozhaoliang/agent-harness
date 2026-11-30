"""Small SQLite task/event store alongside LangGraph checkpoints."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class TaskStore:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS harness_runs (
              thread_id TEXT PRIMARY KEY,
              task TEXT NOT NULL,
              status TEXT NOT NULL,
              updated_at TEXT NOT NULL,
              snapshot_json TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS harness_events (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              thread_id TEXT NOT NULL,
              event_type TEXT NOT NULL,
              created_at TEXT NOT NULL,
              payload_json TEXT NOT NULL
            );
            """
        )
        self.connection.commit()

    def save(self, thread_id: str, task: str, status: str, snapshot: dict[str, Any]) -> None:
        now = datetime.now(timezone.utc).isoformat()
        payload = json.dumps(snapshot, ensure_ascii=False, default=str)
        self.connection.execute(
            """INSERT INTO harness_runs(thread_id, task, status, updated_at, snapshot_json)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(thread_id) DO UPDATE SET
                 task=excluded.task, status=excluded.status,
                 updated_at=excluded.updated_at, snapshot_json=excluded.snapshot_json""",
            (thread_id, task, status, now, payload),
        )
        self.connection.execute(
            "INSERT INTO harness_events(thread_id, event_type, created_at, payload_json) VALUES (?, ?, ?, ?)",
            (thread_id, status, now, payload),
        )
        self.connection.commit()

    def load(self, thread_id: str) -> dict[str, Any] | None:
        row = self.connection.execute(
            "SELECT * FROM harness_runs WHERE thread_id = ?", (thread_id,)
        ).fetchone()
        if row is None:
            return None
        return {
            "thread_id": row["thread_id"],
            "task": row["task"],
            "status": row["status"],
            "updated_at": row["updated_at"],
            "snapshot": json.loads(row["snapshot_json"]),
        }


def public_snapshot(state: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in state.items() if not key.startswith("_")}

