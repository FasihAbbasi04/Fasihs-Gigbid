from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from agent.marketplace_port import MarketplaceUnavailable, get_marketplace
from apps.api.schemas import MarketplaceToggle
from apps.api.services import CurrentUser

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/marketplace")
def marketplace_status(user_id: str = CurrentUser) -> dict[str, Any]:
    mp = get_marketplace()
    try:
        connects = mp.get_connects_balance(user_id=user_id)
    except MarketplaceUnavailable:
        connects = None  # degraded mode: show "unknown" instead of failing the page
    return {**mp.health(), "connects": connects}


@router.post("/marketplace")
def toggle_marketplace(body: MarketplaceToggle, user_id: str = CurrentUser) -> dict[str, Any]:
    """Demo/viva switch: simulate the marketplace server going down and coming back."""
    mp = get_marketplace()
    if hasattr(mp, "set_available"):
        mp.set_available(body.available)
    return mp.health()


@router.get("/audit")
def audit(user_id: str = CurrentUser) -> dict[str, Any]:
    mp = get_marketplace()
    return {"audit": mp.audit_log(user_id) if hasattr(mp, "audit_log") else []}
