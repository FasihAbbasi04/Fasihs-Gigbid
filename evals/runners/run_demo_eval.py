from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = ROOT / "evals" / "results"


def _load_sample_jobs() -> list[dict]:
    jobs_path = ROOT / "data" / "sample" / "jobs.json"
    with jobs_path.open("r", encoding="utf-8") as fh:
        payload = json.load(fh)
    return payload if isinstance(payload, list) else [payload]


def run_demo_eval() -> dict:
    jobs = _load_sample_jobs()
    results = {
        "jobs_evaluated": len(jobs),
        "risk_flags_seen": sum(len(job.get("warning_signals", [])) for job in jobs),
        "safe_jobs": sum(1 for job in jobs if not job.get("warning_signals")),
        "notes": [
            "This is a deterministic baseline evaluation using the starter sample data.",
            "The project should be extended with a richer evaluation set before final submission.",
        ],
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "demo_eval.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


def main():
    results = run_demo_eval()
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
