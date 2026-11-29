"""MCP servers through the SDK's in-memory client, plus tool-schema snapshots (A7).

A tool signature change fails this test until the snapshot is regenerated on purpose:
    UPDATE_SNAPSHOTS=1 pytest tests/contract
"""

import json
import os
from pathlib import Path

import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from mcp_servers.marketplace.server import mcp as marketplace
from mcp_servers.portfolio.server import mcp as portfolio
from mcp_servers.workspace.server import mcp as workspace

SNAPSHOTS = Path(__file__).parent / "snapshots"
SERVERS = {"portfolio": portfolio, "marketplace": marketplace, "workspace": workspace}


def _structured(result):
    assert not result.isError, result.content
    data = result.structuredContent
    return data.get("result", data) if isinstance(data, dict) else data


@pytest.mark.asyncio
@pytest.mark.parametrize("name", sorted(SERVERS))
async def test_tool_schema_snapshot(name):
    async with create_connected_server_and_client_session(SERVERS[name]) as client:
        tools = (await client.list_tools()).tools
    current = {
        t.name: {
            "input": t.inputSchema,
            "output": t.outputSchema,
            "annotations": t.annotations.model_dump(exclude_none=True) if t.annotations else None,
        }
        for t in sorted(tools, key=lambda t: t.name)
    }
    path = SNAPSHOTS / f"{name}.json"
    if os.getenv("UPDATE_SNAPSHOTS") == "1" or not path.exists():
        SNAPSHOTS.mkdir(exist_ok=True)
        path.write_text(json.dumps(current, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    assert current == json.loads(path.read_text(encoding="utf-8")), (
        f"{name} tool schemas changed; if intentional run UPDATE_SNAPSHOTS=1 pytest tests/contract"
    )


@pytest.mark.asyncio
async def test_portfolio_tools_resources_prompts():
    async with create_connected_server_and_client_session(portfolio) as client:
        names = {t.name for t in (await client.list_tools()).tools}
        assert names == {"search_evidence", "get_case_study", "list_skills"}
        hits = _structured(await client.call_tool("search_evidence", {"requirement": "pandas", "k": 3}))
        assert hits[0]["id"] == "evidence-002"
        assert {"type", "source", "date", "outcome"} <= hits[0].keys()
        filtered = _structured(await client.call_tool(
            "search_evidence", {"requirement": "classification", "filters": {"type": "proposal"}}))
        assert [h["id"] for h in filtered] == ["proposal-001"]
        templates = {t.uriTemplate for t in (await client.list_resource_templates()).resourceTemplates}
        assert {"portfolio://case/{id}", "portfolio://proposal/{id}"} <= templates
        case = await client.read_resource("portfolio://case/evidence-001")
        assert "churn" in case.contents[0].text.lower()
        prompts = {p.name for p in (await client.list_prompts()).prompts}
        assert "answer_screening_question" in prompts
        bad = await client.call_tool("get_case_study", {"id": "nope"})
        assert bad.isError


@pytest.mark.asyncio
async def test_marketplace_annotations_dry_run_and_idempotency():
    async with create_connected_server_and_client_session(marketplace) as client:
        tools = {t.name: t for t in (await client.list_tools()).tools}
        assert tools["search_jobs"].annotations.readOnlyHint is True
        assert tools["submit_proposal"].annotations.destructiveHint is True
        assert tools["submit_proposal"].annotations.idempotentHint is True
        proposal = {"job_id": "sample-job-001", "bid_amount": 400,
                    "cover_letter": "I built a reproducible churn baseline in Python and scikit-learn."}
        preview = _structured(await client.call_tool(
            "submit_proposal", {"proposal": proposal, "idempotency_key": "key-0001", "dry_run": True}))
        assert preview["dry_run"] is True and preview["connects_cost"] == 8
        first = _structured(await client.call_tool(
            "submit_proposal", {"proposal": proposal, "idempotency_key": "key-0001", "dry_run": False}))
        again = _structured(await client.call_tool(
            "submit_proposal", {"proposal": proposal, "idempotency_key": "key-0001", "dry_run": False}))
        assert first["replayed"] is False and again["replayed"] is True
        balance = _structured(await client.call_tool("get_connects_balance", {}))
        assert balance["balance"] == 112  # charged once
        # schema constraints are enforced: too-short letter and bad key are rejected
        bad = await client.call_tool("submit_proposal", {"proposal": {**proposal, "cover_letter": "hi"},
                                                         "idempotency_key": "key-0002"})
        assert bad.isError
        bad_key = await client.call_tool("submit_proposal", {"proposal": proposal, "idempotency_key": "x"})
        assert bad_key.isError


@pytest.mark.asyncio
async def test_workspace_slots_holds_and_drafts():
    async with create_connected_server_and_client_session(workspace) as client:
        slots = _structured(await client.call_tool("free_slots", {"days": 2}))
        assert slots and slots[0]["slots"]
        day, slot = slots[0]["day"], slots[0]["slots"][0]
        hold = _structured(await client.call_tool("create_interview_hold", {"day": day, "slot": slot}))
        assert hold["status"] == "tentative_hold"
        after = _structured(await client.call_tool("free_slots", {"days": 2}))
        assert slot not in next(s for s in after if s["day"] == day)["slots"]
        draft = _structured(await client.call_tool("create_email_draft", {"subject": "Hi", "body": "Thanks"}))
        assert draft["status"] == "draft_ready"


def test_audit_log_masks_pii():
    from agent.marketplace_port import get_marketplace

    mp = get_marketplace()
    mp.send_message({"body": "reach me at someone@example.com or +1 555 123 4567"}, "audit-key-1")
    row = mp.audit_log()[0]
    text = json.dumps(row)
    assert "someone@example.com" not in text and "[EMAIL]" in text and "[PHONE]" in text
    assert row["tool"] == "send_message"
