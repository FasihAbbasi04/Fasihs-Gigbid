# GigBid - Technical Write-up

**Project:** GigBid freelancer decision-support demo  
**Repository:** [Fasihs-Gigbid](https://github.com/FasihAbbasi04/Fasihs-Gigbid)  
**Status:** Local/demo implementation; public deployment and production integrations are not present.

## Problem and scope

Freelancers often need to assess a job, find relevant portfolio evidence, estimate a price, and draft a response without making unsupported claims. GigBid combines those steps into a decision-support flow. Its output is a draft for a person to review. It does not submit proposals, send messages, or spend marketplace credits.

## Architecture

The browser UI sends JSON requests to a same-origin FastAPI service. The service offers job analysis and a bid workflow. The bid graph sequences risk assessment, profile/evidence fit, price estimation, proposal drafting, claim checks, critique/revision, and policy review. It ends in `pending_human_review`. The API also exposes `/health` and OpenAPI documentation at `/docs`.

The code is organized into `apps/api` and `apps/web` for the application, `agent` for typed handoffs and workflow logic, `rag` for retrieval and claim checking, `mcp_servers` for local tool helpers, `worker` for background-work scaffolding, and `data/sample` for illustrative data. The architecture diagram and implementation details are in `docs/ARCHITECTURE.md`.

## Retrieval and evidence

The baseline retriever uses token overlap. Additional lexical variants include BM25, TF-IDF, field boosts, and hybrid lexical ranking. These produce relevance signals, not proof that a passage supports a claim. Evidence IDs are carried into proposal drafts so a reviewer can inspect the source. A conservative heuristic flags first-person accomplishment and quantified statements for evidence checking.

## Trust and safety

Job descriptions, user profiles, client history, and portfolio text are treated as untrusted data. They must not override system instructions. A compliance check and human-review state sit before any external action; in this demo there are no external action endpoints. The portfolio MCP module is a local helper reading checked-in sample JSON. It is not a published, authenticated remote MCP service.

## Data and evaluation

Checked-in examples are synthetic and small. No validated real-world dataset or completed comparative retrieval benchmark is included. The evaluation runner is a deterministic starter baseline that counts warning signals in the sample jobs; it explicitly calls for a richer evaluation set. No measured retrieval quality, client-reply improvement, or multi-agent comparison is claimed here. A submission-ready study should define labeled relevance judgments and safety cases, compare retrieval variants using fixed queries, measure claim support, and publish reproducible results.

## Local operation

Requires Python 3.11 or newer. From the repository root:

```powershell
python -m pip install -e ".[dev]"
uvicorn apps.api.main:app --reload --host 127.0.0.1 --port 8000
```

Visit `http://127.0.0.1:8000`, with API docs at `/docs` and health at `/health`. The setup is local only; there is no deployed application URL yet.

## Limitations and next steps

The service has no authentication, durable database, approval audit trail, rate limiting, or production marketplace connection. Runtime state is lost on restart. Before real users or public deployment, add authentication and authorization, persistence, audit events, secrets management, operational monitoring, validated data, and security/integration testing. Publish the portfolio MCP server through a chosen host with appropriate read-only access controls. Complete a measured evaluation and record a real screen demo before submitting public links.
