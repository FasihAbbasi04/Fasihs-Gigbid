"""Glue between HTTP and the LangGraph threads."""

from __future__ import annotations

import json
import time
from functools import lru_cache
from typing import Any

from fastapi import Depends, HTTPException, Request
from langgraph.errors import GraphRecursionError
from langgraph.types import Command

from agent.graphs.bid_graph import build_bid_graph, graph_config, thread_snapshot
from agent.graphs.conversation_graph import build_conversation_graph
from agent.marketplace_port import MarketplaceUnavailable, get_marketplace
from agent.persistence import checkpointer, get_run, new_thread_id, record_trace, store, upsert_run
from agent.settings import ROOT
from apps.api.auth import service as auth

SAMPLE_DIR = ROOT / "data" / "sample"


# ------------------------------------------------------------------ auth dependency


def current_user(request: Request) -> str:
    header = request.headers.get("authorization", "")
    token = header[7:] if header.lower().startswith("bearer ") else request.query_params.get("token", "")
    user = auth.verify_token(token) if token else None
    if not user:
        raise HTTPException(status_code=401, detail="Sign in required.")
    return user


CurrentUser = Depends(current_user)


# ------------------------------------------------------------------ graphs and data


@lru_cache(maxsize=1)
def bid_graph():
    return build_bid_graph(checkpointer=checkpointer(), store=store())


@lru_cache(maxsize=1)
def conversation_graph():
    return build_conversation_graph(checkpointer=checkpointer(), store=store())


def reset_graphs() -> None:
    bid_graph.cache_clear()
    conversation_graph.cache_clear()


def load_sample(name: str) -> list[dict[str, Any]]:
    path = SAMPLE_DIR / name
    if not path.exists():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload if isinstance(payload, list) else [payload]


def persona(user_id: str) -> dict[str, Any]:
    persona_id = auth.get_settings(user_id).get("persona_id")
    personas = load_sample("freelancers.json")
    return next((p for p in personas if p.get("freelancer_id") == persona_id), personas[0] if personas else {})


def evidence_for(user_id: str) -> list[dict[str, Any]]:
    persona_id = persona(user_id).get("freelancer_id")
    base = [i for i in load_sample("portfolio_items.json")
            if not i.get("freelancer_id") or i.get("freelancer_id") == persona_id]
    return base + auth.user_portfolio(user_id)


def marketplace_error(error: Exception) -> HTTPException:
    return HTTPException(status_code=503, detail={
        "code": "marketplace_unavailable",
        "message": f"The marketplace is unavailable ({error}). Work is queued and will resume.",
    })


def client_history_for(job: dict[str, Any], user_id: str) -> dict[str, Any]:
    if job.get("client_history"):
        return job["client_history"]
    if job.get("client_id"):
        try:
            return get_marketplace().get_client_history(str(job["client_id"]), user_id=user_id)
        except MarketplaceUnavailable:
            return {}
    return {}


def bid_inputs(job: dict[str, Any], user_id: str) -> dict[str, Any]:
    return {
        "job": job,
        "freelancer_profile": persona(user_id),
        "evidence": evidence_for(user_id),
        "client_history": client_history_for(job, user_id),
        "user_id": user_id,
    }


# ------------------------------------------------------------------ thread helpers


def _graph_for(kind: str):
    return bid_graph() if kind == "bid" else conversation_graph()


def status_of(snapshot: dict[str, Any]) -> str:
    interrupt = snapshot.get("interrupt")
    if interrupt:
        return "marketplace_unavailable" if interrupt.get("kind") == "marketplace_unavailable" else "awaiting_approval"
    values = snapshot.get("values") or {}
    return str(values.get("status") or values.get("approval_status") or "completed")


def summarize(kind: str, values: dict[str, Any]) -> dict[str, Any]:
    if kind == "bid":
        return {
            "decision": values.get("decision"),
            "risk": (values.get("risk_report") or {}).get("score"),
            "fit": (values.get("fit_report") or {}).get("score"),
            "price": (values.get("price_quote") or {}).get("recommended_price"),
            "connects": (values.get("price_quote") or {}).get("connects_cost"),
            "category": (values.get("job_spec") or {}).get("category"),
            "evidence_ids": (values.get("proposal_draft") or {}).get("evidence_ids", []),
            "revisions": values.get("revision_count", 0),
            "unsupported_before": values.get("unsupported_before"),
            "unsupported_after": values.get("unsupported_after"),
            "tokens": values.get("tokens_used", 0),
            "reject_reason": next((h.get("reason") for h in reversed(values.get("approval_history") or [])
                                   if h.get("action") == "reject"), None),
        }
    return {"intent": values.get("intent"), "job_id": values.get("job_id")}


def snapshot(thread_id: str, user_id: str) -> dict[str, Any]:
    run = get_run(thread_id, user_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    snap = thread_snapshot(_graph_for(run["kind"]), thread_id)
    return {"thread_id": thread_id, "kind": run["kind"], "status": status_of(snap),
            "title": run.get("title"), "job_id": run.get("job_id"), **snap}


def sync_run(thread_id: str, kind: str, user_id: str) -> dict[str, Any]:
    snap = thread_snapshot(_graph_for(kind), thread_id)
    status = status_of(snap)
    upsert_run(thread_id, kind=kind, user_id=user_id, status=status,
               summary=summarize(kind, snap["values"]))
    return {"thread_id": thread_id, "kind": kind, "status": status, **snap}


def _invoke(kind: str, thread_id: str, payload: Any, user_id: str) -> dict[str, Any]:
    started = time.perf_counter()
    try:
        _graph_for(kind).invoke(payload, graph_config(thread_id))
    except GraphRecursionError:
        upsert_run(thread_id, kind=kind, user_id=user_id, status="needs_attention")
        record_trace(thread_id, "graph", "step_budget_exceeded")
    finally:
        record_trace(thread_id, "graph", "invoke_done",
                     duration_ms=(time.perf_counter() - started) * 1000)
    return sync_run(thread_id, kind, user_id)


def start_bid(job: dict[str, Any], user_id: str) -> dict[str, Any]:
    job_id = str(job.get("job_id") or "custom")
    thread_id = new_thread_id("bid", job_id)
    upsert_run(thread_id, kind="bid", user_id=user_id, status="running", job_id=job_id,
               title=str(job.get("title") or job_id))
    return _invoke("bid", thread_id, bid_inputs(job, user_id), user_id)


def start_conversation(message: str, job_id: str | None, user_id: str) -> dict[str, Any]:
    thread_id = new_thread_id("msg", job_id)
    upsert_run(thread_id, kind="conversation", user_id=user_id, status="running", job_id=job_id,
               title=message[:60])
    return _invoke("conversation", thread_id, {"message": message, "job_id": job_id,
                                                "user_id": user_id}, user_id)


def connects_spent_this_week(user_id: str) -> int:
    week_ago = time.time() - 7 * 24 * 3600
    return sum(int(p.get("connects_spent") or 0) for p in get_marketplace().list_proposals(user_id=user_id)
               if (p.get("created_at") or 0) >= week_ago)


def resume(thread_id: str, user_id: str, decision: dict[str, Any]) -> dict[str, Any]:
    current = snapshot(thread_id, user_id)
    if not current.get("interrupt"):
        raise HTTPException(status_code=409, detail="This run is not waiting for a decision.")
    kind = current["kind"]
    if kind == "bid" and decision.get("action") == "approve" and current["interrupt"].get("kind") == "proposal_approval":
        if not current["interrupt"].get("can_approve"):
            raise HTTPException(status_code=409, detail="Compliance Guard blocked this draft; edit or reject it.")
        cost = int((current["values"].get("price_quote") or {}).get("connects_cost") or 0)
        limit = int(auth.get_settings(user_id).get("weekly_connects_budget", 0))
        spent = connects_spent_this_week(user_id)
        if limit and spent + cost > limit:
            raise HTTPException(status_code=409, detail=(
                f"Weekly Connects budget exceeded: {spent} spent + {cost} > {limit}. "
                "Raise the budget in Settings to continue."))
    return _invoke(kind, thread_id, Command(resume=decision), user_id)


def replay(thread_id: str, user_id: str, checkpoint_id: str) -> dict[str, Any]:
    """Re-run a thread from any earlier checkpoint (time travel)."""
    run = get_run(thread_id, user_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    config = {**graph_config(thread_id),
              "configurable": {"thread_id": thread_id, "checkpoint_id": checkpoint_id}}
    _graph_for(run["kind"]).invoke(None, config)
    return sync_run(thread_id, run["kind"], user_id)


def history(thread_id: str, user_id: str) -> list[dict[str, Any]]:
    run = get_run(thread_id, user_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    out = []
    for snap in _graph_for(run["kind"]).get_state_history(graph_config(thread_id)):
        out.append({
            "checkpoint_id": snap.config["configurable"].get("checkpoint_id"),
            "next": list(snap.next or ()),
            "step": (snap.metadata or {}).get("step"),
            "created_at": snap.created_at,
        })
    return out
