"""Run the Playwright suite against a fresh API server, then stop the server.

Used instead of Playwright's managed webServer because that hangs for minutes on Windows
while stopping uvicorn. Usage (from the repo root or apps/web):  python tools/run_e2e.py
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "apps" / "web"
PORT = 8765


def main() -> int:
    db = Path(tempfile.mkdtemp()) / "e2e.db"
    env = {**os.environ, "GIGBID_DB_PATH": str(db), "GIGBID_DISABLE_LLM": "1", "APP_SECRET_KEY": "e2e",
           "REVIEWER_PASSWORD": "gigbid-review"}
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "apps.api.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=1)
                break
            except OSError:
                time.sleep(0.5)
        else:
            print("API server did not start", file=sys.stderr)
            return 1
        npx = shutil.which("npx") or shutil.which("npx.cmd") or "npx"
        return subprocess.call([npx, "playwright", "test", *sys.argv[1:]], cwd=WEB,
                               env={**os.environ, "PW_REUSE": "1"})
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()


if __name__ == "__main__":
    raise SystemExit(main())
