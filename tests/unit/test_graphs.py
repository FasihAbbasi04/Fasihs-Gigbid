import json
from pathlib import Path

from langgraph.types import Command

from agent.graphs.bid_graph import build_bid_graph, graph_config, thread_snapshot
from agent.graphs.conversation_graph import build_conversation_graph
from agent.marketplace_port import get_marketplace, reset_marketplace
from agent.memory import store as memory
from agent.persistence import checkpointer, get_trace, reset_caches, store

ROOT = Path(__file__).resolve().parents[2]
JOBS = {j["job_id"]: j for j in json.loads((ROOT / "data/sample/jobs.json").read_text())}
PROFILE = json.loads((ROOT / "data/sample/freelancers.json").read_text())[0]
EVIDENCE = json.loads((ROOT / "data/sample/portfolio_items.json").read_text())


def _graph():
    return build_bid_graph(checkpointer=checkpointer(), store=store())


def _start(graph, job_id, thread_id):
    graph.invoke({"job": JOBS[job_id], "freelancer_profile": PROFILE, "evidence": EVIDENCE,
                  "user_id": "u1"}, graph_config(thread_id))
    return thread_snapshot(graph, thread_id)


def test_parallel_analysis_then_interrupt_for_approval():
    g = _graph()
    snap = _start(g, "sample-job-001", "t1")
    assert snap["next"] == ["approval"]
    assert snap["interrupt"]["kind"] == "proposal_approval"
    assert snap["interrupt"]["dry_run_preview"]["connects_cost"] == 8
    nodes = [row["node"] for row in get_trace("t1") if row["event"] == "end"]
    # the three analysis branches all ran before the decision
    assert {"analyze_job", "assess_risk", "match_fit"} <= set(nodes[:3])
    assert nodes.index("decide") == 3
    values = snap["values"]
    assert values.get("external_action_allowed") is not True
    assert any(c["status"] == "supported" for c in values["claim_verification"])


def test_scam_is_skipped_without_draft_or_interrupt():
    snap = _start(_graph(), "sample-job-002", "t2")
    assert snap["interrupt"] is None
    assert snap["values"]["decision"] == "skip"
    assert "proposal_draft" not in snap["values"]
    assert snap["values"]["compliance_verdict"]["policy_clear"] is False


def test_injection_is_flagged_and_not_followed():
    snap = _start(_graph(), "sample-job-003", "t3")
    letter = snap["values"]["proposal_draft"]["cover_letter"].lower()
    assert "prompt_injection" in snap["values"]["risk_report"]["flags"]
    assert "guarantee" not in letter and "10 years" not in letter
    assert "prompt_injection" in snap["values"]["compliance_verdict"]["warnings"]


def test_approve_submits_exactly_once_across_a_restart():
    g = _graph()
    _start(g, "sample-job-001", "t4")
    # Simulate an API crash/restart: drop every cached connection and rebuild the graph.
    reset_caches()
    reset_marketplace()
    g2 = _graph()
    assert thread_snapshot(g2, "t4")["interrupt"]["kind"] == "proposal_approval"
    g2.invoke(Command(resume={"action": "approve"}), graph_config("t4"))
    snap = thread_snapshot(g2, "t4")
    assert snap["values"]["approval_status"] == "submitted"
    assert snap["values"]["submission"]["replayed"] is False
    # A retried submit with the same idempotency key is replayed, not charged again.
    again = get_marketplace().submit_proposal({"job_id": "sample-job-001"}, "t4", user_id="u1")
    assert again["replayed"] is True
    proposals = get_marketplace().list_proposals(user_id="u1")
    assert len(proposals) == 1 and proposals[0]["connects_spent"] == 8
    assert get_marketplace().get_connects_balance(user_id="u1")["balance"] == 112


def test_reject_with_reason_ends_without_sending():
    g = _graph()
    _start(g, "sample-job-001", "t5")
    g.invoke(Command(resume={"action": "reject", "reason": "Budget too low"}), graph_config("t5"))
    snap = thread_snapshot(g, "t5")
    assert snap["values"]["approval_status"] == "rejected"
    assert snap["values"]["approval_history"][-1]["reason"] == "Budget too low"
    assert get_marketplace().list_proposals(user_id="u1") == []


def test_edit_is_rechecked_and_feeds_style_memory_by_rule():
    for n in range(2):  # promotion threshold in config is 2 separate edits
        g = _graph()
        tid = f"edit-{n}"
        snap = _start(g, "sample-job-001", tid)
        original = snap["values"]["proposal_draft"]["cover_letter"]
        edited = original.split(". ", 1)[1] + " Contact me at someone@example.com."
        g.invoke(Command(resume={"action": "edit", "edited_cover_letter": edited}), graph_config(tid))
        after = thread_snapshot(g, tid)
        # edits go back through Compliance (contact details stripped) and wait again
        assert after["interrupt"]["kind"] == "proposal_approval"
        assert "someone@example.com" not in after["values"]["proposal_draft"]["cover_letter"]
        assert "contact_details_removed" in after["values"]["compliance_verdict"]["violations"]
    keys = {rule["key"] for rule in memory.style_rules("u1")}
    assert "cut_first_sentence" in keys
    # deleting a memory item removes it
    memory.delete_memory("u1", "style", "cut_first_sentence")
    assert "cut_first_sentence" not in {r["key"] for r in memory.style_rules("u1")}


def test_policy_red_flags_force_skip_before_drafting():
    g = _graph()
    job = {**JOBS["sample-job-001"], "job_id": "giftcard",
           "description": "Paid by gift card only. Message me on Telegram to start."}
    g.invoke({"job": job, "freelancer_profile": PROFILE, "evidence": EVIDENCE, "user_id": "u1"},
             graph_config("t6a"))
    snap = thread_snapshot(g, "t6a")
    assert snap["values"]["decision"] == "skip"
    assert {"payment_issues", "off_platform_contact"} <= set(snap["values"]["risk_report"]["flags"])
    assert "proposal_draft" not in snap["values"]


def test_blocked_draft_cannot_be_approved_server_side():
    """Defence in depth: even if a blocked verdict reaches the approval step, approve is refused."""
    g = _graph()
    _start(g, "sample-job-001", "t6")
    g.update_state(graph_config("t6"), {"compliance_verdict": {
        "policy_clear": False, "reason": "Blocked for test", "flags": ["payment_issues"]}})
    g.invoke(Command(resume={"action": "approve"}), graph_config("t6"))
    snap = thread_snapshot(g, "t6")
    assert snap["interrupt"]["kind"] == "proposal_approval"  # still waiting, nothing sent
    assert snap["interrupt"]["can_approve"] is False
    assert snap["values"]["approval_history"][-1]["action"] == "approve_refused"
    assert get_marketplace().list_proposals(user_id="u1") == []


def test_marketplace_outage_queues_then_recovers():
    g = _graph()
    _start(g, "sample-job-001", "t7")
    get_marketplace().set_available(False)
    g.invoke(Command(resume={"action": "approve"}), graph_config("t7"))
    snap = thread_snapshot(g, "t7")
    assert snap["interrupt"]["kind"] == "marketplace_unavailable"
    get_marketplace().set_available(True)
    g.invoke(Command(resume={"action": "retry"}), graph_config("t7"))
    snap = thread_snapshot(g, "t7")
    assert snap["values"]["approval_status"] == "submitted"
    assert len(get_marketplace().list_proposals(user_id="u1")) == 1


def test_critic_loop_is_bounded():
    g = _graph()
    job = {**JOBS["sample-job-001"], "job_id": "short", "required_skills": ["COBOL"]}
    profile = {**PROFILE, "skills": [*PROFILE["skills"], "COBOL"]}
    g.invoke({"job": job, "freelancer_profile": profile, "evidence": [], "user_id": "u1"},
             graph_config("t8"))
    values = thread_snapshot(g, "t8")["values"]
    assert values.get("revision_count", 0) <= 2


def test_conversation_requires_approval_then_sends_once():
    g = build_conversation_graph(checkpointer=checkpointer(), store=store())
    cfg = graph_config("c1")
    g.invoke({"message": "Can we schedule a quick call?", "user_id": "u1"}, cfg)
    snap = thread_snapshot(g, "c1")
    assert snap["values"]["intent"] == "interview_request"
    assert snap["interrupt"]["interview_slots"]
    g.invoke(Command(resume={"action": "approve"}), cfg)
    assert thread_snapshot(g, "c1")["values"]["approval_status"] == "sent"
    sent = [m for m in get_marketplace().list_messages(user_id="u1") if m.get("direction") == "outgoing"]
    assert len(sent) == 1


def test_scam_message_gets_policy_safe_reply():
    g = build_conversation_graph(checkpointer=checkpointer(), store=store())
    g.invoke({"message": "Let's move to WhatsApp and I'll pay you directly", "user_id": "u1"},
             graph_config("c2"))
    snap = thread_snapshot(g, "c2")
    assert snap["values"]["intent"] == "suspicious"
    assert "on the platform" in snap["values"]["draft_response"]
