# Rafiq - Product Information Assistant (LangGraph)

A Python re-implementation of the **Rafiq - Product Information Assistant** n8n workflow using **LangGraph + LangChain + FastAPI**, extended with deterministic health-profile checking and an Egyptian-Arabic TTS reply generator.

## Tech Stack
- **FastAPI** & **Uvicorn** (webhook server)
- **LangGraph** (`StateGraph` with conditional edges)
- **LangChain** (`langchain-openai` / `langchain-google-genai`, with deterministic Arabic template fallback)
- **httpx** (async/sync HTTP client with 45s timeout)
- **Pydantic Settings** (`.env` configuration)
- **pytest** (unit & integration tests)

## n8n to LangGraph Node Mapping

| n8n Node | LangGraph Node | Notes |
| --- | --- | --- |
| Webhook (`POST /rafiq-product-info`) | `main.py` (`rafiq_product_info`) + `validate_input` | Validates `product_name` and optional `profile` |
| HTTP Request (`c0r.ai/v1/search`) | `search_api` | `GET` to Open Food Facts (or `c0r.ai` via `SOURCE_PROVIDER`), 45s timeout, never throws |
| Code (`Select Best Match`) | `select_best_match` (`scoring.py`) | Exact Python port (+100 exact, +60 contains, ratio*40, +10 brand) |
| *(Extension)* | `check_health_profile` (`profile_rules.py`) | **NEW:** Deterministic rules for diabetic, allergies, halal, vegan |
| *(Extension)* | `compose_spoken_reply` (`llm.py`) | **NEW:** Short Egyptian-Arabic TTS sentence (LLM or template fallback) |
| Respond to Webhook | `build_response` | Returns `{success, product, source, verdict, reasons, spoken_reply_ar}` |

## Graph Diagram

```mermaid
flowchart TD
    START([__start__]) --> validate_input
    validate_input -->|valid| search_api
    validate_input -->|empty| compose_spoken_reply
    search_api -->|200 OK| select_best_match
    search_api -->|error / non-200| compose_spoken_reply
    select_best_match -->|found| check_health_profile
    select_best_match -->|not found| compose_spoken_reply
    check_health_profile --> compose_spoken_reply
    compose_spoken_reply --> build_response
    build_response --> END([__end__])
```

## How to Run

1. Copy `.env.example` to `.env` (keep `MOCK_MODE=true` for offline demo, or set `C0R_API_KEY` for live API).
2. Install dependencies and start the server:
   ```bash
   pip install -r requirements.txt
   uvicorn main:app --host 127.0.0.1 --port 8000
   ```
3. Run tests:
   ```bash
   pytest -v
   ```
4. Export graph diagram (`workflow.mmd` / `workflow.png`):
   ```bash
   python export_graph.py
   ```

## Example Requests

### curl
```bash
curl -X POST http://127.0.0.1:8000/rafiq-product-info \
  -H "Content-Type: application/json" \
  -d '{"product_name": "Nutella", "profile": {"allergies": ["nuts"]}}'
```

### PowerShell
```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/rafiq-product-info" `
  -ContentType "application/json" `
  -Body '{"product_name": "Coca Cola Zero", "profile": {"diabetic": true}}' | ConvertTo-Json -Depth 5
```

---

## نظرة سريعة (بالعربي)
المشروع ده بيحوّل سير عمل **رفيق (Rafiq)** من n8n لكود بايثون باستخدام **LangGraph** و **FastAPI**، وبيزود عليه فحص تلقائي للملف الصحي للمستخدم (السكر، الحساسية، الحلال، النباتي) مع رد صوتي مختصر باللهجة المصرية جاهز للتحويل لصوت (TTS).
