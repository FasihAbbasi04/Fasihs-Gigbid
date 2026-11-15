import json
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_PATH = BASE_DIR / "data" / "sample" / "portfolio_items.json"


def _load_portfolio_items() -> list[dict[str, Any]]:
    if not DATA_PATH.exists():
        return []
    with DATA_PATH.open("r", encoding="utf-8") as fh:
        payload = json.load(fh)
    return payload if isinstance(payload, list) else [payload]


def list_skills() -> list[str]:
    skills = sorted({skill.lower() for item in _load_portfolio_items() for skill in (item.get("skills") or [])})
    return skills


def search_evidence(requirement: str, k: int = 5, filters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    requirement = (requirement or "").lower().strip()
    filters = filters or {}
    items = _load_portfolio_items()
    filtered: list[dict[str, Any]] = []
    for item in items:
        text = " ".join([
            str(item.get("title") or ""),
            str(item.get("summary") or ""),
            str(item.get("outcome") or ""),
            " ".join(str(skill) for skill in (item.get("skills") or [])),
        ]).lower()
        if requirement and requirement not in text:
            continue
        if filters.get("freelancer_id") and item.get("freelancer_id") != filters.get("freelancer_id"):
            continue
        if filters.get("type") and item.get("type") != filters.get("type"):
            continue
        filtered.append(item)
    return filtered[:k]


def get_case_study(case_id: str) -> dict[str, Any] | None:
    for item in _load_portfolio_items():
        if str(item.get("evidence_id")) == str(case_id):
            return item
    return None


def build_prompt_templates() -> dict[str, list[str]]:
    return {
        "portfolio_summary": [
            "Summarize the best evidence for the required skills.",
            "Highlight specific evidence IDs and why they match the role.",
        ],
        "claim_check": [
            "Check whether the claim is directly supported by evidence.",
            "Mention gaps and unsupported statements before submission.",
        ],
    }
