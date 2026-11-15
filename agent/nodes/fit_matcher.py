from __future__ import annotations

import re
from typing import Any

from agent.handoffs import FitReport, JobSpec


def _as_values(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [part.strip() for part in value.replace(";", ",").split(",") if part.strip()]
    if isinstance(value, (list, tuple, set)):
        return [str(item).strip() for item in value if str(item).strip()]
    return []


def match_fit(job_spec: JobSpec | dict[str, Any], freelancer_profile: dict[str, Any] | None = None,
              evidence: list[dict[str, Any]] | None = None) -> FitReport:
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
    matched = [skill for skill in required if skill.lower() in profile_skills]
    missing = [skill for skill in required if skill.lower() not in profile_skills]
    score = len(matched) / max(1, len(required)) if required else 0.5
    score = min(max(score, 0.0), 1.0)

    evidence_ids: list[str] = []
    for item in evidence or []:
        if not isinstance(item, dict):
            continue
        item_id = str(item.get("id") or item.get("evidence_id") or "")
        if not item_id:
            continue
        tags = {tag.lower() for tag in _as_values(item.get("tags"))}
        required_set = {skill.lower() for skill in required}
        if tags & required_set or (
            title and title.lower() in str(item.get("title") or "").lower()
        ):
            evidence_ids.append(item_id)

    return FitReport(
        score=round(score, 3),
        matched_skills=matched,
        missing_skills=missing,
        evidence_ids=evidence_ids,
    )


def fit_matcher_node(state: dict[str, Any]) -> dict[str, Any]:
    job_spec = state.get("job_spec") or {}
    freelancer_profile = state.get("freelancer_profile") or {}
    evidence = state.get("evidence") or []
    state["fit_report"] = match_fit(job_spec, freelancer_profile, evidence).model_dump()
    return state
