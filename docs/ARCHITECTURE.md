# Architecture

```
 Browser (React + TS, apps/web)                       Worker (worker/scout.py)
   │  REST + SSE  /api/*                                │ saved searches on a schedule
   ▼                                                    ▼
 FastAPI (apps/api) ── auth, routers, SSE bridge ──► LangGraph threads (agent/graphs)
   │                                                    │
   │        ┌───────────── bid graph (one thread per job) ─────────────┐
   │        │ START ┬ Job Analyst ─┐                                     │
   │        │       ├ Risk Assessor┼─► decide ─► Pricing ─► Writer ─► verify ─► Critic ─┐
   │        │       └ Fit Matcher ─┘     │skip/watch          ▲  (≤2 revisions) ◄───────┤
   │        │                            ▼                     │                        ▼
   │        │                         finalize              Compliance ◄── edit ── APPROVAL (interrupt)
   │        │                                                                 │ approve
   │        │                                                                 ▼
   │        │                                              submit (idempotent; waits if marketplace down)
   │        └────────────────────────────────────────────────────────────────┘
   │        conversation graph (one thread per client conversation):
   │          classify ─► draft reply (+ interview slots) ─► APPROVAL (interrupt) ─► send
   ▼
 Stores (SQLite locally; Postgres checkpointer optional)
   checkpoints (LangGraph) · long-term memory (LangGraph store: style + outcome)
   runs + execution trace (PII-masked) · marketplace audit log · users/settings
   │
 Marketplace port (agent/marketplace_port.py) ─┬─ GigSim adapter (local simulator)
                                               └─ Upwork live adapter (official MCP server)
 MCP servers: portfolio (read) · marketplace (read/write) · workspace (calendar, email drafts)
```

## Why each agent exists

| Agent | Why it is separate | Implementation |
|---|---|---|
| Scout | Runs on a schedule, outside web requests; de-duplicates and claims jobs idempotently. | `worker/scout.py` |
| Job Analyst | Turns untrusted text into a typed `JobSpec` everything else depends on. | `agent/nodes/analyst.py` |
| Risk Assessor | Scam, free-work, off-platform and injection signals must be judged before any effort is spent. Patterns and weights live in config. | `agent/nodes/risk_assessor.py` (+ optional small-model second opinion) |
| Fit Matcher | Maps every requirement to portfolio evidence (requirement → evidence matrix) using the retrieval variant chosen by evaluation. | `agent/nodes/fit_matcher.py`, `rag/variants/variants.py` |
| Decision | Bid / watch / skip from configured thresholds; policy red flags force a skip. | `bid_graph.decide` |
| Pricing Strategist | Bid from budget, fit and risk; decides whether the Connects cost is worth it. | `agent/nodes/pricing.py` |
| Proposal Writer | Drafts with citations; follows promoted style rules. LLM when configured, template otherwise. | `agent/nodes/writer.py`, `agent/prompts/writer.md` |
| Claim verification | Splits the draft into claims and removes unsupported ones before the Critic sees it. | `rag/verify.py` |
| Critic | Grounding, personalisation and length; sends back at most `max_revisions` times. | `agent/nodes/critic.py` |
| Compliance Guard | Enforces the policy pack; strips contact details, links, guarantees; blocks on red flags. | `agent/nodes/compliance.py` |
| Client Liaison | Classifies client replies (question, negotiation, interview, scam) and drafts responses with slots. | `agent/nodes/client_liaison.py`, `agent/graphs/conversation_graph.py` |

The three analysis branches run in parallel from `START` and join at `decide`. All hand-offs
are Pydantic models in `agent/handoffs.py` (`JobSpec`, `RiskReport`, `FitReport`, `BidDecision`,
`PriceQuote`, `ProposalDraft`, `Critique`, `ComplianceVerdict`, `ApprovalDecision`).

## State, trace and memory are kept apart

- **State** (`agent/state.py`): what this job or conversation needs now. Fields written by
  more than one step (critique history, approval history, steps, tokens, errors) use reducers.
- **Execution trace** (`trace` table): every node's start, end, output, duration, tokens and cost,
  PII-masked. Shown in the run viewer. Never fed into memory.
- **Long-term memory** (LangGraph store): only knowledge promoted by
  `agent/memory/promotion_rules.py`:
  - *style memory*: a style signal from a user edit is promoted after it is seen in
    `memory.style_promotion_threshold` separate threads;
  - *outcome memory*: per job category, only outcomes confirmed by the user or the marketplace.
  Users can view and delete memory in Settings.

## Human in the loop

`approval` calls `interrupt()` with the draft, the evidence behind every claim, the risk report,
the price rationale, the compliance verdict and a marketplace `dry_run` preview. The API resumes
the thread with `Command(resume=...)`:

- **approve**: refused server-side if Compliance blocked the draft or the weekly Connects
  budget would be exceeded; otherwise `submit` runs with the thread id as idempotency key.
- **edit**: the edit is diffed, observed for style memory and sent back through Compliance,
  then waits for approval again.
- **reject**: requires a reason, which is recorded in the trace and analytics.

Because checkpoints are durable, a pending approval survives page refreshes and API restarts
(`tools/crash_resume_demo.py`). Any run can be replayed from any checkpoint in the run viewer.

## Budgets and failure handling

- Step budget = LangGraph `recursion_limit` (`budgets.max_graph_steps`); token budget checked in
  routing (`budgets.max_tokens_per_job`). Exceeding either moves the run to `needs_attention`.
- Per-node retry policy (2 attempts, backoff); LLM calls have timeouts, retries and a fallback model.
- Marketplace outage or rate limit raises `MarketplaceUnavailable`: reads show a degraded banner;
  an approved submission waits at a second interrupt and is retried (idempotently) later.

## Model routing

`agent/config.yaml` has `open` (hosted open-weight via an OpenAI-compatible API), `local`
(Ollama) and `paid` profiles, with a model per node. Without `LLM_API_KEY` every node runs its
deterministic fallback, which is how the evaluation numbers in `docs/RESULTS.md` were produced.
