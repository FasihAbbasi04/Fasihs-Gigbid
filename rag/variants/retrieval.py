from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

_TOKEN_RE = re.compile(r"[a-zA-Z0-9_]+")
_VARIANTS = {"v0_naive", "bm25", "tfidf", "field_boost", "hybrid"}


@dataclass(frozen=True)
class RetrievalConfig:
    variant: str = "hybrid"
    k: int = 5
    score_threshold: float = 0.0
    boost_title: float = 2.5
    boost_tags: float = 1.5
    boost_summary: float = 1.0
    hybrid_cosine_weight: float = 0.45
    hybrid_bm25_weight: float = 0.35
    hybrid_field_weight: float = 0.2

    def __post_init__(self) -> None:
        numeric_values = (
            self.score_threshold,
            self.boost_title,
            self.boost_tags,
            self.boost_summary,
            self.hybrid_cosine_weight,
            self.hybrid_bm25_weight,
            self.hybrid_field_weight,
        )
        if not all(math.isfinite(value) for value in numeric_values):
            raise ValueError("retrieval weights and thresholds must be finite")
        if self.variant not in _VARIANTS:
            raise ValueError(f"Unknown retrieval variant: {self.variant}")
        if self.k < 0:
            raise ValueError("k must be non-negative")
        if self.score_threshold < 0:
            raise ValueError("score_threshold must be non-negative")
        if min(self.boost_title, self.boost_tags, self.boost_summary) < 0:
            raise ValueError("field boost weights must be non-negative")
        if min(
            self.hybrid_cosine_weight,
            self.hybrid_bm25_weight,
            self.hybrid_field_weight,
        ) < 0:
            raise ValueError("hybrid weights must be non-negative")
        if sum(
            (
                self.hybrid_cosine_weight,
                self.hybrid_bm25_weight,
                self.hybrid_field_weight,
            )
        ) <= 0:
            raise ValueError("at least one hybrid weight must be positive")


def _tokenize(text: Any) -> list[str]:
    return [token.lower() for token in _TOKEN_RE.findall(str(text)) if token]


def _as_text_values(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, (list, tuple, set)):
        return [str(item) for item in value]
    return [str(value)]


def _as_documents(index: Any) -> list[Any]:
    if index is None:
        return []
    if isinstance(index, dict):
        return list(index.values())
    if isinstance(index, (list, tuple, set)):
        return list(index)
    return [index]


def _doc_text(doc: Any) -> str:
    if not isinstance(doc, dict):
        return str(doc)
    parts = [
        str(doc.get("title") or ""),
        str(doc.get("summary") or ""),
        str(doc.get("description") or ""),
        str(doc.get("outcome") or ""),
        " ".join(_as_text_values(doc.get("tags"))),
        " ".join(_as_text_values(doc.get("skills"))),
    ]
    return " ".join(part for part in parts if part)


def _doc_id(doc: Any) -> str:
    if isinstance(doc, dict):
        for key in ("id", "evidence_id", "job_id", "title"):
            if doc.get(key) is not None:
                return str(doc[key])
        return "doc"
    return str(doc)


def _cosine_overlap(query: Counter[str], document: Counter[str]) -> float:
    if not query or not document:
        return 0.0
    overlap = sum((query & document).values())
    query_norm = math.sqrt(sum(count**2 for count in query.values()))
    document_norm = math.sqrt(sum(count**2 for count in document.values()))
    return overlap / (query_norm * document_norm) if query_norm and document_norm else 0.0


def _bm25_score(
    query: Counter[str],
    document: Counter[str],
    corpus: list[Counter[str]],
) -> float:
    if not query or not corpus:
        return 0.0
    k1, b = 1.5, 0.75
    average_length = sum(sum(item.values()) for item in corpus) / len(corpus)
    document_length = sum(document.values())
    score = 0.0
    for term, query_frequency in query.items():
        document_frequency = sum(1 for item in corpus if item.get(term))
        inverse_frequency = math.log(
            (len(corpus) - document_frequency + 0.5) / (document_frequency + 0.5) + 1
        )
        term_frequency = document.get(term, 0)
        denominator = term_frequency + k1 * (
            1 - b + b * document_length / max(average_length, 1)
        )
        score += (
            inverse_frequency
            * term_frequency
            * (k1 + 1)
            / max(denominator, 1e-9)
            * query_frequency
        )
    return score


def _tfidf_scores(
    query: Counter[str],
    documents: list[Counter[str]],
) -> list[float]:
    vocabulary = sorted({term for document in documents for term in document})
    if not query or not vocabulary:
        return [0.0] * len(documents)

    idf = {
        term: math.log((1 + len(documents)) / (1 + sum(term in doc for doc in documents))) + 1
        for term in vocabulary
    }
    query_vector = [query.get(term, 0) * idf[term] for term in vocabulary]
    query_norm = math.sqrt(sum(value**2 for value in query_vector))
    if not query_norm:
        return [0.0] * len(documents)

    scores = []
    for document in documents:
        vector = [document.get(term, 0) * idf[term] for term in vocabulary]
        document_norm = math.sqrt(sum(value**2 for value in vector))
        dot_product = sum(left * right for left, right in zip(query_vector, vector))
        scores.append(dot_product / (query_norm * document_norm) if document_norm else 0.0)
    return scores


def _field_score(
    query_terms: set[str],
    doc: Any,
    config: RetrievalConfig,
) -> float:
    if not isinstance(doc, dict) or not query_terms:
        return 0.0
    title_match = query_terms & set(_tokenize(doc.get("title") or ""))
    tags_match = query_terms & set(_tokenize(" ".join(_as_text_values(doc.get("tags")))))
    summary_match = query_terms & set(_tokenize(doc.get("summary") or ""))
    return (
        len(title_match) * config.boost_title
        + len(tags_match) * config.boost_tags
        + len(summary_match) * config.boost_summary
    ) / len(query_terms)


def _result(doc: Any, score: float) -> dict[str, Any]:
    result = {
        "id": _doc_id(doc),
        "content": _doc_text(doc),
        "score": round(float(score), 4),
    }
    if isinstance(doc, dict):
        result.update(
            {
                key: value
                for key, value in doc.items()
                if key not in {"id", "evidence_id", "job_id", "content", "score"}
            }
        )
    return result


def retrieve_documents(
    query: str,
    index: Any,
    *,
    variant: str = "hybrid",
    k: int = 5,
    score_threshold: float = 0.0,
    boost_title: float = 2.5,
    boost_tags: float = 1.5,
    boost_summary: float = 1.0,
    hybrid_cosine_weight: float = 0.45,
    hybrid_bm25_weight: float = 0.35,
    hybrid_field_weight: float = 0.2,
) -> list[dict[str, Any]]:
    config = RetrievalConfig(
        variant=variant,
        k=k,
        score_threshold=score_threshold,
        boost_title=boost_title,
        boost_tags=boost_tags,
        boost_summary=boost_summary,
        hybrid_cosine_weight=hybrid_cosine_weight,
        hybrid_bm25_weight=hybrid_bm25_weight,
        hybrid_field_weight=hybrid_field_weight,
    )
    if not query.strip() or config.k == 0:
        return []

    documents = sorted(
        _as_documents(index),
        key=lambda doc: (_doc_id(doc), _doc_text(doc)),
    )
    if not documents:
        return []
    tokenized_documents = [Counter(_tokenize(_doc_text(doc))) for doc in documents]
    query_terms = Counter(_tokenize(query))
    query_term_set = set(query_terms)

    if variant == "v0_naive":
        scores = [
            _cosine_overlap(query_terms, document)
            for document in tokenized_documents
        ]
    elif variant == "bm25":
        scores = [
            _bm25_score(query_terms, document, tokenized_documents)
            for document in tokenized_documents
        ]
    elif variant == "tfidf":
        scores = _tfidf_scores(query_terms, tokenized_documents)
    elif variant == "field_boost":
        cosine_scores = [
            _cosine_overlap(query_terms, document)
            for document in tokenized_documents
        ]
        field_scores = [_field_score(query_term_set, doc, config) for doc in documents]
        scores = [
            cosine + field for cosine, field in zip(cosine_scores, field_scores)
        ]
    else:
        cosine_scores = [
            _cosine_overlap(query_terms, document)
            for document in tokenized_documents
        ]
        raw_bm25 = [
            _bm25_score(query_terms, document, tokenized_documents)
            for document in tokenized_documents
        ]
        field_scores = [_field_score(query_term_set, doc, config) for doc in documents]
        bm25_normalized = [
            score / (score + 1) if score > 0 else 0.0
            for score in raw_bm25
        ]
        total_weight = (
            config.hybrid_cosine_weight
            + config.hybrid_bm25_weight
            + config.hybrid_field_weight
        )
        scores = [
            (
                config.hybrid_cosine_weight * cosine
                + config.hybrid_bm25_weight * bm25
                + config.hybrid_field_weight * field
            )
            / total_weight
            for cosine, bm25, field in zip(cosine_scores, bm25_normalized, field_scores)
        ]

    ranked = [
        (score, doc)
        for score, doc in zip(scores, documents)
        if score > 0 and score >= config.score_threshold
    ]
    ranked.sort(key=lambda item: (-item[0], _doc_id(item[1])))
    return [_result(doc, score) for score, doc in ranked[: config.k]]


def build_retriever(
    config: RetrievalConfig | None = None,
) -> Callable[..., list[dict[str, Any]]]:
    selected = config or RetrievalConfig()

    def retrieve(query: str, index: Any, k: int | None = None) -> list[dict[str, Any]]:
        return retrieve_documents(
            query,
            index,
            variant=selected.variant,
            k=selected.k if k is None else k,
            score_threshold=selected.score_threshold,
            boost_title=selected.boost_title,
            boost_tags=selected.boost_tags,
            boost_summary=selected.boost_summary,
            hybrid_cosine_weight=selected.hybrid_cosine_weight,
            hybrid_bm25_weight=selected.hybrid_bm25_weight,
            hybrid_field_weight=selected.hybrid_field_weight,
        )

    return retrieve
