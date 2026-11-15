from __future__ import annotations

from typing import Any

from agent.handoffs import ProposalDraft
from rag.verify import verify_claims


def _candidate_evidence(job: dict[str, Any], evidence: list[dict[str, Any]] | None) -> list[str]:
    raw_skills = job.get("required_skills") or []
    if isinstance(raw_skills, str):
        required_skills = [skill.strip() for skill in raw_skills.split(",") if skill.strip()]
    elif isinstance(raw_skills, (list, tuple, set)):
        required_skills = [str(skill).strip() for skill in raw_skills if str(skill).strip()]
    else:
        required_skills = []
    if not evidence:
        return []

    ids: list[str] = []
    skill_set = {skill.lower() for skill in required_skills}
    for item in evidence:
        if not isinstance(item, dict):
            continue
        item_id = str(item.get("id") or item.get("evidence_id") or "").strip()
        if not item_id:
            continue
        raw_tags = item.get("tags") or []
        if isinstance(raw_tags, str):
            raw_tags = [raw_tags]
        tags = {str(tag).lower() for tag in raw_tags}
        title = str(item.get("title") or "").lower()
        if skill_set & tags or any(skill.lower() in title for skill in required_skills):
            ids.append(item_id)
    return ids


def draft_proposal(
    job: dict[str, Any],
    profile: dict[str, Any] | None = None,
    evidence: list[dict[str, Any]] | None = None,
    risk_report: dict[str, Any] | None = None,
    fit_report: dict[str, Any] | None = None,
) -> ProposalDraft:
    job_title = str(job.get("title") or "the requested project")
    client_name = str(job.get("client_id") or "client")
    evidence_ids = _candidate_evidence(job, evidence)
    if not evidence_ids and fit_report and isinstance(fit_report, dict):
        evidence_ids = [str(item) for item in fit_report.get("evidence_ids", [])]

    cited_evidence = [
        item for item in (evidence or [])
        if isinstance(item, dict)
        and str(item.get("id") or item.get("evidence_id") or "") in evidence_ids
    ]
    evidence_titles = [
        str(item.get("title")).strip()
        for item in cited_evidence
        if str(item.get("title") or "").strip()
    ]
    if evidence_titles:
        evidence_note = f"Relevant portfolio evidence to review: {', '.join(evidence_titles[:3])}."
    else:
        evidence_note = "I would first confirm the project requirements and agree on measurable acceptance criteria."
    flags = (risk_report or {}).get("flags") or []
    safety_note = (
        "The job terms need a human policy review before any commitment."
        if flags
        else "I will confirm scope and milestones before work begins."
    )
    cover_letter = (
        f"Hi {client_name}, I am interested in the '{job_title}' project. {evidence_note} "
        f"I would clarify the data, success metrics, constraints, and milestones, then propose a reproducible delivery plan "
        f"with appropriate documentation and testing. {safety_note}"
    )

    screening_answers = []
    questions = job.get("screening_questions") or []
    if isinstance(questions, str):
        questions = [questions]
    for question in questions:
        if isinstance(question, str) and question.strip():
            screening_answers.append(f"Freelancer input required: {question.strip()}")

    return ProposalDraft(
        job_id=str(job.get("job_id") or "unknown-job"),
        cover_letter=cover_letter,
        screening_answers=screening_answers,
        evidence_ids=evidence_ids,
        status="pending_review",
    )


def write_proposal_node(state: dict[str, Any]) -> dict[str, Any]:
    proposal = draft_proposal(
        state.get("job") or {},
        state.get("freelancer_profile") or {},
        state.get("evidence") or [],
        state.get("risk_report"),
        state.get("fit_report"),
    )
    state["proposal_draft"] = proposal.model_dump()
    state["claim_verification"] = verify_claims(
        proposal.cover_letter,
        [
            item
            for item in (state.get("evidence") or [])
            if isinstance(item, dict)
            and str(item.get("id") or item.get("evidence_id") or "") in proposal.evidence_ids
        ],
    )
    return state
