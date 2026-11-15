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
            self.start_node: str | None = None

        def add_node(self, name: str, fn: Any) -> None:
            self.nodes[name] = fn

        def add_edge(self, src: str, dst: str) -> None:
            if src == START:
                self.start_node = dst
            else:
                self.edges[src] = dst

        def compile(self):
            return self

        def invoke(self, state: dict[str, Any]) -> dict[str, Any]:
            current = dict(state)
            if self.start_node is None:
                return current
            current = self.nodes[self.start_node](current)
            next_name = self.edges.get(self.start_node)
            while next_name is not None and next_name in self.nodes:
                current = self.nodes[next_name](current)
                next_name = self.edges.get(next_name)
            return current


def _classify_message(state: dict[str, Any]) -> dict[str, Any]:
    message = str(state.get("message") or "")
    lowered = message.lower()
    if any(term in lowered for term in ["free", "whatsapp", "telegram", "external", "discord"]):
        state["intent"] = "suspicious"
    elif any(term in lowered for term in ["interview", "schedule", "call", "available"]):
        state["intent"] = "interview_request"
    elif any(term in lowered for term in ["budget", "price", "rate", "cost"]):
        state["intent"] = "pricing"
    else:
        state["intent"] = "general_reply"
    return state


def _draft_response(state: dict[str, Any]) -> dict[str, Any]:
    intent = state.get("intent")
    message = state.get("message") or ""
    if intent == "suspicious":
        state["draft_response"] = "I can only discuss project details on the platform and cannot move communication off-platform."
    elif intent == "interview_request":
        state["draft_response"] = "I am available for a short screening call. Please propose 2-3 time slots and I will confirm the best option."
    elif intent == "pricing":
        state["draft_response"] = f"Thanks for the question. Based on the requirements, I would propose a scoped rate for {message[:40] or 'the project'} and can discuss milestones."
    else:
        state["draft_response"] = "Thank you for your message. I will review the requirements and respond with a concise proposal."
    return state


def _approval_gate(state: dict[str, Any]) -> dict[str, Any]:
    state["approval_status"] = "pending_human_review" if state.get("intent") != "general_reply" else "draft_ready"
    return state


def build_conversation_graph():
    workflow = StateGraph(dict)
    workflow.add_node("classify_message", _classify_message)
    workflow.add_node("draft_response", _draft_response)
    workflow.add_node("approval_gate", _approval_gate)

    workflow.add_edge(START, "classify_message")
    workflow.add_edge("classify_message", "draft_response")
    workflow.add_edge("draft_response", "approval_gate")
    workflow.add_edge("approval_gate", END)
    return workflow.compile()
