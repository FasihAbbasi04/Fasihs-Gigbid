# MCP tool inventory

All agent capabilities are MCP tools with a schema, an owner and a test
(`tests/contract/test_mcp_servers.py`, with schema snapshots in `tests/contract/snapshots/`).
Agents see only the tools on their allowlist (`agent/mcp_client.py`).

## Own servers

| Tool | Server | Read/write | Annotations | Auth | Notes |
|---|---|---|---|---|---|
| `search_evidence(requirement, k, filters)` | portfolio | read | readOnly, idempotent, closed-world | none (stdio) / local HTTP | Returns type, source, date, outcome, score. Filters: type, outcome, freelancer, since. |
| `get_case_study(id)` | portfolio | read | readOnly, idempotent | as above | Error if the id does not exist. |
| `list_skills()` | portfolio | read | readOnly, idempotent | as above | |
| resource `portfolio://case/{id}` | portfolio | read | n/a | as above | Full case study JSON. |
| resource `portfolio://proposal/{id}` | portfolio | read | n/a | as above | Past proposal with outcome. |
| prompts `answer_screening_question`, `best_evidence_for_job`, `check_claim` | portfolio | n/a | n/a | as above | Prompt templates a freelancer can pick in Claude Desktop / Cursor. |
| `search_jobs(query, limit)` | marketplace | read | readOnly, idempotent, open-world | Bearer token on HTTP | Cached 60 s; rate-limited per user. |
| `get_job(job_id)` | marketplace | read | readOnly, idempotent, open-world | Bearer | |
| `get_client_history(client_id)` | marketplace | read | readOnly, idempotent, open-world | Bearer | |
| `get_connects_balance()` | marketplace | read | readOnly, idempotent, open-world | Bearer | |
| `list_messages()` | marketplace | read | readOnly, idempotent, open-world | Bearer | |
| `create_proposal_draft(proposal, idempotency_key, dry_run=true)` | marketplace | write | not readOnly, not destructive, idempotent | Bearer | Pydantic input (letter 50-5000 chars, bid > 0, key pattern). |
| `submit_proposal(proposal, idempotency_key, dry_run=true)` | marketplace | write (spends Connects) | **destructive**, idempotent | Bearer | Same key never charges twice; dry run returns exact payload and cost. |
| `send_message(message, idempotency_key, dry_run=true)` | marketplace | write | not destructive, idempotent | Bearer | |
| `free_slots(days)` | workspace | read | readOnly, idempotent | local | Local mock calendar (documented). |
| `create_interview_hold(day, slot, title)` | workspace | write | not destructive, not idempotent | local | Tentative hold only. |
| `create_email_draft(subject, body, to)` | workspace | write | not destructive | local | Never sends. |

Every marketplace write is appended to an audit log (user, tool, arguments, result, trace id)
with emails, phones and payment details masked (`mp_audit` table; `GET /api/admin/audit`).

## Third-party servers

| Server | Used for | Trust rationale | Status |
|---|---|---|---|
| Upwork official MCP (`https://mcp.upwork.com/mcp`) | Live marketplace through the same port (`mcp_servers/marketplace/adapters/upwork_live.py`) | Operated by the platform itself; every write is a draft the user confirms on Upwork, so a bug in GigBid cannot submit anything. | Adapter written, OAuth token store encrypted; **not tested against a live account**. |
| GitHub MCP (`https://api.githubcopilot.com/mcp/`) | Ingesting the freelancer's repos into the portfolio | Official GitHub server, read scope only, the user's own token. | Configured in `agent/mcp_client.py` when `GITHUB_TOKEN` is set; ingestion pipeline not built yet. |

## Running the servers

```powershell
python -m mcp_servers.portfolio.server            # stdio (Claude Desktop, Cursor, Inspector)
python -m mcp_servers.portfolio.server --http     # http://127.0.0.1:8101/mcp
python -m mcp_servers.marketplace.server --http   # needs MCP_MARKETPLACE_TOKEN
npx @modelcontextprotocol/inspector python -m mcp_servers.portfolio.server
```
