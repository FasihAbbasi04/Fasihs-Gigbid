from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _load_saved_queries(path: str | Path | None = None) -> set[str]:
    base = Path(path) if path is not None else Path(__file__).resolve().parents[2] / "data" / "sample"
    for candidate in [base / "saved_queries.json", base / "jobs.json"]:
        if candidate.exists():
            try:
                payload = json.loads(candidate.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            if isinstance(payload, list):
                return {str(item.get("query") or "").strip().lower() for item in payload if isinstance(item, dict)}
            if isinstance(payload, dict):
                items = payload.get("queries") or []
                if isinstance(items, list):
                    return {str(item).strip().lower() for item in items}
    return set()


def deduplicate_jobs(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    deduped: list[dict[str, Any]] = []
    for job in jobs:
        job_id = str(job.get("job_id") or job.get("id") or json.dumps(job, sort_keys=True))
        key = job_id.lower()
        if key in seen:
            continue
        seen.add(key)
        deduped.append(job)
    return deduped


def search_saved_queries(query: str, *, saved_queries: set[str] | None = None) -> list[str]:
    search_text = (query or "").strip().lower()
    items = saved_queries if saved_queries is not None else _load_saved_queries()
    if not search_text:
        return sorted(items)
    return sorted(item for item in items if search_text in item)


def scout_node(state: dict[str, Any]) -> dict[str, Any]:
    incoming = state.get("jobs") or []
    deduped = deduplicate_jobs(incoming)
    state["jobs"] = deduped
    state["saved_queries"] = search_saved_queries(str(state.get("search_query") or ""))
    return state
