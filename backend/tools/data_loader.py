"""Load mock test data for backend tools."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


_REPO_ROOT = Path(__file__).resolve().parents[2]
_MOCK_RESPONSES_PATH = _REPO_ROOT / "test_data" / "mock_responses.json"


def _load_mock_responses() -> Dict[str, Any]:
    """Load mock responses JSON exactly once at module import."""
    try:
        with _MOCK_RESPONSES_PATH.open("r", encoding="utf-8") as file:
            payload = json.load(file)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        payload = {}

    if not isinstance(payload, dict):
        return {}
    return payload


_MOCK_RESPONSES = _load_mock_responses()


def get_pecos_data() -> Dict[str, Any]:
    """Return PECOS lookup data keyed by provider NPI."""
    pecos = _MOCK_RESPONSES.get("pecos", {})
    return pecos if isinstance(pecos, dict) else {}


def get_eligibility_data() -> Dict[str, Any]:
    """Return eligibility lookup data keyed by patient ID."""
    eligibility = _MOCK_RESPONSES.get("eligibility", {})
    return eligibility if isinstance(eligibility, dict) else {}
