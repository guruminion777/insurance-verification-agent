"""PECOS lookup tool."""

from __future__ import annotations

from typing import Any, Dict

from backend.tools.data_loader import get_pecos_data


def check_pecos(provider_npi: str) -> dict:
    """Return PECOS enrollment details for a provider NPI."""
    if not isinstance(provider_npi, str) or not provider_npi.strip():
        return {"found": False, "error": "NPI not found"}

    pecos_data: Dict[str, Any] = get_pecos_data()
    record = pecos_data.get(provider_npi.strip())

    if not isinstance(record, dict):
        return {"found": False, "error": "NPI not found"}

    return {
        "found": True,
        "enrolled": bool(record.get("enrolled", False)),
        "specialty": record.get("specialty"),
        "dme_eligible": bool(record.get("dme_eligible", False)),
    }
