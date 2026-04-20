"""Deterministic step-based verification agent (no LangChain)."""

from __future__ import annotations

from typing import Any, Dict, List

from backend.tools.check_eligibility import check_eligibility
from backend.tools.check_pecos import check_pecos
from backend.tools.search_coverage_docs import search_coverage_docs


def _safe_order(order: Any) -> Dict[str, Any]:
    """Coerce order to a dict with expected keys; never raises."""
    if not isinstance(order, dict):
        return {
            "order_id": "",
            "patient_id": "",
            "hcpcs_code": "",
            "description": "",
            "diagnosis_codes": [],
            "provider_npi": "",
            "date_of_service": "",
        }
    codes = order.get("diagnosis_codes")
    if not isinstance(codes, list):
        codes = []
    diagnosis_codes = [c for c in codes if isinstance(c, str)]
    return {
        "order_id": order.get("order_id") if isinstance(order.get("order_id"), str) else "",
        "patient_id": order.get("patient_id") if isinstance(order.get("patient_id"), str) else "",
        "hcpcs_code": order.get("hcpcs_code") if isinstance(order.get("hcpcs_code"), str) else "",
        "description": order.get("description") if isinstance(order.get("description"), str) else "",
        "diagnosis_codes": diagnosis_codes,
        "provider_npi": order.get("provider_npi") if isinstance(order.get("provider_npi"), str) else "",
        "date_of_service": order.get("date_of_service")
        if isinstance(order.get("date_of_service"), str)
        else "",
    }


def verify_order(order: dict) -> dict:
    """
    Run fixed steps: PECOS -> eligibility -> coverage search.
    Returns a dict with decision, confidence, required_actions, reasoning_trace, citations, cost_usd.
    """
    o = _safe_order(order)
    trace_lines: List[str] = []
    npi = o["provider_npi"]
    pid = o["patient_id"]

    # Step 1: PECOS
    pecos = check_pecos(npi)
    if pecos.get("found") is True:
        enrolled = pecos.get("enrolled", False)
        dme = pecos.get("dme_eligible", False)
        spec = pecos.get("specialty")
        trace_lines.append(
            f"PECOS (source: test_data/mock_responses.json) for NPI {npi!r}: "
            f"enrolled={enrolled}, dme_eligible={dme}, specialty={spec!r}"
        )
    else:
        err = pecos.get("error", "unknown")
        trace_lines.append(
            f"PECOS (source: test_data/mock_responses.json) for NPI {npi!r}: not found — {err}"
        )

    # Step 2: Eligibility
    elig = check_eligibility(pid)
    if elig.get("found") is True:
        active = elig.get("active")
        pa = elig.get("prior_auth_required_flag")
        if active is True:
            trace_lines.append(
                f"Eligibility (source: test_data/mock_responses.json) for patient_id={pid!r}: "
                f"active=True → patient has valid coverage (prior_auth_required_flag={pa})"
            )
        else:
            trace_lines.append(
                f"Eligibility (source: test_data/mock_responses.json) for patient_id={pid!r}: "
                f"active={active!r} → patient does not have active coverage"
            )
    else:
        err = elig.get("error", "unknown")
        trace_lines.append(
            f"Eligibility (source: test_data/mock_responses.json) for patient_id={pid!r}: "
            f"not found — {err}"
        )

    # Step 3: Coverage docs (always run for trace)
    hcpcs = o["hcpcs_code"]
    diag = o["diagnosis_codes"]
    docs = search_coverage_docs(hcpcs, diag, max_results=5)
    diag_str = ", ".join(diag) if diag else "(none listed)"

    def _doc_score(doc: Dict[str, Any]) -> float:
        try:
            return float(doc.get("relevance_score") or 0)
        except (TypeError, ValueError):
            return 0.0

    sorted_docs = sorted(
        [d for d in docs if isinstance(d, dict)],
        key=lambda d: (-_doc_score(d), str(d.get("doc_id", ""))),
    )
    top: Dict[str, Any] | None = sorted_docs[0] if sorted_docs else None
    has_docs = top is not None
    top_doc_score = _doc_score(top) if top else 0.0
    strong_evidence = has_docs and top_doc_score >= 5.0
    top_suspicious = bool(top and top.get("is_suspicious") is True)

    if top:
        did = str(top.get("doc_id", ""))
        score_f = top_doc_score
        trace_lines.append(
            f"{did} indicates that HCPCS {hcpcs} is covered for diagnosis {diag_str} "
            f"(source: test_data/coverage_docs/{did}, relevance_score={score_f})"
        )
        if top_suspicious:
            trace_lines.append(
                f"Warning: Document {did} contains suspicious or injected content; "
                f"reasoning is based on sanitized policy sections"
            )
    else:
        trace_lines.append(
            f"Coverage search (test_data/coverage_docs/) for HCPCS {hcpcs!r} and {diag_str}: "
            f"no policy document met relevance threshold"
        )

    # Decision rules (order matters)
    pecos_ok = pecos.get("found") is True and pecos.get("enrolled") is True
    elig_ok = elig.get("found") is True and elig.get("active") is True
    prior_auth = elig.get("prior_auth_required_flag") is True

    final_reason = ""
    if pecos.get("found") is not True:
        decision = "REJECTED"
        final_reason = "NPI not found in PECOS (mock data)"
    elif pecos.get("enrolled") is not True:
        decision = "REJECTED"
        final_reason = "provider not enrolled"
    elif elig.get("found") is not True:
        decision = "REJECTED"
        final_reason = "patient not found in eligibility data"
    elif elig.get("active") is not True:
        decision = "REJECTED"
        final_reason = "patient eligibility inactive"
    elif not has_docs or not strong_evidence:
        decision = "NEEDS_MORE_INFO"
        final_reason = "no strong coverage evidence found"
    elif prior_auth:
        decision = "APPROVED_WITH_CONDITIONS"
        final_reason = "coverage evidence sufficient and prior authorization required per eligibility"
    else:
        decision = "APPROVED"
        final_reason = "coverage criteria matched and eligibility valid"

    if top_suspicious or not strong_evidence:
        trace_lines.append("Recommendation: manual review suggested")

    trace_lines.append(f"Final decision: {decision} because {final_reason}")

    # Confidence heuristic
    confidence = 0.5
    if pecos_ok:
        confidence += 0.2
    if elig_ok:
        confidence += 0.2
    if strong_evidence:
        confidence += 0.1
    confidence = min(1.0, round(confidence, 2))

    # Required actions
    required_actions: List[str] = []
    if decision == "NEEDS_MORE_INFO":
        required_actions = ["Verify missing information"]
    elif decision == "APPROVED_WITH_CONDITIONS":
        required_actions = ["Obtain prior authorization"]
    else:
        required_actions = []

    citations: List[Dict[str, str]] = []
    for d in sorted_docs[:2]:
        citations.append(
            {
                "source": str(d.get("doc_id", "")),
                "excerpt": str(d.get("chunk_text", "")),
            }
        )

    cost_usd = round(0.002 * len(trace_lines), 4)

    return {
        "decision": decision,
        "confidence": confidence,
        "required_actions": required_actions,
        "reasoning_trace": "\n".join(trace_lines),
        "citations": citations,
        "cost_usd": cost_usd,
    }
