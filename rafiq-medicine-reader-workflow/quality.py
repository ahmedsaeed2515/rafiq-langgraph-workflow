"""Deterministic OCR quality check."""

MIN_AVG_CONFIDENCE = 0.45


def is_readable(full_text: str, avg_confidence: float) -> bool:
    """Return True if OCR text is non-empty and meets the confidence threshold."""
    if not full_text or not full_text.strip():
        return False
    return avg_confidence >= MIN_AVG_CONFIDENCE
