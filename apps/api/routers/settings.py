from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from agent.memory import store as memory
from apps.api.auth import service as auth
from apps.api.schemas import PortfolioItemIn, SettingsUpdate
from apps.api.services import CurrentUser, evidence_for, load_sample, persona

router = APIRouter(tags=["settings"])


@router.get("/settings")
def get_settings(user_id: str = CurrentUser) -> dict[str, Any]:
    return {"settings": auth.get_settings(user_id), "personas": load_sample("freelancers.json"),
            "persona": persona(user_id)}


@router.put("/settings")
def put_settings(body: SettingsUpdate, user_id: str = CurrentUser) -> dict[str, Any]:
    return {"settings": auth.save_settings(user_id, body.model_dump(exclude_none=True))}


@router.get("/portfolio")
def portfolio(user_id: str = CurrentUser) -> dict[str, Any]:
    return {"items": evidence_for(user_id)}


@router.post("/portfolio")
def add_item(item: PortfolioItemIn, user_id: str = CurrentUser) -> dict[str, Any]:
    """Adding work re-indexes immediately: retrieval reads the live portfolio on every run."""
    return {"item": auth.add_portfolio_item(user_id, item.model_dump(exclude_none=True))}


@router.delete("/portfolio/{evidence_id}")
def delete_item(evidence_id: str, user_id: str = CurrentUser) -> dict[str, Any]:
    auth.delete_portfolio_item(user_id, evidence_id)
    return {"deleted": evidence_id}


@router.get("/memory")
def memory_view(user_id: str = CurrentUser) -> dict[str, Any]:
    return {
        "style": memory.style_rules(user_id),
        "style_candidates": memory._items(("style_candidates", user_id)),
        "outcome": memory.outcome_stats(user_id),
    }


@router.delete("/memory/{kind}/{key:path}")
def memory_delete(kind: str, key: str, user_id: str = CurrentUser) -> dict[str, Any]:
    try:
        memory.delete_memory(user_id, kind, key)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {"deleted": key}
