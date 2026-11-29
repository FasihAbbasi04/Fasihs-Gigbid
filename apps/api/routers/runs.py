from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from agent.persistence import get_trace, list_runs
from apps.api.services import CurrentUser, history, replay, snapshot

router = APIRouter(prefix="/runs", tags=["runs"])


@router.get("")
def runs(kind: str | None = None, user_id: str = CurrentUser) -> dict[str, Any]:
    return {"runs": list_runs(user_id, kind=kind)}


@router.get("/{thread_id}")
def run_detail(thread_id: str, user_id: str = CurrentUser) -> dict[str, Any]:
    snap = snapshot(thread_id, user_id)
    return {**snap, "trace": get_trace(thread_id)}


@router.get("/{thread_id}/history")
def run_history(thread_id: str, user_id: str = CurrentUser) -> dict[str, Any]:
    return {"checkpoints": history(thread_id, user_id)}


@router.post("/{thread_id}/replay/{checkpoint_id}")
def run_replay(thread_id: str, checkpoint_id: str, user_id: str = CurrentUser) -> dict[str, Any]:
    return replay(thread_id, user_id, checkpoint_id)
