from __future__ import annotations

import math
from typing import Any

from agent.handoffs import FitReport, JobSpec, PriceQuote, RiskReport
from agent.settings import threshold


def estimate_price(job_spec: JobSpec | dict[str, Any], risk_report: RiskReport | None = None,
                   fit_report: FitReport | None = None) -> dict[str, Any]:
    if isinstance(job_spec, dict):
        job_id = str(job_spec.get("job_id") or "unknown-job")
        title = str(job_spec.get("title") or "Untitled job")
        budget = job_spec.get("budget")
        if budget is not None and not isinstance(budget, dict):
            raise ValueError("budget must be an object with optional min and max values")
        budget = budget if isinstance(budget, dict) else {}
        budget_min = job_spec.get("budget_min")
        if budget_min is None:
            budget_min = budget.get("min", budget.get("minimum"))
        budget_max = job_spec.get("budget_max")
        if budget_max is None:
            budget_max = budget.get("max", budget.get("maximum"))
        connects_cost = job_spec.get("connects_cost") or 0
    else:
        job_id = job_spec.job_id
        title = job_spec.title
        budget_min = job_spec.budget_min
        budget_max = job_spec.budget_max
        connects_cost = job_spec.connects_cost

    if isinstance(risk_report, dict):
        risk_score = float(risk_report.get("score", 0.0) or 0.0)
    else:
        risk_score = float(getattr(risk_report, "score", 0.0) or 0.0)

    if isinstance(fit_report, dict):
        raw_fit_score = fit_report.get("score")
    else:
        raw_fit_score = getattr(fit_report, "score", None)
    fit_score = 0.5 if raw_fit_score is None else float(raw_fit_score)

    if not math.isfinite(risk_score) or not 0 <= risk_score <= 1:
        raise ValueError("risk score must be between 0 and 1")
    if not math.isfinite(fit_score) or not 0 <= fit_score <= 1:
        raise ValueError("fit score must be between 0 and 1")

    base = float(budget_min) if budget_min is not None else 0.0
    ceiling = float(budget_max) if budget_max is not None else (base * 1.5 if base else 250.0)
    if base < 0 or ceiling < 0:
        raise ValueError("budget bounds must be non-negative")
    if budget_min is not None and budget_max is not None and ceiling < base:
        raise ValueError("budget_max must be greater than or equal to budget_min")
    recommended = base + (ceiling - base) * (0.35 + 0.65 * fit_score)
    recommended *= max(0.55, 1.0 - risk_score * 0.45)
    recommended = round(max(0.0, recommended), 2)

    connects_cost = int(connects_cost or 0)
    usd_per_connect = recommended / connects_cost if connects_cost else float("inf")
    minimum = threshold("minimum_usd_per_connect", 10)
    worth_it = connects_cost == 0 or usd_per_connect >= minimum
    rationale = (
        f"Positioned at {0.35 + 0.65 * fit_score:.0%} of the client's budget range for a fit of "
        f"{fit_score:.0%}, discounted {min(risk_score * 0.45, 0.45):.0%} for a risk of {risk_score:.0%}."
    )
    if connects_cost:
        rationale += (
            f" {connects_cost} Connects for a ${recommended:,.0f} bid is "
            f"${usd_per_connect:,.0f} per Connect "
            f"({'above' if worth_it else 'below'} the ${minimum:,.0f} minimum)."
        )
    return PriceQuote(
        job_id=job_id,
        title=title,
        recommended_price=recommended,
        budget_min=budget_min,
        budget_max=budget_max,
        connects_cost=connects_cost,
        connects_worth_it=worth_it,
        rationale=rationale,
    ).model_dump()


def pricing_node(state: dict[str, Any]) -> dict[str, Any]:
    state["price_quote"] = estimate_price(
        state.get("job_spec") or state.get("job") or {},
        state.get("risk_report") and RiskReport(**state["risk_report"]),
        state.get("fit_report") and FitReport(**state["fit_report"]),
    )
    return state
