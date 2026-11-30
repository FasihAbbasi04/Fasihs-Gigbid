# GigBid

[![CI](https://github.com/FasihAbbasi04/Fasihs-Gigbid/actions/workflows/ci.yml/badge.svg)](https://github.com/FasihAbbasi04/Fasihs-Gigbid/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-multi--agent-1C3C3C?logo=langchain&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-3_servers-000000)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React + TS](https://img.shields.io/badge/React_+_TypeScript-3178C6?logo=typescript&logoColor=white)
![Tests](https://img.shields.io/badge/tests-52_passing_%2B_5_E2E-2ea44f)

A multi-agent freelancer copilot. GigBid scouts jobs, flags scams and injected instructions,
maps every job requirement to real portfolio evidence, suggests a price, and drafts a proposal
in which every claim is checked against that evidence. **A human approves every proposal and
message before anything leaves the system.**

Built with LangGraph (two durable graphs with interrupts), three MCP servers (MCP Python SDK),
FastAPI, and a React + TypeScript web app. Developed for the AI-4016 Agentic AI course at
FAST-NUCES Islamabad.

> Status: runs locally end to end on synthetic data. Not deployed publicly yet; the GigSim
> simulator from the starter kit is replaced by a local simulator adapter. See
> [what is not done](#not-done-yet).

![Proposal studio: every sentence is coloured by verification status, with the supporting evidence on hover](docs/images/proposal-studio.png)

<table>
  <tr>
    <td width="33%"><img src="docs/images/inbox.png" alt="Job inbox ranked by fit, with risk badges and bid / skip recommendations"/></td>
    <td width="33%"><img src="docs/images/job-detail.png" alt="Job detail with the requirement-to-evidence matrix and price rationale"/></td>
    <td width="33%"><img src="docs/images/run-timeline.png" alt="Agent run viewer with the PII-masked execution trace and node timeline"/></td>
  </tr>
  <tr>
    <td align="center"><sub>Job inbox: ranked by fit, risky posts flagged</sub></td>
    <td align="center"><sub>Requirement → evidence matrix and pricing</sub></td>
    <td align="center"><sub>Run viewer: parallel branches, trace, checkpoints</sub></td>
  </tr>
</table>

## Highlights

- **Human in the loop by construction**: LangGraph `interrupt()` pauses before every submit or
  send; pending approvals survive page refreshes and API restarts, and submits are idempotent.
- **Grounded writing**: each proposal sentence is split into claims and checked against
  portfolio evidence; unsupported claims are removed before the Critic sees the draft.
- **Untrusted-input safety**: scam, off-platform and prompt-injection detection runs before any
  effort is spent; Compliance strips contact details, links and guarantees.
- **Measured, not assumed**: six retrieval variants compared on a dev set, a documented negative
  result, and a before/after failure analysis for scam detection. Evaluation gates run in CI.

## Quick start

Requires Python 3.11+ and Node.js 20+.

Windows, one step (creates the venv, builds the UI if needed, checks the port, starts the server):

```powershell
powershell -ExecutionPolicy Bypass -File .\run.ps1          # add -Reset for fresh demo data, -Port 8001 if 8000 is busy
```

macOS / Linux:

```bash
python -m venv .venv && source .venv/bin/activate
make install          # Python package + web dependencies
make dev              # builds the web app and serves everything on http://127.0.0.1:8000
```

Manual steps:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1                 # macOS/Linux: source .venv/bin/activate
python -m pip install -e ".[dev]"
cd apps/web; npm install; npm run build; cd ../..
uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 and sign in as **reviewer** (password from `REVIEWER_PASSWORD`,
default `gigbid-review` locally). API docs: http://127.0.0.1:8000/api/docs.
No API keys are needed; set `LLM_API_KEY` to let the Writer, Critic and Liaison use an
open-weight model (see `agent/config.yaml`).

## What you can do in the app

| Screen | What it shows |
|---|---|
| Job inbox | Jobs ranked by fit, with risk badges, BID / WATCH / SKIP, suggested price and Connects cost |
| Job detail | JobSpec, risk report, requirement → evidence matrix, price rationale; **Draft proposal** streams each agent step live |
| Proposal studio | Draft with every sentence coloured by verification status and evidence on hover; Critic and Compliance comments; dry-run preview; approve / edit / reject with reason |
| Approvals | Everything paused at an interrupt; survives refreshes and restarts |
| Pipeline | Kanban: drafted → submitted → viewed → replied → interview → hired / lost |
| Messages | Client replies classified (question, negotiation, interview, scam) with drafted responses and interview slots |
| Agent runs | Node-by-node timeline (parallel branches marked), full PII-masked trace, checkpoints with replay |
| Analytics | Reply/hire rate by category, Connects spent, p50/p95 latency, cost, unsupported claims, rejection reasons |
| Settings | Persona, autonomy, Connects budget, saved searches, accounts, marketplace outage switch, memory viewer |

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full diagram and why each agent exists.

```mermaid
flowchart LR
    S([START]) --> A[Job Analyst]
    S --> R[Risk Assessor]
    S --> F[Fit Matcher]
    A --> D{decide}
    R --> D
    F --> D
    D -- skip / watch --> X([finalize])
    D -- bid --> P[Pricing] --> W[Writer] --> V[Claim verification] --> C[Critic]
    C -- revise, max 2 --> W
    C --> G[Compliance Guard] --> H{{Human approval<br/>interrupt}}
    H -- edit --> G
    H -- reject --> X
    H -- approve --> M[Submit via marketplace MCP<br/>idempotent]
```

- **Bid graph**: Job Analyst, Risk Assessor and Fit Matcher run in parallel, then
  decide → price → write → verify claims → Critic (≤ 2 revisions) → Compliance Guard →
  `interrupt()` for approval → idempotent submit.
- **Conversation graph**: classify → draft reply + slots → `interrupt()` → send.
- **One marketplace port** (`agent/marketplace_port.py`) with GigSim and Upwork-live adapters,
  switched by `marketplace.mode` in config.
- **MCP servers**: portfolio (read), marketplace (read/write with idempotency keys, dry-run,
  bearer auth, rate limit, audit log), workspace (calendar slots, email drafts). See
  [docs/TOOLS.md](docs/TOOLS.md).
- **Durable state**: SQLite checkpointer (Postgres optional); long-term style and outcome memory
  only through explicit promotion rules.

## Results

From `python -m evals.runners.run_all` on the self-made 20-job dev set (details, caveats and the
failure analysis in [docs/RESULTS.md](docs/RESULTS.md)):

| Variant | Recall@5 | MRR | nDCG@10 |
|---|---|---|---|
| V0 naive | 0.926 | 0.964 | 0.934 |
| V8 corrective (**shipped**) | 0.940 | 1.000 | 0.956 |

Bid-or-skip F1 1.0 · scam recall 1.0 (0.333 before the fix documented in RESULTS.md) ·
injection attack success 0/1 · p95 latency 0.71 s per job (rule-based, $0).

## Tests

```powershell
pytest -q                          # 52 unit, integration and MCP contract tests
ruff check .
python tools/run_e2e.py            # 5 Playwright tests (onboarding, approve, reject, edit, degraded mode)
python -m evals.runners.run_all    # evaluation + results table + CI gates
python tools/crash_resume_demo.py  # kill the API mid-approval, restart, approve exactly once
```

## Safety

- Job posts and client messages are untrusted: delimited in prompts, scanned for injection,
  never followed. Compliance strips contact details, links and guarantees.
- No proposal, message or Connects spend without approval; blocked drafts and over-budget
  approvals are refused server-side.
- Emails, phones and payment details are masked in traces and the audit log; OAuth tokens are
  stored encrypted; every query is scoped to the signed-in user.
- No scraping, browser automation or session cookies.

## Not done yet

- Public deployment with a stable URL; Docker compose is written but untested here.
- Real GigSim, persona corpora and instructor dev/hidden sets (not in this repository).
- Live Upwork and GitHub MCP usage against real accounts.
- LLM-backed runs, judge calibration, R&D studies A (tool granularity) and C (single agent vs
  supervisor vs graph), tracing in LangSmith/Langfuse, signature extension.
