from __future__ import annotations

import re
from pathlib import Path
from typing import Any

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


def check_compliance(job: dict[str, Any] | None, risk_report: dict[str, Any] | None = None) -> dict[str, Any]:
    raw_flags = (risk_report or {}).get("flags") or []
    if isinstance(raw_flags, str):
        raw_flags = [raw_flags]
    flags = {str(flag).strip() for flag in raw_flags if str(flag).strip()}
    policy = load_policy_rules()
    blocked = bool(flags)
    verdict = {
        "policy_clear": not blocked,
        "requires_human_review": True,
        "flags": sorted(flags),
        "policy_rules": policy,
        "reason": (
            "High-risk policy signals require manual review."
            if blocked
            else "No blocking policy signals detected; human approval is still required before any external action."
        ),
    }
    return verdict


def compliance_node(state: dict[str, Any]) -> dict[str, Any]:
    verdict = check_compliance(state.get("job"), state.get("risk_report"))
    state["compliance_verdict"] = verdict
    return state
