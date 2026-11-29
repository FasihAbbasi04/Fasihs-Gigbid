from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from agent.marketplace_port import MarketplaceUnavailable, get_marketplace
from agent.persistence import list_runs
from apps.api.schemas import MessageRequest
from apps.api.services import CurrentUser, marketplace_error, snapshot, start_conversation

router = APIRouter(tags=["messages"])


@router.get("/messages")
def messages(user_id: str = CurrentUser) -> dict[str, Any]:
    try:
        inbox = get_marketplace().list_messages(user_id=user_id)
    except MarketplaceUnavailable as error:
        raise marketplace_error(error) from error
    threads = [snapshot(run["thread_id"], user_id) for run in list_runs(user_id, kind="conversation")[:30]]
    return {"inbox": inbox, "threads": threads}


@router.post("/runs/conversation")
def run_conversation(payload: MessageRequest, user_id: str = CurrentUser) -> dict[str, Any]:
    return start_conversation(payload.message, payload.job_id, user_id)
