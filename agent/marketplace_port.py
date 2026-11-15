import json
from pathlib import Path
from typing import Any, Protocol


class MarketplacePort(Protocol):
    async def search_jobs(self, query: str) -> list[dict[str, Any]]: ...
    async def get_job(self, job_id: str) -> dict[str, Any]: ...
    async def get_client_history(self, client_id: str) -> dict[str, Any]: ...
    async def get_connects_balance(self) -> dict[str, Any]: ...
    async def create_proposal_draft(self, payload: dict[str, Any], idempotency_key: str) -> dict[str, Any]: ...


class GigSimMarketplaceAdapter:
    """Sample marketplace adapter for the student starter kit."""

    def __init__(self, data_dir: str | Path | None = None):
        base = Path(data_dir) if data_dir is not None else Path(__file__).resolve().parent.parent / "data" / "sample"
        self.jobs_path = base / "jobs.json"
        self.history_path = base / "client_history.json"
        self._jobs = self._load_json(self.jobs_path)
        self._history = {row.get("client_id"): row for row in self._load_json(self.history_path)}

    @staticmethod
    def _load_json(path: Path) -> list[dict[str, Any]]:
        if not path.exists():
            return []
        with path.open("r", encoding="utf-8") as fh:
            payload = json.load(fh)
        return payload if isinstance(payload, list) else [payload]

    async def search_jobs(self, query: str) -> list[dict[str, Any]]:
        q = (query or "").lower().strip()
        if not q:
            return self._jobs
        return [job for job in self._jobs if q in json.dumps(job, ensure_ascii=False).lower()]

    async def get_job(self, job_id: str) -> dict[str, Any]:
        for job in self._jobs:
            if str(job.get("job_id")) == str(job_id):
                return job
        raise KeyError(f"Unknown job_id: {job_id}")

    async def get_client_history(self, client_id: str) -> dict[str, Any]:
        if client_id in self._history:
            return self._history[client_id]
        return {"client_id": client_id, "completed_projects": 0, "average_rating": 0.0, "payment_verified": False, "notes": "No history found."}

    async def get_connects_balance(self) -> dict[str, Any]:
        return {"balance": 100, "currency": "connects", "source": "gigsim-sample"}

    async def create_proposal_draft(self, payload: dict[str, Any], idempotency_key: str) -> dict[str, Any]:
        return {
            "status": "draft_created",
            "idempotency_key": idempotency_key,
            "proposal": {
                "job_id": payload.get("job_id"),
                "cover_letter": payload.get("cover_letter") or "Proposed based on the project requirements.",
                "screening_answers": payload.get("screening_answers") or [],
                "evidence_ids": payload.get("evidence_ids") or [],
            },
        }

