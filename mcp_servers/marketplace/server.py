import json
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_PATH = BASE_DIR / "data" / "sample" / "jobs.json"


class GigSimMarketplaceTools:
    """Simple marketplace tool surface used by the student project."""

    def __init__(self, jobs_path: str | Path | None = None):
        self.jobs_path = Path(jobs_path) if jobs_path is not None else DATA_PATH
        self._jobs = self._load_jobs()

    def _load_jobs(self) -> list[dict[str, Any]]:
        if not self.jobs_path.exists():
            return []
        with self.jobs_path.open("r", encoding="utf-8") as fh:
            payload = json.load(fh)
        if isinstance(payload, list):
            return payload
        return [payload]

    def search_jobs(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        q = (query or "").lower().strip()
        jobs = self._jobs
        if q:
            jobs = [job for job in jobs if q in json.dumps(job, ensure_ascii=False).lower()]
        return jobs[:limit]

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        for job in self._jobs:
            if str(job.get("job_id")) == str(job_id):
                return job
        return None

    def get_connects_balance(self) -> dict[str, Any]:
        return {"balance": 100, "currency": "connects", "source": "gigsim-sample"}

    def create_proposal_draft(self, payload: dict[str, Any], idempotency_key: str, dry_run: bool = True) -> dict[str, Any]:
        return {
            "dry_run": dry_run,
            "idempotency_key": idempotency_key,
            "status": "preview" if dry_run else "submitted",
            "proposal": {
                "job_id": payload.get("job_id"),
                "cover_letter": payload.get("cover_letter") or "Proposal drafted.",
                "screening_answers": payload.get("screening_answers") or [],
                "evidence_ids": payload.get("evidence_ids") or [],
            },
        }
