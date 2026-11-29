from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from agent.settings import section

_POLICY_PATH = Path(__file__).resolve().parents[2] / "data" / "policy_pack" / "marketplace_policy.md"


def load_policy_rules() -> list[str]:
    if not _POLICY_PATH.exists():
        raise FileNotFoundError(f"Policy pack not found: {_POLICY_PATH}")
    lines = _POLICY_PATH.read_text(encoding="utf-8").splitlines()
    rules: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        numbered_rule = re.match(r"^\d+\.\s+(.*)$", stripped)
        if numbered_rule:
            rules.append(numbered_rule.group(1).strip())
        elif rules:
            rules[-1] = f"{rules[-1]} {stripped}"
    return rules


_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE = re.compile(r"(?<![\w.])\+?\d[\d\s().-]{7,}\d\b")
_URL = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_SENT = re.compile(r"(?<=[.!?])\s+")


def _blocking_flags() -> set[str]:
    return set(section("compliance").get("blocking_flags") or [
        "unpaid_work", "off_platform_contact", "payment_issues", "zero_budget",
    ])


def sanitize_proposal(text: str) -> tuple[str, list[str]]:
    """Remove contact details, links and banned phrases (e.g. guarantees) from a draft."""
    violations: list[str] = []
    if _EMAIL.search(text) or _PHONE.search(text):
        violations.append("contact_details_removed")
        text = _PHONE.sub("[removed]", _EMAIL.sub("[removed]", text))
    if _URL.search(text):
        violations.append("external_link_removed")
        text = _URL.sub("[removed]", text)
    banned = [str(b).lower() for b in section("proposal").get("banned_phrases") or []]
    kept = []
    for sentence in _SENT.split(text.strip()):
        hit = next((b for b in banned if b in sentence.lower()), None)
        if hit:
            violations.append(f"banned_phrase_removed:{hit}")
        else:
            kept.append(sentence)
    return " ".join(kept), violations


def check_compliance(job: dict[str, Any] | None, risk_report: dict[str, Any] | None = None,
                     proposal_text: str | None = None) -> dict[str, Any]:
    raw_flags = (risk_report or {}).get("flags") or []
    if isinstance(raw_flags, str):
        raw_flags = [raw_flags]
    flags = {str(flag).strip() for flag in raw_flags if str(flag).strip()}
    blocking = sorted(flag for flag in flags if flag in _blocking_flags())
    warnings = sorted(flags - set(blocking))
    violations: list[str] = []
    if proposal_text is not None:
        _, violations = sanitize_proposal(proposal_text)
    policy = load_policy_rules()
    if blocking:
        reason = "Blocked: " + ", ".join(f.replace("_", " ") for f in blocking) + " breaks platform policy."
    elif warnings:
        reason = (
            "Clear to review, with warnings: " + ", ".join(w.replace("_", " ") for w in warnings)
            + ". Check the draft ignores them; human approval is still required."
        )
    else:
        reason = "No blocking policy signals detected; human approval is still required before any external action."
    return {
        "policy_clear": not blocking,
        "requires_human_review": True,
        "flags": sorted(flags),
        "blocking_flags": blocking,
        "warnings": warnings,
        "violations": violations,
        "policy_rules": policy,
        "reason": reason,
    }


def compliance_node(state: dict[str, Any]) -> dict[str, Any]:
    proposal = state.get("proposal_draft") or {}
    verdict = check_compliance(state.get("job"), state.get("risk_report"),
                               proposal.get("cover_letter"))
    state["compliance_verdict"] = verdict
    return state
