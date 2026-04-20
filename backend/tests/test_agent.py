"""Tests for deterministic verify_order agent."""

from __future__ import annotations

from backend.services.agent import verify_order


def test_valid_cpap_order_approved_or_conditional() -> None:
    # O-9001: Medicare CPAP, enrolled NPI, active eligibility, no prior_auth_flag
    order = {
        "order_id": "O-9001",
        "patient_id": "P-1001",
        "hcpcs_code": "E0601",
        "description": "CPAP device",
        "diagnosis_codes": ["G47.33"],
        "provider_npi": "1234567890",
        "date_of_service": "2026-04-10",
    }
    out = verify_order(order)
    assert out["decision"] in ("APPROVED", "APPROVED_WITH_CONDITIONS")
    assert out["confidence"] >= 0.5
    assert isinstance(out["reasoning_trace"], str)
    assert len(out["reasoning_trace"]) > 0
    assert out["cost_usd"] == round(0.002 * len(out["reasoning_trace"].splitlines()), 4)
    assert len(out["citations"]) <= 2
    assert "Recommendation: manual review suggested" in out["reasoning_trace"]


def test_invalid_npi_rejected() -> None:
    order = {
        "order_id": "O-X",
        "patient_id": "P-1001",
        "hcpcs_code": "E0601",
        "description": "CPAP",
        "diagnosis_codes": ["G47.33"],
        "provider_npi": "9999999999",
        "date_of_service": "2026-04-10",
    }
    out = verify_order(order)
    assert out["decision"] == "REJECTED"
    assert out["required_actions"] == []


def test_inactive_patient_rejected() -> None:
    # Valid enrolled NPI but inactive eligibility (P-1005)
    order = {
        "order_id": "O-INACTIVE",
        "patient_id": "P-1005",
        "hcpcs_code": "E0601",
        "description": "CPAP device",
        "diagnosis_codes": ["G47.33"],
        "provider_npi": "1234567890",
        "date_of_service": "2026-04-10",
    }
    out = verify_order(order)
    assert out["decision"] == "REJECTED"
    assert out["required_actions"] == []
