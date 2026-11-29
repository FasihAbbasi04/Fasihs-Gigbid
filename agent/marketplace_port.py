"""The single marketplace interface (R1).

Agents and the API only ever see `MarketplacePort`. Two adapters implement it:
- GigSimMarketplaceAdapter (mcp_servers/marketplace/adapters/gigsim.py): local simulator.
- UpworkLiveAdapter (mcp_servers/marketplace/adapters/upwork_live.py): official Upwork MCP server.
`get_marketplace()` picks one from `marketplace.mode` in agent/config.yaml, so switching to live
mode is a config change, not a code change.
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any, Protocol


class MarketplaceUnavailable(RuntimeError):
    """Raised when the marketplace (or its MCP server) cannot be reached."""


class RateLimited(MarketplaceUnavailable):
    """Raised when our own per-user limiter refuses a call to stay under platform limits."""


class MarketplacePort(Protocol):
    name: str

    def health(self) -> dict[str, Any]: ...
    def search_jobs(self, query: str = "", limit: int = 20, *, user_id: str = "demo") -> list[dict[str, Any]]: ...
    def get_job(self, job_id: str, *, user_id: str = "demo") -> dict[str, Any]: ...
    def get_client_history(self, client_id: str, *, user_id: str = "demo") -> dict[str, Any]: ...
    def get_connects_balance(self, *, user_id: str = "demo") -> dict[str, Any]: ...
    def list_messages(self, *, user_id: str = "demo") -> list[dict[str, Any]]: ...
    def list_proposals(self, *, user_id: str = "demo") -> list[dict[str, Any]]: ...
    def create_proposal_draft(self, payload: dict[str, Any], idempotency_key: str, *,
                              dry_run: bool = True, user_id: str = "demo",
                              trace_id: str | None = None) -> dict[str, Any]: ...
    def submit_proposal(self, payload: dict[str, Any], idempotency_key: str, *,
                        dry_run: bool = False, user_id: str = "demo",
                        trace_id: str | None = None) -> dict[str, Any]: ...
    def send_message(self, payload: dict[str, Any], idempotency_key: str, *,
                     dry_run: bool = False, user_id: str = "demo",
                     trace_id: str | None = None) -> dict[str, Any]: ...


@lru_cache(maxsize=1)
def get_marketplace() -> MarketplacePort:
    from agent.settings import section

    mode = os.getenv("MARKETPLACE_MODE") or section("marketplace").get("mode", "gigsim")
    if mode == "upwork_live":
        from mcp_servers.marketplace.adapters.upwork_live import UpworkLiveAdapter

        return UpworkLiveAdapter()
    from mcp_servers.marketplace.adapters.gigsim import GigSimMarketplaceAdapter

    return GigSimMarketplaceAdapter()


def reset_marketplace() -> None:
    get_marketplace.cache_clear()


# Backwards-compatible import path used by older code and tests.
def __getattr__(name: str) -> Any:
    if name == "GigSimMarketplaceAdapter":
        from mcp_servers.marketplace.adapters.gigsim import GigSimMarketplaceAdapter

        return GigSimMarketplaceAdapter
    raise AttributeError(name)
