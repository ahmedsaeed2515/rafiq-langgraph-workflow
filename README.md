# Rafiq LangGraph Workflows

Two independent LangGraph + FastAPI workflows for the **Rafiq** voice-first assistant project:

| Folder | Description |
| --- | --- |
| [rafiq-langgraph-workflow/](rafiq-langgraph-workflow/) | **Product Information Assistant** — searches Open Food Facts (or c0r.ai), scores best match, checks health profile, and composes an Egyptian-Arabic TTS reply. |
| [rafiq-medicine-reader-workflow/](rafiq-medicine-reader-workflow/) | **Smart Medicine & Label Reader** — checks image readability with a retry loop, extracts text via pluggable OCR, checks expiry dates, and summarizes safely in Egyptian Arabic. |

Each folder is independent (own `README.md`, `requirements.txt`, `.env.example`, and `tests/`). Run `copy .env.example .env` inside the folder you want to run first.

---
مجلدان مستقلان لمشروع **رفيق** باستخدام LangGraph و FastAPI (مساعد المنتجات الغذائية وقارئ علب الأدوية). اتبع تعليمات الـ `README.md` داخل كل مجلد للتشغيل.
