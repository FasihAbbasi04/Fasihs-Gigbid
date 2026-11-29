"""Retriever factory: the deployed variant is chosen in agent/config.yaml (retrieval.variant),
which in turn is chosen by evals/runners/rag_eval.py, not by default."""

from __future__ import annotations

from typing import Any

from agent.settings import section
from rag.variants.variants import VARIANTS


def get_retriever(name: str | None = None):
    name = name or section("retrieval").get("variant", "V8_corrective")
    if name not in VARIANTS:
        raise ValueError(f"Unknown retrieval variant {name!r}; choose from {sorted(VARIANTS)}")
    return VARIANTS[name]


def retrieve(job: dict[str, Any], corpus: list[dict[str, Any]], k: int = 10) -> list[tuple[str, float]]:
    return get_retriever()(job, corpus, k=k)
