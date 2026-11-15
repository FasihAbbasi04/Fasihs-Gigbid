from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from agent.graphs.bid_graph import build_bid_graph
from agent.handoffs import JobSpec
from agent.nodes.analyst import extract_job_spec
from agent.nodes.fit_matcher import match_fit
from agent.nodes.pricing import estimate_price
from agent.nodes.risk_assessor import assess_risk

app = FastAPI(title="GigBid Student API", version="0.1.0")


class JobRequest(BaseModel):
    job: dict[str, Any]
    freelancer_profile: dict[str, Any] | None = None
    evidence: list[dict[str, Any]] | None = None
    client_history: dict[str, Any] = Field(default_factory=dict)


def _validate_job(job: dict[str, Any]) -> JobSpec:
    try:
        return extract_job_spec(job)
    except (TypeError, ValueError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "gigbid-api"}


@app.post("/jobs/analyze")
async def analyze_job(payload: JobRequest) -> dict[str, Any]:
    job = payload.job
    job_spec = _validate_job(job)
    risk = assess_risk(job, payload.client_history)
    fit = match_fit(job_spec, payload.freelancer_profile, payload.evidence)
    price = estimate_price(job_spec, risk, fit)
    return {
        "job_spec": job_spec.model_dump(),
        "risk_report": risk.model_dump(),
        "fit_report": fit.model_dump(),
        "price_quote": price,
    }


@app.post("/runs/bid")
async def run_bid(payload: JobRequest) -> dict[str, Any]:
    _validate_job(payload.job)
    graph = build_bid_graph()
    result = graph.invoke({
        "job": payload.job,
        "freelancer_profile": payload.freelancer_profile or {},
        "evidence": payload.evidence or [],
        "client_history": payload.client_history or payload.job.get("client_history", {}),
    })
    return result


WEB_DIR = Path(__file__).resolve().parents[1] / "web"
app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
