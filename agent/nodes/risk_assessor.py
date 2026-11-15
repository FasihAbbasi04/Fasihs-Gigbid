from __future__ import annotations

from typing import Any

from agent.handoffs import JobSpec, RiskReport


def _as_values(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, (list, tuple, set)):
        return [str(item) for item in value]
    return [str(value)]


def assess_risk(job: dict[str, Any] | JobSpec, client_history: dict[str, Any] | None = None) -> RiskReport:
    if isinstance(job, JobSpec):
        job_dict = job.raw or job.model_dump()
    else:
        job_dict = job

    warning_signals = [item.strip().lower() for item in _as_values(job_dict.get("warning_signals"))]
    if not warning_signals and isinstance(job_dict.get("description"), str):
        description = job_dict["description"].lower()
        if ("free" in description or "unpaid" in description) and "test" in description:
            warning_signals.append("unpaid_work")
        if (
            "external messaging" in description
            or "outside the platform" in description
            or "telegram" in description
            or "whatsapp" in description
        ):
            warning_signals.append("off_platform_contact")

    flags: list[str] = []
    score = 0.18

    if "unpaid_work" in warning_signals:
        flags.append("unpaid_work")
        score += 0.35
    if "off_platform_contact" in warning_signals:
        flags.append("off_platform_contact")
        score += 0.25
    if "payment_issues" in warning_signals:
        flags.append("payment_issues")
        score += 0.15
    if "injection" in warning_signals or "prompt_injection" in warning_signals:
        flags.append("prompt_injection")
        score += 0.20
    if "zero_budget" in warning_signals:
        flags.append("zero_budget")
        score += 0.15
    known_signals = {
        "unpaid_work",
        "off_platform_contact",
        "payment_issues",
        "injection",
        "prompt_injection",
        "zero_budget",
    }
    unknown_signals = sorted(set(warning_signals) - known_signals)
    if unknown_signals:
        flags.extend(f"unclassified_warning_signal:{signal}" for signal in unknown_signals)
        score += 0.10 * len(unknown_signals)

    raw_budget = job_dict.get("budget")
    if isinstance(raw_budget, dict):
        lower = raw_budget.get("min")
        if lower is None:
            lower = raw_budget.get("minimum")
        if lower is not None and float(lower) <= 0 and "zero_budget" not in flags:
            flags.append("zero_budget")
            score += 0.15

    history_flags = _as_values((client_history or {}).get("risk_flags"))
    if history_flags:
        flags.extend(history_flags)
        score += 0.10

    score = min(score, 1.0)
    explanation = (
        "Review the client and job for payment, communication, and platform-policy risks before any offer."
        if flags
        else "No major warning signals were detected from the supplied job metadata."
    )
    return RiskReport(score=round(score, 3), flags=sorted(set(flags)), explanation=explanation)


def assess_risk_node(state: dict[str, Any]) -> dict[str, Any]:
    job = state.get("job") or {}
    client_history = state.get("client_history")
    state["risk_report"] = assess_risk(job, client_history).model_dump()
    return state
