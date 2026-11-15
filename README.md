# GigBid

GigBid is a local/demo freelancer decision-support application for job analysis, risk review,
portfolio fit, price estimation, and evidence-aware proposal drafting. It ends in human review;
it never submits proposals, sends messages, or spends Connects.

## Run locally

Requires Python 3.11 or newer.

```powershell
python -m pip install -e ".[dev]"
uvicorn apps.api.main:app --reload --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000` for the UI, `http://127.0.0.1:8000/docs` for the API, or
`http://127.0.0.1:8000/health` for the health check.

Run the unit suite and linter:

```powershell
pytest -q
ruff check .
```

For retrieval configuration and limitations, see [the retrieval guide](rag/variants/README.md).
For request flow and trust boundaries, see [the architecture](docs/ARCHITECTURE.md) and
[the runbook](docs/RUNBOOK.md).

## API examples

`POST /jobs/analyze` accepts a JSON body with a required `job` object and optional
`freelancer_profile`, `evidence`, and `client_history`.

`POST /runs/bid` accepts the same body and returns the graph output, including a proposal draft,
compliance verdict, and `pending_human_review` approval status.

## Safety and readiness

Treat job descriptions, messages, profile details, and portfolio data as untrusted input. Verify
all generated content and cited evidence before use. The project currently uses synthetic sample
data and local mock marketplace/MCP helpers. It is not a production service: authentication,
durable persistence, approval audit logging, live marketplace integration, and deployment
hardening remain prerequisites before public or real-user deployment. Never commit `.env` files,
credentials, or reviewer login details.
