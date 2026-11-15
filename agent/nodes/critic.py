from __future__ import annotations

from typing import Any


def review_proposal(proposal: dict[str, Any], risk_report: dict[str, Any] | None = None,
                   fit_report: dict[str, Any] | None = None,
                   claim_verification: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    text = str(proposal.get("cover_letter") or "")
    word_count = len(text.split())
    risk_score = float((risk_report or {}).get("score", 0.0) or 0.0)
    fit_score = float((fit_report or {}).get("score", 0.5) or 0.5)

    status = "passed"
    notes: list[str] = []
    if word_count < 25:
        status = "needs_revision"
        notes.append("Expand the cover letter with more specific project fit and delivery detail.")
    if risk_score > 0.7:
        status = "needs_revision"
        notes.append("High-risk job requires human review and explicit approval before continuing.")
    if fit_score < 0.6:
        status = "needs_revision"
        notes.append("The proposal should better match the required skills or present a realistic scope.")
    unsupported_claims = [
        claim for claim in (claim_verification or [])
        if claim.get("status") == "unsupported"
    ]
    if unsupported_claims:
        status = "needs_revision"
        notes.append("Remove or substantiate claims not supported by the cited portfolio evidence.")

    return {
        "status": status,
        "notes": notes,
        "revisions_used": 0,
        "word_count": word_count,
        "unsupported_claims": len(unsupported_claims),
    }


def critic_node(state: dict[str, Any]) -> dict[str, Any]:
    proposal = state.get("proposal_draft") or {}
    risk_report = state.get("risk_report") or {}
    fit_report = state.get("fit_report") or {}
    critique = review_proposal(
        proposal,
        risk_report,
        fit_report,
        state.get("claim_verification"),
    )
    state["critique"] = critique
    state["proposal_draft"] = {**proposal, "status": "pending_review"}
    return state
