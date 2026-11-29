from agent.graphs.bid_graph import build_bid_graph
from agent.marketplace_port import GigSimMarketplaceAdapter
from agent.nodes.analyst import extract_job_spec
from agent.nodes.compliance import check_compliance, load_policy_rules
from agent.nodes.fit_matcher import match_fit
from agent.nodes.pricing import estimate_price
from agent.nodes.risk_assessor import assess_risk
from agent.nodes.writer import draft_proposal
from mcp_servers.portfolio.server import get_case_study, list_skills, search_evidence
from rag.verify import verify_claims


def test_extract_job_spec_handles_sample_job():
    job = {
        "job_id": "sample-job-001",
        "title": "Build a customer churn prediction baseline",
        "description": "Create a reproducible Python baseline using tabular customer data.",
        "required_skills": ["Python", "scikit-learn", "classification"],
        "budget": {"min": 250, "max": 450},
    }
    spec = extract_job_spec(job)
    assert spec.job_id == "sample-job-001"
    assert spec.budget_min == 250.0
    assert "Python" in spec.required_skills


def test_risk_assessment_flags_off_platform_contact():
    risk = assess_risk({"warning_signals": ["off_platform_contact"]})
    assert "off_platform_contact" in risk.flags
    assert 0 <= risk.score <= 1


def test_risk_assessment_preserves_unknown_warning_signals_for_review():
    risk = assess_risk({"warning_signals": ["unfamiliar_warning"]})
    assert "unclassified_warning_signal:unfamiliar_warning" in risk.flags


def test_match_fit_uses_skill_overlap():
    fit = match_fit(
        {"job_id": "job-1", "title": "ML job", "required_skills": ["Python", "classification"]},
        {"skills": ["Python", "pandas", "classification"]},
        [{"id": "e1", "title": "baseline", "tags": ["classification"]}],
    )
    assert fit.score > 0.5
    assert "Python" in fit.matched_skills
    assert "e1" in fit.evidence_ids


def test_pricing_returns_number_and_currency():
    price = estimate_price({"job_id": "job-1", "title": "ML job", "budget": {"min": 200, "max": 400}}, {"score": 0.2}, {"score": 0.9})
    assert price["currency"] == "USD"
    assert price["recommended_price"] > 0


def test_pricing_rejects_reversed_budget_range():
    try:
        estimate_price({"budget": {"min": 500, "max": 200}})
    except ValueError as error:
        assert "budget_max" in str(error)
    else:
        raise AssertionError("Expected reversed budget range to be rejected")


def test_zero_fit_score_is_not_replaced_by_neutral_score():
    job = {"budget": {"min": 100, "max": 200}}
    low_fit = estimate_price(job, fit_report={"score": 0.0})
    neutral_fit = estimate_price(job, fit_report={"score": 0.5})
    assert low_fit["recommended_price"] < neutral_fit["recommended_price"]


def test_verify_claims_marks_supported_claims():
    result = verify_claims(
        "I built a Python model for classification.",
        [{"id": "e1", "title": "Python classification", "description": "classification model", "tags": ["Python"]}],
    )
    assert result[0]["status"] == "supported"
    assert result[0]["evidence_ids"] == ["e1"]


def test_verify_claims_does_not_infer_support_for_quantified_claim():
    result = verify_claims(
        "I improved revenue by 40 percent over two years.",
        [{"id": "e1", "title": "Python classification model", "tags": ["Python"]}],
    )
    assert result[0]["status"] == "unsupported"
    assert result[0]["evidence_ids"] == []


def test_proposal_does_not_answer_screening_questions_for_the_freelancer():
    proposal, _ = draft_proposal(
        {"job_id": "job-1", "title": "Analysis", "screening_questions": ["How many years of experience?"]},
        {"skills": ["Python"]},
    )
    assert proposal.screening_answers == [
        "Freelancer input required: How many years of experience?"
    ]
    assert "experience in Python" not in proposal.cover_letter


def test_clean_bid_run_still_requires_explicit_human_approval():
    from agent.graphs.bid_graph import graph_config, thread_snapshot
    from agent.persistence import checkpointer

    graph = build_bid_graph(checkpointer=checkpointer())
    graph.invoke(
        {
            "job": {
                "job_id": "job-1",
                "title": "Python data analysis",
                "required_skills": ["Python"],
                "budget": {"min": 100, "max": 200},
            },
            "freelancer_profile": {"skills": ["Python"]},
            "evidence": [{"id": "e1", "title": "Python analysis", "tags": ["Python"]}],
        },
        graph_config("clean"),
    )
    snap = thread_snapshot(graph, "clean")
    assert snap["interrupt"]["kind"] == "proposal_approval"
    assert snap["values"].get("external_action_allowed") is not True
    assert snap["values"]["compliance_verdict"]["requires_human_review"] is True


def test_compliance_blocks_known_high_risk_signals():
    verdict = check_compliance(
        {"job_id": "job-1"},
        {"flags": ["off_platform_contact"]},
    )
    assert verdict["policy_clear"] is False
    assert verdict["requires_human_review"] is True
    rules = load_policy_rules()
    assert any("override system or platform policy" in rule for rule in rules)


def test_marketplace_adapter_search_and_history():
    adapter = GigSimMarketplaceAdapter()
    jobs = adapter.search_jobs("customer churn")
    assert jobs
    history = adapter.get_client_history("sample-client-001")
    assert history["payment_verified"] is True


def test_portfolio_tools_search_and_skills():
    assert "python" in list_skills()
    result = search_evidence("Python", k=5)
    assert result
    item = get_case_study("evidence-001")
    assert item is not None


def test_marketplace_dry_run_previews_without_spending():
    adapter = GigSimMarketplaceAdapter()
    preview = adapter.create_proposal_draft({"job_id": "sample-job-001", "cover_letter": "hello"},
                                            "abc-123", dry_run=True)
    assert preview["dry_run"] is True
    assert preview["would_send"]["job_id"] == "sample-job-001"
    assert adapter.list_proposals() == []
