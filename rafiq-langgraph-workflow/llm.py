"""LangChain LLM wrapper for composing a short Egyptian-Arabic TTS reply."""

from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from config import settings


def _template_reply(
    success: bool,
    product: dict[str, Any] | None,
    verdict: str | None,
    reasons: list[str],
    error: str | None,
) -> str:
    """Deterministic Egyptian-Arabic fallback template when no LLM key is set."""
    if not success or not product:
        if error and "unavailable" in error.lower():
            return "الخدمة مش متاحة دلوقتي، جرب تاني بعد شوية."
        return "مع الأسف ملقتش المنتج ده، جرب تقول الاسم بطريقة تانية."

    name = product.get("name") or "المنتج"
    if verdict == "not_suitable":
        return f"خلي بالك، {name} مش مناسب ليك حسب ملفك الصحي."
    if verdict == "caution":
        return f"{name} ممكن تحتاج تاخد بالك منه، راجع التفاصيل قبل ما تستخدمه."
    return f"{name} مناسب ليك حسب ملفك الصحي."


def _get_chat_model() -> Any | None:
    """Instantiate a LangChain chat model if the configured provider has an API key."""
    provider = (settings.llm_provider or "openai").strip().lower()
    model = settings.llm_model

    if provider == "openai" and settings.openai_api_key:
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(model=model, api_key=settings.openai_api_key, temperature=0.2)

    if provider in ("google", "google_genai", "gemini") and settings.google_api_key:
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(model=model, google_api_key=settings.google_api_key, temperature=0.2)

    return None


def compose_arabic_reply(
    success: bool,
    product: dict[str, Any] | None,
    verdict: str | None,
    reasons: list[str],
    error: str | None,
) -> str:
    """Generate a short Egyptian-Arabic sentence for TTS using LangChain or fallback template."""
    llm = _get_chat_model()
    if llm is None:
        return _template_reply(success, product, verdict, reasons, error)

    facts = {
        "success": success,
        "product_name": (product or {}).get("name"),
        "verdict": verdict,
        "reasons": reasons,
        "error": error,
    }
    system_prompt = (
        "You are Rafiq, a voice assistant for blind users in Egypt. "
        "Rephrase ONLY the provided facts into ONE short, natural Egyptian-Arabic sentence "
        "suitable for text-to-speech. Do NOT invent any nutrition, ingredients, or safety claims."
    )
    try:
        response = llm.invoke(
            [
                SystemMessage(content=system_prompt),
                HumanMessage(content=f"Facts: {facts}"),
            ]
        )
        content = getattr(response, "content", "")
        if isinstance(content, str) and content.strip():
            return content.strip()
    except Exception:
        pass

    return _template_reply(success, product, verdict, reasons, error)
