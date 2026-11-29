"""GigSim adapter: a local, durable marketplace simulator behind the marketplace port.

The real GigSim service from the starter kit was not available in this repository, so this
adapter simulates it from data/sample with SQLite state. It enforces the same contract the live
adapter must honour: idempotent writes, dry-run previews, Connects accounting, an append-only
audit log, a per-user rate limit, and a clear "unavailable" failure mode.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

from agent.marketplace_port import MarketplaceUnavailable, RateLimited
from agent.safety import masked_json
from agent.settings import ROOT, db_path, section

SAMPLE_DIR = ROOT / "data" / "sample"
_LOCK = threading.RLock()


def _load(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload if isinstance(payload, list) else [payload]


class GigSimMarketplaceAdapter:
    name = "gigsim"

    def __init__(self, data_dir: str | Path | None = None, db_file: str | Path | None = None):
        base = Path(data_dir) if data_dir is not None else SAMPLE_DIR
        self._jobs = _load(base / "jobs.json")
        self._history = {row.get("client_id"): row for row in _load(base / "client_history.json")}
        self._messages = _load(base / "messages.json")
        self._db_file = str(db_file or db_path())
        self._calls: dict[str, deque[float]] = defaultdict(deque)
        # Short read cache: repeated reads (inbox refreshes, detail pages) do not hit the
        # marketplace again, which keeps us well under its rate limit.
        self._cache: dict[tuple[Any, ...], tuple[float, Any]] = {}
        self._cache_ttl = float(cfg_ttl) if (cfg_ttl := section("marketplace").get("read_cache_seconds")) else 60.0
        cfg = section("marketplace")
        self._rpm = int(cfg.get("max_requests_per_minute", 20))
        self._starting_connects = int(cfg.get("starting_connects", 120))
        self._conn = sqlite3.connect(self._db_file, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS mp_proposals (
                idempotency_key TEXT PRIMARY KEY, user_id TEXT, job_id TEXT, payload TEXT,
                status TEXT, connects_spent INTEGER, created_at REAL, updated_at REAL);
            CREATE TABLE IF NOT EXISTS mp_messages (
                idempotency_key TEXT PRIMARY KEY, user_id TEXT, payload TEXT, created_at REAL);
            CREATE TABLE IF NOT EXISTS mp_connects (user_id TEXT PRIMARY KEY, balance INTEGER);
            CREATE TABLE IF NOT EXISTS mp_audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, user_id TEXT, tool TEXT,
                arguments TEXT, result TEXT, trace_id TEXT);
            CREATE TABLE IF NOT EXISTS mp_flags (key TEXT PRIMARY KEY, value TEXT);
            """
        )
        self._conn.commit()

    # ------------------------------------------------------------ plumbing

    def set_available(self, available: bool) -> None:
        """Simulate the marketplace (or its MCP server) going down / coming back."""
        with _LOCK:
            self._conn.execute(
                "INSERT OR REPLACE INTO mp_flags VALUES ('available', ?)", ("1" if available else "0",)
            )
            self._conn.commit()

    def _available(self) -> bool:
        row = self._conn.execute("SELECT value FROM mp_flags WHERE key='available'").fetchone()
        return row is None or row["value"] == "1"

    def _guard(self, user_id: str) -> None:
        if not self._available():
            raise MarketplaceUnavailable("GigSim marketplace is unavailable")
        now = time.monotonic()
        window = self._calls[user_id]
        while window and now - window[0] > 60:
            window.popleft()
        if len(window) >= self._rpm:
            raise RateLimited(f"Rate limit: {self._rpm} requests/minute per user")
        window.append(now)

    def _audit(self, user_id: str, tool: str, arguments: Any, result: Any,
               trace_id: str | None) -> None:
        with _LOCK:  # append-only: rows are never updated or deleted
            self._conn.execute(
                "INSERT INTO mp_audit (ts, user_id, tool, arguments, result, trace_id)"
                " VALUES (?,?,?,?,?,?)",
                (time.time(), user_id, tool, masked_json(arguments), masked_json(result), trace_id),
            )
            self._conn.commit()

    def audit_log(self, user_id: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
        query = "SELECT * FROM mp_audit"
        params: list[Any] = []
        if user_id:
            query += " WHERE user_id=?"
            params.append(user_id)
        query += " ORDER BY id DESC LIMIT ?"
        params.append(limit)
        rows = self._conn.execute(query, params).fetchall()
        return [
            {**dict(r), "arguments": json.loads(r["arguments"]), "result": json.loads(r["result"])}
            for r in rows
        ]

    def _cached_read(self, user_id: str, key: tuple[Any, ...], loader: Any) -> Any:
        if not self._available():  # an outage is never hidden by the cache
            raise MarketplaceUnavailable("GigSim marketplace is unavailable")
        hit = self._cache.get((user_id, *key))
        if hit and time.monotonic() - hit[0] < self._cache_ttl:
            return hit[1]
        self._guard(user_id)
        value = loader()
        self._cache[(user_id, *key)] = (time.monotonic(), value)
        return value

    def health(self) -> dict[str, Any]:
        return {"name": self.name, "available": self._available()}

    # ------------------------------------------------------------ read tools

    def search_jobs(self, query: str = "", limit: int = 20, *, user_id: str = "demo") -> list[dict[str, Any]]:
        def load() -> list[dict[str, Any]]:
            q = (query or "").lower().strip()
            jobs = [j for j in self._jobs if not q or q in json.dumps(j, ensure_ascii=False).lower()]
            return jobs[:limit]

        return self._cached_read(user_id, ("search_jobs", query, limit), load)

    def get_job(self, job_id: str, *, user_id: str = "demo") -> dict[str, Any]:
        def load() -> dict[str, Any] | None:
            return next((j for j in self._jobs if str(j.get("job_id")) == str(job_id)), None)

        job = self._cached_read(user_id, ("get_job", job_id), load)
        if job is None:
            raise KeyError(f"Unknown job_id: {job_id}")
        return job

    def get_client_history(self, client_id: str, *, user_id: str = "demo") -> dict[str, Any]:
        def load() -> dict[str, Any]:
            if client_id in self._history:
                return self._history[client_id]
            return {"client_id": client_id, "completed_projects": 0, "average_rating": 0.0,
                    "payment_verified": False, "notes": "No history found."}

        return self._cached_read(user_id, ("get_client_history", client_id), load)

    def get_connects_balance(self, *, user_id: str = "demo") -> dict[str, Any]:
        self._guard(user_id)
        return {"balance": self._balance(user_id), "currency": "connects", "source": self.name}

    def _balance(self, user_id: str) -> int:
        row = self._conn.execute("SELECT balance FROM mp_connects WHERE user_id=?", (user_id,)).fetchone()
        return int(row["balance"]) if row else self._starting_connects

    def list_messages(self, *, user_id: str = "demo") -> list[dict[str, Any]]:
        self._guard(user_id)
        sent = self._conn.execute(
            "SELECT payload, created_at FROM mp_messages WHERE user_id=? ORDER BY created_at",
            (user_id,),
        ).fetchall()
        outgoing = [{**json.loads(r["payload"]), "direction": "outgoing", "ts": r["created_at"]}
                    for r in sent]
        return [*self._messages, *outgoing]

    def list_proposals(self, *, user_id: str = "demo") -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM mp_proposals WHERE user_id=? ORDER BY created_at DESC", (user_id,)
        ).fetchall()
        return [{**dict(r), "payload": json.loads(r["payload"])} for r in rows]

    # ------------------------------------------------------------ write tools

    def _preview(self, payload: dict[str, Any], job: dict[str, Any] | None, user_id: str,
                 action: str) -> dict[str, Any]:
        cost = int((job or {}).get("connects_cost") or payload.get("connects_cost") or 0)
        balance = self._balance(user_id)
        return {
            "dry_run": True,
            "action": action,
            "would_send": {
                "job_id": payload.get("job_id"),
                "cover_letter": payload.get("cover_letter", ""),
                "bid_amount": payload.get("bid_amount"),
                "screening_answers": payload.get("screening_answers") or [],
            },
            "connects_cost": cost if action == "submit_proposal" else 0,
            "connects_balance_before": balance,
            "connects_balance_after": balance - (cost if action == "submit_proposal" else 0),
        }

    def create_proposal_draft(self, payload: dict[str, Any], idempotency_key: str, *,
                              dry_run: bool = True, user_id: str = "demo",
                              trace_id: str | None = None) -> dict[str, Any]:
        return self._write_proposal("create_proposal_draft", payload, idempotency_key,
                                    dry_run=dry_run, user_id=user_id, trace_id=trace_id)

    def submit_proposal(self, payload: dict[str, Any], idempotency_key: str, *,
                        dry_run: bool = False, user_id: str = "demo",
                        trace_id: str | None = None) -> dict[str, Any]:
        return self._write_proposal("submit_proposal", payload, idempotency_key,
                                    dry_run=dry_run, user_id=user_id, trace_id=trace_id)

    def _write_proposal(self, action: str, payload: dict[str, Any], idempotency_key: str, *,
                        dry_run: bool, user_id: str, trace_id: str | None) -> dict[str, Any]:
        if not idempotency_key:
            raise ValueError("idempotency_key is required for every write")
        self._guard(user_id)
        job = next((j for j in self._jobs if str(j.get("job_id")) == str(payload.get("job_id"))), None)
        preview = self._preview(payload, job, user_id, action)
        if dry_run:
            self._audit(user_id, f"{action}(dry_run)", payload, preview, trace_id)
            return preview
        with _LOCK:
            key = f"{action}:{idempotency_key}"
            existing = self._conn.execute(
                "SELECT * FROM mp_proposals WHERE idempotency_key=?", (key,)
            ).fetchone()
            if existing:  # retried call: return the original result, never charge twice
                result = {"status": existing["status"], "idempotency_key": idempotency_key,
                          "connects_spent": existing["connects_spent"], "replayed": True,
                          "job_id": existing["job_id"]}
                self._audit(user_id, action, payload, result, trace_id)
                return result
            cost = preview["connects_cost"]
            balance = self._balance(user_id)
            if cost > balance:
                raise ValueError(f"Not enough Connects: need {cost}, have {balance}")
            status = "submitted" if action == "submit_proposal" else "draft"
            now = time.time()
            self._conn.execute(
                "INSERT INTO mp_proposals VALUES (?,?,?,?,?,?,?,?)",
                (key, user_id, str(payload.get("job_id")), json.dumps(payload), status, cost, now, now),
            )
            self._conn.execute(
                "INSERT OR REPLACE INTO mp_connects VALUES (?, ?)", (user_id, balance - cost)
            )
            self._conn.commit()
        result = {"status": status, "idempotency_key": idempotency_key, "connects_spent": cost,
                  "connects_balance": balance - cost, "replayed": False,
                  "job_id": payload.get("job_id")}
        self._audit(user_id, action, payload, result, trace_id)
        return result

    def send_message(self, payload: dict[str, Any], idempotency_key: str, *,
                     dry_run: bool = False, user_id: str = "demo",
                     trace_id: str | None = None) -> dict[str, Any]:
        if not idempotency_key:
            raise ValueError("idempotency_key is required for every write")
        self._guard(user_id)
        if dry_run:
            preview = {"dry_run": True, "action": "send_message", "would_send": payload,
                       "connects_cost": 0}
            self._audit(user_id, "send_message(dry_run)", payload, preview, trace_id)
            return preview
        with _LOCK:
            existing = self._conn.execute(
                "SELECT * FROM mp_messages WHERE idempotency_key=?", (idempotency_key,)
            ).fetchone()
            if existing:
                result = {"status": "sent", "idempotency_key": idempotency_key, "replayed": True}
            else:
                self._conn.execute(
                    "INSERT INTO mp_messages VALUES (?,?,?,?)",
                    (idempotency_key, user_id, json.dumps(payload), time.time()),
                )
                self._conn.commit()
                result = {"status": "sent", "idempotency_key": idempotency_key, "replayed": False}
        self._audit(user_id, "send_message", payload, result, trace_id)
        return result

    def set_proposal_status(self, job_id: str, status: str, *, user_id: str = "demo") -> int:
        """Simulated marketplace event (viewed, replied, interview, hired, lost)."""
        with _LOCK:
            cur = self._conn.execute(
                "UPDATE mp_proposals SET status=?, updated_at=? WHERE job_id=? AND user_id=?",
                (status, time.time(), job_id, user_id),
            )
            self._conn.commit()
        return cur.rowcount
