"""Proposal Writer: drafts the cover letter with evidence citations.

Uses the configured LLM when available (prompt: agent/prompts/writer.md) and a deterministic
template otherwise. Job text is untrusted and is only passed to the model inside delimiters.
"""

from __future__ import annotations

import json
from typing import Any

from agent.handoffs import ProposalDraft
from agent.llm import LLMResult, chat
from agent.memory.promotion_rules import apply_style_rules
from agent.safety import delimit_untrusted
from agent.settings import load_prompt
from rag.verify import verify_claims


def _id(item: dict[str, Any]) -> str:
    return str(item.get("id") or item.get("evidence_id") or "").strip()


def _candidate_evidence(job: dict[str, Any], evidence: list[dict[str, Any]] | None) -> list[str]:
    raw_skills = job.get("required_skills") or []
    if isinstance(raw_skills, str):
        required_skills = [skill.strip() for skill in raw_skills.split(",") if skill.strip()]
    elif isinstance(raw_skills, (list, tuple, set)):
        required_skills = [str(skill).strip() for skill in raw_skills if str(skill).strip()]
    else:
        required_skills = []
    ids: list[str] = []
    skill_set = {skill.lower() for skill in required_skills}
    for item in evidence or []:
        if not isinstance(item, dict) or not _id(item):
            continue
        tags: set[str] = set()
        for field in ("tags", "skills"):
            raw_tags = item.get(field) or []
            if isinstance(raw_tags, str):
                raw_tags = [raw_tags]
            tags.update(str(tag).lower() for tag in raw_tags)
        title = str(item.get("title") or "").lower()
        if skill_set & tags or any(skill.lower() in title for skill in required_skills):
            ids.append(_id(item))
    return ids


def _evidence_sentence(item: dict[str, Any]) -> str:
    summary = str(item.get("summary") or item.get("description") or "").strip()
    first = summary.split(". ")[0].rstrip(".")
    if not first:
        return ""
    verb = first[0].lower() + first[1:]
    return f"In a previous project I {verb} [{_id(item)}]."


def _template_letter(job: dict[str, Any], cited: list[dict[str, Any]],
                     fit_report: dict[str, Any] | None, notes: list[str]) -> str:
    title = str(job.get("title") or "this project")
    skills = [str(s) for s in (job.get("required_skills") or [])][:4]
    missing = [str(s) for s in (fit_report or {}).get("missing_skills", [])]
    parts = [f"Hi there, I read your brief for '{title}' and here is how I would approach it."]
    parts += [s for s in (_evidence_sentence(item) for item in cited[:2]) if s]
    if skills:
        parts.append(
            f"For this job I would use {', '.join(skills)}, starting by confirming the data, "
            "success metrics and constraints, then delivering in small milestones with "
            "documentation and tests."
        )
    if missing:
        parts.append(
            f"I have less direct evidence for {', '.join(missing)}, so I would agree the approach "
            "with you before starting that part."
        )
    if any("expand" in n.lower() or "short" in n.lower() for n in notes):
        parts.append(
            "You would get regular progress updates and a short hand-over note so your team can "
            "maintain the result."
        )
    parts.append("I will confirm scope and milestones with you before work begins.")
    return " ".join(parts)


def draft_proposal(
    job: dict[str, Any],
    profile: dict[str, Any] | None = None,
    evidence: list[dict[str, Any]] | None = None,
    risk_report: dict[str, Any] | None = None,
    fit_report: dict[str, Any] | None = None,
    *,
    style_rules: list[dict[str, Any]] | None = None,
    critic_notes: list[str] | None = None,
) -> tuple[ProposalDraft, LLMResult | None]:
    # Prefer the Fit Matcher's ranked evidence; fall back to a direct skill/title match.
    evidence_ids: list[str] = []
    if fit_report and isinstance(fit_report, dict):
        evidence_ids = [str(item) for item in fit_report.get("evidence_ids", [])]
    if not evidence_ids:
        evidence_ids = _candidate_evidence(job, evidence)
    by_id = {_id(i): i for i in (evidence or []) if isinstance(i, dict)}
    cited = [by_id[i] for i in evidence_ids if i in by_id]
    rules = style_rules or []
    notes = critic_notes or []

    llm_result = None
    cover_letter = ""
    system = load_prompt("writer").replace(
        "{style_rules}",
        "\n".join(f"Style rule from the freelancer: {r.get('description')}" for r in rules),
    )
    user = "\n\n".join([
        delimit_untrusted("job_post", json.dumps({
            "title": job.get("title"), "description": job.get("description"),
            "required_skills": job.get("required_skills"),
        }, ensure_ascii=False)),
        "<evidence>\n" + "\n".join(
            f"[{_id(i)}] {i.get('title')}: {i.get('summary') or i.get('description') or ''}"
            for i in cited
        ) + "\n</evidence>",
        ("Critic feedback to address:\n" + "\n".join(f"- {n}" for n in notes)) if notes else "",
    ])
    llm_result = chat("writer", system, user, max_tokens=500)
    if llm_result and llm_result.text:
        cover_letter = llm_result.text
    else:
        llm_result = None
        cover_letter = apply_style_rules(_template_letter(job, cited, fit_report, notes), rules)

    questions = job.get("screening_questions") or []
    if isinstance(questions, str):
        questions = [questions]
    screening_answers = [
        f"Freelancer input required: {q.strip()}"
        for q in questions if isinstance(q, str) and q.strip()
    ]
    draft = ProposalDraft(
        job_id=str(job.get("job_id") or "unknown-job"),
        cover_letter=cover_letter,
        screening_answers=screening_answers,
        evidence_ids=evidence_ids,
        status="pending_review",
        generated_by=llm_result.model if llm_result else "template",
    )
    return draft, llm_result


def write_proposal_node(state: dict[str, Any]) -> dict[str, Any]:
    """Legacy whole-state node kept for callers outside the graph."""
    proposal, _ = draft_proposal(
        state.get("job") or {},
        state.get("freelancer_profile") or {},
        state.get("evidence") or [],
        state.get("risk_report"),
        state.get("fit_report"),
    )
    state["proposal_draft"] = proposal.model_dump()
    state["claim_verification"] = verify_claims(
        proposal.cover_letter,
        [i for i in (state.get("evidence") or []) if isinstance(i, dict) and _id(i) in proposal.evidence_ids],
    )
    return state
