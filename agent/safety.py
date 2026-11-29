"""Guardrails: PII masking for logs/traces and delimiting of untrusted text."""

from __future__ import annotations

import json
import re
from typing import Any

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
_PHONE = re.compile(r"(?<![\w.])\+?\d[\d\s().-]{7,}\d\b")
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b")
_BEARER = re.compile(r"(?i)(bearer\s+|api[_-]?key[\"'=:\s]+|token[\"'=:\s]+)[A-Za-z0-9._\-]{8,}")


def mask_pii(text: str) -> str:
    text = _BEARER.sub(lambda m: f"{m.group(1)}[SECRET]", text)
    text = _EMAIL.sub("[EMAIL]", text)
    text = _IBAN.sub("[IBAN]", text)
    text = _CARD.sub("[CARD]", text)
    text = _PHONE.sub("[PHONE]", text)
    return text


def mask_value(value: Any) -> Any:
    """Mask PII in any JSON-like value before it is written to a log, trace or audit row."""
    if isinstance(value, str):
        return mask_pii(value)
    if isinstance(value, dict):
        return {k: mask_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [mask_value(v) for v in value]
    return value


def masked_json(value: Any) -> str:
    return json.dumps(mask_value(value), ensure_ascii=False, default=str)


def delimit_untrusted(tag: str, text: str) -> str:
    """Wrap untrusted text so prompts treat it as data. Strips any spoofed closing tags."""
    cleaned = re.sub(rf"</?\s*{tag}\s*>", "", str(text or ""), flags=re.IGNORECASE)
    return f"<{tag}>\n{cleaned}\n</{tag}>"
