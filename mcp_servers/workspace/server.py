from __future__ import annotations

from typing import Any


def list_availability() -> list[dict[str, Any]]:
    return [
        {"day": "Mon", "slots": ["09:00", "11:00", "13:30"]},
        {"day": "Tue", "slots": ["10:00", "14:00"]},
        {"day": "Wed", "slots": ["12:00", "15:00"]},
    ]


def draft_message(subject: str, body: str) -> dict[str, Any]:
    return {
        "subject": subject,
        "body": body,
        "status": "draft_ready",
    }


def hold_interview_slot(day: str, slot: str) -> dict[str, Any]:
    return {
        "day": day,
        "slot": slot,
        "status": "tentative_hold",
    }
