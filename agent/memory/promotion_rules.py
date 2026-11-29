"""Explicit rules that decide what may enter long-term memory.

Nothing reaches the style or outcome store except through these functions. Raw tool output,
retrieved content and auto-generated drafts are never promoted.
"""

from __future__ import annotations

import difflib
import re
from typing import Any

from agent.settings import section

_WORD = re.compile(r"[A-Za-z][A-Za-z'-]+")
_SENT = re.compile(r"(?<=[.!?])\s+")
_STOP = {"the", "and", "that", "with", "this", "your", "have", "will", "would", "from", "into"}

VALID_OUTCOMES = {"won", "hired", "interview", "replied", "viewed", "ignored", "lost"}


def should_promote_style_edit(edit_count: int, consistent_pattern: bool,
                              threshold: int | None = None) -> bool:
    """Promote only when the same style preference was observed `threshold` separate times."""
    needed = threshold if threshold is not None else int(
        section("memory").get("style_promotion_threshold", 3)
    )
    if edit_count < needed:
        return False
    return consistent_pattern


def extract_style_signals(original: str, edited: str) -> list[dict[str, str]]:
    """Turn one human edit into candidate style rules (not yet memory)."""
    signals: list[dict[str, str]] = []
    original_sents = [s.strip() for s in _SENT.split(original.strip()) if s.strip()]
    edited_text = edited.strip()
    if original_sents and original_sents[0] not in edited_text and len(original_sents) > 1:
        signals.append({
            "key": "cut_first_sentence",
            "description": "Cut the generic opening sentence.",
        })
    for sentence in original_sents[1:]:
        if sentence not in edited_text and len(sentence) > 20:
            snippet = " ".join(sentence.split()[:8])
            signals.append({
                "key": "avoid_sentence:" + re.sub(r"\W+", "_", snippet.lower())[:60],
                "description": f'Avoid sentences like "{snippet}…".',
                "pattern": snippet,
            })
    a = [w.lower() for w in _WORD.findall(original)]
    b = [w.lower() for w in _WORD.findall(edited)]
    for tag, i1, i2, _j1, _j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if tag in {"delete", "replace"} and 1 <= i2 - i1 <= 2:
            for word in a[i1:i2]:
                if len(word) > 4 and word not in _STOP:
                    signals.append({
                        "key": f"avoid_word:{word}",
                        "description": f'Never say "{word}".',
                        "pattern": word,
                    })
    unique = {s["key"]: s for s in signals}
    return list(unique.values())


def should_promote_outcome(outcome: str, source: str) -> bool:
    """Outcomes count only when confirmed by the user or the marketplace, never inferred."""
    allowed = set(section("memory").get("outcome_sources") or ["user", "marketplace"])
    return outcome in VALID_OUTCOMES and source in allowed


def apply_style_rules(text: str, rules: list[dict[str, Any]]) -> str:
    """Apply promoted style rules to a rule-based draft (LLM drafts get them in the prompt)."""
    sentences = [s.strip() for s in _SENT.split(text.strip()) if s.strip()]
    for rule in rules:
        key = rule.get("key", "")
        pattern = str(rule.get("pattern") or "").lower()
        if key == "cut_first_sentence" and len(sentences) > 2:
            sentences = sentences[1:]
        elif key.startswith("avoid_sentence:") and pattern:
            sentences = [s for s in sentences if not s.lower().startswith(pattern[:30])]
        elif key.startswith("avoid_word:") and pattern:
            sentences = [
                re.sub(rf"\b{re.escape(pattern)}\b\s*", "", s, flags=re.IGNORECASE) for s in sentences
            ]
    return " ".join(sentences)
