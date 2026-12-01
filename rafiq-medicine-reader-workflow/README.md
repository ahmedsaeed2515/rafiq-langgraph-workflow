# Rafiq - Smart Medicine & Label Reader (LangGraph)

Workflow #2 for the **Rafiq** university project: a voice-first assistant for blind users that checks image readability (with an automatic retry loop across burst frames), extracts text via pluggable OCR, checks expiry dates, and produces a short, safe Egyptian-Arabic TTS summary.

## Relation to the Other Workflow
This folder (`rafiq-medicine-reader-workflow/`) is a **standalone deliverable** of the Rafiq project, completely independent from `rafiq-langgraph-workflow/` (Product Information Assistant) and `Rafiq---main/`. It has its own `requirements.txt`, `.env.example`, tests, and FastAPI server.

## Safety Limits
- **Not a medical device.** This tool only reads visible text from packaging.
- It **never invents or infers dosage**, never gives medical advice, and reminds the user to confirm with a pharmacist.

## Tech Stack
- **FastAPI** + **Uvicorn** (`POST /rafiq-read-label`, `GET /health`)
- **LangGraph** (`StateGraph` with a deterministic `check_quality` → `extract_text` retry loop)
- **LangChain** (`langchain-google-genai` / `langchain-groq`, with deterministic Arabic template fallback)
- **OCR**: `mock` (offline samples), `gemini` (Vision), or `easyocr` (optional local `ar+en`)

## Environment Variables

| Variable | Values | Default |
| --- | --- | --- |
| `OCR_PROVIDER` | `mock` \| `gemini` \| `easyocr` | `mock` |
| `LLM_PROVIDER` | `none` \| `gemini` \| `groq` | `none` |
| `LLM_MODEL` | e.g. `gemini-2.0-flash`, `llama-3.1-8b-instant` | `gemini-2.0-flash` |
| `GOOGLE_API_KEY` | Gemini API key | *(empty)* |
| `GROQ_API_KEY` | Groq API key | *(empty)* |

## Graph Diagram

```mermaid
flowchart TD
    START([__start__]) --> receive_input
    receive_input --> extract_text
    extract_text --> check_quality
    check_quality -->|retry| extract_text
    check_quality -->|ok| expiry_check
    check_quality -->|unreadable| build_response
    expiry_check --> summarize_text
    summarize_text --> build_response
    build_response --> END([__end__])
```

## Install & Run

```bash
pip install -r requirements.txt
# Optional for local EasyOCR / edge-tts:
# pip install -r requirements-optional.txt

python -m pytest -v
uvicorn main:app --host 127.0.0.1 --port 8000
```

### curl (multipart)
```bash
curl -X POST http://127.0.0.1:8000/rafiq-read-label \
  -F "frames=@samples/clear_box.png" \
  -F "command=اقرأ لي الدواء ده"
```

### PowerShell (multipart)
```powershell
curl.exe -X POST http://127.0.0.1:8000/rafiq-read-label `
  -F "frames=@samples/clear_box.png" `
  -F "command=اقرأ لي الدواء ده"
```

---

## نظرة سريعة (بالعربي)
ده الـ Workflow التاني في مشروع **رفيق**: بيستقبل صورة أو أكتر لعلبة دواء، يتأكد إن الصورة واضحة (ولو مش واضحة يجرب الفريم اللي بعده)، يقرأ النص، يفحص تاريخ الصلاحية، ويرجّع ملخص قصير وآمن باللهجة المصرية جاهز للتحويل لصوت (TTS) مع تنبيه للتأكد من الصيدلي.
