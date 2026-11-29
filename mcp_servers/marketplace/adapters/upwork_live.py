"""Live Upwork adapter behind the same marketplace port (A4).

Talks to Upwork's official MCP server over Streamable HTTP with the user's OAuth 2.1 access
token (stored encrypted, see token_store.py). The graph cannot tell this adapter from GigSim.

Rules enforced here, as the assignment and Upwork's automation policy require:
- reads are throttled (no more than one search per LIVE_MIN_SEARCH_INTERVAL_S per user);
- proposals and messages are only ever created as DRAFTS, which the user confirms on Upwork;
  submit_proposal therefore maps to the draft tool, never to an auto-submit;
- no scraping, browser automation or session cookies.

Status: not exercised against a live account in this repository (no Upwork account was
available). The tool-name mapping below must be checked against the server's tool list.
"""

from __future__ import annotations

import asyncio
import json
import os
import time
from typing import Any

from agent.marketplace_port import MarketplaceUnavailable, RateLimited
from mcp_servers.marketplace.adapters.token_store import load_token

# Our port method -> Upwork MCP tool name (verify with `list_tools` before enabling live mode).
TOOL_MAP = {
    "search_jobs": "search_jobs",
    "get_job": "get_job_details",
    "get_client_history": "get_client_details",
    "get_connects_balance": "get_connects_balance",
    "list_messages": "list_messages",
    "create_proposal_draft": "create_proposal_draft",
    "send_message": "create_message_draft",
}
LIVE_MIN_SEARCH_INTERVAL_S = int(os.getenv("LIVE_MIN_SEARCH_INTERVAL_S", "3600"))


class UpworkLiveAdapter:
    name = "upwork_live"

    def __init__(self) -> None:
        self.url = os.getenv("UPWORK_MCP_URL", "https://mcp.upwork.com/mcp")
        self._last_search: dict[str, float] = {}

    def _call(self, user_id: str, port_method: str, arguments: dict[str, Any]) -> Any:
        token = load_token(user_id, "upwork")
        if not token:
            raise MarketplaceUnavailable("Upwork is not connected for this user (OAuth required).")
        return asyncio.run(self._acall(token, TOOL_MAP[port_method], arguments))

    async def _acall(self, token: str, tool: str, arguments: dict[str, Any]) -> Any:
        from langchain_mcp_adapters.client import MultiServerMCPClient

        client = MultiServerMCPClient({"upwork": {
            "transport": "streamable_http", "url": self.url,
            "headers": {"Authorization": f"Bearer {token}"},
        }})
        try:
            tools = {t.name: t for t in await asyncio.wait_for(client.get_tools(), timeout=20)}
            result = await asyncio.wait_for(tools[tool].ainvoke(arguments), timeout=30)
        except Exception as error:
            raise MarketplaceUnavailable(f"Upwork MCP error: {error}") from error
        return json.loads(result) if isinstance(result, str) and result[:1] in "[{" else result

    def health(self) -> dict[str, Any]:
        return {"name": self.name, "available": True, "url": self.url}

    def search_jobs(self, query: str = "", limit: int = 20, *, user_id: str = "demo") -> list[dict[str, Any]]:
        now = time.time()
        if now - self._last_search.get(user_id, 0) < LIVE_MIN_SEARCH_INTERVAL_S:
            raise RateLimited("Live searches are limited to one per hour per user (polite scheduling).")
        self._last_search[user_id] = now
        return self._call(user_id, "search_jobs", {"query": query, "limit": limit})

    def get_job(self, job_id: str, *, user_id: str = "demo") -> dict[str, Any]:
        return self._call(user_id, "get_job", {"job_id": job_id})

    def get_client_history(self, client_id: str, *, user_id: str = "demo") -> dict[str, Any]:
        return self._call(user_id, "get_client_history", {"client_id": client_id})

    def get_connects_balance(self, *, user_id: str = "demo") -> dict[str, Any]:
        return self._call(user_id, "get_connects_balance", {})

    def list_messages(self, *, user_id: str = "demo") -> list[dict[str, Any]]:
        return self._call(user_id, "list_messages", {})

    def list_proposals(self, *, user_id: str = "demo") -> list[dict[str, Any]]:
        return []

    def create_proposal_draft(self, payload: dict[str, Any], idempotency_key: str, *,
                              dry_run: bool = True, user_id: str = "demo",
                              trace_id: str | None = None) -> dict[str, Any]:
        if dry_run:
            return {"dry_run": True, "would_send": payload, "connects_cost": payload.get("connects_cost", 0),
                    "note": "Will be created as an Upwork draft for you to confirm on Upwork."}
        return self._call(user_id, "create_proposal_draft", {**payload, "idempotency_key": idempotency_key})

    def submit_proposal(self, payload: dict[str, Any], idempotency_key: str, *,
                        dry_run: bool = False, user_id: str = "demo",
                        trace_id: str | None = None) -> dict[str, Any]:
        # Live mode never auto-submits: the approved proposal becomes an Upwork draft.
        return self.create_proposal_draft(payload, idempotency_key, dry_run=dry_run,
                                          user_id=user_id, trace_id=trace_id)

    def send_message(self, payload: dict[str, Any], idempotency_key: str, *,
                     dry_run: bool = False, user_id: str = "demo",
                     trace_id: str | None = None) -> dict[str, Any]:
        if dry_run:
            return {"dry_run": True, "would_send": payload}
        return self._call(user_id, "send_message", {**payload, "idempotency_key": idempotency_key})
