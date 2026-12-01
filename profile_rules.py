"""Deterministic health-profile rules for product suitability."""

import re
from typing import Any, Literal

Verdict = Literal["suitable", "caution", "not_suitable"]

ALLERGEN_KEYWORDS: dict[str, list[str]] = {
    "nuts": ["nut", "nuts", "hazelnut", "almond", "walnut", "cashew", "pistachio", "pecan", "peanut", "nutella", "praline"],
    "peanuts": ["peanut", "peanuts", "groundnut"],
    "dairy": ["milk", "dairy", "cheese", "butter", "cream", "whey", "lactose", "yogurt"],
    "gluten": ["wheat", "gluten", "barley", "rye", "oat", "flour", "bread", "pasta"],
    "soy": ["soy", "soya", "soybean", "lecithin"],
    "eggs": ["egg", "eggs", "albumin"],
}

HIGH_SUGAR_THRESHOLD_G = 10.0
MODERATE_SUGAR_THRESHOLD_G = 5.0


def _extract_sugar_per_100g(nutrition: Any) -> float | None:
    """Safely extract sugar (g per 100g) from various nutrition dict shapes."""
    if not isinstance(nutrition, dict):
        return None

    for key in ("sugars_100g", "sugar_100g", "sugars", "sugar"):
        val = nutrition.get(key)
        if val is not None:
            if isinstance(val, (int, float)):
                return float(val)
            if isinstance(val, str):
                match = re.search(r"[-+]?\d*\.?\d+", val)
                if match:
                    return float(match.group())
    return None


def check_health_profile(
    product: dict[str, Any],
    profile: dict[str, Any] | None,
) -> tuple[Verdict, list[str]]:
    """Compare a product against a user's health profile deterministically.

    Missing or null fields never yield 'suitable'; they yield at least 'caution'.
    """
    if not profile:
        return "suitable", ["No health restrictions specified."]

    reasons: list[str] = []
    has_not_suitable = False
    has_caution = False

    # 1. Halal check
    if profile.get("halal_only"):
        is_halal = product.get("is_halal")
        if is_halal is False:
            has_not_suitable = True
            reasons.append("Product is not halal.")
        elif is_halal is None:
            has_caution = True
            reasons.append("Halal status is unknown.")

    # 2. Vegan check
    if profile.get("vegan"):
        is_vegan = product.get("is_vegan")
        if is_vegan is False:
            has_not_suitable = True
            reasons.append("Product is not vegan.")
        elif is_vegan is None:
            has_caution = True
            reasons.append("Vegan status is unknown.")

    # 3. Diabetic / sugar check
    if profile.get("diabetic"):
        nutrition = product.get("nutrition_per_100g") or product.get("nutrition")
        sugar = _extract_sugar_per_100g(nutrition)
        if sugar is None:
            has_caution = True
            reasons.append("Sugar content per 100g is missing.")
        elif sugar >= HIGH_SUGAR_THRESHOLD_G:
            has_not_suitable = True
            reasons.append(f"High sugar content ({sugar}g per 100g) is not suitable for diabetics.")
        elif sugar >= MODERATE_SUGAR_THRESHOLD_G:
            has_caution = True
            reasons.append(f"Moderate sugar content ({sugar}g per 100g); consume with caution.")
        else:
            reasons.append(f"Low sugar content ({sugar}g per 100g).")

    # 4. Allergies check against name, brand, category, ingredients, and allergens_tags
    allergies = profile.get("allergies") or []
    if allergies:
        allergen_tags = " ".join(str(t) for t in (product.get("allergens_tags") or []))
        searchable_text = " ".join(
            [
                *(str(product.get(field) or "") for field in ("name", "brand", "category", "ingredients")),
                allergen_tags,
            ]
        ).lower()

        if not searchable_text.strip():
            has_caution = True
            reasons.append("Product text is missing; cannot verify allergens.")
        else:
            for allergy in allergies:
                allergy_norm = str(allergy).strip().lower()
                if not allergy_norm:
                    continue
                keywords = ALLERGEN_KEYWORDS.get(allergy_norm, [allergy_norm])
                if any(kw in searchable_text for kw in keywords):
                    has_not_suitable = True
                    reasons.append(f"May contain allergen: {allergy}.")

    if has_not_suitable:
        return "not_suitable", reasons
    if has_caution:
        return "caution", reasons
    if not reasons:
        reasons.append("Matches your health profile.")
    return "suitable", reasons
