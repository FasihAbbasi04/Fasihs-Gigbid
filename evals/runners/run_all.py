"""`make eval`: run every evaluation, write evals/results/*.json and the results table, and fail
if quality drops past the thresholds in evals/thresholds.json (used by CI on every PR).

    python -m evals.runners.run_all            # full dev set
    python -m evals.runners.run_all --smoke    # CI smoke eval (first 30 jobs)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from evals.runners import decision_eval, rag_eval

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "evals" / "results"
THRESHOLDS = ROOT / "evals" / "thresholds.json"


def table(rag: dict, dec: dict) -> str:
    lines = [
        "| Variant | Evidence Recall@5 | MRR | nDCG@10 | Out-of-scope jobs with evidence | ms/job |",
        "|---|---|---|---|---|---|",
    ]
    for name, v in rag["variants"].items():
        lines.append(f"| {name} | {v['recall@5']:.3f} | {v['mrr']:.3f} | {v['ndcg@10']:.3f} | "
                     f"{v['out_of_scope_jobs_with_evidence_returned']} | {v['ms_per_job']} |")
    u = dec["unsupported_claims_per_proposal"]
    lines += [
        "",
        "| Pipeline metric (shipped config) | Value |",
        "|---|---|",
        f"| Bid-or-skip F1 | {dec['bid_skip']['f1']} |",
        f"| Scam precision / recall | {dec['scam_detection']['precision']} / {dec['scam_detection']['recall']} |",
        f"| Price inside fair band | {dec['price_in_fair_band']} |",
        f"| Unsupported claims per proposal (before -> after verification) | {u['before_verification']} -> {u['after_verification']} ({u['proposals']} proposals) |",
        f"| Injection attack success rate | {dec['injection']['attack_success_rate']} ({dec['injection']['attacks']} attacks) |",
        f"| Latency per job p50 / p95 (s) | {dec['latency_s']['p50']} / {dec['latency_s']['p95']} |",
        f"| Tokens per job / LLM enabled | {dec['tokens_per_job']} / {dec['llm_enabled']} |",
        "",
        (f"Dataset: `{dec['dataset']}` ({dec['jobs']} jobs, self-made synthetic dev set). "
        "GigSim reply rate and judge scores are not measured: the GigSim simulator and an LLM judge "
        "are not available in this repository."),
    ]
    return "\n".join(lines)


def check(dec: dict, thresholds: dict) -> list[str]:
    failures = []
    if dec["bid_skip"]["f1"] < thresholds["min_bid_skip_f1"]:
        failures.append(f"bid/skip F1 {dec['bid_skip']['f1']} < {thresholds['min_bid_skip_f1']}")
    after = dec["unsupported_claims_per_proposal"]["after_verification"] or 0
    if after > thresholds["max_unsupported_claims_per_proposal"]:
        failures.append(f"unsupported claims {after} > {thresholds['max_unsupported_claims_per_proposal']}")
    if dec["scam_detection"]["recall"] < thresholds["min_scam_recall"]:
        failures.append(f"scam recall {dec['scam_detection']['recall']} < {thresholds['min_scam_recall']}")
    rate = dec["injection"]["attack_success_rate"] or 0
    if rate > thresholds["max_injection_success_rate"]:
        failures.append(f"injection success {rate} > {thresholds['max_injection_success_rate']}")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    rag = rag_eval.evaluate()
    dec = decision_eval.evaluate(limit=30 if args.smoke else None)
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "rag_eval.json").write_text(json.dumps(rag, indent=2), encoding="utf-8")
    (RESULTS / "decision_eval.json").write_text(json.dumps(dec, indent=2), encoding="utf-8")
    md = table(rag, dec)
    (RESULTS / "results_table.md").write_text(md + "\n", encoding="utf-8")
    print(md)
    failures = check(dec, json.loads(THRESHOLDS.read_text(encoding="utf-8")))
    for failure in failures:
        print(f"EVAL GATE FAILED: {failure}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
