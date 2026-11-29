"""Retrieval variants compared by evals/runners/rag_eval.py (B2).

Every variant has the same signature:
    retrieve(job, corpus, k=10, outcomes=None) -> list[(evidence_id, score)]  best first

| ID | Variant | Group | Notes |
|----|---------|-------|-------|
| V0 | Naive: whole post, top-k cosine | Baseline | Lexical cosine stands in for dense embeddings (no embedding model runs offline here). |
| V1 | Requirement decomposition | Query | One retrieval per requirement, merged with RRF. |
| V2 | Hybrid BM25 + cosine, RRF | Retrieval | Exact tool names ("dbt", "Celery") that embeddings blur. |
| V3 | Rerank top-20 | Retrieval | bge-reranker-v2-m3 cross-encoder when sentence-transformers is installed; else a field-aware lexical reranker. |
| V4 | Outcome-aware | Ranking | V1 + boost for skills that appear in won/replied proposals, demote ignored ones. |
| V8 | Corrective | Agentic | V1, then grade each hit; drop weak hits and return nothing rather than weak evidence. |
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Callable
from functools import lru_cache
from typing import Any

Hit = tuple[str, float]
_TOK = re.compile(r"[a-z0-9_+#.]+")
_STOP = {"the", "and", "for", "with", "our", "your", "a", "an", "to", "of", "in", "on", "we", "you",
         "is", "are", "be", "as", "it", "that", "this", "from", "by", "or", "into", "who", "next"}
PROOF_TYPES = {"case_study", "repo", "review", "code", "cv"}


def _tokens(text: str) -> list[str]:
    return [t.strip(".") for t in _TOK.findall(text.lower()) if t.strip(".") and t not in _STOP]


def _eid(item: dict[str, Any]) -> str:
    return str(item.get("evidence_id") or item.get("id"))


def _text(item: dict[str, Any]) -> str:
    return " ".join([str(item.get("title") or ""), str(item.get("summary") or ""),
                     " ".join(item.get("skills") or [])])


def _proof(corpus: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Past proposals are not proof of delivered work; they only inform V4's outcome boost."""
    return [i for i in corpus if i.get("type", "case_study") in PROOF_TYPES]


def _job_query(job: dict[str, Any]) -> str:
    return " ".join([str(job.get("title") or ""), str(job.get("description") or ""),
                     " ".join(job.get("required_skills") or [])])


def _cosine(q: Counter[str], d: Counter[str]) -> float:
    dot = sum(q[t] * d.get(t, 0) for t in q)
    nq = math.sqrt(sum(v * v for v in q.values()))
    nd = math.sqrt(sum(v * v for v in d.values()))
    return dot / (nq * nd) if nq and nd else 0.0


def _bm25(q: list[str], docs: list[list[str]], k1: float = 1.5, b: float = 0.75) -> list[float]:
    n = len(docs)
    avg = sum(map(len, docs)) / max(n, 1)
    df = Counter(t for d in docs for t in set(d))
    scores = []
    for d in docs:
        tf = Counter(d)
        s = 0.0
        for t in set(q):
            if t not in tf:
                continue
            idf = math.log((n - df[t] + 0.5) / (df[t] + 0.5) + 1)
            s += idf * tf[t] * (k1 + 1) / (tf[t] + k1 * (1 - b + b * len(d) / max(avg, 1)))
        scores.append(s)
    return scores


def _rank(scores: dict[str, float]) -> list[Hit]:
    return sorted(((i, s) for i, s in scores.items() if s > 0), key=lambda x: (-x[1], x[0]))


def _rrf(*rankings: list[Hit], k: int = 60) -> list[Hit]:
    fused: dict[str, float] = {}
    for ranking in rankings:
        for pos, (eid, _) in enumerate(ranking):
            fused[eid] = fused.get(eid, 0.0) + 1.0 / (k + pos + 1)
    return _rank(fused)


# ---------------------------------------------------------------- variants


def v0_naive(job: dict[str, Any], corpus: list[dict[str, Any]], k: int = 10, outcomes: Any = None) -> list[Hit]:
    items = _proof(corpus)
    q = Counter(_tokens(_job_query(job)))
    return _rank({_eid(i): _cosine(q, Counter(_tokens(_text(i)))) for i in items})[:k]


def _hybrid(query: str, items: list[dict[str, Any]]) -> list[Hit]:
    q = _tokens(query)
    docs = [_tokens(_text(i)) for i in items]
    bm = _rank({_eid(i): s for i, s in zip(items, _bm25(q, docs))})
    cos = _rank({_eid(i): _cosine(Counter(q), Counter(d)) for i, d in zip(items, docs)})
    return _rrf(bm, cos)


def v2_hybrid(job: dict[str, Any], corpus: list[dict[str, Any]], k: int = 10, outcomes: Any = None) -> list[Hit]:
    return _hybrid(_job_query(job), _proof(corpus))[:k]


def _requirements(job: dict[str, Any]) -> list[str]:
    reqs = [str(r) for r in job.get("required_skills") or []]
    return reqs or [str(job.get("title") or "")]


def v1_decomposition(job: dict[str, Any], corpus: list[dict[str, Any]], k: int = 10, outcomes: Any = None) -> list[Hit]:
    items = _proof(corpus)
    per_req: list[list[Hit]] = []
    for req in _requirements(job):
        exact = [(_eid(i), 1.0) for i in items if req.lower() in {s.lower() for s in i.get("skills") or []}]
        per_req.append(_rrf(exact, _hybrid(f"{req} {job.get('title', '')}", items)))
    return _rrf(*per_req)[:k]


@lru_cache(maxsize=1)
def _cross_encoder() -> Any:
    try:
        from sentence_transformers import CrossEncoder  # type: ignore[import-not-found]

        return CrossEncoder("BAAI/bge-reranker-v2-m3")
    except Exception:  # noqa: BLE001 - optional heavy dependency
        return None


def v3_rerank(job: dict[str, Any], corpus: list[dict[str, Any]], k: int = 10, outcomes: Any = None) -> list[Hit]:
    candidates = v1_decomposition(job, corpus, k=20)
    by_id = {_eid(i): i for i in corpus}
    query = _job_query(job)
    model = _cross_encoder()
    if model is not None:
        scores = model.predict([(query, _text(by_id[e])) for e, _ in candidates])
        return sorted(((e, float(s)) for (e, _), s in zip(candidates, scores)), key=lambda x: -x[1])[:k]
    reqs = [r.lower() for r in _requirements(job)]
    rescored = {}
    for pos, (eid, _) in enumerate(candidates):
        item = by_id[eid]
        skills = {s.lower() for s in item.get("skills") or []}
        title = str(item.get("title") or "").lower()
        coverage = sum(1 for r in reqs if r in skills) / max(len(reqs), 1)
        title_hit = sum(1 for r in reqs if r in title) / max(len(reqs), 1)
        rescored[eid] = 2.0 * coverage + 0.5 * title_hit + 1.0 / (pos + 2)
    return _rank(rescored)[:k]


def v4_outcome_aware(job: dict[str, Any], corpus: list[dict[str, Any]], k: int = 10,
                     outcomes: Any = None) -> list[Hit]:
    base = v1_decomposition(job, corpus, k=20)
    good, bad = Counter(), Counter()
    for item in corpus:
        if item.get("type") != "proposal":
            continue
        target = good if item.get("outcome") in {"won", "replied", "interview", "hired"} else bad
        target.update(s.lower() for s in item.get("skills") or [])
    by_id = {_eid(i): i for i in corpus}
    boosted = {}
    for eid, score in base:
        skills = {s.lower() for s in by_id[eid].get("skills") or []}
        boost = 1 + 0.15 * sum(good[s] for s in skills) - 0.1 * sum(bad[s] for s in skills)
        boosted[eid] = score * max(boost, 0.5)
    return _rank(boosted)[:k]


def v8_corrective(job: dict[str, Any], corpus: list[dict[str, Any]], k: int = 10, outcomes: Any = None) -> list[Hit]:
    """Grade hits; keep only those that cover a requirement. No good evidence -> no claim."""
    by_id = {_eid(i): i for i in corpus}
    reqs = [r.lower() for r in _requirements(job)]
    kept = []
    for eid, score in v3_rerank(job, corpus, k=20):
        item = by_id[eid]
        skills = {s.lower() for s in item.get("skills") or []}
        text = _text(item).lower()
        if any(r in skills or re.search(rf"\b{re.escape(r)}\b", text) for r in reqs):
            kept.append((eid, score))
    return kept[:k]


VARIANTS: dict[str, Callable[..., list[Hit]]] = {
    "V0_naive": v0_naive,
    "V1_decomposition": v1_decomposition,
    "V2_hybrid_rrf": v2_hybrid,
    "V3_rerank": v3_rerank,
    "V4_outcome_aware": v4_outcome_aware,
    "V8_corrective": v8_corrective,
}
