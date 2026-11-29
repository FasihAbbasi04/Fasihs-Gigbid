from __future__ import annotations

from typing import Any

from agent.handoffs import JobSpec


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [part.strip() for part in value.replace(";", ",").split(",") if part.strip()]
    if isinstance(value, (list, tuple, set)):
        return [str(part).strip() for part in value if str(part).strip()]
    if isinstance(value, dict):
        return [str(k).strip() for k, v in value.items() if v]
    return [str(value).strip()]


_CATEGORIES = {
    "machine_learning": ["classification", "scikit", "machine learning", "model", "ml", "nlp"],
    "data_analysis": ["pandas", "dashboard", "sql", "analysis", "analytics", "excel", "data cleaning"],
    "web_development": ["react", "django", "fastapi", "frontend", "backend", "api", "next.js"],
}


def infer_category(job: dict[str, Any], skills: list[str]) -> str:
    if job.get("category"):
        return str(job["category"])
    text = " ".join([str(job.get("title") or ""), " ".join(skills)]).lower()
    scores = {
        name: sum(1 for keyword in keywords if keyword in text)
        for name, keywords in _CATEGORIES.items()
    }
    best = max(scores, key=lambda name: scores[name])
    return best if scores[best] else "general"


def extract_job_spec(job: dict[str, Any] | JobSpec) -> JobSpec:
    if isinstance(job, JobSpec):
        return job

    if not isinstance(job, dict):
        raise TypeError("job must be a dict or JobSpec")

    raw_budget = job.get("budget")
    if raw_budget is None:
        raw_budget = {}
    if isinstance(raw_budget, dict):
        budget_min = raw_budget.get("min", raw_budget.get("minimum"))
        budget_max = raw_budget.get("max", raw_budget.get("maximum"))
    else:
        raise TypeError("budget must be an object with optional min and max values")
    budget_min = float(budget_min) if budget_min is not None else None
    budget_max = float(budget_max) if budget_max is not None else None
    if budget_min is not None and budget_min < 0:
        raise ValueError("budget minimum must be non-negative")
    if budget_max is not None and budget_max < 0:
        raise ValueError("budget maximum must be non-negative")
    if budget_min is not None and budget_max is not None and budget_max < budget_min:
        raise ValueError("budget maximum must be greater than or equal to budget minimum")

    raw_skills = job.get("required_skills") or job.get("skills") or []
    required_skills = _as_list(raw_skills)
    if not required_skills and isinstance(job.get("description"), str):
        text = job["description"]
        for keyword in ["python", "sql", "ml", "api", "dashboard", "classification", "data"]:
            if keyword.lower() in text.lower():
                required_skills.append(keyword.title())

    return JobSpec(
        job_id=str(job.get("job_id") or job.get("id") or "unknown-job"),
        title=str(job.get("title") or "Untitled job"),
        description=str(job.get("description") or ""),
        deliverables=_as_list(job.get("deliverables") or []),
        required_skills=required_skills,
        budget_min=budget_min,
        budget_max=budget_max,
        client_id=job.get("client_id"),
        warning_signals=_as_list(job.get("warning_signals") or []),
        screening_questions=_as_list(job.get("screening_questions") or []),
        connects_cost=int(job.get("connects_cost") or 0),
        category=infer_category(job, required_skills),
        raw=job,
    )


def analyze_job_node(state: dict[str, Any]) -> dict[str, Any]:
    job = state.get("job") or {}
    state["job_spec"] = extract_job_spec(job).model_dump()
    return state
