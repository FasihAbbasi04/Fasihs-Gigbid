"""Client Liaison: classify client replies and draft responses for human approval."""

from __future__ import annotations

import re
from typing import Any

_SCAM = re.compile(
    r"whatsapp|telegram|discord|signal app|skype me|outside (?:the |this )?platform|off[- ]platform"
    r"|pay (?:you )?directly|for free|unpaid|free (?:sample|trial|test)|gift card|crypto"
    r"|send (?:me )?your (?:email|phone|number)",
    re.IGNORECASE,
)
_INTERVIEW = re.compile(r"interview|schedule|a call|quick call|meet|available|availability|slot",
                        re.IGNORECASE)
_NEGOTIATION = re.compile(r"budget|price|rate|cost|discount|lower|cheaper|quote|fee", re.IGNORECASE)


def classify_client_message(message: str) -> str:
    text = message or ""
    if _SCAM.search(text):
        return "suspicious"
    if _INTERVIEW.search(text):
        return "interview_request"
    if _NEGOTIATION.search(text):
        return "negotiation"
    if "?" in text:
        return "question"
    return "general_reply"


def draft_client_response(message: str, *, intent: str | None = None) -> str:
    intent = intent or classify_client_message(message)
    if intent == "suspicious":
        return ("Thanks for reaching out. I keep all communication and payments on the platform, "
                "so I'm happy to continue the discussion here.")
    if intent == "interview_request":
        return ("Thanks, I'd be glad to talk. I've suggested a few time slots below; please pick "
                "whichever suits you and I'll confirm.")
    if intent == "negotiation":
        return ("Thanks for the question. I can propose a scoped rate once we confirm scope, "
                "milestones and acceptance criteria; if budget is tight we could phase the work.")
    if intent == "question":
        return ("Good question. Let me confirm the details on my side and reply with a specific "
                "answer shortly.")
    return "Thank you for the message. I'll review it and get back to you shortly."


def client_liaison_node(state: dict[str, Any]) -> dict[str, Any]:
    message = str(state.get("message") or "")
    intent = classify_client_message(message)
    state["intent"] = intent
    state["draft_response"] = draft_client_response(message, intent=intent)
    state["approval_status"] = "pending_human_review"
    return state
