"""LangGraph StateGraph mirroring the Rafiq n8n workflow + health & Arabic TTS extensions."""

from typing import Any, TypedDict

import httpx
from langgraph.graph import END, START, StateGraph

from config import settings
from llm import compose_arabic_reply
from profile_rules import check_health_profile
from scoring import normalize_text, select_best_match

MOCK_PRODUCTS: dict[str, list[dict[str, Any]]] = {
    "coca cola zero": [
        {
            "id": "mock-ccz-1",
            "name": "Coca Cola Zero Sugar 330ml",
            "brand": "Coca-Cola",
            "category": "Beverages / Zero Sugar Sodas",
            "is_halal": True,
            "is_vegan": True,
            "nutrition": {"sugars_100g": 0.0, "calories_100g": 0.3},
            "ingredients": "Carbonated water, caramel color, phosphoric acid, aspartame, potassium benzoate.",
        }
    ],
    "pepsi": [
        {
            "id": "mock-pepsi-1",
            "name": "Pepsi Cola 330ml",
            "brand": "Pepsi",
            "category": "Beverages / Sodas",
            "is_halal": True,
            "is_vegan": True,
            "nutrition": {"sugars_100g": 11.0, "calories_100g": 42.0},
            "ingredients": "Carbonated water, sugar, caramel color, phosphoric acid, caffeine.",
        }
    ],
    "nutella": [
        {
            "id": "mock-nutella-1",
            "name": "Nutella Hazelnut Spread 350g",
            "brand": "Ferrero",
            "category": "Spreads / Chocolate & Hazelnut",
            "is_halal": True,
            "is_vegan": False,
            "nutrition": {"sugars_100g": 56.3, "calories_100g": 539.0},
            "ingredients": "Sugar, palm oil, hazelnuts, skim milk powder, cocoa, soy lecithin, vanillin.",
        }
    ],
}


class RafiqState(TypedDict, total=False):
    product_name: str
    profile: dict[str, Any] | None
    api_status: int
    api_results: list[dict[str, Any]]
    success: bool
    product: dict[str, Any] | None
    error: str | None
    verdict: str | None
    reasons: list[str]
    spoken_reply_ar: str
    response: dict[str, Any]


def validate_input(state: RafiqState) -> dict[str, Any]:
    """Validate that product_name is non-empty."""
    name = (state.get("product_name") or "").strip()
    if not name:
        return {
            "success": False,
            "product": None,
            "error": "No matching product found",
            "reasons": ["Empty product name."],
        }
    return {"product_name": name, "error": None}


def _route_after_validate(state: RafiqState) -> str:
    return "compose_spoken_reply" if state.get("error") else "search_api"


def _map_openfoodfacts_product(raw: dict[str, Any]) -> dict[str, Any]:
    """Map an Open Food Facts product object to Rafiq's standard product shape."""
    analysis_tags = raw.get("ingredients_analysis_tags") or []
    if "en:vegan" in analysis_tags:
        is_vegan: bool | None = True
    elif "en:non-vegan" in analysis_tags:
        is_vegan = False
    else:
        is_vegan = None

    labels_tags = raw.get("labels_tags") or []
    is_halal: bool | None = True if "en:halal" in labels_tags else None

    return {
        "name": raw.get("product_name") or "",
        "brand": raw.get("brands") or "",
        "category": raw.get("categories") or "",
        "barcode": raw.get("code") or "",
        "image_url": raw.get("image_url"),
        "is_vegan": is_vegan,
        "is_halal": is_halal,
        "nutrition_per_100g": raw.get("nutriments") or {},
        "allergens_tags": raw.get("allergens_tags") or [],
    }


def search_api(state: RafiqState) -> dict[str, Any]:
    """Call Open Food Facts (or c0r.ai) search API, or return canned data in MOCK_MODE."""
    product_name = state["product_name"]

    if settings.mock_mode:
        norm = normalize_text(product_name)
        for key, items in MOCK_PRODUCTS.items():
            if key in norm or norm in key:
                return {"api_status": 200, "api_results": items, "error": None}
        return {"api_status": 200, "api_results": [], "error": None}

    provider = (settings.source_provider or "openfoodfacts").strip().lower()

    try:
        if provider == "c0r":
            headers = {"Accept": "application/json"}
            if settings.c0r_api_key:
                headers[settings.c0r_auth_header] = settings.c0r_api_key
            resp = httpx.get(
                settings.c0r_api_url,
                params={"q": product_name, "limit": 10},
                headers=headers,
                timeout=settings.c0r_timeout_seconds,
            )
        else:
            resp = httpx.get(
                settings.openfoodfacts_url,
                params={
                    "search_terms": product_name,
                    "search_simple": 1,
                    "action": "process",
                    "json": 1,
                    "page_size": 10,
                },
                headers={
                    "Accept": "application/json",
                    "User-Agent": settings.openfoodfacts_user_agent,
                },
                timeout=settings.c0r_timeout_seconds,
            )

        if resp.status_code != 200:
            return {
                "api_status": resp.status_code,
                "api_results": [],
                "success": False,
                "product": None,
                "error": f"Product search service unavailable (HTTP {resp.status_code})",
                "reasons": [f"Upstream API returned HTTP {resp.status_code}."],
            }
        payload = resp.json()
        if provider == "c0r":
            results = payload if isinstance(payload, list) else payload.get("results") or payload.get("products") or []
        else:
            raw_products = payload.get("products") or []
            results = [_map_openfoodfacts_product(p) for p in raw_products if isinstance(p, dict)]
        return {"api_status": 200, "api_results": results, "error": None}
    except Exception as exc:
        return {
            "api_status": 0,
            "api_results": [],
            "success": False,
            "product": None,
            "error": f"Product search service unavailable ({type(exc).__name__})",
            "reasons": ["Upstream API request failed."],
        }


def _route_after_search(state: RafiqState) -> str:
    if state.get("api_status") != 200 or state.get("error"):
        return "compose_spoken_reply"
    return "select_best_match"


def select_best_match_node(state: RafiqState) -> dict[str, Any]:
    """Run the ported n8n scoring logic on API candidates."""
    result = select_best_match(state["product_name"], state.get("api_results") or [])
    if not result["success"]:
        return {
            "success": False,
            "product": None,
            "error": result["error"],
            "reasons": [result["error"] or "No matching product found."],
        }
    return {
        "success": True,
        "product": result["product"],
        "error": None,
    }


def _route_after_match(state: RafiqState) -> str:
    return "check_health_profile" if state.get("success") else "compose_spoken_reply"


def check_health_profile_node(state: RafiqState) -> dict[str, Any]:
    """Evaluate product suitability against the user's health profile."""
    verdict, reasons = check_health_profile(state["product"] or {}, state.get("profile"))
    return {"verdict": verdict, "reasons": reasons}


def compose_spoken_reply_node(state: RafiqState) -> dict[str, Any]:
    """Generate a short Egyptian-Arabic TTS reply."""
    reply = compose_arabic_reply(
        success=bool(state.get("success")),
        product=state.get("product"),
        verdict=state.get("verdict"),
        reasons=state.get("reasons") or [],
        error=state.get("error"),
    )
    return {"spoken_reply_ar": reply}


def build_response_node(state: RafiqState) -> dict[str, Any]:
    """Assemble the final JSON response."""
    provider = (settings.source_provider or "openfoodfacts").strip().lower()
    source_name = "c0r.ai" if provider == "c0r" else "openfoodfacts"
    response: dict[str, Any] = {
        "success": bool(state.get("success")),
        "product": state.get("product"),
        "source": source_name,
        "verdict": state.get("verdict"),
        "reasons": state.get("reasons") or [],
        "spoken_reply_ar": state.get("spoken_reply_ar") or "",
    }
    if state.get("error"):
        response["error"] = state["error"]
    return {"response": response}


def build_graph():
    """Compile and return the Rafiq LangGraph StateGraph."""
    builder = StateGraph(RafiqState)

    builder.add_node("validate_input", validate_input)
    builder.add_node("search_api", search_api)
    builder.add_node("select_best_match", select_best_match_node)
    builder.add_node("check_health_profile", check_health_profile_node)
    builder.add_node("compose_spoken_reply", compose_spoken_reply_node)
    builder.add_node("build_response", build_response_node)

    builder.add_edge(START, "validate_input")
    builder.add_conditional_edges(
        "validate_input",
        _route_after_validate,
        {"search_api": "search_api", "compose_spoken_reply": "compose_spoken_reply"},
    )
    builder.add_conditional_edges(
        "search_api",
        _route_after_search,
        {"select_best_match": "select_best_match", "compose_spoken_reply": "compose_spoken_reply"},
    )
    builder.add_conditional_edges(
        "select_best_match",
        _route_after_match,
        {"check_health_profile": "check_health_profile", "compose_spoken_reply": "compose_spoken_reply"},
    )
    builder.add_edge("check_health_profile", "compose_spoken_reply")
    builder.add_edge("compose_spoken_reply", "build_response")
    builder.add_edge("build_response", END)

    return builder.compile()


rafiq_graph = build_graph()
