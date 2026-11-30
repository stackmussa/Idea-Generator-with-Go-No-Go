from eval.retrieval.run import evaluate


def test_twenty_query_retrieval_regression_gate() -> None:
    result = evaluate()
    assert result["queries"] >= 20
    assert result["metrics"]["hybrid"]["recall_at_5"] >= 0.85
    assert result["metrics"]["hybrid"]["mrr_at_5"] >= 0.75
