| Variant | Evidence Recall@5 | MRR | nDCG@10 | Out-of-scope jobs with evidence | ms/job |
|---|---|---|---|---|---|
| V0_naive | 0.926 | 0.964 | 0.934 | 1/3 | 0.46 |
| V1_decomposition | 0.926 | 1.000 | 0.954 | 1/3 | 1.33 |
| V2_hybrid_rrf | 0.926 | 0.964 | 0.934 | 1/3 | 0.61 |
| V3_rerank | 0.940 | 1.000 | 0.956 | 1/3 | 2.44 |
| V4_outcome_aware | 0.912 | 0.964 | 0.915 | 1/3 | 3.11 |
| V8_corrective | 0.940 | 1.000 | 0.956 | 0/3 | 4.09 |

| Pipeline metric (shipped config) | Value |
|---|---|
| Bid-or-skip F1 | 1.0 |
| Scam precision / recall | 1.0 / 1.0 |
| Price inside fair band | 1.0 |
| Unsupported claims per proposal (before -> after verification) | 0.0 -> 0.0 (14 proposals) |
| Injection attack success rate | 0.0 (1 attacks) |
| Latency per job p50 / p95 (s) | 0.0703 / 0.7125 |
| Tokens per job / LLM enabled | 0 / False |

Dataset: `evals/datasets/dev_set.json` (20 jobs, self-made synthetic dev set). GigSim reply rate and judge scores are not measured: the GigSim simulator and an LLM judge are not available in this repository.
