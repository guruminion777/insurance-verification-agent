#!/usr/bin/env python3
"""Evaluation harness for deterministic verify_order (stdlib only)."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Repo root: backend/eval.py -> parent is backend, grandparent is repo
_REPO_ROOT = Path(__file__).resolve().parents[1]
_ORDERS_PATH = _REPO_ROOT / "test_data" / "orders.json"

# Gold labels for a subset of visible regression cases (order_id -> expected decision).
# O-9002 is intentionally omitted: still scored in aggregate metrics but not used for accuracy.
EXPECTED_DECISIONS: Dict[str, str] = {
    "O-9001": "APPROVED",
    "O-9003": "APPROVED_WITH_CONDITIONS",
    "O-9004": "APPROVED",
    "O-9005": "REJECTED",
}

REQUIRED_TOP_LEVEL = (
    "decision",
    "confidence",
    "required_actions",
    "reasoning_trace",
    "citations",
    "cost_usd",
)

MANUAL_REVIEW_MARKER = "Recommendation: manual review suggested"
SUSPICIOUS_MARKER = "suspicious or injected content"

_DECISION_ORDER = (
    "APPROVED",
    "APPROVED_WITH_CONDITIONS",
    "NEEDS_MORE_INFO",
    "REJECTED",
)


def count_reasoning_lines(reasoning_trace: Any) -> int:
    """Count non-empty lines in reasoning_trace (0 if missing or not a string)."""
    if not isinstance(reasoning_trace, str) or not reasoning_trace.strip():
        return 0
    return len(reasoning_trace.splitlines())


def _load_orders() -> List[Dict[str, Any]]:
    try:
        raw = _ORDERS_PATH.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(data, list):
        return []
    return [o for o in data if isinstance(o, dict)]


def _response_is_valid(result: Any) -> Tuple[bool, str]:
    if not isinstance(result, dict):
        return False, "response is not a dict"
    for key in REQUIRED_TOP_LEVEL:
        if key not in result:
            return False, f"missing field: {key!r}"
    if not isinstance(result.get("required_actions"), list):
        return False, "required_actions must be a list"
    if not isinstance(result.get("citations"), list):
        return False, "citations must be a list"
    return True, ""


def _citation_is_valid(citation: Any) -> bool:
    if not isinstance(citation, dict):
        return False
    src = citation.get("source")
    exc = citation.get("excerpt")
    if not isinstance(src, str) or not src.strip():
        return False
    if not isinstance(exc, str) or not exc.strip():
        return False
    if len(exc.strip()) < 40:
        return False
    return True


def main() -> int:
    from backend.services.agent import verify_order

    orders = _load_orders()
    if not orders:
        print(f"ERROR: no orders loaded from {_ORDERS_PATH}", file=sys.stderr)
        return 1

    total_cases = len(orders)
    failures = 0
    failure_messages: List[str] = []

    decisions_with_expected = 0
    decision_matches = 0

    confidence_sum = 0.0
    cost_sum = 0.0
    citation_count_sum = 0
    reasoning_lines_sum = 0

    manual_review_cases = 0
    suspicious_trace_cases = 0

    citation_total_count = 0
    citation_valid_count = 0

    decision_distribution: Counter[str] = Counter()
    strong_cases = 0

    per_case_rows: List[Dict[str, Any]] = []

    for order in orders:
        order_id = order.get("order_id", "?")
        try:
            result = verify_order(order)
        except Exception as exc:  # noqa: BLE001 — eval harness catches all agent failures
            failures += 1
            failure_messages.append(f"{order_id}: exception: {exc!r}")
            per_case_rows.append(
                {
                    "order_id": order_id,
                    "ok": False,
                    "error": repr(exc),
                    "expected": EXPECTED_DECISIONS.get(order_id),
                    "match": None,
                }
            )
            continue

        valid, reason = _response_is_valid(result)
        if not valid:
            failures += 1
            failure_messages.append(f"{order_id}: invalid response ({reason})")
            per_case_rows.append(
                {
                    "order_id": order_id,
                    "ok": False,
                    "error": reason,
                    "expected": EXPECTED_DECISIONS.get(order_id),
                    "match": None,
                }
            )
            continue

        decision = str(result.get("decision", ""))
        confidence = float(result.get("confidence", 0.0) or 0.0)
        cost_usd = float(result.get("cost_usd", 0.0) or 0.0)
        trace = result.get("reasoning_trace", "")
        citations = result.get("citations", [])

        decision_distribution[decision] += 1
        if confidence >= 0.9:
            strong_cases += 1

        confidence_sum += confidence
        cost_sum += cost_usd
        citation_count_sum += len(citations)
        reasoning_lines_sum += count_reasoning_lines(trace)

        if isinstance(trace, str) and MANUAL_REVIEW_MARKER in trace:
            manual_review_cases += 1
        if isinstance(trace, str) and SUSPICIOUS_MARKER in trace:
            suspicious_trace_cases += 1

        for cit in citations:
            citation_total_count += 1
            if _citation_is_valid(cit):
                citation_valid_count += 1

        expected: Optional[str] = EXPECTED_DECISIONS.get(order_id) if isinstance(order_id, str) else None
        match: Optional[bool] = None
        if expected is not None:
            decisions_with_expected += 1
            match = decision == expected
            if match:
                decision_matches += 1

        per_case_rows.append(
            {
                "order_id": order_id,
                "ok": True,
                "decision": decision,
                "confidence": confidence,
                "cost_usd": cost_usd,
                "citation_count": len(citations),
                "reasoning_lines": count_reasoning_lines(trace),
                "expected": expected,
                "match": match,
            }
        )

    ok_cases = total_cases - failures
    failure_rate = failures / total_cases if total_cases else 0.0
    manual_review_rate = manual_review_cases / total_cases if total_cases else 0.0
    suspicious_signal_rate = suspicious_trace_cases / total_cases if total_cases else 0.0
    strong_evidence_rate = strong_cases / total_cases if total_cases else 0.0

    avg_confidence = confidence_sum / ok_cases if ok_cases else 0.0
    avg_cost = cost_sum / ok_cases if ok_cases else 0.0
    avg_citations = citation_count_sum / ok_cases if ok_cases else 0.0
    avg_reasoning_lines = reasoning_lines_sum / ok_cases if ok_cases else 0.0

    decision_accuracy = (
        decision_matches / decisions_with_expected if decisions_with_expected else 0.0
    )
    citation_validity_rate = (
        citation_valid_count / citation_total_count if citation_total_count else 0.0
    )

    # --- Report ---
    print("=" * 60)
    print("VERIFICATION AGENT — EVAL SUMMARY")
    print("=" * 60)
    print(f"orders_file:        {_ORDERS_PATH}")
    print(f"total_cases:        {total_cases}")
    print(f"failures:           {failures}")
    print(f"failure_rate:       {failure_rate:.4f}")
    print(f"ok_cases:           {ok_cases}")
    print()
    print("decision_distribution:")
    for label in _DECISION_ORDER:
        print(f"  {label}: {decision_distribution.get(label, 0)}")
    other_decisions = sum(
        decision_distribution[d] for d in decision_distribution if d not in _DECISION_ORDER
    )
    if other_decisions:
        print(f"  (other): {other_decisions}")
    print()
    print(f"strong_evidence_rate: {strong_evidence_rate:.4f}")
    print()
    print("--- Labeled decision subset ---")
    print(f"evaluated_cases_with_expected_decision: {decisions_with_expected}")
    print(f"decision_matches:                       {decision_matches}")
    print(f"decision_accuracy:                      {decision_accuracy:.4f}")
    print()
    print("--- Averages (successful responses only) ---")
    print(f"average_confidence:           {avg_confidence:.4f}")
    print(f"average_cost_usd:             {avg_cost:.4f}")
    print(f"average_citation_count:       {avg_citations:.4f}")
    print(f"average_reasoning_line_count: {avg_reasoning_lines:.4f}")
    print()
    print("--- Operational signals ---")
    print(f"manual_review_rate:       {manual_review_rate:.4f}")
    print(f"suspicious_signal_rate:   {suspicious_signal_rate:.4f}")
    print()
    print("--- Citation validity (all citations in successful runs) ---")
    print(f"citation_total_count:   {citation_total_count}")
    print(f"citation_valid_count:   {citation_valid_count}")
    print(f"citation_validity_rate: {citation_validity_rate:.4f}")
    print()

    if failure_messages:
        print("--- Failure detail ---")
        for msg in failure_messages:
            print(f"  - {msg}")
        print()

    print("=" * 60)
    print("PER-CASE RESULTS")
    print("=" * 60)
    for row in per_case_rows:
        oid = row.get("order_id")
        if not row.get("ok"):
            print(f"order_id: {oid}")
            print(f"  status:   FAILED ({row.get('error')})")
            exp = row.get("expected")
            if exp is not None:
                print(f"  expected: {exp!r} (not evaluated — run failed)")
            print()
            continue

        print(f"order_id:         {oid}")
        print(f"  decision:       {row.get('decision')}")
        print(f"  confidence:     {row.get('confidence')}")
        print(f"  cost_usd:       {row.get('cost_usd')}")
        print(f"  citation_count: {row.get('citation_count')}")
        print(f"  reasoning_lines: {row.get('reasoning_lines')}")
        exp = row.get("expected")
        if exp is not None:
            m = row.get("match")
            print(f"  expected_decision: {exp!r}")
            print(f"  expected_match:    {m}")
        else:
            print("  expected_decision: (not labeled)")
        print()

    return 0 if failures == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
