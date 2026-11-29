"""Bid graph: one durable thread per job.

    START ─┬─ analyze_job ──┐
           ├─ assess_risk ──┼─> decide ─┬─ skip/watch ──────────────────────────> finalize ─> END
           └─ match_fit ────┘           └─ bid ─> price ─┬─ not worth Connects ─> finalize
                                                         └─> write ─> verify ─> critic ─┐
                                    (needs revision, at most max_revisions) <── write <─┤
                                                                                        v
                     ┌──────────── edit (diffed, style memory, re-checked) ──── compliance
                     v                                                                  │
                approval  ── interrupt() waits for the human ──<────────────────────────┘
                     ├─ approve ─> submit (idempotent; waits again if marketplace is down) ─> END
                     └─ reject  ─> END

Job Analyst, Risk Assessor and Fit Matcher run in parallel. Nothing leaves the system without
the approval interrupt, and the checkpointer lets a pending approval survive a restart.
"""

from __future__ import annotations

import difflib
import time
from collections.abc import Callable
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.errors import GraphInterrupt
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, RetryPolicy, interrupt

from agent.handoffs import ApprovalDecision, BidDecision, FitReport, RiskReport
from agent.llm import chat
from agent.marketplace_port import MarketplaceUnavailable, get_marketplace
from agent.memory import store as memory
from agent.nodes.analyst import extract_job_spec
from agent.nodes.compliance import check_compliance, sanitize_proposal
from agent.nodes.critic import review_proposal
from agent.nodes.fit_matcher import match_fit
from agent.nodes.pricing import estimate_price
from agent.nodes.risk_assessor import assess_risk
from agent.nodes.writer import draft_proposal
from agent.persistence import record_trace
from agent.safety import delimit_untrusted
from agent.settings import budget, load_prompt, section, threshold
from agent.state import GigBidState
from rag.verify import remove_unsupported, verify_claims

_RETRY = RetryPolicy(max_attempts=2, initial_interval=0.2)
_LLM_RISK_LABELS = {"unpaid_work", "off_platform_contact", "payment_issues", "prompt_injection",
                    "zero_budget", "scope_mismatch"}


def _thread_id(config: RunnableConfig | dict[str, Any] | None) -> str:
    return str(((config or {}).get("configurable") or {}).get("thread_id") or "adhoc")


def _user(state: dict[str, Any]) -> str:
    return str(state.get("user_id") or "demo")


def traced(name: str, fn: Callable[..., Any]) -> Callable[..., Any]:
    """Wrap a node: time it, count the step, and write an execution-trace row."""

    def wrapper(state: dict[str, Any], config: RunnableConfig) -> Any:
        thread_id = _thread_id(config)
        started = time.perf_counter()
        record_trace(thread_id, name, "start")
        try:
            result = fn(state, config)
        except GraphInterrupt:
            record_trace(thread_id, name, "waiting_for_human",
                         duration_ms=(time.perf_counter() - started) * 1000)
            raise
        except Exception as error:
            record_trace(thread_id, name, "error", {"error": str(error)},
                         duration_ms=(time.perf_counter() - started) * 1000)
            raise
        update = result.update if isinstance(result, Command) else result
        update = dict(update or {})
        meta = update.pop("_llm", None) or {}
        update["steps"] = 1
        if meta.get("tokens"):
            update["tokens_used"] = int(meta["tokens"])
        record_trace(
            thread_id, name, "end",
            {k: v for k, v in update.items() if k not in {"steps"}},
            duration_ms=(time.perf_counter() - started) * 1000,
            tokens=int(meta.get("tokens", 0)), cost_usd=float(meta.get("cost", 0.0)),
        )
        if isinstance(result, Command):
            return Command(goto=result.goto, update=update, graph=result.graph)
        return update

    wrapper.__name__ = name
    return wrapper


def _llm_meta(*results: Any) -> dict[str, Any]:
    results = [r for r in results if r is not None]
    return {
        "tokens": sum(r.total_tokens for r in results),
        "cost": sum(r.cost_usd for r in results),
        "models": [r.model for r in results],
    }


# ------------------------------------------------------------------ parallel analysis


def analyze_job(state: dict[str, Any], config: Any = None) -> dict[str, Any]:
    return {"job_spec": extract_job_spec(state.get("job") or {}).model_dump()}


def assess_risk_node(state: dict[str, Any], config: Any = None) -> dict[str, Any]:
    job = state.get("job") or {}
    report = assess_risk(job, state.get("client_history"))
    llm = chat(
        "risk_assessor", load_prompt("risk_assessor"),
        delimit_untrusted("job_post", f"{job.get('title', '')}\n{job.get('description', '')}"),
        max_tokens=40, temperature=0,
    )
    if llm:  # second opinion from a small model; only known labels are accepted
        labels = {lbl.strip().lower() for lbl in llm.text.replace("\n", ",").split(",")}
        extra = sorted((labels & _LLM_RISK_LABELS) - set(report.flags))
        if extra:
            report = RiskReport(
                score=min(1.0, report.score + 0.1 * len(extra)),
                flags=sorted(set(report.flags) | set(extra)),
                explanation=report.explanation + f" Model second opinion added: {', '.join(extra)}.",
            )
    return {"risk_report": report.model_dump(), "_llm": _llm_meta(llm)}


def match_fit_node(state: dict[str, Any], config: Any = None) -> dict[str, Any]:
    spec = extract_job_spec(state.get("job") or {})
    fit = match_fit(spec, state.get("freelancer_profile") or {}, state.get("evidence") or [],
                    winning_evidence=memory.winning_evidence(_user(state)))
    return {"fit_report": fit.model_dump()}


# ------------------------------------------------------------------ decision and pricing


def decide(state: dict[str, Any], config: Any = None) -> dict[str, Any]:
    risk = RiskReport(**state["risk_report"])
    fit = FitReport(**state["fit_report"])
    reasons: list[str] = []
    action = "bid"
    max_risk = threshold("maximum_risk_score", 0.7)
    min_fit = threshold("minimum_fit_score", 0.6)
    watch_fit = threshold("watch_fit_score", 0.45)
    blocking = sorted(set(risk.flags) & set(section("compliance").get("blocking_flags") or []))
    if blocking:
        action = "skip"
        reasons.append("Platform-policy red flags: " + ", ".join(f.replace("_", " ") for f in blocking) + ".")
    if risk.score > max_risk:
        action = "skip"
        reasons.append(f"Risk score {risk.score:.2f} exceeds the configured maximum of {max_risk:.2f}.")
    if fit.score < min_fit:
        if action != "skip" and fit.score >= watch_fit:
            action = "watch"
            reasons.append(
                f"Fit score {fit.score:.2f} is below {min_fit:.2f} but above {watch_fit:.2f}: watch, don't bid yet."
            )
        else:
            action = "skip"
            reasons.append(f"Fit score {fit.score:.2f} is below the configured minimum of {min_fit:.2f}.")
    if not reasons:
        reasons.append("Fit and risk are within the configured thresholds.")
    decision = BidDecision(action=action, reasons=reasons, fit_score=fit.score, risk_score=risk.score)
    return {"decision": action, "decision_reasons": reasons, "bid_decision": decision.model_dump()}


def price(state: dict[str, Any], config: Any = None) -> dict[str, Any]:
    quote = estimate_price(
        state.get("job_spec") or {}, RiskReport(**state["risk_report"]), FitReport(**state["fit_report"])
    )
    update: dict[str, Any] = {"price_quote": quote}
    if not quote["connects_worth_it"]:
        update["decision"] = "watch"
        update["decision_reasons"] = [
            *state.get("decision_reasons", []),
            "The Connects cost is not worth it at this price; watching instead of bidding.",
        ]
    return update


# ------------------------------------------------------------------ drafting loop


def write(state: dict[str, Any], config: Any = None) -> dict[str, Any]:
    revision = int(state.get("revision_count", 0))
    notes = (state.get("critique") or {}).get("notes", []) if revision else []
    draft, llm = draft_proposal(
        state.get("job") or {}, state.get("freelancer_profile") or {}, state.get("evidence") or [],
        state.get("risk_report"), state.get("fit_report"),
        style_rules=memory.style_rules(_user(state)), critic_notes=notes,
    )
    return {"proposal_draft": draft.model_dump(), "_llm": _llm_meta(llm)}


def verify(state: dict[str, Any], config: Any = None) -> dict[str, Any]:
    proposal = dict(state.get("proposal_draft") or {})
    ids = set(proposal.get("evidence_ids") or [])
    cited = [i for i in (state.get("evidence") or [])
             if isinstance(i, dict) and str(i.get("id") or i.get("evidence_id")) in ids]
    before = verify_claims(proposal.get("cover_letter", ""), cited)
    cleaned, removed = remove_unsupported(proposal.get("cover_letter", ""), before)
    after = verify_claims(cleaned, cited)
    proposal["cover_letter"] = cleaned
    return {
        "proposal_draft": proposal,
        "claim_verification": after,
        "claims_removed": removed,
        "unsupported_before": sum(1 for c in before if c["status"] == "unsupported"),
        "unsupported_after": sum(1 for c in after if c["status"] == "unsupported"),
    }


def critic(state: dict[str, Any], config: Any = None) -> dict[str, Any]:
    critique, llm = review_proposal(
        state.get("proposal_draft") or {}, state.get("risk_report"), state.get("fit_report"),
        state.get("claim_verification"), job=state.get("job") or {},
        revisions_used=int(state.get("revision_count", 0)),
    )
    return {"critique": critique, "critique_history": [critique], "_llm": _llm_meta(llm)}


def revise(state: dict[str, Any], config: Any = None) -> dict[str, Any]:
    return {"revision_count": int(state.get("revision_count", 0)) + 1}


def compliance(state: dict[str, Any], config: Any = None) -> dict[str, Any]:
    proposal = dict(state.get("proposal_draft") or {})
    verdict = check_compliance(state.get("job"), state.get("risk_report"), proposal.get("cover_letter"))
    cleaned, _ = sanitize_proposal(proposal.get("cover_letter", ""))
    proposal["cover_letter"] = cleaned
    return {"compliance_verdict": verdict, "proposal_draft": proposal}


# ------------------------------------------------------------------ human approval


def _submission_payload(state: dict[str, Any]) -> dict[str, Any]:
    proposal = state.get("proposal_draft") or {}
    quote = state.get("price_quote") or {}
    return {
        "job_id": proposal.get("job_id"),
        "cover_letter": proposal.get("cover_letter"),
        "screening_answers": proposal.get("screening_answers") or [],
        "bid_amount": quote.get("recommended_price"),
        "connects_cost": quote.get("connects_cost", 0),
    }


def approval(state: dict[str, Any], config: Any = None) -> Command:
    thread_id = _thread_id(config)
    verdict = state.get("compliance_verdict") or {}
    try:
        preview = get_marketplace().submit_proposal(
            _submission_payload(state), thread_id, dry_run=True, user_id=_user(state),
            trace_id=thread_id,
        )
    except MarketplaceUnavailable as error:
        preview = {"dry_run": True, "error": f"Marketplace unavailable: {error}"}
    evidence_by_id = {str(i.get("id") or i.get("evidence_id")): i
                      for i in (state.get("evidence") or []) if isinstance(i, dict)}
    payload = {
        "kind": "proposal_approval",
        "draft": state.get("proposal_draft"),
        "claims": [
            {**c, "evidence": [evidence_by_id.get(e, {"id": e}) for e in c.get("evidence_ids", [])]}
            for c in state.get("claim_verification") or []
        ],
        "risk_report": state.get("risk_report"),
        "price_quote": state.get("price_quote"),
        "compliance_verdict": verdict,
        "dry_run_preview": preview,
        "can_approve": bool(verdict.get("policy_clear")),
    }
    raw = interrupt(payload)
    decision = ApprovalDecision(**(raw if isinstance(raw, dict) else {"action": str(raw)}))
    history = {"action": decision.action, "reason": decision.reason, "ts": time.time()}

    if decision.action == "approve":
        if not verdict.get("policy_clear"):
            # Server-side enforcement: a blocked draft cannot be approved, whatever the UI sends.
            return Command(goto="approval", update={
                "approval_history": [{**history, "action": "approve_refused",
                                      "reason": "Compliance Guard blocked this draft."}],
                "dry_run_preview": preview,
            })
        return Command(goto="submit", update={
            "approval_status": "approved", "approval_history": [history],
            "dry_run_preview": preview, "external_action_allowed": True,
        })
    if decision.action == "edit":
        original = (state.get("proposal_draft") or {}).get("cover_letter", "")
        edited = (decision.edited_cover_letter or "").strip()
        if not edited:
            return Command(goto="approval", update={"approval_history": [
                {**history, "action": "edit_ignored", "reason": "Empty edit."}]})
        diff = list(difflib.unified_diff(original.split(". "), edited.split(". "), lineterm="", n=0))
        promoted = memory.observe_edit(_user(state), original, edited, thread_id)
        proposal = {**(state.get("proposal_draft") or {}), "cover_letter": edited,
                    "generated_by": "human_edit"}
        return Command(goto="compliance", update={
            "proposal_draft": proposal,
            "approval_history": [{**history, "diff": diff, "promoted_style_rules": promoted}],
        })
    return Command(goto=END, update={
        "approval_status": "rejected", "approval_history": [history],
        "external_action_allowed": False, "status": "rejected",
    })


def submit(state: dict[str, Any], config: Any = None) -> Command:
    """Exactly-once: the thread id is the idempotency key, so a retry never double-submits."""
    thread_id = _thread_id(config)
    try:
        result = get_marketplace().submit_proposal(
            _submission_payload(state), thread_id, dry_run=False, user_id=_user(state),
            trace_id=thread_id,
        )
    except MarketplaceUnavailable as error:
        # Degraded mode: keep the approved work queued and wait until someone retries.
        interrupt({"kind": "marketplace_unavailable", "message": str(error),
                   "action": "Retry once the marketplace is back."})
        return Command(goto="submit", update={"approval_status": "approved_queued"})
    return Command(goto=END, update={
        "submission": result, "approval_status": "submitted", "status": "submitted",
    })


def finalize(state: dict[str, Any], config: Any = None) -> dict[str, Any]:
    decision = state.get("decision")
    status = {"skip": "recommended_skip", "watch": "watching"}.get(str(decision), "needs_attention")
    verdict = state.get("compliance_verdict") or check_compliance(state.get("job"), state.get("risk_report"))
    return {"approval_status": status, "status": status, "external_action_allowed": False,
            "compliance_verdict": verdict}


def needs_attention(state: dict[str, Any], config: Any = None) -> dict[str, Any]:
    return {"status": "needs_attention", "approval_status": "needs_attention",
            "errors": [f"Token budget exceeded: {state.get('tokens_used', 0)} tokens."]}


# ------------------------------------------------------------------ routing


def _over_budget(state: dict[str, Any]) -> bool:
    return int(state.get("tokens_used", 0)) > budget("max_tokens_per_job", 12000)


def route_after_decide(state: dict[str, Any]) -> str:
    if _over_budget(state):
        return "needs_attention"
    return "price" if state.get("decision") == "bid" else "finalize"


def route_after_price(state: dict[str, Any]) -> str:
    return "write" if state.get("decision") == "bid" else "finalize"


def route_after_critic(state: dict[str, Any]) -> str:
    if _over_budget(state):
        return "needs_attention"
    critique = state.get("critique") or {}
    if critique.get("status") == "needs_revision" and int(state.get("revision_count", 0)) < budget(
        "max_revisions", 2
    ):
        return "revise"
    return "compliance"


def build_bid_graph(checkpointer: Any = None, store: Any = None):
    g = StateGraph(GigBidState)
    for name, fn in [
        ("analyze_job", analyze_job), ("assess_risk", assess_risk_node), ("match_fit", match_fit_node),
        ("decide", decide), ("price", price), ("write", write), ("verify", verify),
        ("critic", critic), ("revise", revise), ("compliance", compliance),
        ("finalize", finalize), ("needs_attention", needs_attention),
    ]:
        g.add_node(name, traced(name, fn), retry_policy=_RETRY)
    g.add_node("approval", traced("approval", approval), destinations=("submit", "compliance", "approval", END))
    g.add_node("submit", traced("submit", submit), destinations=("submit", END))

    for branch in ("analyze_job", "assess_risk", "match_fit"):
        g.add_edge(START, branch)
    g.add_edge(["analyze_job", "assess_risk", "match_fit"], "decide")
    g.add_conditional_edges("decide", route_after_decide, ["price", "finalize", "needs_attention"])
    g.add_conditional_edges("price", route_after_price, ["write", "finalize"])
    g.add_edge("write", "verify")
    g.add_edge("verify", "critic")
    g.add_conditional_edges("critic", route_after_critic, ["revise", "compliance", "needs_attention"])
    g.add_edge("revise", "write")
    g.add_edge("compliance", "approval")
    g.add_edge("finalize", END)
    g.add_edge("needs_attention", END)
    return g.compile(checkpointer=checkpointer, store=store)


def graph_config(thread_id: str) -> dict[str, Any]:
    return {"configurable": {"thread_id": thread_id},
            "recursion_limit": budget("max_graph_steps", 30)}


def thread_snapshot(graph: Any, thread_id: str) -> dict[str, Any]:
    """State values plus any pending interrupt payload for a thread."""
    snap = graph.get_state(graph_config(thread_id))
    pending = [i.value for t in snap.tasks for i in (t.interrupts or [])]
    return {"values": dict(snap.values or {}), "next": list(snap.next or ()),
            "interrupt": pending[0] if pending else None}


__all__ = ["build_bid_graph", "graph_config", "section", "thread_snapshot"]
