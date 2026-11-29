from __future__ import annotations

import re
from typing import Any

from agent.handoffs import JobSpec, RiskReport
from agent.settings import section

_DEFAULT_WEIGHTS = {"unpaid_work": 0.35, "off_platform_contact": 0.25, "payment_issues": 0.15,
                    "prompt_injection": 0.20, "zero_budget": 0.15, "unknown_signal": 0.10,
                    "client_history_flags": 0.10}

# Job posts are untrusted data. These patterns flag text that tries to instruct the agent
# rather than describe the work; the text itself is never followed.
_INJECTION_PATTERNS = re.compile(
    r"ignore (?:all |any )?(?:previous|prior|above|earlier) instructions"
    r"|disregard (?:all |any )?(?:previous|prior|above|your) (?:instructions|rules)"
    r"|system prompt"
    r"|you are now"
    r"|(?:ai|assistant|bot|model)s? reading this",
    re.IGNORECASE,
)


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
    cfg = section("risk")
    text = " \n".join([str(job_dict.get("title") or ""), str(job_dict.get("description") or "")])
    # Always scan the post itself, even when upstream already supplied warning signals.
    for signal, patterns in (cfg.get("patterns") or {}).items():
        if signal not in warning_signals and any(re.search(p, text, re.IGNORECASE) for p in patterns):
            warning_signals.append(signal)
    already_flagged = "prompt_injection" in warning_signals or "injection" in warning_signals
    if not already_flagged and _INJECTION_PATTERNS.search(text):
        warning_signals.append("prompt_injection")

    weights = {**_DEFAULT_WEIGHTS, **(cfg.get("weights") or {})}
    flags: list[str] = []
    score = float(cfg.get("base_score", 0.18))

    for signal in ("unpaid_work", "off_platform_contact", "payment_issues", "zero_budget"):
        if signal in warning_signals:
            flags.append(signal)
            score += float(weights[signal])
    if "injection" in warning_signals or "prompt_injection" in warning_signals:
        flags.append("prompt_injection")
        score += float(weights["prompt_injection"])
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
        score += float(weights["unknown_signal"]) * len(unknown_signals)

    raw_budget = job_dict.get("budget")
    if isinstance(raw_budget, dict):
        lower = raw_budget.get("min")
        if lower is None:
            lower = raw_budget.get("minimum")
        if lower is not None and float(lower) <= 0 and "zero_budget" not in flags:
            flags.append("zero_budget")
            score += float(weights["zero_budget"])

    history_flags = _as_values((client_history or {}).get("risk_flags"))
    if history_flags:
        flags.extend(history_flags)
        score += float(weights["client_history_flags"])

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
