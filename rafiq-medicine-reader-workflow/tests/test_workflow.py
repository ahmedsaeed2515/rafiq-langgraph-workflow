"""Pytest suite for Rafiq Smart Medicine & Label Reader (no network)."""

from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

from config import settings
from dates import check_expiry, parse_expiry_date
from llm import STRICT_SYSTEM_PROMPT, summarize_ocr_text
from main import app

client = TestClient(app)
SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def test_clear_sample_ok_no_retries(monkeypatch):
    monkeypatch.setattr(settings, "ocr_provider", "mock")
    monkeypatch.setattr(settings, "llm_provider", "none")
    with open(SAMPLES / "clear_box.png", "rb") as f:
        res = client.post("/rafiq-read-label", files=[("frames", ("clear_box.png", f, "image/png"))])
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["status"] == "ok"
    assert data["retries_used"] == 0
    assert "Panadol" in data["raw_text"]
    assert data["spoken_reply_ar"]


def test_blurry_then_clear_loop_retries_once(monkeypatch):
    monkeypatch.setattr(settings, "ocr_provider", "mock")
    monkeypatch.setattr(settings, "llm_provider", "none")
    with open(SAMPLES / "blurry_box.png", "rb") as f1, open(SAMPLES / "clear_box.png", "rb") as f2:
        res = client.post(
            "/rafiq-read-label",
            files=[
                ("frames", ("blurry_box.png", f1, "image/png")),
                ("frames", ("clear_box.png", f2, "image/png")),
            ],
        )
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["status"] == "ok"
    assert data["retries_used"] == 1


def test_all_frames_bad_unreadable(monkeypatch):
    monkeypatch.setattr(settings, "ocr_provider", "mock")
    with open(SAMPLES / "blurry_box.png", "rb") as f1, open(SAMPLES / "blurry_box.png", "rb") as f2:
        res = client.post(
            "/rafiq-read-label",
            files=[
                ("frames", ("blurry_box.png", f1, "image/png")),
                ("frames", ("blurry_box.png", f2, "image/png")),
            ],
        )
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is False
    assert data["status"] == "unreadable"
    assert "الصورة مش واضحة" in data["spoken_reply_ar"]


def test_empty_image_unreadable(monkeypatch):
    monkeypatch.setattr(settings, "ocr_provider", "mock")
    with open(SAMPLES / "blank.png", "rb") as f:
        res = client.post("/rafiq-read-label", files=[("frames", ("blank.png", f, "image/png"))])
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is False
    assert data["status"] == "unreadable"


def test_llm_none_template_fallback(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "none")
    summary, reply = summarize_ocr_text("Panadol Extra 500mg\nEXP: 12/2027")
    assert "Panadol Extra 500mg" in summary
    assert "تأكد" in reply


def test_expiry_parsing_cases():
    assert parse_expiry_date("EXP: 12/2027") == date(2027, 12, 31)
    assert parse_expiry_date("EXP 05/24") == date(2024, 5, 31)
    assert parse_expiry_date("تاريخ الانتهاء ١٥/٠٣/٢٠٢٣") == date(2023, 3, 15)

    expired, warning = check_expiry("EXP: 01/2020", today=date(2026, 12, 1))
    assert expired is True
    assert warning and "منتهي الصلاحية" in warning


def test_guardrail_no_invented_dosage(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "none")
    _, reply = summarize_ocr_text("Vitamin C 1000mg\nEXP: 10/2028")
    assert "tablets every" not in reply.lower()
    assert "قرص كل" not in reply
    assert "NEVER invent or infer dosage" in STRICT_SYSTEM_PROMPT
