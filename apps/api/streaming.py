"""Server-Sent Events bridge from LangGraph `stream(stream_mode="updates")` to the browser.

The UI opens an EventSource and sees each node finish as it happens, so a long run never
looks like a frozen spinner. EventSource cannot send headers, so the token comes as ?token=.
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from langgraph.errors import GraphRecursionError

from agent.graphs.bid_graph import graph_config
from agent.marketplace_port import MarketplaceUnavailable, get_marketplace
from agent.persistence import new_thread_id, record_trace, upsert_run
from apps.api.services import CurrentUser, bid_graph, bid_inputs, sync_run

router = APIRouter(tags=["streaming"])

NODE_LABELS = {
    "analyze_job": "Job Analyst extracted the JobSpec",
    "assess_risk": "Risk Assessor scored the client and post",
    "match_fit": "Fit Matcher mapped requirements to evidence",
    "decide": "Decision node chose bid / watch / skip",
    "price": "Pricing Strategist proposed a bid",
    "write": "Proposal Writer drafted the cover letter",
    "verify": "Claim verifier checked every sentence",
    "critic": "Critic reviewed the draft",
    "revise": "Critic sent the draft back for revision",
    "compliance": "Compliance Guard checked platform policy",
    "approval": "Waiting for your approval",
    "finalize": "Run finished without a draft",
    "needs_attention": "Budget exceeded: needs attention",
}


def _sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


def _brief(node: str, update: dict[str, Any]) -> dict[str, Any]:
    keys = {
        "decide": ["decision", "decision_reasons"],
        "assess_risk": ["risk_report"],
        "match_fit": ["fit_report"],
        "price": ["price_quote"],
        "critic": ["critique"],
        "verify": ["unsupported_before", "unsupported_after", "claims_removed"],
        "compliance": ["compliance_verdict"],
    }.get(node, [])
    return {k: update.get(k) for k in keys if k in update}


@router.get("/runs/bid/stream")
def stream_bid(job_id: str, user_id: str = CurrentUser) -> StreamingResponse:
    try:
        job = get_marketplace().get_job(job_id, user_id=user_id)
    except MarketplaceUnavailable as error:
        raise HTTPException(status_code=503, detail=f"Marketplace unavailable: {error}") from error
    except KeyError as error:
        raise HTTPException(status_code=404, detail="Job not found.") from error
    thread_id = new_thread_id("bid", job_id)
    upsert_run(thread_id, kind="bid", user_id=user_id, status="running", job_id=job_id,
               title=str(job.get("title") or job_id))

    def events() -> Iterator[str]:
        yield _sse("start", {"thread_id": thread_id, "job_id": job_id})
        started = time.perf_counter()
        try:
            for chunk in bid_graph().stream(bid_inputs(job, user_id), graph_config(thread_id),
                                            stream_mode="updates"):
                for node, update in chunk.items():
                    if node == "__interrupt__":
                        yield _sse("interrupt", {"node": "approval", "label": NODE_LABELS["approval"]})
                        continue
                    yield _sse("node", {
                        "node": node, "label": NODE_LABELS.get(node, node),
                        "elapsed_s": round(time.perf_counter() - started, 3),
                        "data": _brief(node, update or {}),
                    })
        except GraphRecursionError:
            upsert_run(thread_id, kind="bid", user_id=user_id, status="needs_attention")
            yield _sse("error", {"message": "Step budget exceeded; the run needs attention."})
        except Exception as error:  # noqa: BLE001 - reported to the UI, run kept for inspection
            record_trace(thread_id, "graph", "error", {"error": str(error)})
            upsert_run(thread_id, kind="bid", user_id=user_id, status="failed")
            yield _sse("error", {"message": str(error)})
        record_trace(thread_id, "graph", "invoke_done",
                     duration_ms=(time.perf_counter() - started) * 1000)
        yield _sse("done", sync_run(thread_id, "bid", user_id))

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
