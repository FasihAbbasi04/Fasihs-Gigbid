from rag.variants.retrieval import RetrievalConfig, build_retriever, retrieve_documents

INDEX = [
    {
        "id": "evidence-001",
        "title": "Customer churn forecast",
        "summary": "Built a churn prediction model using Python and scikit-learn for a subscription business.",
        "tags": ["python", "classification", "retention"],
    },
    {
        "id": "evidence-002",
        "title": "Pricing experiment",
        "summary": "Designed a pricing test plan and dashboard for e-commerce revenue optimization.",
        "tags": ["analytics", "dashboard"],
    },
    {
        "id": "evidence-003",
        "title": "Marketing automation review",
        "summary": "Wrote retention workflows and customer lifecycle analysis for a SaaS product.",
        "tags": ["python", "workflow"],
    },
]


def test_v0_naive_returns_sorted_results():
    result = retrieve_documents("python churn prediction", INDEX, variant="v0_naive", k=2)
    assert result
    assert result[0]["id"] == "evidence-001"


def test_each_variant_is_configurable_and_reproducible():
    config = RetrievalConfig(variant="bm25", k=2)
    retriever = build_retriever(config)
    first = retriever("customer churn prediction", INDEX)
    second = retriever("customer churn prediction", INDEX)
    assert first == second
    assert first[0]["id"] == "evidence-001"


def test_hybrid_variant_handles_broad_queries():
    result = retrieve_documents("python customer retention", INDEX, variant="hybrid", k=3)
    assert result
    ids = [item["id"] for item in result]
    assert "evidence-001" in ids
    assert all(item["score"] >= 0.0 for item in result)


def test_all_variants_return_stable_rankings_without_mutating_input():
    original = list(INDEX)
    for variant in ("v0_naive", "bm25", "tfidf", "field_boost", "hybrid"):
        first = retrieve_documents("customer churn Python", INDEX, variant=variant, k=3)
        second = retrieve_documents("customer churn Python", INDEX, variant=variant, k=3)
        assert first == second
        assert first[0]["id"] == "evidence-001"
    assert INDEX == original


def test_retrieval_rejects_unknown_variant_and_zero_k_returns_empty():
    try:
        retrieve_documents("python", INDEX, variant="semantic")
    except ValueError as error:
        assert "Unknown retrieval variant" in str(error)
    else:
        raise AssertionError("Expected unknown variant to be rejected")

    assert retrieve_documents("python", INDEX, variant="bm25", k=0) == []


def test_retrieval_does_not_return_zero_score_documents():
    assert retrieve_documents("unrelated term", INDEX, variant="tfidf") == []
