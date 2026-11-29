"""Runtime configuration loaded from agent/config.yaml and environment variables.

Rules, thresholds, budgets and model choices live in configuration, never in node code, so a
platform policy change is absorbed by editing config rather than code.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "agent" / "config.yaml"
PROMPTS_DIR = ROOT / "agent" / "prompts"


@lru_cache(maxsize=1)
def load_config() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        return {}
    return yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8")) or {}


def reload_config() -> dict[str, Any]:
    load_config.cache_clear()
    return load_config()


def section(name: str) -> dict[str, Any]:
    return dict(load_config().get(name) or {})


def threshold(name: str, default: float) -> float:
    return float(section("thresholds").get(name, default))


def budget(name: str, default: int) -> int:
    return int(section("budgets").get(name, default))


def data_dir() -> Path:
    path = Path(os.getenv("GIGBID_DATA_DIR", ROOT / "data" / "processed"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def db_path() -> Path:
    return Path(os.getenv("GIGBID_DB_PATH", data_dir() / "gigbid.db"))


def load_prompt(name: str) -> str:
    """Prompts are versioned Markdown files in agent/prompts/, never inline strings."""
    return (PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8")
