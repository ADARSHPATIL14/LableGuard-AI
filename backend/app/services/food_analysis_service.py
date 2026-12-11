import hashlib
import json
from decimal import Decimal

from flask import current_app

from app.models import FoodAnalysisRevision, db
from app.services.food_label_parser import (
    INGREDIENT_HEADER, NON_FOOD, NUTRITION_HEADER, SOLID_FOOD, extract_allergens, extract_ingredients,
    ingredient_occurrences, label_lines,
)
from app.services.ingredient_knowledge import load_ingredients
from app.services.nutrition_parser import NUTRIENT_LABELS, extract_nutrition
from app.services.nutrition_scoring import PROFILE_SOURCE, PROFILE_VERSION, score_nutrition

PARSER_VERSION = "1.1.0"
FOOD_CATEGORY = "Packaged Food"
INSUFFICIENT = "Insufficient information to generate a reliable rating."
RATING_DISABLED = "Nutrition ratings are disabled for this installation."
REASONS = {
    "ingredients_missing": "Upload a clear photo of the full ingredients list.",
    "ingredients_partial": "Part of the ingredients list could not be verified. Include the full panel in one photo.",
    "ingredients_conflict": "The uploaded ingredients panels do not agree. Check that they show the same product.",
    "category": "This score requires an identifiable, supported solid packaged food.",
    "fvnl": "The label did not establish the quantities of qualifying fruit, vegetables, nuts, or legumes.",
    "nutrition_missing": "Upload a clear photo of the complete nutrition panel, including the column headers.",
}


def _reason(code):
    if code in REASONS:
        return {"code": code, "message": REASONS[code]}
    return {"code": code, "message": f"Could not verify {NUTRIENT_LABELS[code].lower()} per 100 g from the nutrition panel."}


def _empty(status, message):
    return {"status": status, "message": message, "score": None, "reasons": []}


def _fvnl_composition(section):
    amounts = {"ordinary": Decimal(0), "concentrated": Decimal(0)}
    for ingredient in ingredient_occurrences(section["items"]):
        record = ingredient["ingredient"]
        if not record:
            return None
        kind = record["fvnl"]
        if kind == "none":
            continue
        if ingredient not in section["items"] or ingredient["children"] or ingredient["percentage"] is None:
            return None
        amounts[kind] += Decimal(ingredient["percentage"])
    if sum(amounts.values()) > 100:
        return None
    return {f"{kind}_pct": str(amount) for kind, amount in amounts.items()}


def _category_evidence(panels):
    for lines in panels:
        for line in lines[:16]:
            if INGREDIENT_HEADER.match(line.text) or NUTRITION_HEADER.match(line.text):
                break
            if (SOLID_FOOD.search(line.text) and line.confidence is not None
                    and line.confidence >= 0.90 and not line.disputed):
                return line.evidence()
    return None


def analyze_food(category, per_image, *, ratings_enabled):
    if category != FOOD_CATEGORY:
        return _empty("NOT_ASSESSED", "Ingredient assessments are available for packaged food only.")
    panels = [label_lines(item) for item in per_image if item.get("status") == "success"]
    # The user's selected category is not sufficient to override contrary label evidence.
    if any(NON_FOOD.search(line.text) for panel in panels for line in panel):
        return _empty("NOT_ASSESSED", "The uploaded label contains non-food indications.")

    dataset_version, aliases = load_ingredients()
    ingredients = extract_ingredients(panels, aliases)
    focused_panels = [label_lines({**item, "regions": item["focus_regions"]}) for item in per_image
                      if item.get("focus_kind") == "nutrition" and item.get("focus_regions")]
    refined_panels = [label_lines({**item, "regions": item["focus_retry_regions"]}) for item in per_image
                      if item.get("focus_retry_regions")]
    nutrition = extract_nutrition(panels, focused_panels, refined_panels)
    allergens = extract_allergens(panels, ingredients)
    category_evidence = _category_evidence(panels)
    reasons = []
    if ingredients["status"] != "COMPLETE":
        reasons.append(_reason({"NOT_DETECTED": "ingredients_missing", "PARTIAL": "ingredients_partial",
                                "CONFLICT": "ingredients_conflict"}[ingredients["status"]]))
    if not category_evidence:
        reasons.append(_reason("category"))
    if not nutrition:
        reasons.append(_reason("nutrition_missing"))

    score = None
    if not reasons:
        score, missing = score_nutrition(nutrition, _fvnl_composition(ingredients))
        reasons.extend(_reason(key) for key in missing)
    if score and not ratings_enabled:
        score = None
        reasons.append({"code": "rating_disabled", "message": RATING_DISABLED})
        status, message = "UNAVAILABLE", RATING_DISABLED
    elif score:
        status, message = "RATED", "A nutrition estimate based on the verified values on the label."
    else:
        status, message = "INSUFFICIENT_INFORMATION", INSUFFICIENT

    return {
        "status": status, "message": message, "score": score, "reasons": reasons,
        "schema_version": 1, "parser_version": PARSER_VERSION, "knowledge_version": dataset_version,
        "profile_version": PROFILE_VERSION, "profile_url": PROFILE_SOURCE, "category_evidence": category_evidence,
        "ingredients": ingredients, "nutrition": nutrition, "allergens": allergens,
    }


def save_food_analysis(inspection, per_image, settings):
    if not settings.get("FOOD_ANALYSIS_ENABLED", True):
        return
    try:
        snapshot = analyze_food(inspection.product_category, per_image,
                                ratings_enabled=settings.get("FOOD_RATINGS_ENABLED", False))
    except (OSError, ValueError, TypeError, KeyError, ArithmeticError) as exc:
        current_app.logger.warning("Food analysis failed (%s)", type(exc).__name__)
        snapshot = _empty("UNAVAILABLE", "The ingredient assessment could not be completed. You can retry the analysis.")
    snapshot.setdefault("parser_version", PARSER_VERSION)
    payload = json.dumps({"inputs": [image.image_hash for image in inspection.images], "result": snapshot}, sort_keys=True)
    fingerprint = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    revision = FoodAnalysisRevision.query.filter_by(inspection_id=inspection.id, fingerprint=fingerprint).first()
    if revision is None:
        db.session.add(FoodAnalysisRevision(inspection_id=inspection.id, fingerprint=fingerprint,
                                            status=snapshot["status"], snapshot=snapshot))
    inspection.food_analysis_fingerprint = fingerprint
    current_app.logger.info("Food analysis status=%s knowledge=%s reasons=%s", snapshot["status"],
                            snapshot.get("knowledge_version"), [reason["code"] for reason in snapshot["reasons"]])


def food_analysis_for(inspection, settings):
    if inspection.product_category != FOOD_CATEGORY:
        return _empty("NOT_ASSESSED", "Ingredient assessments are available for packaged food only.")
    if not inspection.food_analysis_fingerprint:
        if inspection.inspection_status == "FAILED":
            if inspection.processing_status in {"NO_MEANINGFUL_TEXT", "OCR_FAILED"}:
                return {**_empty("INSUFFICIENT_INFORMATION", INSUFFICIENT),
                        "reasons": [_reason("ingredients_missing"), _reason("nutrition_missing")]}
            return _empty("UNAVAILABLE", "The ingredient assessment could not be completed. You can retry the analysis.")
        return _empty("NOT_ANALYZED", "No ingredient assessment has been saved for this inspection.")
    revision = FoodAnalysisRevision.query.filter_by(inspection_id=inspection.id,
                                                    fingerprint=inspection.food_analysis_fingerprint).first()
    if revision is None:
        return _empty("UNAVAILABLE", "The saved ingredient assessment could not be read.")
    result = {**revision.snapshot, "revision_id": revision.id, "created_at": revision.created_at.isoformat(),
              "is_previous_attempt": inspection.inspection_status != "COMPLETED"}
    if result["status"] == "RATED" and not settings.get("FOOD_RATINGS_ENABLED", False):
        result.update(status="UNAVAILABLE", message=RATING_DISABLED, score=None)
    return result
