from apps.api.auth.service import ensure_reviewer
from worker.scout import scout_user


def test_worker_is_idempotent_across_restarts():
    ensure_reviewer()
    first = scout_user("reviewer", force=True)
    assert first["searched"] == ["python"]
    assert "sample-job-001" in first["new"]
    assert len(first["started"]) == 2  # churn + retail are bids; the scam is not drafted
    # A second pass (e.g. after a worker restart) claims nothing new and starts nothing.
    second = scout_user("reviewer", force=True)
    assert second["new"] == [] and second["started"] == []
    # Schedules are respected without --force.
    assert scout_user("reviewer")["searched"] == []
