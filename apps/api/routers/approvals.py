from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from agent.persistence import list_runs
from apps.api.schemas import ApprovalDecision
from apps.api.services import CurrentUser, resume, snapshot

router = APIRouter(prefix="/approvals", tags=["approvals"])


@router.get("")
def pending(user_id: str = CurrentUser) -> dict[str, Any]:
    """Every thread paused at an interrupt. Survives page refreshes and API restarts."""
    out = []
    for run in list_runs(user_id):
        if run["status"] in {"awaiting_approval", "marketplace_unavailable"}:
            snap = snapshot(run["thread_id"], user_id)
            out.append({**run, "interrupt": snap.get("interrupt")})
    return {"pending": out}


@router.post("/{thread_id}")
def decide(thread_id: str, decision: ApprovalDecision, user_id: str = CurrentUser) -> dict[str, Any]:
    """Approve, edit (diffed, saved for style memory, re-checked) or reject with a reason."""
    return resume(thread_id, user_id, decision.model_dump())


@router.post("/{thread_id}/retry")
def retry(thread_id: str, user_id: str = CurrentUser) -> dict[str, Any]:
    """Resume a thread queued while the marketplace was down. Idempotent: never double-sends."""
    return resume(thread_id, user_id, {"action": "approve", "reason": "retry after outage"})
