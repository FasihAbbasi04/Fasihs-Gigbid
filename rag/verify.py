"""Claim splitting and grounding (B3).

Every sentence of a draft is classified as supported, partly_supported, unsupported or
not_verifiable against the evidence the writer was given. Unsupported claims are removed
before the Critic sees the draft, and the before/after counts are recorded.
"""

from __future__ import annotations

import re
from typing import Any

_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "before", "by", "can", "could",
    "for", "from", "had", "has", "have", "i", "in", "into", "is", "it", "its", "of",
    "on", "or", "our", "the", "their", "then", "there", "they", "this", "to", "was",
    "we", "were", "will", "with", "would", "you", "your", "previous", "project",
}
_CITATION = re.compile(r"\[(?:evidence|e)[-\w]*\]|\[[\w-]+-\d+\]", re.IGNORECASE)
_CITED_ID = re.compile(r"\[([\w-]+)\]")
_PERSONAL_CLAIM = re.compile(
    r"\b(?:i|we|i've|i have|we have)\s+(?:have\s+)?(?:built|created|developed|implemented|managed|"
    r"led|delivered|improved|reduced|increased|achieved|worked|completed|hold|earned|served|"
    r"designed|shipped|trained|deployed|automated|analy[sz]ed|cleaned|compared|documented)\b",
    re.IGNORECASE,
)
_EXPERIENCE_CLAIM = re.compile(r"\b(?:years? of experience|expert in|specialist in|certified)\b",
                               re.IGNORECASE)
_NUMBER = re.compile(r"\b\d+(?:\.\d+)?\s*(?:\+|%|percent|x)?")
_QUANTIFIED_CLAIM = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:years?|months?|clients?|projects?|percent|%|x)\b", re.IGNORECASE
)


def _tokens(text: str) -> set[str]:
    return {
        token.lower()
        for token in re.findall(r"[a-zA-Z0-9_]+", text)
        if len(token) > 2 and token.lower() not in _STOP_WORDS
    }


def _evidence_text(item: dict[str, Any]) -> str:
    return " ".join([
        str(item.get("title") or ""),
        str(item.get("description") or ""),
        str(item.get("summary") or ""),
        str(item.get("outcome") or ""),
        " ".join(str(tag) for tag in (item.get("tags") or [])),
        " ".join(str(skill) for skill in (item.get("skills") or [])),
    ])


def split_claims(draft: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", (draft or "").strip()) if s.strip()]


def verify_claims(draft: str, evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not draft:
        return []
    items = [item for item in evidence if isinstance(item, dict)]
    claims: list[dict[str, Any]] = []
    for sentence in split_claims(draft):
        cited = {m.lower() for m in _CITED_ID.findall(sentence)}
        plain = _CITATION.sub("", sentence)
        claim_tokens = _tokens(plain)
        is_factual = bool(
            _PERSONAL_CLAIM.search(plain) or _QUANTIFIED_CLAIM.search(plain)
            or _EXPERIENCE_CLAIM.search(plain)
        )
        status = "not_verifiable"
        matching: list[str] = []
        if is_factual:
            numbers = {n.strip().rstrip("%+x").strip() for n in _NUMBER.findall(plain)}
            best_ratio = 0.0
            # Prefer the items the sentence cites; fall back to all evidence given to the writer.
            pool = [i for i in items if str(i.get("id") or i.get("evidence_id") or "").lower() in cited]
            for item in pool or items:
                evidence_text = _evidence_text(item)
                overlap = claim_tokens & _tokens(evidence_text)
                ratio = len(overlap) / max(len(claim_tokens), 1)
                numbers_ok = all(n in evidence_text for n in numbers)
                if len(overlap) >= 2 and ratio >= 0.5 and numbers_ok:
                    matching.append(str(item.get("id") or item.get("evidence_id") or "").strip())
                best_ratio = max(best_ratio, ratio if len(overlap) >= 2 else 0.0)
            matching = [m for m in matching if m]
            if matching:
                status = "supported"
            elif best_ratio >= 0.25 and not numbers:
                status = "partly_supported"
            else:
                status = "unsupported"
        claims.append({"claim": sentence, "status": status, "evidence_ids": matching})
    return claims


def remove_unsupported(draft: str, checks: list[dict[str, Any]]) -> tuple[str, list[str]]:
    """Drop unsupported sentences; return the cleaned draft and what was removed."""
    removed = [c["claim"] for c in checks if c.get("status") == "unsupported"]
    kept = [c["claim"] for c in checks if c.get("status") != "unsupported"]
    return " ".join(kept), removed
