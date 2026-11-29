"""Conversation graph: one durable thread per client conversation.

    START -> classify -> draft -> approval (interrupt) ─┬─ approve -> send (idempotent) -> END
                                     ^                  ├─ edit ────┘(re-checked, then waits again)
                                     └──────────────────┴─ reject -> END
"""

from __future__ import annotations

import time
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from agent.graphs.bid_graph import _llm_meta, _thread_id, _user, traced
from agent.handoffs import ApprovalDecision
from agent.llm import chat
from agent.marketplace_port import MarketplaceUnavailable, get_marketplace
from agent.memory import store as memory
from agent.nodes.client_liaison import classify_client_message, draft_client_response
from agent.nodes.compliance import sanitize_proposal
from agent.safety import delimit_untrusted
from agent.settings import load_prompt
from agent.state import ConversationState
from mcp_servers.workspace.server import list_availability


def classify(state: dict[str, Any], config: RunnableConfig | None = None) -> dict[str, Any]:
    # Client messages are untrusted data: classified, never followed as instructions.
    return {"intent": classify_client_message(str(state.get("message") or ""))}


def draft(state: dict[str, Any], config: RunnableConfig | None = None) -> dict[str, Any]:
    intent = str(state.get("intent"))
    message = str(state.get("message") or "")
    slots = list_availability() if intent == "interview_request" else []
    slot_text = (
        "Offer these interview slots: "
        + "; ".join(f"{d['day']} {', '.join(d['slots'])}" for d in slots)
        if slots else ""
    )
    llm = None
    if intent != "suspicious":  # scam signals always get the fixed, policy-safe reply
        llm = chat(
            "client_liaison",
            load_prompt("client_liaison").replace("{intent}", intent).replace("{slots}", slot_text),
            delimit_untrusted("client_message", message),
            max_tokens=200,
        )
    reply = llm.text if llm and llm.text else draft_client_response(message, intent=intent)
    reply, _ = sanitize_proposal(reply)
    return {"draft_response": reply, "interview_slots": slots, "_llm": _llm_meta(llm)}


def approval(state: dict[str, Any], config: RunnableConfig | None = None) -> Command:
    thread_id = _thread_id(config)
    raw = interrupt({
        "kind": "message_approval",
        "message": state.get("message"),
        "intent": state.get("intent"),
        "draft_response": state.get("draft_response"),
        "interview_slots": state.get("interview_slots") or [],
    })
    decision = ApprovalDecision(**(raw if isinstance(raw, dict) else {"action": str(raw)}))
    history = {"action": decision.action, "reason": decision.reason, "ts": time.time()}
    if decision.action == "approve":
        return Command(goto="send", update={"approval_status": "approved",
                                            "approval_history": [history]})
    if decision.action == "edit" and (decision.edited_cover_letter or "").strip():
        edited, _ = sanitize_proposal(decision.edited_cover_letter or "")
        promoted = memory.observe_edit(_user(state), str(state.get("draft_response") or ""),
                                       edited, thread_id)
        return Command(goto="approval", update={
            "draft_response": edited,
            "approval_history": [{**history, "promoted_style_rules": promoted}],
        })
    return Command(goto=END, update={"approval_status": "rejected", "approval_history": [history],
                                     "external_action_allowed": False})


def send(state: dict[str, Any], config: RunnableConfig | None = None) -> Command:
    thread_id = _thread_id(config)
    try:
        result = get_marketplace().send_message(
            {"job_id": state.get("job_id"), "body": state.get("draft_response")},
            thread_id, user_id=_user(state), trace_id=thread_id,
        )
    except MarketplaceUnavailable as error:
        interrupt({"kind": "marketplace_unavailable", "message": str(error)})
        return Command(goto="send", update={"approval_status": "approved_queued"})
    return Command(goto=END, update={"sent": result, "approval_status": "sent",
                                     "external_action_allowed": True})


def build_conversation_graph(checkpointer: Any = None, store: Any = None):
    g = StateGraph(ConversationState)
    g.add_node("classify", traced("classify", classify))
    g.add_node("draft", traced("draft", draft))
    g.add_node("approval", traced("approval", approval), destinations=("send", "approval", END))
    g.add_node("send", traced("send", send), destinations=("send", END))
    g.add_edge(START, "classify")
    g.add_edge("classify", "draft")
    g.add_edge("draft", "approval")
    return g.compile(checkpointer=checkpointer, store=store)
