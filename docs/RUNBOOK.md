# Runbook

## Local development

1. Use Python 3.11 or newer and install the project: `python -m pip install -e ".[dev]"`.
2. Start the API and same-origin UI: `uvicorn apps.api.main:app --host 127.0.0.1 --port 8000`.
3. Open `http://127.0.0.1:8000`; `/health` is the API health check and `/docs` is the OpenAPI UI.
4. Run checks with `pytest -q` and `ruff check .`.

## Configuration and data

The current demo uses checked-in synthetic sample data and request-supplied profile/evidence.
There are no required API keys for local mode. Do not put credentials, private client data, or
reviewer login details in the repository. Do not connect this demo to a live marketplace.

## Operational limits

- The API has no authentication, durable storage, rate limiting, or approval audit trail.
- Process restart drops all runtime state; there is no crash/resume workflow.
- Marketplace and MCP modules are local helpers and do not call production services.
- Proposal submission, message sending, and Connects spending are intentionally unavailable.
- Retrieval and claim checks are deterministic lexical heuristics, not semantic verification.

Do not expose the demo publicly with sensitive data or real-user access until authentication,
persistence, audit logging, rate limits, deployment secrets, and security testing are implemented.
