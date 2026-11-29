"""MCP client setup: MultiServerMCPClient plus per-agent tool allowlists (A6).

Each agent gets only the tools it needs, filtered by name. Calls have a timeout and bounded
retries with backoff; when a server cannot be reached the caller gets MarketplaceUnavailable
(degraded mode) instead of a crash.
"""

from __future__ import annotations

import asyncio
import os
import sys
from typing import Any

from agent.marketplace_port import MarketplaceUnavailable

PY = sys.executable

SERVERS: dict[str, dict[str, Any]] = {
    "portfolio": {"transport": "stdio", "command": PY, "args": ["-m", "mcp_servers.portfolio.server"]},
    "marketplace": {"transport": "stdio", "command": PY, "args": ["-m", "mcp_servers.marketplace.server"]},
    "workspace": {"transport": "stdio", "command": PY, "args": ["-m", "mcp_servers.workspace.server"]},
}

# Third-party servers (see docs/TOOLS.md for the trust rationale). Enabled only when configured.
THIRD_PARTY: dict[str, dict[str, Any]] = {
    "upwork": {"transport": "streamable_http", "url": os.getenv("UPWORK_MCP_URL", "https://mcp.upwork.com/mcp")},
    "github": {"transport": "streamable_http", "url": "https://api.githubcopilot.com/mcp/"},
}

# Least privilege: the tools each agent may see, by name.
ALLOWLISTS: dict[str, set[str]] = {
    "scout": {"search_jobs", "get_job"},
    "job_analyst": set(),
    "risk_assessor": {"get_client_history", "get_job"},
    "fit_matcher": {"search_evidence", "get_case_study", "list_skills"},
    "pricing": {"get_connects_balance", "get_client_history"},
    "writer": {"search_evidence", "get_case_study"},
    "critic": {"get_case_study"},
    "compliance": set(),
    "client_liaison": {"list_messages", "send_message", "free_slots", "create_interview_hold",
                       "create_email_draft"},
    "submitter": {"create_proposal_draft", "submit_proposal"},
}

TIMEOUT_S = float(os.getenv("MCP_TIMEOUT_S", "20"))
RETRIES = int(os.getenv("MCP_RETRIES", "2"))


def server_config(include_third_party: bool = False) -> dict[str, dict[str, Any]]:
    config = {name: dict(spec) for name, spec in SERVERS.items()}
    for spec in config.values():
        spec["cwd"] = os.getcwd()
    if include_third_party:
        if os.getenv("UPWORK_ACCESS_TOKEN"):
            config["upwork"] = {**THIRD_PARTY["upwork"],
                                "headers": {"Authorization": f"Bearer {os.getenv('UPWORK_ACCESS_TOKEN')}"}}
        if os.getenv("GITHUB_TOKEN"):
            config["github"] = {**THIRD_PARTY["github"],
                                "headers": {"Authorization": f"Bearer {os.getenv('GITHUB_TOKEN')}"}}
    return config


async def tools_for(agent: str, include_third_party: bool = False) -> list[Any]:
    """LangChain tools for one agent, filtered to its allowlist."""
    from langchain_mcp_adapters.client import MultiServerMCPClient

    allowed = ALLOWLISTS.get(agent, set())
    client = MultiServerMCPClient(server_config(include_third_party))
    last_error: Exception | None = None
    for attempt in range(RETRIES + 1):
        try:
            tools = await asyncio.wait_for(client.get_tools(), timeout=TIMEOUT_S)
            return [t for t in tools if t.name in allowed]
        except Exception as error:  # noqa: BLE001 - any transport failure means degraded mode
            last_error = error
            await asyncio.sleep(min(2**attempt, 4))
    raise MarketplaceUnavailable(f"MCP servers unreachable: {last_error}")


async def call_tool(agent: str, tool: str, arguments: dict[str, Any]) -> Any:
    """Call one tool on behalf of an agent, enforcing its allowlist."""
    if tool not in ALLOWLISTS.get(agent, set()):
        raise PermissionError(f"Agent {agent!r} is not allowed to call {tool!r}")
    for candidate in await tools_for(agent):
        if candidate.name == tool:
            return await asyncio.wait_for(candidate.ainvoke(arguments), timeout=TIMEOUT_S)
    raise LookupError(f"Tool {tool!r} not found")
