from __future__ import annotations

from typing import Any


def classify_client_message(message: str) -> str:
    lowered = (message or "").lower()
    if any(term in lowered for term in ["free", "whatsapp", "telegram", "external", "discord"]):
        return "suspicious"
    if any(term in lowered for term in ["interview", "schedule", "call", "available"]):
        return "interview_request"
    if any(term in lowered for term in ["budget", "price", "rate", "cost"]):
        return "pricing"
    return "general_reply"


def draft_client_response(message: str, *, intent: str | None = None) -> str:
    intent = intent or classify_client_message(message)
    if intent == "suspicious":
        return "I can only discuss project details on the official platform and will not move communication off-platform."
    if intent == "interview_request":
        return "I am available for a short screening conversation. Please share 2-3 time slots and I will confirm my availability."
    if intent == "pricing":
        return "Thank you for the question. I can propose a scoped rate after confirming project scope, milestones, and validation steps."
    return "Thank you for the message. I will review the requirements and respond with a concise proposal aligned to the agreed scope."


def client_liaison_node(state: dict[str, Any]) -> dict[str, Any]:
    message = str(state.get("message") or "")
    intent = classify_client_message(message)
    state["intent"] = intent
    state["draft_response"] = draft_client_response(message, intent=intent)
    state["approval_status"] = "pending_human_review" if intent != "general_reply" else "draft_ready"
    return state
