from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

load_dotenv()

from agent.llm import active_profile, llm_enabled
from agent.marketplace_port import get_marketplace
from apps.api.auth.service import ensure_reviewer
from apps.api.routers import (
    admin,
    analytics,
    approvals,
    auth,
    jobs,
    messages,
    pipeline,
    runs,
    settings,
)
from apps.api.services import load_sample
from apps.api.streaming import router as streaming_router

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_reviewer()
    yield


# The JSON API lives under /api (its own OpenAPI schema at /api/openapi.json and docs at
# /api/docs) so browser routes like /runs or /jobs/:id always load the web app on refresh.
api = FastAPI(title="GigBid API", version="0.2.0")
for module in (auth, jobs, runs, approvals, messages, pipeline, analytics, settings, admin):
    api.include_router(module.router)
api.include_router(streaming_router)


@api.get("/health", tags=["meta"])
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "gigbid-api",
        "marketplace": get_marketplace().health(),
        "llm": {"enabled": llm_enabled(), "profile_base_url": active_profile().get("base_url")},
    }


@api.get("/samples", tags=["meta"])
def samples() -> dict[str, Any]:
    """Synthetic sample records (no auth: contains no user data)."""
    return {
        "jobs": load_sample("jobs.json"),
        "freelancers": load_sample("freelancers.json"),
        "portfolio": load_sample("portfolio_items.json"),
        "client_history": load_sample("client_history.json"),
    }


app = FastAPI(title="GigBid", version="0.2.0", lifespan=lifespan, docs_url=None, redoc_url=None,
              openapi_url=None)
app.mount("/api", api)
app.add_api_route("/health", health, methods=["GET"], include_in_schema=False)


# Serve the built React app (apps/web/dist) when present, else the legacy single page.
WEB_DIR = Path(__file__).resolve().parents[1] / "web"
DIST = WEB_DIR / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        candidate = DIST / path
        if path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(DIST / "index.html")
else:
    app.mount("/", StaticFiles(directory=WEB_DIR / "legacy", html=True), name="web")
