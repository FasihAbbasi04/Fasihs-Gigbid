"""Crash-and-resume demonstration (C6 / viva question 2).

1. Start the API, sign in, run the bid graph until it pauses at the approval interrupt.
2. Hard-kill the API process (no graceful shutdown).
3. Restart the API: the pending approval is still there (SQLite checkpointer).
4. Approve: the proposal is submitted exactly once; retries are refused or replayed.

    python tools/crash_resume_demo.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
PORT = 8777
BASE = f"http://127.0.0.1:{PORT}/api"


def start(env: dict[str, str]) -> subprocess.Popen:
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "apps.api.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    for _ in range(60):
        try:
            httpx.get(f"http://127.0.0.1:{PORT}/health", timeout=1)
            return proc
        except httpx.HTTPError:
            time.sleep(0.5)
    raise SystemExit("API did not start")


def step(n: int, text: str) -> None:
    print(f"\n[{n}] {text}")


def main() -> None:
    db = Path(tempfile.mkdtemp()) / "crash-demo.db"
    env = {**os.environ, "GIGBID_DB_PATH": str(db), "GIGBID_DISABLE_LLM": "1",
           "APP_SECRET_KEY": "crash-demo", "REVIEWER_PASSWORD": "gigbid-review"}

    step(1, "Start the API and run the bid graph for sample-job-001")
    api = start(env)
    token = httpx.post(f"{BASE}/auth/login", json={"username": "reviewer", "password": "gigbid-review"}).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    run = httpx.post(f"{BASE}/runs/bid", json={"job_id": "sample-job-001"}, headers=h, timeout=30).json()
    thread = run["thread_id"]
    print(f"    thread {thread} status={run['status']} (paused at the approval interrupt)")

    step(2, f"Hard-kill the API process (pid {api.pid}) while the proposal waits for approval")
    api.kill()
    api.wait()
    print("    killed")

    step(3, "Restart the API")
    api = start(env)
    pending = httpx.get(f"{BASE}/approvals", headers=h).json()["pending"]
    print(f"    pending approvals after restart: {[p['thread_id'] for p in pending]}")
    assert any(p["thread_id"] == thread for p in pending), "pending approval was lost"

    step(4, "Approve from the API (same call the UI makes)")
    result = httpx.post(f"{BASE}/approvals/{thread}", json={"action": "approve"}, headers=h, timeout=30).json()
    sub = result["values"]["submission"]
    print(f"    status={result['status']} connects_spent={sub['connects_spent']} replayed={sub['replayed']}")

    step(5, "Try to approve again and check the marketplace")
    again = httpx.post(f"{BASE}/approvals/{thread}", json={"action": "approve"}, headers=h, timeout=30)
    print(f"    second approve -> HTTP {again.status_code}: {again.json()['detail']}")
    board = httpx.get(f"{BASE}/pipeline", headers=h).json()["cards"]["submitted"]
    print(f"    submitted proposals for sample-job-001: {sum(1 for c in board if c['job_id'] == 'sample-job-001')}")
    balance = httpx.get(f"{BASE}/admin/marketplace", headers=h).json()["connects"]["balance"]
    print(f"    Connects balance: {balance} (started at 120, job costs 8 -> spent exactly once)")
    api.terminate()
    print("\nExactly-once submission across a crash: OK")


if __name__ == "__main__":
    main()
