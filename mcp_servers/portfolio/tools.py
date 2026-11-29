"""Portfolio tool logic (read-only). Kept free of MCP so it is easy to unit test."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from rag.variants.retrieval import retrieve_documents

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_PATH = Path(os.getenv("PORTFOLIO_PATH", BASE_DIR / "data" / "sample" / "portfolio_items.json"))

EvidenceType = Literal["case_study", "repo", "review", "proposal", "cv"]


class EvidenceItem(BaseModel):
    id: str = Field(description="Stable evidence id, e.g. evidence-001")
    type: str
    title: str
    summary: str
    skills: list[str] = Field(default_factory=list)
    source: str = ""
    date: str | None = None
    outcome: str | None = None
    score: float | None = Field(default=None, description="Retrieval score (higher is better)")


class SearchFilters(BaseModel):
    freelancer_id: str | None = None
    type: EvidenceType | None = None
    outcome: str | None = Field(default=None, description="e.g. won, replied, ignored")
    since: str | None = Field(default=None, description="ISO date; only items on/after it")


def load_items() -> list[dict[str, Any]]:
    if not DATA_PATH.exists():
        return []
    payload = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    return payload if isinstance(payload, list) else [payload]


def _to_item(raw: dict[str, Any], score: float | None = None) -> EvidenceItem:
    return EvidenceItem(
        id=str(raw.get("evidence_id") or raw.get("id")),
        type=str(raw.get("type") or "case_study"),
        title=str(raw.get("title") or ""),
        summary=str(raw.get("summary") or raw.get("description") or ""),
        skills=[str(s) for s in raw.get("skills") or []],
        source=str(raw.get("source") or ""),
        date=raw.get("date"),
        outcome=raw.get("outcome"),
        score=score,
    )


def _passes(raw: dict[str, Any], filters: SearchFilters) -> bool:
    if filters.freelancer_id and raw.get("freelancer_id") != filters.freelancer_id:
        return False
    if filters.type and raw.get("type") != filters.type:
        return False
    if filters.outcome and raw.get("outcome") != filters.outcome:
        return False
    return not (filters.since and str(raw.get("date") or "") < filters.since)


def search(requirement: str, k: int = 5, filters: SearchFilters | None = None) -> list[EvidenceItem]:
    filters = filters or SearchFilters()
    pool = [raw for raw in load_items() if _passes(raw, filters)]
    if not requirement.strip():
        return [_to_item(raw) for raw in pool[:k]]
    hits = retrieve_documents(requirement, pool, variant="hybrid", k=k)
    by_id = {str(raw.get("evidence_id") or raw.get("id")): raw for raw in pool}
    return [_to_item(by_id[h["id"]], h["score"]) for h in hits if h["id"] in by_id]


def get(item_id: str, item_type: str | None = None) -> EvidenceItem | None:
    for raw in load_items():
        if str(raw.get("evidence_id") or raw.get("id")) == str(item_id) and (
            item_type is None or raw.get("type") == item_type
        ):
            return _to_item(raw)
    return None


def skills() -> list[str]:
    return sorted({str(s).lower() for raw in load_items() for s in raw.get("skills") or []})
