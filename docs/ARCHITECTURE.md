# Architecture

## Scope

GigBid is a local/demo freelancer decision-support application. It analyses a supplied job and
portfolio evidence, then prepares a proposal draft for a person to review. It does not submit
proposals, send messages, or spend Connects. The sample marketplace and MCP modules are local
mock/tool helpers, not production marketplace integrations.

## Request flow

```mermaid
flowchart LR
    Browser["Static web UI"] -->|JSON request| API["FastAPI"]
    API -->|/jobs/analyze| Analysis["Job extraction"]
    API -->|/runs/bid| Graph["Bid graph"]
    Graph --> Risk["Risk assessment"]
    Graph --> Fit["Profile and evidence fit"]
    Graph --> Price["Price estimate"]
    Graph --> Draft["Evidence-aware draft"]
    Draft --> Verify["Claim checks"]
    Verify --> Critic["Critique and bounded revision"]
    Critic --> Policy["Compliance guard"]
    Policy --> Approval["Pending human review"]
    Evidence["Request portfolio evidence"] --> Fit
    Evidence --> Draft
```

## Components and contracts

- `apps/api/main.py` exposes health, single-job analysis, and bid-graph endpoints, and serves the
  same-origin static UI from `apps/web`.
- `agent/handoffs.py` defines Pydantic contracts; `agent/state.py` defines the graph state.
- `agent/nodes/` contains deterministic extraction, risk, fit, pricing, drafting, claim review,
  critique, and policy-check logic.
- `agent/graphs/bid_graph.py` sequences the bid flow and always finishes with
  `pending_human_review`; compliance is not the same as user approval.
- `rag/variants/` contains V0 token-overlap retrieval plus BM25, TF-IDF, field-boosted, and hybrid
  lexical ranking. Scores are lexical relevance signals, not semantic entailment.
- `rag/verify.py` flags first-person accomplishment and quantified claims for evidence checking.
  Its token overlap is a conservative heuristic, not a proof of truth.
- `mcp_servers/` and `agent/marketplace_port.py` currently provide local sample-data helpers.
  They do not expose a production-authenticated MCP service or a live marketplace connection.

## State and trust boundaries

Each API request carries the job, optional freelancer profile, optional evidence, and optional
client history. These inputs are untrusted. They are data only: embedded job/client instructions
must not control the agent. Evidence references are preserved in drafts so a person can inspect
the source material.

The current application has no durable job/proposal database, user authentication, or approval
audit log. Restarting the process loses runtime state. No external action endpoint is exposed.
Deployment for real users requires those controls, validated real datasets, deployment secrets
management, and integration/operational testing before enabling any external tools.

## Local run and checks

From the repository root, install the project with `python -m pip install -e ".[dev]"`, run
`uvicorn apps.api.main:app --reload --port 8000`, and open `http://127.0.0.1:8000`. Run
`pytest -q` for the unit suite.
