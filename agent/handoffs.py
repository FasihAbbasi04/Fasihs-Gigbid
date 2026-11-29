"""Typed hand-offs exchanged between agents.

Anything a later step decides on travels as one of these Pydantic objects, never as free text.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class JobSpec(BaseModel):
    job_id: str
    title: str
    description: str = ""
    deliverables: list[str] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)
    budget_min: float | None = None
    budget_max: float | None = None
    client_id: str | None = None
    category: str = "general"
    warning_signals: list[str] = Field(default_factory=list)
    screening_questions: list[str] = Field(default_factory=list)
    connects_cost: int = Field(default=0, ge=0)
    raw: dict[str, Any] = Field(default_factory=dict)


class RiskReport(BaseModel):
    score: float = Field(ge=0, le=1)
    flags: list[str] = Field(default_factory=list)
    explanation: str


class FitReport(BaseModel):
    score: float = Field(ge=0, le=1)
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    # requirement -> evidence ids that prove it
    requirement_evidence: dict[str, list[str]] = Field(default_factory=dict)


class BidDecision(BaseModel):
    action: Literal["bid", "watch", "skip"]
    reasons: list[str] = Field(default_factory=list)
    fit_score: float = Field(ge=0, le=1)
    risk_score: float = Field(ge=0, le=1)


class PriceQuote(BaseModel):
    job_id: str
    title: str
    recommended_price: float = Field(ge=0)
    currency: str = "USD"
    budget_min: float | None = None
    budget_max: float | None = None
    connects_cost: int = Field(default=0, ge=0)
    connects_worth_it: bool = True
    rationale: str


class ClaimCheck(BaseModel):
    claim: str
    status: Literal["supported", "partly_supported", "unsupported", "not_verifiable"]
    evidence_ids: list[str] = Field(default_factory=list)


class ProposalDraft(BaseModel):
    job_id: str
    cover_letter: str
    screening_answers: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    status: str = "pending_review"
    generated_by: str = "template"


class Critique(BaseModel):
    status: Literal["passed", "needs_revision"]
    notes: list[str] = Field(default_factory=list)
    word_count: int = 0
    unsupported_claims: int = 0
    revisions_used: int = 0


class ComplianceVerdict(BaseModel):
    policy_clear: bool
    requires_human_review: bool = True
    flags: list[str] = Field(default_factory=list)
    violations: list[str] = Field(default_factory=list)
    policy_rules: list[str] = Field(default_factory=list)
    reason: str


class ApprovalDecision(BaseModel):
    """What the human sends back to resume an interrupted thread."""

    action: Literal["approve", "edit", "reject"]
    edited_cover_letter: str | None = Field(default=None, max_length=8000)
    reason: str | None = Field(default=None, max_length=1000)
