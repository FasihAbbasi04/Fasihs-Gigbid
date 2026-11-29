"""Fit Matcher: map every requirement to portfolio evidence and score the fit.

Evidence is retrieved per requirement (requirement decomposition, variant V1) using the
retrieval variant selected in agent/config.yaml, then merged.
"""

from __future__ import annotations

import re
from typing import Any

from agent.handoffs import FitReport, JobSpec
from agent.settings import section
from rag.retriever import get_retriever


def _as_values(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [part.strip() for part in value.replace(";", ",").split(",") if part.strip()]
    if isinstance(value, (list, tuple, set)):
        return [str(item).strip() for item in value if str(item).strip()]
    return []


def _item_id(item: dict[str, Any]) -> str:
    return str(item.get("id") or item.get("evidence_id") or "")


def _item_skills(item: dict[str, Any]) -> set[str]:
    return {t.lower() for t in _as_values(item.get("tags")) + _as_values(item.get("skills"))}


def evidence_for_requirement(requirement: str, evidence: list[dict[str, Any]],
                             variant: str | None = None, k: int | None = None) -> list[str]:
    """Return evidence ids that prove one requirement, using the configured retrieval variant."""
    cfg = section("retrieval")
    k = k or int(cfg.get("k", 5))
    req = requirement.lower().strip()
    docs = [item for item in evidence if isinstance(item, dict) and _item_id(item)]
    hits = [_item_id(item) for item in docs if req in _item_skills(item)]  # exact tags always count
    retriever = get_retriever(variant or cfg.get("variant"))
    for evidence_id, _score in retriever({"title": requirement, "required_skills": [requirement]}, docs, k=k):
        if evidence_id not in hits:
            hits.append(evidence_id)
    return hits


def match_fit(job_spec: JobSpec | dict[str, Any], freelancer_profile: dict[str, Any] | None = None,
              evidence: list[dict[str, Any]] | None = None,
              winning_evidence: dict[str, int] | None = None) -> FitReport:
    if isinstance(job_spec, dict):
        skills = job_spec.get("required_skills") or []
        title = str(job_spec.get("title") or "")
    else:
        skills = job_spec.required_skills
        title = job_spec.title

    profile = freelancer_profile or {}
    profile_skills = {item.lower() for item in _as_values(profile.get("skills"))}
    if isinstance(profile.get("summary"), str):
        profile_skills.update(
            word.lower() for word in re.findall(r"[a-zA-Z0-9_+#.-]+", profile["summary"])
        )

    required = _as_values(skills)
    # Past proposals show what was offered, not what was delivered, so they never count as proof.
    evidence = [item for item in (evidence or [])
                if isinstance(item, dict) and item.get("type") != "proposal"]
    requirement_evidence = {req: evidence_for_requirement(req, evidence) for req in required}

    matched = [s for s in required if s.lower() in profile_skills or requirement_evidence.get(s)]
    missing = [s for s in required if s not in matched]
    if required:
        profile_share = sum(1 for s in required if s.lower() in profile_skills) / len(required)
        evidence_share = sum(1 for s in required if requirement_evidence.get(s)) / len(required)
        score = 0.6 * profile_share + 0.4 * evidence_share if evidence else profile_share
    else:
        score = 0.5
    score = min(max(score, 0.0), 1.0)

    # Rank items by how many requirements they prove; keep those covering more than half as
    # many as the best item, so one generic shared skill does not pull in unrelated work.
    coverage: dict[str, int] = {}
    for ids in requirement_evidence.values():
        for item_id in ids:
            coverage[item_id] = coverage.get(item_id, 0) + 1
    for item in evidence:
        if title and title.lower() in str(item.get("title") or "").lower():
            coverage[_item_id(item)] = max(coverage.get(_item_id(item), 0), 1)
    best = max(coverage.values(), default=0)
    wins = winning_evidence or {}
    evidence_ids = [
        item_id
        for item_id, count in sorted(coverage.items(), key=lambda kv: (-kv[1], -wins.get(kv[0], 0)))
        if item_id and count * 2 > best
    ]

    return FitReport(
        score=round(score, 3),
        matched_skills=matched,
        missing_skills=missing,
        evidence_ids=evidence_ids,
        requirement_evidence=requirement_evidence,
    )


def fit_matcher_node(state: dict[str, Any]) -> dict[str, Any]:
    job_spec = state.get("job_spec") or {}
    state["fit_report"] = match_fit(
        job_spec, state.get("freelancer_profile") or {}, state.get("evidence") or []
    ).model_dump()
    return state
