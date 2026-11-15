from typing import Any

from rag.variants.retrieval import retrieve_documents


def retrieve(query: str, index: Any, k: int = 5) -> list[dict[str, Any]]:
    return retrieve_documents(query, index, variant="v0_naive", k=k)
