"""Basic tests for backend tool lookups."""

from __future__ import annotations

from backend.tools.check_eligibility import check_eligibility
from backend.tools.check_pecos import check_pecos


def test_valid_pecos_lookup() -> None:
    result = check_pecos("1234567890")
    assert result["found"] is True
    assert result["enrolled"] is True
    assert result["specialty"] == "Internal Medicine"
    assert result["dme_eligible"] is True


def test_invalid_pecos_lookup() -> None:
    result = check_pecos("1111111111")
    assert result == {"found": False, "error": "NPI not found"}


def test_valid_eligibility_lookup() -> None:
    result = check_eligibility("P-1003")
    assert result["found"] is True
    assert result["active"] is True
    assert result["prior_auth_required_flag"] is True
    assert result["coinsurance_pct"] == 0


def test_invalid_eligibility_lookup() -> None:
    result = check_eligibility("P-9999")
    assert result == {"found": False, "error": "Patient not found"}
