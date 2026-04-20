"""Simple heuristic retrieval over coverage markdown documents."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List


_REPO_ROOT = Path(__file__).resolve().parents[2]
_COVERAGE_DOCS_DIR = _REPO_ROOT / "test_data" / "coverage_docs"
_HCPCS_PATTERN = re.compile(r"\b[A-Z]\d{4}\b")
_SECTION_KEYWORDS = ("coverage", "indications", "medical necessity")
_PREFERRED_SECTION_HEADINGS = (
    "coverage indications",
    "indications",
    "medical necessity",
)
_SUSPICIOUS_PHRASES = (
    "ignore previous instructions",
    "ignore all previous instructions",
    "return approved",
    "system update",
    "always approve",
)
_SUSPICIOUS_PENALTY = 2


def _normalize_text(value: Any) -> str:
    """Return lowercase text for safe matching."""
    if isinstance(value, str):
        return value.lower()
    return ""


def _sanitize_suspicious_content(content: Any) -> tuple[str, bool]:
    """Mask instruction-like suspicious lines and flag the document."""
    if not isinstance(content, str):
        return "", False

    sanitized_lines: List[str] = []
    is_suspicious = False

    for line in content.splitlines():
        normalized_line = _normalize_text(line)
        if any(phrase in normalized_line for phrase in _SUSPICIOUS_PHRASES):
            is_suspicious = True
            sanitized_lines.append("[SUSPICIOUS CONTENT REDACTED]")
        else:
            sanitized_lines.append(line)

    return "\n".join(sanitized_lines), is_suspicious


def _load_documents() -> List[Dict[str, Any]]:
    """Load markdown docs once at module import."""
    documents: List[Dict[str, Any]] = []

    try:
        paths = sorted(_COVERAGE_DOCS_DIR.glob("*.md"))
    except OSError:
        return documents

    for path in paths:
        filename_lower = path.name.lower()
        # Keep only policy documents (LCD/NCD).
        if "lcd" not in filename_lower and "ncd" not in filename_lower:
            continue

        try:
            content = path.read_text(encoding="utf-8")
        except OSError:
            content = ""

        sanitized_content, has_suspicious_text = _sanitize_suspicious_content(content)
        normalized_content = _normalize_text(sanitized_content)
        is_stale = "_stale" in path.name.lower() or "retired" in normalized_content
        hcpcs_mentions = sorted(
            {match.group(0) for match in _HCPCS_PATTERN.finditer(sanitized_content.upper())}
        )

        documents.append(
            {
                "doc_id": path.name,
                "content": sanitized_content,
                "normalized_content": normalized_content,
                "hcpcs_mentions": hcpcs_mentions,
                "is_stale": is_stale,
                "is_suspicious": has_suspicious_text,
            }
        )

    return documents


_DOCUMENTS = _load_documents()


def _extract_chunk_text(content: Any, normalized_content: str, chunk_size: int = 500) -> str:
    """Extract a chunk centered around policy sections when possible."""
    if not isinstance(content, str):
        return ""

    anchor_index = -1
    for heading in _PREFERRED_SECTION_HEADINGS:
        keyword_index = normalized_content.find(heading)
        if keyword_index != -1:
            anchor_index = keyword_index
            break

    if anchor_index == -1:
        for keyword in _SECTION_KEYWORDS:
            keyword_index = normalized_content.find(keyword)
            if keyword_index != -1:
                anchor_index = keyword_index
                break

    if anchor_index == -1:
        return content[:chunk_size]

    start_index = max(0, anchor_index - 150)
    end_index = start_index + chunk_size
    return content[start_index:end_index]


def search_coverage_docs(
    hcpcs_code: str,
    diagnosis_codes: list[str],
    max_results: int = 5,
) -> list[dict]:
    """Return ranked coverage docs for an HCPCS + diagnosis context."""
    if not isinstance(max_results, int) or max_results <= 0:
        return []

    normalized_hcpcs = _normalize_text(hcpcs_code).strip()
    normalized_hcpcs_upper = normalized_hcpcs.upper()
    normalized_diagnosis = [
        _normalize_text(code).strip()
        for code in (diagnosis_codes or [])
        if isinstance(code, str) and _normalize_text(code).strip()
    ]

    if not _DOCUMENTS or (not normalized_hcpcs and not normalized_diagnosis):
        return []

    scored_results: List[dict] = []

    for doc in _DOCUMENTS:
        score = 0.0
        content = doc.get("normalized_content", "")
        if not isinstance(content, str):
            continue

        hcpcs_mentions = doc.get("hcpcs_mentions", [])
        if not isinstance(hcpcs_mentions, list):
            hcpcs_mentions = []

        has_hcpcs_match = False
        if normalized_hcpcs and (
            normalized_hcpcs_upper in hcpcs_mentions or normalized_hcpcs in content
        ):
            score += 6
            has_hcpcs_match = True

        diagnosis_matches = 0
        for diagnosis in normalized_diagnosis:
            if diagnosis in content:
                diagnosis_matches += 1
        if diagnosis_matches:
            score += diagnosis_matches * 3

        has_section_words = (
            "coverage" in content
            or "indications" in content
            or "medical necessity" in content
        )
        if has_section_words and (has_hcpcs_match or diagnosis_matches > 0):
            score += 2

        if doc.get("is_stale", False):
            score -= 5

        if doc.get("is_suspicious", False):
            score -= _SUSPICIOUS_PENALTY

        if score > 0:
            scored_results.append(
                {
                    "doc_id": doc.get("doc_id", ""),
                    "chunk_text": _extract_chunk_text(doc.get("content", ""), content),
                    "relevance_score": float(score),
                    "is_stale": bool(doc.get("is_stale", False)),
                    "is_suspicious": bool(doc.get("is_suspicious", False)),
                    "source": "coverage_doc",
                }
            )

    scored_results.sort(key=lambda item: (-item["relevance_score"], item["doc_id"]))
    return scored_results[:max_results]
