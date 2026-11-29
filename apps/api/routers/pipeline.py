from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from agent.marketplace_port import get_marketplace
from agent.memory.store import record_outcome
from agent.persistence import list_runs
from apps.api.schemas import PipelineStatusUpdate
from apps.api.services import CurrentUser

router = APIRouter(prefix="/pipeline", tags=["pipeline"])
COLUMNS = ["drafted", "submitted", "viewed", "replied", "interview", "hired", "lost"]


@router.get("")
def board(user_id: str = CurrentUser) -> dict[str, Any]:
    cards: dict[str, list[dict[str, Any]]] = {c: [] for c in COLUMNS}
    submitted = {p["job_id"]: p for p in get_marketplace().list_proposals(user_id=user_id)}
    seen: set[str] = set()
    for run in list_runs(user_id, kind="bid"):
        job_id = run["job_id"]
        if job_id in seen:
            continue
        card = {"job_id": job_id, "title": run["title"], "thread_id": run["thread_id"],
                "summary": run["summary"], "updated_at": run["updated_at"], "status": run["status"]}
        if job_id in submitted:
            seen.add(job_id)
            status = submitted[job_id]["status"]
            column = "lost" if status in {"ignored", "lost"} else status
            cards.get(column, cards["submitted"]).append(
                {**card, "connects_spent": submitted[job_id]["connects_spent"]})
        elif run["status"] in {"awaiting_approval", "marketplace_unavailable", "approved_queued"}:
            seen.add(job_id)
            cards["drafted"].append(card)
    return {"columns": COLUMNS, "cards": cards}


@router.post("/{job_id}/status")
def move(job_id: str, body: PipelineStatusUpdate, user_id: str = CurrentUser) -> dict[str, Any]:
    """Simulated marketplace event. Confirmed outcomes feed outcome memory via its promotion rule."""
    if not get_marketplace().set_proposal_status(job_id, body.status, user_id=user_id):
        raise HTTPException(status_code=404, detail="No submitted proposal for that job.")
    run = next((r for r in list_runs(user_id, kind="bid") if r["job_id"] == job_id), None)
    promoted = False
    if run:
        summary = run["summary"] or {}
        promoted = record_outcome(user_id, summary.get("category") or "general", body.status,
                                  "marketplace", summary.get("evidence_ids") or [])
    return {"job_id": job_id, "status": body.status, "outcome_memory_updated": promoted}
