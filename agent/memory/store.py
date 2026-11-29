"""Long-term memory backed by the LangGraph store.

Namespaces (all scoped per user):
- ("style_candidates", user): observed edit signals with counts. Not memory yet.
- ("style", user): promoted style rules the Writer must follow.
- ("outcome", user): promoted outcome stats per job category.
"""

from __future__ import annotations

import time
from typing import Any

from agent.memory.promotion_rules import (
    extract_style_signals,
    should_promote_outcome,
    should_promote_style_edit,
)
from agent.persistence import store


def _items(namespace: tuple[str, ...]) -> list[dict[str, Any]]:
    return [
        {"key": item.key, **item.value}
        for item in store().search(namespace, limit=200)
    ]


def style_rules(user_id: str) -> list[dict[str, Any]]:
    return _items(("style", user_id))


def outcome_stats(user_id: str) -> list[dict[str, Any]]:
    return _items(("outcome", user_id))


def observe_edit(user_id: str, original: str, edited: str, thread_id: str) -> list[dict[str, Any]]:
    """Record a human edit; promote any signal that crosses the promotion rule.

    Returns the rules promoted by this edit.
    """
    promoted: list[dict[str, Any]] = []
    s = store()
    for signal in extract_style_signals(original, edited):
        ns = ("style_candidates", user_id)
        current = s.get(ns, signal["key"])
        value = dict(current.value) if current else {**signal, "count": 0, "threads": []}
        if thread_id not in value["threads"]:  # one count per separate interaction
            value["count"] += 1
            value["threads"] = (value["threads"] + [thread_id])[-10:]
        s.put(ns, signal["key"], value)
        already = s.get(("style", user_id), signal["key"])
        if not already and should_promote_style_edit(value["count"], consistent_pattern=True):
            rule = {
                "pattern": signal.get("pattern", ""),
                "description": signal["description"],
                "evidence_count": value["count"],
                "promoted_at": time.time(),
                "rule": "style_promotion_threshold",
            }
            s.put(("style", user_id), signal["key"], rule)
            promoted.append({"key": signal["key"], **rule})
    return promoted


def record_outcome(user_id: str, category: str, outcome: str, source: str,
                   evidence_ids: list[str] | None = None) -> bool:
    if not should_promote_outcome(outcome, source):
        return False
    s = store()
    ns = ("outcome", user_id)
    current = s.get(ns, category)
    value = dict(current.value) if current else {"category": category, "total": 0, "counts": {},
                                                  "winning_evidence": {}}
    value["total"] += 1
    value["counts"][outcome] = value["counts"].get(outcome, 0) + 1
    if outcome in {"won", "hired", "interview", "replied"}:
        for evidence_id in evidence_ids or []:
            value["winning_evidence"][evidence_id] = value["winning_evidence"].get(evidence_id, 0) + 1
    value["updated_at"] = time.time()
    s.put(ns, category, value)
    return True


def winning_evidence(user_id: str) -> dict[str, int]:
    totals: dict[str, int] = {}
    for item in outcome_stats(user_id):
        for evidence_id, count in (item.get("winning_evidence") or {}).items():
            totals[evidence_id] = totals.get(evidence_id, 0) + int(count)
    return totals


def delete_memory(user_id: str, kind: str, key: str) -> None:
    if kind not in {"style", "outcome", "style_candidates"}:
        raise ValueError("unknown memory kind")
    store().delete((kind, user_id), key)
    if kind == "style":  # forget the evidence too, so it is not re-promoted immediately
        store().delete(("style_candidates", user_id), key)
