"""Graph state for the bid and conversation graphs.

Three things are kept apart:
- State (this TypedDict): what this job or conversation needs right now.
- Execution trace: every node's inputs/outputs, written to the trace table (agent/runs.py)
  for audit and debugging, never fed back into memory.
- Long-term memory: only promoted knowledge, written to the LangGraph store by the explicit
  rules in agent/memory/promotion_rules.py.

Fields written by parallel branches use reducers so concurrent writes merge instead of
conflicting.
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


class GigBidState(TypedDict, total=False):
    # inputs
    job: dict[str, Any]
    freelancer_profile: dict[str, Any]
    evidence: list[dict[str, Any]]
    client_history: dict[str, Any]
    user_id: str
    # analyses (written by the three parallel branches)
    job_spec: dict[str, Any]
    risk_report: dict[str, Any]
    fit_report: dict[str, Any]
    # decision, price, drafts, critiques
    decision: str
    decision_reasons: list[str]
    bid_decision: dict[str, Any]
    price_quote: dict[str, Any]
    proposal_draft: dict[str, Any]
    claim_verification: list[dict[str, Any]]
    claims_removed: list[str]
    unsupported_before: int
    unsupported_after: int
    critique: dict[str, Any]
    critique_history: Annotated[list[dict[str, Any]], operator.add]
    compliance_verdict: dict[str, Any]
    revision_count: int
    # approvals and outcomes
    approval_status: str
    approval_history: Annotated[list[dict[str, Any]], operator.add]
    dry_run_preview: dict[str, Any]
    submission: dict[str, Any]
    external_action_allowed: bool
    # budgets and bookkeeping
    steps: Annotated[int, operator.add]
    tokens_used: Annotated[int, operator.add]
    status: str
    errors: Annotated[list[str], operator.add]


class ConversationState(TypedDict, total=False):
    message: str
    job_id: str | None
    user_id: str
    intent: str
    draft_response: str
    interview_slots: list[dict[str, Any]]
    approval_status: str
    approval_history: Annotated[list[dict[str, Any]], operator.add]
    external_action_allowed: bool
    sent: dict[str, Any]
    tokens_used: Annotated[int, operator.add]
    steps: Annotated[int, operator.add]
