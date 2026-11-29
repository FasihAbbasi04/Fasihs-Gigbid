from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from agent.graphs.bid_graph import decide
from agent.marketplace_port import MarketplaceUnavailable, get_marketplace
from agent.memory.store import winning_evidence
from agent.nodes.analyst import extract_job_spec
from agent.nodes.fit_matcher import match_fit
from agent.nodes.pricing import estimate_price
from agent.nodes.risk_assessor import assess_risk
from agent.persistence import list_runs
from apps.api.auth.service import get_settings
from apps.api.schemas import JobRequest, StartBidRequest
from apps.api.services import (
    CurrentUser,
    client_history_for,
    evidence_for,
    marketplace_error,
    persona,
    start_bid,
)

router = APIRouter(tags=["jobs"])


def quick_analysis(job: dict[str, Any], user_id: str, *, profile: dict[str, Any] | None = None,
                   evidence: list[dict[str, Any]] | None = None,
                   client_history: dict[str, Any] | None = None) -> dict[str, Any]:
    """Fast, read-only analysis for the inbox and job detail (no graph thread)."""
    try:
        spec = extract_job_spec(job)
    except (TypeError, ValueError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    history = client_history if client_history is not None else client_history_for(job, user_id)
    risk = assess_risk(job, history)
    fit = match_fit(spec, profile if profile is not None else persona(user_id),
                    evidence if evidence is not None else evidence_for(user_id),
                    winning_evidence=winning_evidence(user_id))
    price = estimate_price(spec, risk, fit)
    decision = decide({"risk_report": risk.model_dump(), "fit_report": fit.model_dump()})
    return {
        "job": job,
        "job_spec": spec.model_dump(exclude={"raw"}),
        "risk_report": risk.model_dump(),
        "fit_report": fit.model_dump(),
        "price_quote": price,
        "decision": decision["decision"],
        "decision_reasons": decision["decision_reasons"],
        "client_history": history,
    }


@router.get("/jobs/inbox")
def inbox(q: str = "", user_id: str = CurrentUser) -> dict[str, Any]:
    try:
        jobs = get_marketplace().search_jobs(q, limit=50, user_id=user_id)
    except MarketplaceUnavailable as error:
        raise marketplace_error(error) from error
    runs = {}
    for run in list_runs(user_id, kind="bid"):
        runs.setdefault(run["job_id"], run)
    auto_skip = get_settings(user_id).get("autonomy") == "auto_skip_low_fit"
    items = []
    for job in jobs:
        a = quick_analysis(job, user_id)
        run = runs.get(str(job.get("job_id")))
        items.append({
            "job_id": job.get("job_id"), "title": job.get("title"), "budget": job.get("budget"),
            "connects_cost": job.get("connects_cost", 0), "required_skills": job.get("required_skills", []),
            "category": a["job_spec"]["category"], "risk": a["risk_report"], "fit_score": a["fit_report"]["score"],
            "decision": a["decision"], "price": a["price_quote"]["recommended_price"],
            "auto_skipped": auto_skip and a["decision"] == "skip",
            "run": {"thread_id": run["thread_id"], "status": run["status"]} if run else None,
        })
    items.sort(key=lambda i: (i["auto_skipped"], -i["fit_score"], i["risk"]["score"]))
    return {"jobs": items, "marketplace": get_marketplace().health()}


@router.get("/jobs/{job_id}")
def job_detail(job_id: str, user_id: str = CurrentUser) -> dict[str, Any]:
    try:
        job = get_marketplace().get_job(job_id, user_id=user_id)
    except MarketplaceUnavailable as error:
        raise marketplace_error(error) from error
    except KeyError as error:
        raise HTTPException(status_code=404, detail="Job not found.") from error
    analysis = quick_analysis(job, user_id)
    evidence = {str(i.get("evidence_id") or i.get("id")): i for i in evidence_for(user_id)}
    analysis["evidence"] = [evidence[e] for e in analysis["fit_report"]["evidence_ids"] if e in evidence]
    analysis["evidence_index"] = evidence
    analysis["runs"] = [r for r in list_runs(user_id, kind="bid") if r["job_id"] == job_id]
    return analysis


@router.post("/jobs/analyze")
def analyze_job(payload: JobRequest, user_id: str = CurrentUser) -> dict[str, Any]:
    return quick_analysis(payload.job, user_id, profile=payload.freelancer_profile or {},
                          evidence=payload.evidence or [], client_history=payload.client_history)


@router.post("/runs/bid")
def run_bid(body: StartBidRequest, user_id: str = CurrentUser) -> dict[str, Any]:
    if body.job is not None:
        job = body.job
        try:
            extract_job_spec(job)
        except (TypeError, ValueError) as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
    elif body.job_id:
        try:
            job = get_marketplace().get_job(body.job_id, user_id=user_id)
        except MarketplaceUnavailable as error:
            raise marketplace_error(error) from error
        except KeyError as error:
            raise HTTPException(status_code=404, detail="Job not found.") from error
    else:
        raise HTTPException(status_code=422, detail="Provide job_id or job.")
    return start_bid(job, user_id)
