"""FastAPI entrypoint exposing the n8n-compatible /rafiq-product-info webhook."""

from typing import Any

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from graph import rafiq_graph

app = FastAPI(
    title="Rafiq - Product Information Assistant (LangGraph)",
    version="1.0.0",
)


class HealthProfile(BaseModel):
    diabetic: bool = False
    allergies: list[str] = Field(default_factory=list)
    halal_only: bool = False
    vegan: bool = False


class ProductInfoRequest(BaseModel):
    product_name: str = ""
    profile: HealthProfile | None = None


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    """Serve a simple web UI for testing Rafiq."""
    return """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Rafiq - مساعد رفيق للمنتجات</title>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; background: #f5f7fa; margin: 0; padding: 24px; color: #1f2937; }
    .card { max-width: 640px; margin: 0 auto; background: #fff; border-radius: 14px; padding: 24px; box-shadow: 0 4px 20px rgba(0,0,0,0.08); }
    h1 { margin-top: 0; font-size: 1.5rem; color: #111827; }
    label { display: block; font-weight: 600; margin: 12px 0 6px; }
    input[type="text"] { width: 100%; padding: 10px 12px; border: 1px solid #d1d5db; border-radius: 8px; font-size: 1rem; box-sizing: border-box; }
    .chips { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 8px; }
    .chip { background: #e5e7eb; border: none; border-radius: 999px; padding: 6px 12px; cursor: pointer; font-size: 0.85rem; }
    .chip:hover { background: #d1d5db; }
    .checks { display: flex; gap: 16px; flex-wrap: wrap; margin: 12px 0; }
    .checks label { display: flex; align-items: center; gap: 6px; font-weight: 500; margin: 0; cursor: pointer; }
    button.primary { width: 100%; margin-top: 16px; padding: 12px; background: #2563eb; color: #fff; border: none; border-radius: 8px; font-size: 1rem; font-weight: 600; cursor: pointer; }
    button.primary:hover { background: #1d4ed8; }
    button.primary:disabled { background: #93c5fd; cursor: wait; }
    .result { margin-top: 20px; padding: 16px; border-radius: 10px; background: #f9fafb; border: 1px solid #e5e7eb; display: none; }
    .badge { display: inline-block; padding: 4px 10px; border-radius: 999px; font-weight: 700; font-size: 0.85rem; }
    .suitable { background: #dcfce7; color: #166534; }
    .caution { background: #fef9c3; color: #854d0e; }
    .not_suitable, .error { background: #fee2e2; color: #991b1b; }
    .arabic-box { margin: 12px 0; padding: 12px; background: #eff6ff; border-radius: 8px; font-size: 1.1rem; display: flex; justify-content: space-between; align-items: center; gap: 12px; }
    .tts-btn { background: #1e40af; color: #fff; border: none; border-radius: 6px; padding: 6px 12px; cursor: pointer; white-space: nowrap; }
    ul { margin: 8px 0 0; padding-right: 20px; }
  </style>
</head>
<body>
  <div class="card">
    <h1>رفيق — فحص المنتجات الغذائية</h1>
    <label for="product">اسم المنتج</label>
    <input id="product" type="text" placeholder="مثال: Nutella أو Pepsi" value="Nutella" />
    <div class="chips">
      <button class="chip" onclick="setProduct('Coca Cola Zero')">Coca Cola Zero</button>
      <button class="chip" onclick="setProduct('Pepsi')">Pepsi</button>
      <button class="chip" onclick="setProduct('Nutella')">Nutella</button>
      <button class="chip" onclick="setProduct('xyzrandomproduct999999')">منتج غير موجود</button>
    </div>

    <div class="checks">
      <label><input type="checkbox" id="diabetic" /> مريض سكر</label>
      <label><input type="checkbox" id="halal_only" /> حلال فقط</label>
      <label><input type="checkbox" id="vegan" /> نباتي (Vegan)</label>
    </div>

    <label for="allergies">الحساسية (افصل بفاصلة، مثال: nuts, milk)</label>
    <input id="allergies" type="text" placeholder="nuts, milk" />

    <button id="submitBtn" class="primary" onclick="checkProduct()">افحص المنتج</button>

    <div id="result" class="result">
      <div id="verdictBadge"></div>
      <div class="arabic-box">
        <span id="spokenReply"></span>
        <button class="tts-btn" onclick="speakReply()">🔊 اسمع الرد</button>
      </div>
      <div id="details"></div>
      <ul id="reasons"></ul>
    </div>
  </div>

  <script>
    function setProduct(name) { document.getElementById('product').value = name; }

    function speakReply() {
      const text = document.getElementById('spokenReply').textContent;
      if (!text || !('speechSynthesis' in window)) return;
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text);
      u.lang = 'ar-EG';
      window.speechSynthesis.speak(u);
    }

    async function checkProduct() {
      const btn = document.getElementById('submitBtn');
      const resBox = document.getElementById('result');
      btn.disabled = true;
      btn.textContent = 'جاري الفحص...';
      try {
        const allergiesRaw = document.getElementById('allergies').value;
        const allergies = allergiesRaw.split(',').map(s => s.trim()).filter(Boolean);
        const body = {
          product_name: document.getElementById('product').value,
          profile: {
            diabetic: document.getElementById('diabetic').checked,
            halal_only: document.getElementById('halal_only').checked,
            vegan: document.getElementById('vegan').checked,
            allergies
          }
        };
        const resp = await fetch('/rafiq-product-info', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body)
        });
        const data = await resp.json();
        resBox.style.display = 'block';

        const verdict = data.verdict || (data.success ? 'suitable' : 'error');
        const labels = { suitable: 'مناسب', caution: 'بحذر', not_suitable: 'غير مناسب', error: 'تعذر الفحص' };
        document.getElementById('verdictBadge').innerHTML = `<span class="badge ${verdict}">${labels[verdict] || verdict}</span> <small>(${data.source})</small>`;
        document.getElementById('spokenReply').textContent = data.spoken_reply_ar || '';

        const p = data.product;
        document.getElementById('details').innerHTML = p
          ? `<p><strong>المنتج:</strong> ${p.name || '-'} | <strong>الماركة:</strong> ${p.brand || '-'}</p>`
          : `<p><strong>الخطأ:</strong> ${data.error || 'غير معروف'}</p>`;

        const reasonsEl = document.getElementById('reasons');
        reasonsEl.innerHTML = (data.reasons || []).map(r => `<li>${r}</li>`).join('');
      } finally {
        btn.disabled = false;
        btn.textContent = 'افحص المنتج';
      }
    }
  </script>
</body>
</html>"""


@app.post("/rafiq-product-info")
def rafiq_product_info(body: ProductInfoRequest) -> dict[str, Any]:
    """Mirror the n8n webhook POST /rafiq-product-info."""
    result = rafiq_graph.invoke(
        {
            "product_name": body.product_name,
            "profile": body.profile.model_dump() if body.profile else None,
        }
    )
    return result["response"]
