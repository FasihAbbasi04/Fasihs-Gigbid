import os

import pytest

os.environ.setdefault("GIGBID_DISABLE_LLM", "1")
os.environ.setdefault("APP_SECRET_KEY", "test-secret")


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    """Every test gets its own SQLite file: checkpoints, memory, runs and marketplace state."""
    monkeypatch.setenv("GIGBID_DB_PATH", str(tmp_path / "gigbid.db"))
    monkeypatch.setenv("GIGBID_DISABLE_LLM", "1")
    from agent.marketplace_port import reset_marketplace
    from agent.persistence import reset_caches
    from agent.settings import reload_config

    reset_caches()
    reset_marketplace()
    reload_config()
    try:
        from apps.api.services import reset_graphs

        reset_graphs()
    except ImportError:
        pass
    yield
    reset_caches()
    reset_marketplace()
