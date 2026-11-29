"""Scheduled scouting worker (E1).

Runs every user's saved searches on their schedule, de-duplicates jobs, and starts one bid-graph
thread per new job, outside any web request. Processing is idempotent: a (user, job) pair is
claimed in SQLite before work starts, so a worker restart never double-analyses a job, and
submission is already exactly-once through the approval interrupt + idempotency key.

    python -m worker.scout --once        # one pass (cron / CI / demo)
    python -m worker.scout               # loop forever, waking every 60 s

Live mode uses a conservative interval (see docs/RUNBOOK.md): never more often than
LIVE_MIN_SEARCH_INTERVAL_S per user, enforced again inside the Upwork adapter.
"""

from __future__ import annotations

import argparse
import logging
import time
from typing import Any

from agent.marketplace_port import MarketplaceUnavailable, get_marketplace
from agent.nodes.scout import deduplicate_jobs
from agent.persistence import connection
from apps.api.auth.service import get_settings

log = logging.getLogger("gigbid.worker")


def _init() -> None:
    conn = connection()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS worker_seen (
            user_id TEXT, job_id TEXT, thread_id TEXT, claimed_at REAL,
            PRIMARY KEY (user_id, job_id));
        CREATE TABLE IF NOT EXISTS worker_schedule (
            user_id TEXT, query TEXT, last_run REAL, PRIMARY KEY (user_id, query));
        """
    )
    conn.commit()


def _claim(user_id: str, job_id: str) -> bool:
    """Atomically claim a job for processing; False if it was already processed."""
    conn = connection()
    cur = conn.execute("INSERT OR IGNORE INTO worker_seen VALUES (?,?,?,?)",
                       (user_id, job_id, None, time.time()))
    conn.commit()
    return cur.rowcount == 1


def _due(user_id: str, query: str, every_hours: float) -> bool:
    row = connection().execute("SELECT last_run FROM worker_schedule WHERE user_id=? AND query=?",
                               (user_id, query)).fetchone()
    return row is None or time.time() - float(row["last_run"]) >= every_hours * 3600


def _mark_run(user_id: str, query: str) -> None:
    connection().execute("INSERT OR REPLACE INTO worker_schedule VALUES (?,?,?)",
                         (user_id, query, time.time()))
    connection().commit()


def users() -> list[str]:
    _init()
    rows = connection().execute("SELECT username FROM users").fetchall()
    return [r["username"] for r in rows]


def scout_user(user_id: str, *, force: bool = False) -> dict[str, Any]:
    """One scouting pass for one user. Returns what happened, for logs and tests."""
    from apps.api.routers.jobs import quick_analysis
    from apps.api.services import start_bid

    _init()
    settings = get_settings(user_id)
    report: dict[str, Any] = {"user": user_id, "searched": [], "new": [], "started": [], "skipped": []}
    found: list[dict[str, Any]] = []
    for search in settings.get("saved_searches") or []:
        query = str(search.get("query") or "")
        if not force and not _due(user_id, query, float(search.get("every_hours") or 6)):
            continue
        try:
            found += get_marketplace().search_jobs(query, limit=20, user_id=user_id)
        except MarketplaceUnavailable as error:
            log.warning("marketplace unavailable for %s: %s; will retry next tick", user_id, error)
            report["error"] = str(error)
            return report
        report["searched"].append(query)
        _mark_run(user_id, query)
    for job in deduplicate_jobs(found):
        job_id = str(job.get("job_id"))
        if not _claim(user_id, job_id):
            continue  # already processed: restart-safe, never analysed twice
        report["new"].append(job_id)
        analysis = quick_analysis(job, user_id)
        if analysis["decision"] == "skip" and settings.get("autonomy") == "auto_skip_low_fit":
            report["skipped"].append(job_id)
            continue
        if analysis["decision"] == "bid":
            run = start_bid(job, user_id)  # pauses at the approval interrupt; never sends
            connection().execute("UPDATE worker_seen SET thread_id=? WHERE user_id=? AND job_id=?",
                                 (run["thread_id"], user_id, job_id))
            connection().commit()
            report["started"].append(run["thread_id"])
    return report


def run_once(force: bool = False) -> list[dict[str, Any]]:
    return [scout_user(u, force=force) for u in users()]


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--force", action="store_true", help="ignore schedules")
    args = parser.parse_args()
    if args.once:
        for report in run_once(args.force):
            log.info("%s", report)
        return
    while True:
        for report in run_once():
            if report["searched"]:
                log.info("%s", report)
        time.sleep(60)


if __name__ == "__main__":
    main()
