import httpx
import pytest

from apps.api.main import app


@pytest.mark.asyncio
async def test_ui_health_and_analysis_endpoints():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        ui = await client.get("/")
        health = await client.get("/health")
        payload = {
            "job": {
                "job_id": "api-test",
                "title": "Python analysis",
                "required_skills": ["Python"],
                "budget": {"min": 100, "max": 200},
            },
            "freelancer_profile": {"skills": ["Python"]},
            "evidence": [],
        }
        analysis = await client.post("/jobs/analyze", json=payload)
        bid_run = await client.post("/runs/bid", json=payload)
        invalid = await client.post(
            "/jobs/analyze",
            json={"job": {"budget": {"min": 500, "max": 100}}},
        )
        invalid_budget_shape = await client.post(
            "/jobs/analyze",
            json={"job": {"budget": "not-an-object"}},
        )

    assert ui.status_code == 200
    assert "Analyze job" in ui.text
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert analysis.status_code == 200
    assert {"job_spec", "risk_report", "fit_report", "price_quote"} <= analysis.json().keys()
    assert bid_run.status_code == 200
    assert bid_run.json()["approval_status"] == "pending_human_review"
    assert bid_run.json()["external_action_allowed"] is False
    assert invalid.status_code == 422
    assert invalid_budget_shape.status_code == 422
