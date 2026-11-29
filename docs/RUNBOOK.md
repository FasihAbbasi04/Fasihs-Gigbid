# Runbook

## Local (tested path, Windows/macOS/Linux)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1           # macOS/Linux: source .venv/bin/activate
python -m pip install -e ".[dev]"
cd apps/web; npm install; npm run build; cd ../..
uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 and sign in as `reviewer` / the `REVIEWER_PASSWORD` (default
`gigbid-review` when unset; set a real one in any shared deployment). API docs: `/api/docs`.

| Task | Command |
|---|---|
| Python tests (unit, integration, MCP contract) | `pytest -q` |
| Lint | `ruff check .` and `cd apps/web && npm run typecheck` |
| Playwright end-to-end | `python tools/run_e2e.py` |
| Evaluation + results table + gates | `python -m evals.runners.run_all` |
| One scouting pass | `python -m worker.scout --once --force` |
| Crash-and-resume demonstration | `python tools/crash_resume_demo.py` |
| Regenerate the TypeScript API client | `cd apps/web && npm run gen:api` |
| Web dev server with hot reload | `cd apps/web && npm run dev` (proxies `/api` to :8000) |

## Configuration

Everything that encodes a rule lives in `agent/config.yaml`, not in code: thresholds, budgets,
risk patterns and weights, compliance blocking flags, banned phrases, memory promotion,
retrieval variant, per-node models. Secrets only come from environment variables (`.env`,
never committed; see `.env.example`).

To turn on LLM nodes: set `LLM_API_KEY` (and optionally `MODEL_PROFILE`, `LLM_BASE_URL`).
For Ollama: `MODEL_PROFILE=local`, `LLM_BASE_URL=http://localhost:11434/v1`.

## Storage

One SQLite file at `data/processed/gigbid.db` (git-ignored) holds checkpoints, memory, runs,
trace, users, marketplace simulator state and the audit log. Delete it to reset the demo.
Postgres checkpointer: `pip install -e ".[postgres]"`, set `DATABASE_URL` and
`GIGBID_USE_POSTGRES=1`.

## Scheduling and politeness

- GigSim saved searches default to every 6 hours per search.
- Live mode: at most one search per user per hour (`LIVE_MIN_SEARCH_INTERVAL_S=3600`), enforced
  in the Upwork adapter as well as the schedule. Rationale: new jobs matter on an hours scale,
  and anything more frequent looks like scraping. No scraping, browser automation or cookies.
- Marketplace reads are cached for 60 s and limited to `marketplace.max_requests_per_minute`
  per user; when the limit is hit the UI shows the degraded banner instead of hammering the API.

## Degraded mode

Settings → Connected accounts → **Simulate outage** (or `POST /api/admin/marketplace
{"available": false}`). The UI shows a red banner, the inbox explains the outage, and an
approved proposal waits in `marketplace_unavailable` until **Retry now** succeeds. Submission
uses the thread id as idempotency key, so a retry never submits twice.

## Operational limits (be honest in the demo)

- Docker images and compose file are written but were not run in the development environment.
- The Upwork live adapter and GitHub ingestion were not exercised against real accounts.
- No hosted deployment or public URL exists yet.
- Without an LLM key, the Writer, Critic and Liaison are deterministic templates/rules.
