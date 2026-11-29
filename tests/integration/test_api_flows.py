import json

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client():
    from apps.api.main import app

    with TestClient(app, base_url="http://testserver/api") as c:
        yield c


def _login(client, username="reviewer", password="gigbid-review"):
    r = client.post("/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_auth_required_and_reviewer_preloaded(client):
    assert client.get("/jobs/inbox").status_code == 401
    assert client.post("/auth/login", json={"username": "reviewer", "password": "nope"}).status_code == 401
    h = _login(client)
    me = client.get("/auth/me", headers=h).json()
    assert me["user"]["username"] == "reviewer"
    assert client.get("/health").json()["status"] == "ok"


def test_inbox_ranks_jobs_and_flags_scam(client):
    h = _login(client)
    jobs = client.get("/jobs/inbox", headers=h).json()["jobs"]
    by_id = {j["job_id"]: j for j in jobs}
    assert by_id["sample-job-002"]["decision"] == "skip"
    assert by_id["sample-job-001"]["decision"] == "bid"
    detail = client.get("/jobs/sample-job-001", headers=h).json()
    assert detail["fit_report"]["requirement_evidence"]["classification"] == ["evidence-001"]


def test_stream_then_approve_then_pipeline_and_outcome_memory(client):
    h = _login(client)
    token = h["Authorization"].split()[1]
    with client.stream("GET", f"/runs/bid/stream?job_id=sample-job-001&token={token}") as r:
        body = "".join(r.iter_text())
    events = [line[7:] for line in body.splitlines() if line.startswith("event: ")]
    assert events[0] == "start" and events[-1] == "done"
    assert "node" in events and "interrupt" in events
    done = json.loads(body.strip().splitlines()[-1][6:])
    thread_id = done["thread_id"]
    assert done["status"] == "awaiting_approval"

    pending = client.get("/approvals", headers=h).json()["pending"]
    assert [p["thread_id"] for p in pending] == [thread_id]
    result = client.post(f"/approvals/{thread_id}", json={"action": "approve"}, headers=h).json()
    assert result["status"] == "submitted"
    # approving twice is refused: nothing is waiting any more
    assert client.post(f"/approvals/{thread_id}", json={"action": "approve"}, headers=h).status_code == 409

    board = client.get("/pipeline", headers=h).json()
    assert board["cards"]["submitted"][0]["job_id"] == "sample-job-001"
    moved = client.post("/pipeline/sample-job-001/status", json={"status": "replied"}, headers=h).json()
    assert moved["outcome_memory_updated"] is True
    mem = client.get("/memory", headers=h).json()
    assert mem["outcome"][0]["counts"]["replied"] == 1
    stats = client.get("/analytics", headers=h).json()
    assert stats["totals"]["submitted"] == 1
    assert stats["by_category"][0]["reply_rate"] == 1.0
    assert stats["latency_s"]["bid"]["p95"] is not None
    trace = client.get(f"/runs/{thread_id}", headers=h).json()["trace"]
    assert any(t["node"] == "approval" and t["event"] == "waiting_for_human" for t in trace)
    assert client.get(f"/runs/{thread_id}/history", headers=h).json()["checkpoints"]


def test_reject_with_reason_and_edit(client):
    h = _login(client)
    run = client.post("/runs/bid", json={"job_id": "sample-job-003"}, headers=h).json()
    tid = run["thread_id"]
    letter = run["interrupt"]["draft"]["cover_letter"]
    edited = client.post(f"/approvals/{tid}", headers=h,
                         json={"action": "edit", "edited_cover_letter": letter + " Thanks!"}).json()
    assert edited["status"] == "awaiting_approval"
    assert edited["values"]["approval_history"][-1]["diff"]
    rejected = client.post(f"/approvals/{tid}", headers=h,
                           json={"action": "reject", "reason": "Client looks risky"}).json()
    assert rejected["status"] == "rejected"
    assert client.get("/analytics", headers=h).json()["top_rejection_reasons"][0]["reason"] == "Client looks risky"


def test_tenant_scoping(client):
    h = _login(client)
    run = client.post("/runs/bid", json={"job_id": "sample-job-001"}, headers=h).json()
    r = client.post("/auth/register", json={"username": "other", "password": "password123"})
    other = {"Authorization": f"Bearer {r.json()['token']}"}
    assert client.get(f"/runs/{run['thread_id']}", headers=other).status_code == 404
    assert client.get("/approvals", headers=other).json()["pending"] == []


def test_connects_budget_is_enforced(client):
    h = _login(client)
    client.put("/settings", json={"weekly_connects_budget": 5}, headers=h)
    run = client.post("/runs/bid", json={"job_id": "sample-job-001"}, headers=h).json()
    r = client.post(f"/approvals/{run['thread_id']}", json={"action": "approve"}, headers=h)
    assert r.status_code == 409 and "budget" in r.json()["detail"].lower()


def test_degraded_mode_banner_and_recovery(client):
    h = _login(client)
    run = client.post("/runs/bid", json={"job_id": "sample-job-001"}, headers=h).json()
    client.post("/admin/marketplace", json={"available": False}, headers=h)
    r = client.get("/jobs/inbox", headers=h)
    assert r.status_code == 503 and r.json()["detail"]["code"] == "marketplace_unavailable"
    queued = client.post(f"/approvals/{run['thread_id']}", json={"action": "approve"}, headers=h).json()
    assert queued["status"] == "marketplace_unavailable"
    client.post("/admin/marketplace", json={"available": True}, headers=h)
    done = client.post(f"/approvals/{run['thread_id']}/retry", headers=h).json()
    assert done["status"] == "submitted"


def test_conversation_and_portfolio_upload(client):
    h = _login(client)
    conv = client.post("/runs/conversation", json={"message": "What is your rate?"}, headers=h).json()
    assert conv["values"]["intent"] == "negotiation"
    sent = client.post(f"/approvals/{conv['thread_id']}", json={"action": "approve"}, headers=h).json()
    assert sent["status"] == "sent"
    item = client.post("/portfolio", headers=h, json={
        "title": "Data cleaning pipeline", "summary": "Cleaned messy CSV exports with pandas.",
        "skills": ["data cleaning", "pandas"]}).json()["item"]
    detail = client.get("/jobs/sample-job-003", headers=h).json()
    assert item["evidence_id"] in detail["fit_report"]["requirement_evidence"]["data cleaning"]


def test_analyze_validates_budget(client):
    h = _login(client)
    bad = client.post("/jobs/analyze", json={"job": {"budget": {"min": 500, "max": 100}}}, headers=h)
    assert bad.status_code == 422
