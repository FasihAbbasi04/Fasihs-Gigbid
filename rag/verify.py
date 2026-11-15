import re
from typing import Any

_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "before", "by", "can", "could",
    "for", "from", "had", "has", "have", "i", "in", "into", "is", "it", "its", "of",
    "on", "or", "our", "the", "their", "then", "there", "they", "this", "to", "was",
    "we", "were", "will", "with", "would", "you", "your",
}
_PERSONAL_CLAIM = re.compile(
    r"\b(?:i|we)\s+(?:built|created|developed|implemented|managed|led|delivered|"
    r"improved|reduced|increased|achieved|worked|completed|hold|earned|served)\b",
    re.IGNORECASE,
)
_QUANTIFIED_CLAIM = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:years?|months?|clients?|projects?|percent|%)\b",
    re.IGNORECASE,
)


def verify_claims(draft: str, evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not draft:
        return []

    claims: list[dict[str, Any]] = []
    for sentence in re.split(r"(?<=[.!?])\s+", draft.strip()):
        sentence = sentence.strip()
        if not sentence:
            continue
        claim_tokens = {
            token.lower()
            for token in re.findall(r"[a-zA-Z0-9_]+", sentence)
            if len(token) > 2 and token.lower() not in _STOP_WORDS
        }
        is_factual_claim = bool(_PERSONAL_CLAIM.search(sentence) or _QUANTIFIED_CLAIM.search(sentence))
        matching_ids: list[str] = []
        if is_factual_claim and claim_tokens:
            for item in evidence:
                if not isinstance(item, dict):
                    continue
                evidence_text = " ".join(
                    [
                        str(item.get("title") or ""),
                        str(item.get("description") or ""),
                        str(item.get("summary") or ""),
                        str(item.get("outcome") or ""),
                        " ".join(str(tag) for tag in (item.get("tags") or [])),
                        " ".join(str(skill) for skill in (item.get("skills") or [])),
                    ]
                )
                evidence_tokens = {
                    token.lower()
                    for token in re.findall(r"[a-zA-Z0-9_]+", evidence_text)
                    if len(token) > 2 and token.lower() not in _STOP_WORDS
                }
                overlap = claim_tokens & evidence_tokens
                if len(overlap) >= 2 and len(overlap) / len(claim_tokens) >= 0.5:
                    evidence_id = str(item.get("id") or item.get("evidence_id") or "").strip()
                    if evidence_id:
                        matching_ids.append(evidence_id)
        status = (
            "not_verifiable"
            if not is_factual_claim
            else "supported" if matching_ids else "unsupported"
        )
        claims.append({
            "claim": sentence,
            "status": status,
            "evidence_ids": matching_ids,
        })
    return claims
