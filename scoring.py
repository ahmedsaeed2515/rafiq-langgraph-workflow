"""Exact Python port of the n8n 'Select Best Match' JavaScript scoring logic."""

import re
from typing import Any


def normalize_text(text: str | None) -> str:
    """Lowercase, strip punctuation, and collapse whitespace."""
    if not text:
        return ""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", str(text).lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def score_candidate(query_norm: str, query_words: list[str], candidate: dict[str, Any]) -> tuple[float, int]:
    """Return (score, word_hits) for a single product candidate."""
    name_norm = normalize_text(candidate.get("name"))
    brand_norm = normalize_text(candidate.get("brand"))

    if not name_norm or not query_words:
        return 0.0, 0

    word_hits = sum(1 for w in query_words if w in name_norm)
    if word_hits == 0:
        return 0.0, 0

    score = 0.0
    if name_norm == query_norm:
        score += 100.0
    elif query_norm in name_norm or name_norm in query_norm:
        score += 60.0

    score += (word_hits / len(query_words)) * 40.0

    if brand_norm and any(w in brand_norm for w in query_words):
        score += 10.0

    return score, word_hits


def select_best_match(product_name: str, candidates: list[dict[str, Any]]) -> dict[str, Any]:
    """Select the highest-scoring candidate or return a not-found result."""
    query_norm = normalize_text(product_name)
    query_words = [w for w in query_norm.split(" ") if w]

    if not query_words or not candidates:
        return {
            "success": False,
            "product": None,
            "error": "No matching product found",
        }

    best_candidate: dict[str, Any] | None = None
    best_score = -1.0

    for candidate in candidates:
        score, word_hits = score_candidate(query_norm, query_words, candidate)
        if word_hits == 0:
            continue
        if score > best_score:
            best_score = score
            best_candidate = candidate

    if best_candidate is None:
        return {
            "success": False,
            "product": None,
            "error": "No matching product found",
        }

    return {
        "success": True,
        "product": best_candidate,
        "error": None,
    }
