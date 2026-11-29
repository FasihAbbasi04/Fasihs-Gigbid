"""Durable storage: LangGraph checkpointer, long-term memory store, run registry and trace.

Locally everything lives in one SQLite file (data/processed/gigbid.db, git-ignored) so a pending
approval survives an API restart. Set DATABASE_URL=postgresql://... and install
langgraph-checkpoint-postgres to use the Postgres checkpointer instead (see docs/RUNBOOK.md).
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
import uuid
from functools import lru_cache
from typing import Any

from agent.safety import mask_value, masked_json
from agent.settings import db_path

_LOCK = threading.RLock()


@lru_cache(maxsize=1)
def connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path()), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS runs (
            thread_id TEXT PRIMARY KEY, kind TEXT NOT NULL, user_id TEXT NOT NULL,
            job_id TEXT, title TEXT, status TEXT NOT NULL,
            created_at REAL NOT NULL, updated_at REAL NOT NULL, summary TEXT
        );
        CREATE TABLE IF NOT EXISTS trace (
            id INTEGER PRIMARY KEY AUTOINCREMENT, thread_id TEXT NOT NULL, ts REAL NOT NULL,
            node TEXT NOT NULL, event TEXT NOT NULL, data TEXT, duration_ms REAL,
            tokens INTEGER DEFAULT 0, cost_usd REAL DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS trace_thread ON trace(thread_id);
        """
    )
    conn.commit()
    return conn


@lru_cache(maxsize=1)
def checkpointer():
    url = os.getenv("DATABASE_URL", "")
    if url.startswith("postgres") and os.getenv("GIGBID_USE_POSTGRES") == "1":
        from langgraph.checkpoint.postgres import PostgresSaver  # type: ignore[import-not-found]
        from psycopg import Connection  # type: ignore[import-not-found]

        conn = Connection.connect(url, autocommit=True, prepare_threshold=0)
        saver = PostgresSaver(conn)
        saver.setup()
        return saver
    from langgraph.checkpoint.sqlite import SqliteSaver

    conn = sqlite3.connect(str(db_path()), check_same_thread=False)
    saver = SqliteSaver(conn)
    saver.setup()
    return saver


@lru_cache(maxsize=1)
def store():
    from langgraph.store.sqlite import SqliteStore

    conn = sqlite3.connect(str(db_path()), check_same_thread=False, isolation_level=None)
    memory_store = SqliteStore(conn)
    memory_store.setup()
    return memory_store


def reset_caches() -> None:
    """Used by tests to point everything at a fresh database."""
    for fn in (connection, checkpointer, store):
        fn.cache_clear()


# ---------------------------------------------------------------- run registry


def new_thread_id(kind: str, ref: str | None = None) -> str:
    suffix = uuid.uuid4().hex[:8]
    return f"{kind}-{ref}-{suffix}" if ref else f"{kind}-{suffix}"


def upsert_run(thread_id: str, *, kind: str, user_id: str, status: str,
               job_id: str | None = None, title: str | None = None,
               summary: dict[str, Any] | None = None) -> None:
    now = time.time()
    with _LOCK:
        conn = connection()
        existing = conn.execute("SELECT thread_id FROM runs WHERE thread_id=?", (thread_id,)).fetchone()
        if existing:
            conn.execute(
                "UPDATE runs SET status=?, updated_at=?, summary=COALESCE(?, summary),"
                " title=COALESCE(?, title) WHERE thread_id=?",
                (status, now, masked_json(summary) if summary is not None else None, title, thread_id),
            )
        else:
            conn.execute(
                "INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?)",
                (thread_id, kind, user_id, job_id, title, status, now, now,
                 masked_json(summary or {})),
            )
        conn.commit()


def get_run(thread_id: str, user_id: str | None = None) -> dict[str, Any] | None:
    query = "SELECT * FROM runs WHERE thread_id=?"
    params: tuple[Any, ...] = (thread_id,)
    if user_id is not None:  # tenant scoping
        query += " AND user_id=?"
        params += (user_id,)
    row = connection().execute(query, params).fetchone()
    return _row(row) if row else None


def list_runs(user_id: str, kind: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
    query = "SELECT * FROM runs WHERE user_id=?"
    params: list[Any] = [user_id]
    if kind:
        query += " AND kind=?"
        params.append(kind)
    query += " ORDER BY updated_at DESC LIMIT ?"
    params.append(limit)
    return [_row(r) for r in connection().execute(query, params).fetchall()]


def _row(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["summary"] = json.loads(data.get("summary") or "{}")
    return data


# ---------------------------------------------------------------- execution trace


def record_trace(thread_id: str, node: str, event: str, data: Any = None, *,
                 duration_ms: float | None = None, tokens: int = 0, cost_usd: float = 0.0) -> None:
    with _LOCK:
        conn = connection()
        conn.execute(
            "INSERT INTO trace (thread_id, ts, node, event, data, duration_ms, tokens, cost_usd)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (thread_id, time.time(), node, event, masked_json(data), duration_ms, tokens, cost_usd),
        )
        conn.commit()


def get_trace(thread_id: str) -> list[dict[str, Any]]:
    rows = connection().execute(
        "SELECT * FROM trace WHERE thread_id=? ORDER BY id", (thread_id,)
    ).fetchall()
    out = []
    for row in rows:
        item = dict(row)
        item["data"] = json.loads(item.get("data") or "null")
        out.append(item)
    return out


def trace_stats(user_id: str) -> list[dict[str, Any]]:
    rows = connection().execute(
        "SELECT r.kind, r.status, r.thread_id, SUM(t.duration_ms) AS ms, SUM(t.tokens) AS tokens,"
        " SUM(t.cost_usd) AS cost FROM runs r LEFT JOIN trace t ON t.thread_id=r.thread_id"
        " WHERE r.user_id=? GROUP BY r.thread_id",
        (user_id,),
    ).fetchall()
    return [dict(r) for r in rows]


__all__ = [
    "checkpointer",
    "connection",
    "get_run",
    "get_trace",
    "list_runs",
    "mask_value",
    "new_thread_id",
    "record_trace",
    "reset_caches",
    "store",
    "trace_stats",
    "upsert_run",
]
