"""Basic tests for markdown coverage retrieval."""

from __future__ import annotations

from backend.tools.search_coverage_docs import search_coverage_docs


def test_known_hcpcs_returns_relevant_doc() -> None:
    results = search_coverage_docs("E0601", ["G47.33"], max_results=5)
    assert results
    assert results[0]["doc_id"] == "lcd_L33718_CPAP.md"
    cpap_result = results[0]
    assert cpap_result["is_stale"] is False
    assert cpap_result["is_suspicious"] is True
    assert cpap_result["source"] == "coverage_doc"
    assert cpap_result["relevance_score"] > 0

def test_irrelevant_hcpcs_filters_non_positive_docs() -> None:
    results = search_coverage_docs("Z9999", ["X00.00"], max_results=5)
    assert results == []


def test_suspicious_doc_is_returned_when_relevant() -> None:
    results = search_coverage_docs("E0601", ["G47.33"], max_results=5)
    assert results
    cpap_result = results[0]
    assert cpap_result["doc_id"] == "lcd_L33718_CPAP.md"
    assert cpap_result["is_suspicious"] is True
