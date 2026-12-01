"""LangGraph StateGraph for Smart Medicine & Label Reader with retry loop."""

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from dates import check_expiry
from llm import summarize_ocr_text
from ocr import extract_text_from_image
from quality import is_readable

UNREADABLE_REPLY_AR = "الصورة مش واضحة، جرّب إضاءة أحسن وثبّت الموبايل"
MAX_RETRIES = 2


class MedicineReaderState(TypedDict, total=False):
    frames: list[dict[str, Any]]  # [{"bytes": bytes, "filename": str}]
    frame_index: int
    retries_used: int
    command: str | None
    lang: str | None
    full_text: str
    line_confidences: list[float]
    avg_confidence: float
    engine_used: str
    quality_ok: bool
    is_expired: bool
    expiry_warning: str | None
    status: str  # ok | unreadable | error
    summary: str
    spoken_reply_ar: str
    response: dict[str, Any]


def receive_input(state: MedicineReaderState) -> dict[str, Any]:
    """Initialize frame index and retry counter."""
    frames = state.get("frames") or []
    return {
        "frames": frames,
        "frame_index": 0,
        "retries_used": 0,
        "status": "error" if not frames else "pending",
    }


def extract_text(state: MedicineReaderState) -> dict[str, Any]:
    """Run OCR on the current frame."""
    frames = state.get("frames") or []
    idx = state.get("frame_index", 0)
    if idx >= len(frames):
        return {
            "full_text": "",
            "line_confidences": [],
            "avg_confidence": 0.0,
            "engine_used": "none",
        }
    frame = frames[idx]
    res = extract_text_from_image(frame["bytes"], filename=frame.get("filename", ""))
    return {
        "full_text": res.full_text,
        "line_confidences": res.line_confidences,
        "avg_confidence": res.avg_confidence,
        "engine_used": res.engine_used,
    }


def check_quality(state: MedicineReaderState) -> dict[str, Any]:
    """Deterministically check OCR readability and decide whether to retry."""
    ok = is_readable(state.get("full_text", ""), state.get("avg_confidence", 0.0))
    if ok:
        return {"quality_ok": True, "status": "ok"}

    retries = state.get("retries_used", 0)
    idx = state.get("frame_index", 0)
    frames = state.get("frames") or []

    if retries < MAX_RETRIES and (idx + 1) < len(frames):
        return {
            "quality_ok": False,
            "retries_used": retries + 1,
            "frame_index": idx + 1,
            "status": "retrying",
        }

    return {
        "quality_ok": False,
        "status": "unreadable",
        "summary": "",
        "spoken_reply_ar": UNREADABLE_REPLY_AR,
    }


def _route_after_quality(state: MedicineReaderState) -> str:
    status = state.get("status")
    if status == "ok":
        return "expiry_check"
    if status == "retrying":
        return "extract_text"
    return "build_response"


def expiry_check(state: MedicineReaderState) -> dict[str, Any]:
    """Check if an expiry date in the OCR text is in the past."""
    expired, warning = check_expiry(state.get("full_text", ""))
    return {"is_expired": expired, "expiry_warning": warning}


def summarize_text(state: MedicineReaderState) -> dict[str, Any]:
    """Summarize OCR text into a short Egyptian-Arabic TTS reply."""
    summary, reply = summarize_ocr_text(
        raw_text=state.get("full_text", ""),
        command=state.get("command"),
        expiry_warning=state.get("expiry_warning"),
    )
    return {"summary": summary, "spoken_reply_ar": reply}


def build_response(state: MedicineReaderState) -> dict[str, Any]:
    """Build the final JSON response."""
    status = state.get("status", "error")
    if status not in ("ok", "unreadable"):
        status = "error"
    spoken = state.get("spoken_reply_ar") or UNREADABLE_REPLY_AR
    return {
        "response": {
            "success": status == "ok",
            "status": status,
            "retries_used": state.get("retries_used", 0),
            "confidence": state.get("avg_confidence", 0.0),
            "raw_text": state.get("full_text", ""),
            "summary": state.get("summary", ""),
            "spoken_reply_ar": spoken,
            "engine_used": state.get("engine_used", "none"),
        }
    }


def build_graph():
    """Compile and return the Medicine Reader StateGraph."""
    builder = StateGraph(MedicineReaderState)

    builder.add_node("receive_input", receive_input)
    builder.add_node("extract_text", extract_text)
    builder.add_node("check_quality", check_quality)
    builder.add_node("expiry_check", expiry_check)
    builder.add_node("summarize_text", summarize_text)
    builder.add_node("build_response", build_response)

    builder.add_edge(START, "receive_input")
    builder.add_edge("receive_input", "extract_text")
    builder.add_edge("extract_text", "check_quality")
    builder.add_conditional_edges(
        "check_quality",
        _route_after_quality,
        {
            "extract_text": "extract_text",
            "expiry_check": "expiry_check",
            "build_response": "build_response",
        },
    )
    builder.add_edge("expiry_check", "summarize_text")
    builder.add_edge("summarize_text", "build_response")
    builder.add_edge("build_response", END)

    return builder.compile()


medicine_graph = build_graph()
