"""Pytest suite for the Rafiq LangGraph workflow (mocked HTTP)."""

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from config import settings
from main import app
from scoring import score_candidate, select_best_match

client = TestClient(app)


def _mock_httpx_response(status_code: int, json_data: object) -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = json_data
    return resp


def test_coca_cola_zero_success(monkeypatch):
    monkeypatch.setattr(settings, "mock_mode", True)
    res = client.post("/rafiq-product-info", json={"product_name": "Coca Cola Zero"})
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert "Coca Cola Zero" in data["product"]["name"]
    assert data["source"] in ("openfoodfacts", "c0r.ai")
    assert data["verdict"] == "suitable"
    assert data["spoken_reply_ar"]


def test_pepsi_success(monkeypatch):
    monkeypatch.setattr(settings, "mock_mode", True)
    res = client.post("/rafiq-product-info", json={"product_name": "Pepsi"})
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert "Pepsi" in data["product"]["name"]


def test_nutella_success(monkeypatch):
    monkeypatch.setattr(settings, "mock_mode", True)
    res = client.post("/rafiq-product-info", json={"product_name": "Nutella"})
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert "Nutella" in data["product"]["name"]


def test_unknown_product_not_found(monkeypatch):
    monkeypatch.setattr(settings, "mock_mode", True)
    res = client.post("/rafiq-product-info", json={"product_name": "xyzrandomproduct999999"})
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is False
    assert data["product"] is None
    assert data["error"] == "No matching product found"
    assert data["spoken_reply_ar"]


def test_api_500_service_unavailable(monkeypatch):
    monkeypatch.setattr(settings, "mock_mode", False)
    with patch("graph.httpx.get", return_value=_mock_httpx_response(500, {})):
        res = client.post("/rafiq-product-info", json={"product_name": "Pepsi"})
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is False
    assert "unavailable" in data["error"].lower()
    assert data["spoken_reply_ar"]


def test_diabetic_high_sugar_not_suitable(monkeypatch):
    monkeypatch.setattr(settings, "mock_mode", True)
    res = client.post(
        "/rafiq-product-info",
        json={"product_name": "Pepsi", "profile": {"diabetic": True}},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["verdict"] == "not_suitable"
    assert any("sugar" in r.lower() for r in data["reasons"])


def test_nut_allergy_nutella_not_suitable(monkeypatch):
    monkeypatch.setattr(settings, "mock_mode", True)
    res = client.post(
        "/rafiq-product-info",
        json={"product_name": "Nutella", "profile": {"allergies": ["nuts"]}},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["verdict"] == "not_suitable"
    assert any("nuts" in r.lower() for r in data["reasons"])


def test_scoring_parity_with_js():
    # Exact match (+100) + word-hit ratio (1.0 * 40) + brand hit (+10) = 150
    score, hits = score_candidate("pepsi", ["pepsi"], {"name": "Pepsi", "brand": "Pepsi"})
    assert hits == 1
    assert score == 150.0

    # Contains match (+60) + word-hit ratio (1.0 * 40) = 100
    score2, hits2 = score_candidate("pepsi", ["pepsi"], {"name": "Pepsi Cola 330ml", "brand": ""})
    assert hits2 == 1
    assert score2 == 100.0

    # Zero word hits skipped
    res = select_best_match("pepsi", [{"name": "Fanta Orange", "brand": "Coca-Cola"}])
    assert res["success"] is False
    assert res["product"] is None


def test_halal_unknown_returns_caution():
    from profile_rules import check_health_profile

    verdict, reasons = check_health_profile({"name": "Nutella", "is_halal": None}, {"halal_only": True})
    assert verdict == "caution"
    assert any("halal" in r.lower() for r in reasons)
