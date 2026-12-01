"""Pluggable OCR engine supporting easyocr (lazy), gemini vision, and mock."""

import base64
import io
from dataclasses import dataclass
from typing import Any

from PIL import Image, ImageStat

from config import settings


@dataclass
class OCRResult:
    full_text: str
    line_confidences: list[float]
    avg_confidence: float
    engine_used: str


_easyocr_reader: Any = None


def _run_easyocr(image_bytes: bytes) -> OCRResult:
    global _easyocr_reader
    import easyocr  # Lazy import so the app runs without easyocr/torch installed

    if _easyocr_reader is None:
        _easyocr_reader = easyocr.Reader(["ar", "en"], gpu=False)

    results = _easyocr_reader.readtext(image_bytes)
    lines: list[str] = []
    confs: list[float] = []
    for _, text, conf in results:
        if text and str(text).strip():
            lines.append(str(text).strip())
            confs.append(float(conf))

    avg = sum(confs) / len(confs) if confs else 0.0
    return OCRResult(
        full_text="\n".join(lines),
        line_confidences=confs,
        avg_confidence=round(avg, 4),
        engine_used="easyocr",
    )


def _run_gemini_ocr(image_bytes: bytes) -> OCRResult:
    from langchain_core.messages import HumanMessage
    from langchain_google_genai import ChatGoogleGenerativeAI

    if not settings.google_api_key:
        raise RuntimeError("GOOGLE_API_KEY is required for OCR_PROVIDER=gemini")

    b64 = base64.b64encode(image_bytes).decode("ascii")
    llm = ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.google_api_key,
        temperature=0.0,
    )
    msg = HumanMessage(
        content=[
            {
                "type": "text",
                "text": "Extract ONLY the raw visible text from this image verbatim. Do not interpret or summarize.",
            },
            {"type": "image_url", "image_url": f"data:image/png;base64,{b64}"},
        ]
    )
    resp = llm.invoke([msg])
    text = str(getattr(resp, "content", "") or "").strip()
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    conf = 0.9 if lines else 0.0
    return OCRResult(
        full_text="\n".join(lines),
        line_confidences=[conf] * len(lines),
        avg_confidence=conf,
        engine_used="gemini",
    )


def _run_mock_ocr(image_bytes: bytes, filename: str = "") -> OCRResult:
    name = (filename or "").lower()
    if "blank" in name or "empty" in name:
        return OCRResult(full_text="", line_confidences=[], avg_confidence=0.0, engine_used="mock")
    if "blur" in name:
        return OCRResult(
            full_text="P..dol 500",
            line_confidences=[0.28],
            avg_confidence=0.28,
            engine_used="mock",
        )
    if "clear" in name:
        lines = [
            "Panadol Extra 500mg",
            "Dosage: 1-2 tablets every 6 hours",
            "EXP: 12/2027",
            "Keep out of reach of children",
        ]
        return OCRResult(
            full_text="\n".join(lines),
            line_confidences=[0.95, 0.92, 0.94, 0.91],
            avg_confidence=0.93,
            engine_used="mock",
        )

    # Fallback: inspect image pixel variance
    try:
        img = Image.open(io.BytesIO(image_bytes)).convert("L")
        stddev = ImageStat.Stat(img).stddev[0]
        if stddev < 1.0:
            return OCRResult(full_text="", line_confidences=[], avg_confidence=0.0, engine_used="mock")
        if stddev < 18.0:
            return OCRResult(
                full_text="P..dol 500",
                line_confidences=[0.28],
                avg_confidence=0.28,
                engine_used="mock",
            )
    except Exception:
        pass

    lines = [
        "Panadol Extra 500mg",
        "Dosage: 1-2 tablets every 6 hours",
        "EXP: 12/2027",
        "Keep out of reach of children",
    ]
    return OCRResult(
        full_text="\n".join(lines),
        line_confidences=[0.95, 0.92, 0.94, 0.91],
        avg_confidence=0.93,
        engine_used="mock",
    )


def extract_text_from_image(image_bytes: bytes, filename: str = "") -> OCRResult:
    """Run the configured OCR provider on a single image frame."""
    provider = (settings.ocr_provider or "mock").strip().lower()
    if provider == "easyocr":
        return _run_easyocr(image_bytes)
    if provider == "gemini":
        return _run_gemini_ocr(image_bytes)
    return _run_mock_ocr(image_bytes, filename=filename)
