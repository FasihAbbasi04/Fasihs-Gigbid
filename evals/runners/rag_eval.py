"""Retrieval evaluation (B4): Recall@5, MRR and nDCG@10 per variant on the dev set.

    python -m evals.runners.rag_eval        -> evals/results/rag_eval.json
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any

from rag.variants.variants import VARIANTS

ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "evals" / "datasets" / "dev_set.json"
RESULTS = ROOT / "evals" / "results"


def recall_at(ranked: list[str], gold: set[str], k: int) -> float:
    return len(set(ranked[:k]) & gold) / len(gold) if gold else 0.0


def mrr(ranked: list[str], gold: set[str]) -> float:
    return next((1.0 / (i + 1) for i, e in enumerate(ranked) if e in gold), 0.0)


def ndcg_at(ranked: list[str], gold: set[str], k: int) -> float:
    dcg = sum(1.0 / math.log2(i + 2) for i, e in enumerate(ranked[:k]) if e in gold)
    ideal = sum(1.0 / math.log2(i + 2) for i in range(min(len(gold), k)))
    return dcg / ideal if ideal else 0.0


def evaluate(dataset: dict[str, Any] | None = None) -> dict[str, Any]:
    data = dataset or json.loads(DATASET.read_text(encoding="utf-8"))
    corpus = data["portfolio"]
    labelled = [j for j in data["jobs"] if j["gold"]["evidence"]]
    # Out-of-scope jobs (not scams): the persona has no relevant work, so nothing should be claimed.
    unlabelled = [j for j in data["jobs"] if not j["gold"]["evidence"] and not j["gold"]["scam"]]
    out: dict[str, Any] = {"dataset": DATASET.relative_to(ROOT).as_posix(), "jobs_with_gold_evidence": len(labelled),
                           "variants": {}}
    for name, fn in VARIANTS.items():
        rows = []
        started = time.perf_counter()
        for job in labelled:
            ranked = [e for e, _ in fn(job, corpus, k=10)]
            gold = set(job["gold"]["evidence"])
            rows.append({"job_id": job["job_id"], "recall@5": recall_at(ranked, gold, 5),
                         "mrr": mrr(ranked, gold), "ndcg@10": ndcg_at(ranked, gold, 10),
                         "multi_requirement": len(job.get("required_skills") or []) >= 3})
        # On jobs the persona should skip, a good retriever returns nothing to claim.
        false_evidence = sum(1 for job in unlabelled if fn(job, corpus, k=5))
        n = len(rows)
        multi = [r for r in rows if r["multi_requirement"]]
        out["variants"][name] = {
            "recall@5": round(sum(r["recall@5"] for r in rows) / n, 3),
            "mrr": round(sum(r["mrr"] for r in rows) / n, 3),
            "ndcg@10": round(sum(r["ndcg@10"] for r in rows) / n, 3),
            "recall@5_multi_requirement": round(sum(r["recall@5"] for r in multi) / len(multi), 3) if multi else None,
            "out_of_scope_jobs_with_evidence_returned": f"{false_evidence}/{len(unlabelled)}",
            "ms_per_job": round((time.perf_counter() - started) * 1000 / n, 2),
            "per_job": rows,
        }
    return out


def main() -> None:
    result = evaluate()
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "rag_eval.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    for name, v in result["variants"].items():
        print(f"{name:18s} R@5={v['recall@5']:.3f} MRR={v['mrr']:.3f} nDCG@10={v['ndcg@10']:.3f} "
              f"out-of-scope-with-evidence={v['out_of_scope_jobs_with_evidence_returned']}")


if __name__ == "__main__":
    main()
