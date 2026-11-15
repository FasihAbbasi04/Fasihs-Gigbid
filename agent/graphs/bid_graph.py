from __future__ import annotations

from typing import Any

try:
    from langgraph.graph import END, START, StateGraph
except ModuleNotFoundError:  # pragma: no cover - fallback for minimal local environments.
    END = "__end__"
    START = "__start__"

    class StateGraph:  # minimal fallback used when langgraph is not installed
        def __init__(self, _state_schema: Any):
            self.nodes: dict[str, Any] = {}
            self.edges: dict[str, str] = {}
            self.conditional_edges: dict[str, tuple[Any, dict[str, str]]] = {}
            self.start_node: str | None = None

        def add_node(self, name: str, fn: Any) -> None:
            self.nodes[name] = fn

        def add_edge(self, src: str, dst: str) -> None:
            if src == START:
                self.start_node = dst
            else:
                self.edges[src] = dst

        def add_conditional_edges(self, node: str, route_fn: Any, mapping: dict[str, str]) -> None:
            self.conditional_edges[node] = (route_fn, mapping)

        def compile(self):
            return self

        def invoke(self, state: dict[str, Any]) -> dict[str, Any]:
            current = dict(state)
            if self.start_node is None:
                return current
            current = self.nodes[self.start_node](current)
            visited: set[str] = set()
            node_name = self.start_node
            while node_name in self.nodes and node_name not in visited:
                visited.add(node_name)
                next_name = self.edges.get(node_name)
                if next_name is None:
                    route = self.conditional_edges.get(node_name)
                    if route is None:
                        break
                    fn, mapping = route
                    route_name = fn(current)
                    if route_name in mapping:
                        next_name = mapping[route_name]
                    else:
                        next_name = None
                if next_name is None or next_name == END:
                    break
                current = self.nodes[next_name](current)
                node_name = next_name
            return current

from agent.nodes.analyst import analyze_job_node
from agent.nodes.compliance import compliance_node
from agent.nodes.critic import critic_node
from agent.nodes.fit_matcher import fit_matcher_node
from agent.nodes.pricing import pricing_node
from agent.nodes.risk_assessor import assess_risk_node
from agent.nodes.writer import write_proposal_node
from agent.state import GigBidState


def _approval_node(state: dict[str, Any]) -> dict[str, Any]:
    state["approval_status"] = "pending_human_review"
    state["external_action_allowed"] = False
    return state


def _route_after_critic(state: dict[str, Any]) -> str:
    critique = state.get("critique") or {}
    if critique.get("status") == "needs_revision" and int(state.get("revision_count", 0)) < 1:
        return "revise_proposal"
    return "compliance_guard"


def _revise_proposal_node(state: dict[str, Any]) -> dict[str, Any]:
    proposal = state.get("proposal_draft") or {}
    addition = "Before starting, I would confirm the scope, milestones, and acceptance criteria with you."
    cover_letter = str(proposal.get("cover_letter") or "").strip()
    if addition not in cover_letter:
        proposal["cover_letter"] = f"{cover_letter} {addition}".strip()
    state["proposal_draft"] = proposal
    state["revision_count"] = int(state.get("revision_count", 0)) + 1
    return state


def _compliance_guard_node(state: dict[str, Any]) -> dict[str, Any]:
    compliance_node(state)
    critique = state.get("critique") or {}
    if critique.get("unsupported_claims", 0):
        verdict = state.get("compliance_verdict") or {}
        verdict["policy_clear"] = False
        verdict["reason"] = "Unsupported proposal claims must be removed or substantiated before approval."
        state["compliance_verdict"] = verdict
    return state


def build_bid_graph():
    workflow = StateGraph(GigBidState)
    workflow.add_node("analyze_job", analyze_job_node)
    workflow.add_node("assess_risk", assess_risk_node)
    workflow.add_node("match_fit", fit_matcher_node)
    workflow.add_node("price_proposal", pricing_node)
    workflow.add_node("write_proposal", write_proposal_node)
    workflow.add_node("critic", critic_node)
    workflow.add_node("revise_proposal", _revise_proposal_node)
    workflow.add_node("compliance_guard", _compliance_guard_node)
    workflow.add_node("approval", _approval_node)

    workflow.add_edge(START, "analyze_job")
    workflow.add_edge("analyze_job", "assess_risk")
    workflow.add_edge("assess_risk", "match_fit")
    workflow.add_edge("match_fit", "price_proposal")
    workflow.add_edge("price_proposal", "write_proposal")
    workflow.add_edge("write_proposal", "critic")
    workflow.add_conditional_edges(
        "critic",
        _route_after_critic,
        {"revise_proposal": "revise_proposal", "compliance_guard": "compliance_guard"},
    )
    workflow.add_edge("revise_proposal", "critic")
    workflow.add_edge("compliance_guard", "approval")
    workflow.add_edge("approval", END)

    return workflow.compile()
