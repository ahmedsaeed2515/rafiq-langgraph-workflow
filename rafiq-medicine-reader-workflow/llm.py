"""LangChain LLM summarizer with strict medical-safety guardrails and template fallback."""

from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from config import settings

STRICT_SYSTEM_PROMPT = (
    "You are Rafiq, a voice assistant for blind users in Egypt. "
    "Summarize ONLY what is literally present in the OCR text (product/medicine name, "
    "dosage instructions, expiry date, warnings) into 1-2 short Egyptian-Arabic sentences for TTS. "
    "STRICT RULES: "
    "1. NEVER invent or infer dosage. "
    "2. NEVER give medical advice. "
    "3. NEVER fill missing fields; if a field is not in the text, say it is not clear and suggest asking the pharmacist. "
    "4. If the text looks like a medicine, end with a short 'confirm with your pharmacist' line in Egyptian Arabic."
)

MEDICINE_HINTS = ("mg", "ml", "tablet", "tablets", "capsule", "syrup", "dosage", "exp", "panadol", "دواء", "قرص", "أقراص")


def _looks_like_medicine(text: str) -> bool:
    low = text.lower()
    return any(h in low for h in MEDICINE_HINTS)


def _template_summarize(raw_text: str, expiry_warning: str | None = None) -> tuple[str, str]:
    """Deterministic fallback that reads cleaned raw text without inventing anything."""
    cleaned = " ".join(ln.strip() for ln in raw_text.splitlines() if ln.strip())
    parts: list[str] = []
    if expiry_warning:
        parts.append(expiry_warning)
    parts.append(f"النص المكتوب على العبوة: {cleaned}")
    if _looks_like_medicine(cleaned):
        parts.append("تأكد من الجرعة مع الصيدلي قبل الاستخدام.")
    reply = " ".join(parts)
    return cleaned, reply


def _get_chat_model() -> Any | None:
    provider = (settings.llm_provider or "none").strip().lower()

    if provider == "gemini" and settings.google_api_key:
        from langchain_google_genai import ChatGoogleGenerativeAI

        model = settings.llm_model or settings.gemini_model
        return ChatGoogleGenerativeAI(model=model, google_api_key=settings.google_api_key, temperature=0.1)

    if provider == "groq" and settings.groq_api_key:
        from langchain_groq import ChatGroq

        model = settings.llm_model or settings.groq_model
        return ChatGroq(model=model, api_key=settings.groq_api_key, temperature=0.1)

    return None


def summarize_ocr_text(
    raw_text: str,
    command: str | None = None,
    expiry_warning: str | None = None,
) -> tuple[str, str]:
    """Return (summary, spoken_reply_ar) using LangChain or deterministic template fallback."""
    llm = _get_chat_model()
    if llm is None:
        return _template_summarize(raw_text, expiry_warning=expiry_warning)

    user_content = f"OCR Text:\n{raw_text}"
    if command:
        user_content += f"\nUser Command: {command}"

    try:
        resp = llm.invoke(
            [
                SystemMessage(content=STRICT_SYSTEM_PROMPT),
                HumanMessage(content=user_content),
            ]
        )
        content = str(getattr(resp, "content", "") or "").strip()
        if content:
            reply = f"{expiry_warning} {content}".strip() if expiry_warning else content
            return content, reply
    except Exception:
        pass

    return _template_summarize(raw_text, expiry_warning=expiry_warning)
