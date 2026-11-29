"""Optional LLM access through any OpenAI-compatible endpoint.

Every node's model comes from agent/config.yaml (never from code). When no API key / endpoint
is configured, `chat()` returns None and the calling node uses its rule-based fallback, so the
system always runs end to end offline.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any

import httpx

from agent.settings import section


@dataclass
class LLMResult:
    text: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float
    latency_s: float

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


def active_profile() -> dict[str, Any]:
    models = section("models")
    name = os.getenv("MODEL_PROFILE") or models.get("profile", "open")
    return dict((models.get("profiles") or {}).get(name) or {})


def llm_enabled() -> bool:
    if os.getenv("GIGBID_DISABLE_LLM") == "1":
        return False
    base_url = os.getenv("LLM_BASE_URL") or active_profile().get("base_url", "")
    return bool(os.getenv("LLM_API_KEY")) or "localhost" in base_url or "ollama" in base_url


def model_for(node: str) -> str | None:
    return (active_profile().get("nodes") or {}).get(node)


def _cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    prices = (active_profile().get("prices") or {}).get(model)
    if not prices:
        return 0.0
    return round((prompt_tokens * prices[0] + completion_tokens * prices[1]) / 1_000_000, 6)


def chat(node: str, system: str, user: str, *, max_tokens: int = 600,
         temperature: float = 0.3) -> LLMResult | None:
    """Call the node's configured model; on failure retry, then try the fallback model."""
    if not llm_enabled():
        return None
    profile = active_profile()
    base_url = (os.getenv("LLM_BASE_URL") or profile.get("base_url", "")).rstrip("/")
    models_cfg = section("models")
    timeout = float(models_cfg.get("timeout_seconds", 30))
    retries = int(models_cfg.get("max_retries", 2))
    candidates = [m for m in [model_for(node), profile.get("fallback_model")] if m]
    headers = {"Content-Type": "application/json"}
    if os.getenv("LLM_API_KEY"):
        headers["Authorization"] = f"Bearer {os.getenv('LLM_API_KEY')}"

    for model in dict.fromkeys(candidates):
        for attempt in range(retries + 1):
            started = time.perf_counter()
            try:
                response = httpx.post(
                    f"{base_url}/chat/completions",
                    headers=headers,
                    timeout=timeout,
                    json={
                        "model": model,
                        "messages": [
                            {"role": "system", "content": system},
                            {"role": "user", "content": user},
                        ],
                        "max_tokens": max_tokens,
                        "temperature": temperature,
                    },
                )
                if response.status_code == 429 or response.status_code >= 500:
                    raise httpx.HTTPStatusError("retryable", request=response.request,
                                                response=response)
                response.raise_for_status()
                payload = response.json()
                text = (payload["choices"][0]["message"].get("content") or "").strip()
                usage = payload.get("usage") or {}
                prompt_tokens = int(usage.get("prompt_tokens", 0))
                completion_tokens = int(usage.get("completion_tokens", 0))
                return LLMResult(
                    text=text,
                    model=model,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    cost_usd=_cost(model, prompt_tokens, completion_tokens),
                    latency_s=round(time.perf_counter() - started, 3),
                )
            except (httpx.HTTPError, KeyError, ValueError):
                if attempt < retries:
                    time.sleep(min(2**attempt, 4))
    return None
