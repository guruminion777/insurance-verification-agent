"""Eligibility lookup tool."""

from __future__ import annotations

from typing import Any, Dict

from backend.tools.data_loader import get_eligibility_data


def check_eligibility(patient_id: str) -> dict:
    """Return eligibility details for a patient ID."""
    if not isinstance(patient_id, str) or not patient_id.strip():
        return {"found": False, "error": "Patient not found"}

    eligibility_data: Dict[str, Any] = get_eligibility_data()
    record = eligibility_data.get(patient_id.strip())

    if not isinstance(record, dict):
        return {"found": False, "error": "Patient not found"}

    # Include all available fields as-is and add explicit found status.
    result = {"found": True}
    result.update(record)
    return result
