from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from typing import Any

from fastapi import APIRouter

from agent.marketplace_port import get_marketplace
from agent.persistence import list_runs, trace_stats
from apps.api.services import CurrentUser

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _quantile_s(values_ms: list[float], q: float) -> float | None:
    if not values_ms:
        return None
    ordered = sorted(values_ms)
    return round(ordered[min(len(ordered) - 1, round(q * (len(ordered) - 1)))] / 1000, 3)


@router.get("")
def analytics(user_id: str = CurrentUser) -> dict[str, Any]:
    runs = list_runs(user_id, kind="bid", limit=1000)
    proposals = get_marketplace().list_proposals(user_id=user_id)
    run_by_job = {r["job_id"]: r for r in runs}
    by_cat: dict[str, Counter] = defaultdict(Counter)
    for p in proposals:
        cat = ((run_by_job.get(p["job_id"]) or {}).get("summary") or {}).get("category") or "general"
        by_cat[cat]["submitted"] += 1
        by_cat[cat]["connects"] += int(p["connects_spent"] or 0)
        if p["status"] in {"replied", "interview", "hired"}:
            by_cat[cat]["replied"] += 1
        if p["status"] == "hired":
            by_cat[cat]["hired"] += 1

    latency: dict[str, list[float]] = defaultdict(list)
    cost: dict[str, list[float]] = defaultdict(list)
    tokens: dict[str, list[int]] = defaultdict(list)
    for s in trace_stats(user_id):
        if s["ms"]:
            latency[s["kind"]].append(float(s["ms"]))
            cost[s["kind"]].append(float(s["cost"] or 0))
            tokens[s["kind"]].append(int(s["tokens"] or 0))

    rejections = Counter((r["summary"] or {}).get("reject_reason") for r in runs if r["status"] == "rejected")
    rejections.pop(None, None)
    decisions = Counter((r["summary"] or {}).get("decision") for r in runs)
    claim_runs = [r["summary"] for r in runs if (r["summary"] or {}).get("unsupported_before") is not None]
    return {
        "totals": {
            "runs": len(runs), "submitted": len(proposals),
            "connects_spent": sum(int(p["connects_spent"] or 0) for p in proposals),
            "decisions": {k or "unknown": v for k, v in decisions.items()},
        },
        "by_category": [
            {"category": cat, **dict(c),
             "reply_rate": round(c["replied"] / c["submitted"], 3) if c["submitted"] else None,
             "hire_rate": round(c["hired"] / c["submitted"], 3) if c["submitted"] else None}
            for cat, c in sorted(by_cat.items())
        ],
        "latency_s": {k: {"p50": _quantile_s(v, 0.5), "p95": _quantile_s(v, 0.95), "n": len(v)}
                      for k, v in latency.items()},
        "cost_usd": {k: {"mean": round(statistics.mean(v), 6) if v else 0.0, "total": round(sum(v), 6)}
                     for k, v in cost.items()},
        "tokens": {k: {"mean": round(statistics.mean(v), 1) if v else 0} for k, v in tokens.items()},
        "unsupported_claims": {
            "before": sum(int(s.get("unsupported_before") or 0) for s in claim_runs),
            "after": sum(int(s.get("unsupported_after") or 0) for s in claim_runs),
            "proposals": len(claim_runs),
        },
        "top_rejection_reasons": [{"reason": r, "count": n} for r, n in rejections.most_common(5)],
    }
