"""Critic: checks grounding, personalisation and length; sends weak drafts back (max twice)."""

from __future__ import annotations

import json
from typing import Any

from agent.llm import LLMResult, chat
from agent.safety import delimit_untrusted
from agent.settings import load_prompt, section

_GENERIC_OPENINGS = ("i am interested", "i am writing", "dear sir", "i am passionate",
                     "i came across your job")


def review_proposal(proposal: dict[str, Any], risk_report: dict[str, Any] | None = None,
                    fit_report: dict[str, Any] | None = None,
                    claim_verification: list[dict[str, Any]] | None = None,
                    *, job: dict[str, Any] | None = None, revisions_used: int = 0,
                    use_llm: bool = True) -> tuple[dict[str, Any], LLMResult | None]:
    cfg = section("proposal")
    text = str(proposal.get("cover_letter") or "")
    lowered = text.lower()
    word_count = len(text.split())
    notes: list[str] = []

    if word_count < int(cfg.get("min_words", 25)):
        notes.append("Too short: expand with specific delivery detail for this job.")
    if word_count > int(cfg.get("max_words", 220)):
        notes.append("Too long: cut to the essentials.")
    if lowered.startswith(_GENERIC_OPENINGS) or any(
        lowered.split(".")[0].find(g) >= 0 for g in _GENERIC_OPENINGS
    ):
        notes.append("Generic opening: start with the client's problem.")
    unsupported = [c for c in (claim_verification or []) if c.get("status") == "unsupported"]
    if unsupported:
        notes.append("Remove or substantiate claims not supported by the cited evidence.")
    if proposal.get("evidence_ids") and not any(
        f"[{e}]" in text or e in text for e in proposal.get("evidence_ids", [])
    ) and "previous project" not in lowered:
        notes.append("Cite at least one portfolio evidence item.")
    skills = [str(s).lower() for s in ((job or {}).get("required_skills") or [])]
    if skills and not any(s in lowered for s in skills):
        notes.append("Not personalised: mention the client's required skills.")

    llm_result = None
    if use_llm and job is not None:
        llm_result = chat(
            "critic",
            load_prompt("critic"),
            delimit_untrusted("job_post", json.dumps(
                {"title": job.get("title"), "required_skills": job.get("required_skills")}
            )) + f"\n\nEvidence ids: {proposal.get('evidence_ids')}\n\nCover letter:\n{text}",
            max_tokens=200,
        )
        if llm_result and llm_result.text.strip().upper() != "PASS":
            notes += [line.lstrip("- ").strip() for line in llm_result.text.splitlines()
                      if line.strip().startswith("-")][:4]

    critique = {
        "status": "needs_revision" if notes else "passed",
        "notes": notes,
        "revisions_used": revisions_used,
        "word_count": word_count,
        "unsupported_claims": len(unsupported),
    }
    return critique, llm_result


def critic_node(state: dict[str, Any]) -> dict[str, Any]:
    """Legacy whole-state node kept for callers outside the graph."""
    critique, _ = review_proposal(
        state.get("proposal_draft") or {},
        state.get("risk_report") or {},
        state.get("fit_report") or {},
        state.get("claim_verification"),
        use_llm=False,
    )
    state["critique"] = critique
    return state
