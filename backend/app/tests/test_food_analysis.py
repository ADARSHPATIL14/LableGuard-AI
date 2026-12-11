import pytest

from app.models import FoodAnalysisRevision
from app.services.extraction_service import extract_declarations
from app.services.food_analysis_service import analyze_food
from app.services.food_label_parser import label_lines, extract_ingredients
from app.services.ingredient_knowledge import load_ingredients
from app.services.nutrition_parser import extract_nutrition
from app.services.nutrition_scoring import score_nutrition
from app.services.product_information import product_information
from app.services.text_processing import parse_paddle_prediction
from app.tests.conftest import make_label_image_bytes


RATABLE_LABEL = [
    "Butter Biscuits", "Ingredients: Wheat flour, sugar, palm oil, salt, emulsifier (INS 322(i))",
    "Contains wheat", "May contain milk", "Nutrition Information", "Per 100 g", "Energy (kJ) 335",
    "Saturated fat (g) 1", "Total sugars (g) 5", "Sodium (mg) 90", "Dietary fibre (g) 0.9", "Protein (g) 1.6",
    "MRP: Rs. 90.00", "MFG: 2026-10-12", "Use by: 25 May 2027",
]


def _photo(lines, image_id=1, confidence=0.98):
    return {"image_id": image_id, "status": "success", "extracted_text": "\n".join(lines),
            "frame": (900, 700), "orientation": 0,
            "regions": [{"text": line, "confidence": confidence, "box": (12, i * 27, 650, i * 27 + 20)}
                        for i, line in enumerate(lines)]}


def test_supported_food_with_grounded_inputs_has_official_category_two_band():
    result = analyze_food("Packaged Food", [_photo(RATABLE_LABEL)], ratings_enabled=True)
    assert result["status"] == "RATED", result["reasons"]
    assert result["score"]["stars"] == 3.5
    assert result["score"]["points"] == 0
    assert result["nutrition"]["energy"]["evidence"][0]["frame"] == (900, 700)
    assert [item["kind"] for item in result["allergens"]] == ["CONTAINS", "MAY_CONTAIN", "INGREDIENT"]
    assert result["ingredients"]["items"][-1]["ingredient"]["id"] == "lecithin"


@pytest.mark.parametrize(("rows", "missing"), [
    ([row for row in RATABLE_LABEL if not row.startswith("Dietary fibre")], "fibre"),
    ([row.replace("palm oil", "unidentified powder") for row in RATABLE_LABEL], "fvnl"),
    (RATABLE_LABEL[:2], "ingredients_partial"),
    (["Chocolate milk", *RATABLE_LABEL[1:]], "category"),
    ([row.replace("Total sugars (g) 5", "Added sugars (g) 5") for row in RATABLE_LABEL], "total_sugars"),
])
def test_score_abstains_for_missing_unverified_or_unsupported_evidence(rows, missing):
    result = analyze_food("Packaged Food", [_photo(rows)], ratings_enabled=True)
    assert result["status"] == "INSUFFICIENT_INFORMATION"
    assert result["score"] is None
    assert missing in {item["code"] for item in result["reasons"]}


def test_product_classification_and_release_gate():
    assert analyze_food("Cosmetics", [_photo(RATABLE_LABEL)], ratings_enabled=True)["status"] == "NOT_ASSESSED"
    rows = [*RATABLE_LABEL, "Detergent. Do not ingest."]
    assert analyze_food("Packaged Food", [_photo(rows)], ratings_enabled=True)["status"] == "NOT_ASSESSED"
    disabled = analyze_food("Packaged Food", [_photo(RATABLE_LABEL)], ratings_enabled=False)
    assert disabled["status"] == "UNAVAILABLE" and disabled["score"] is None
    assert disabled["ingredients"]["items"]


def test_nested_ingredients_preserve_printed_percentages_and_unknown_additive_variants():
    rows = ["Ingredients: seasoning (salt, sodium bicarbonate), peanuts (12%),", "E330, INS 322(ii), fruit flavour.",
            "Nutrition Information"]
    _, aliases = load_ingredients()
    section = extract_ingredients([label_lines(_photo(rows))], aliases)
    first, peanuts, citric, lecithin_variant, flavour = section["items"]
    assert section["status"] == "COMPLETE"
    assert first["children"][1]["ingredient"]["id"] == "sodium-bicarbonate"
    assert peanuts["percentage"] == "12"
    assert citric["ingredient"]["id"] == "citric-acid"
    assert lecithin_variant["match_status"] == "AMBIGUOUS"
    assert flavour["match_status"] == "UNIDENTIFIED"


def test_overlapping_photo_can_extend_partial_transcription_without_making_it_ratable():
    left = _photo(["Ingredients: wheat flour, sugar, palm oil"])
    right = _photo(["sugar, palm oil, salt", "Nutrition Information"], image_id=2)
    _, aliases = load_ingredients()
    result = extract_ingredients([label_lines(left), label_lines(right)], aliases)
    assert result["status"] == "PARTIAL"
    assert [item["name"] for item in result["items"]] == ["wheat flour", "sugar", "palm oil", "salt"]
    assert {line["image_id"] for line in result["evidence"]} == {1, 2}


def test_ingredient_column_excludes_nearby_marketing_from_other_columns():
    photo = _photo([])
    photo["frame"] = (900, 1600)
    photo["regions"] = [{"text": text, "box": box, "confidence": 0.98} for text, box in [
        ("Ingredients", (40, 30, 180, 50)), ("A better way to snack", (1420, 30, 1550, 50)),
        ("Wheat flour, sugar, salt", (40, 60, 330, 80)), ("Discover our range", (1300, 60, 1500, 80)),
        ("Nutrition", (40, 90, 120, 110)),
    ]]
    _, aliases = load_ingredients()
    result = extract_ingredients([label_lines(photo)], aliases)
    assert result["status"] == "COMPLETE"
    assert result["text"] == "Wheat flour, sugar, salt"


def test_nutrition_conflict_is_not_resolved_by_ocr_confidence():
    other = [row.replace("Sodium (mg) 90", "Sodium (mg) 890") for row in RATABLE_LABEL]
    result = analyze_food("Packaged Food", [_photo(RATABLE_LABEL), _photo(other, 2, 0.99)], ratings_enabled=True)
    sodium = result["nutrition"]["sodium"]
    assert sodium["status"] == "CONFLICT"
    assert {ref["image_id"] for ref in sodium["evidence"]} == {1, 2}
    assert result["score"] is None


def test_table_columns_keep_rda_out_and_refuse_ambiguous_binding():
    rows = _photo(["Nutrition Information", "basis", "sodium"])
    rows["regions"][1:] = [
        {"text": text, "confidence": 0.98, "box": (x, y, x + 58, y + 18)}
        for text, x, y in [("Per 100 g", 250, 27), ("Per serving", 340, 27), ("% RDA", 440, 27),
                           ("Sodium (mg)", 12, 54), ("150", 250, 54), ("30", 340, 54), ("5", 440, 54)]
    ]
    nutrients = extract_nutrition([label_lines(rows)])
    assert nutrients["sodium"]["per_100g"] == "150"
    rows["regions"].pop(5)  # Loss of a cell cannot shift the remaining columns.
    assert extract_nutrition([label_lines(rows)])["sodium"]["status"] == "NEEDS_REVIEW"


def test_focused_photo_uses_split_header_and_checks_printed_serving_column():
    photo = _photo([])
    photo["regions"] = [
        {"text": text, "confidence": 0.95, "box": (x, y, x + width, y + 20)}
        for text, x, y, width in [
            ("NUTRITION", 8, 20, 140), ("Per", 265, 20, 65), ("INFORMATION", 8, 41, 165),
            ("100 g", 270, 40, 75), ("(70 g) Per serve", 363, 40, 130),
            ("-Total Sugars (g)", 25, 110, 145), ("8", 283, 110, 40), ("1.3", 378, 110, 40),
            ("Sodium (mg)", 25, 150, 145), ("1000.0", 273, 150, 62), ("700.0", 368, 150, 60),
            ("29%", 480, 150, 48),
        ]
    ]
    result = extract_nutrition([], [label_lines(photo)])
    assert result["sodium"]["per_100g"] == "1000"
    assert result["total_sugars"]["status"] == "CONFLICT"
    assert result["total_sugars"]["declared_value"] is None

    corrected = _photo([])
    corrected["regions"] = [dict(region) for region in photo["regions"][-4:]]
    photo["regions"][-3]["text"] = "100.0"
    combined = extract_nutrition([], [label_lines(photo)], [label_lines(corrected)])
    assert combined["sodium"]["declared_value"] == "1000.0"
    assert combined["sodium"]["status"] == "NEEDS_REVIEW"
    assert combined["sodium"]["per_100g"] is None
    assert "100.0" in combined["sodium"]["evidence"][-1]["text"]


def test_split_stamp_requires_matching_legend_and_remains_in_review():
    stamp = _photo(["Rs.180.00 (Rs. 0.21 Per g)", "SEP-26-SEP-26-M9Y-27-"])
    legend = _photo(["See below for:", "MRP (incl. of all taxes):", "MFD.- PKD. - USE BY-"], image_id=2)
    declarations = extract_declarations("", [stamp, legend], {})["declarations"]
    for key, value in (("mrp", "₹180.00"), ("manufacturing_date", "SEP/26"), ("expiry_date", "MAY/27")):
        assert declarations[key]["value"] == value
        assert declarations[key]["status"] == "NEEDS_MANUAL_REVIEW"
        assert declarations[key]["source_image_id"] == 1
    assert not extract_declarations("", [stamp], {})["declarations"]["mrp"]["value"]


def test_explicit_serving_mass_and_kilocalories_are_normalized_without_guessing():
    rows = _photo(["Nutrition Facts", "Serving Size: 25 g", "Per serving", "Energy (kcal) 100", "Sodium (mg) 20"])
    nutrients = extract_nutrition([label_lines(rows)])
    assert nutrients["energy"]["per_100g"] == "1673.6"
    assert nutrients["sodium"]["per_100g"] == "80"
    rows["regions"][1]["text"] = "Serving Size: 25 ml"
    assert extract_nutrition([label_lines(rows)])["energy"]["status"] == "NEEDS_REVIEW"


def test_protein_eligibility_at_thirteen_points_and_verified_fvnl():
    amounts = {key: {"status": "VERIFIED", "per_100g": value} for key, value in
               {"energy": "3500", "total_sugars": "9", "saturated_fat": "2", "sodium": "90", "fibre": "1"}.items()}
    dry = {"ordinary_pct": "0", "concentrated_pct": "0"}
    score, missing = score_nutrition(amounts, dry)
    assert sum(score["baseline"].values()) == 13
    assert not missing and not score["protein_eligible"]
    assert score_nutrition(amounts, {"ordinary_pct": "81", "concentrated_pct": "0"}) == (None, ["protein"])


def test_primary_projection_does_not_substitute_dates_and_flags_old_ambiguous_values():
    declarations = [{"declaration_key": key, "verification_status": "DETECTED", "effective_value": value}
                    for key, value in {"manufacturing_date": "03/04/2026", "best_before": "6 months",
                                       "mrp": "180,00"}.items()]
    price, manufactured, expiry = product_information(declarations)
    assert price["status"] == manufactured["status"] == "NEEDS_MANUAL_REVIEW"
    assert expiry["status"] == "NOT_DETECTED" and not expiry["value"]


def test_regular_api_persists_assessment_correction_and_pdf(client, app, monkeypatch):
    from types import SimpleNamespace

    from app.services import ocr_service

    app.config["FOOD_RATINGS_ENABLED"] = True
    photo = _photo(RATABLE_LABEL)
    prediction = parse_paddle_prediction({"rec_texts": RATABLE_LABEL, "rec_scores": [0.98] * len(RATABLE_LABEL),
                                          "rec_boxes": [r["box"] for r in photo["regions"]]})
    monkeypatch.setattr(ocr_service, "paddle_engine", SimpleNamespace(ensure_ready=lambda _: None,
                        predict=lambda *_: prediction))
    upload = client.post("/api/inspections", data={"category": "Packaged Food", "product_name": "Butter Biscuits",
                         "images": (make_label_image_bytes(), "biscuits.png")})
    inspection = upload.json["data"]["inspection"]
    assert inspection["food_analysis"]["status"] == "NOT_ANALYZED"
    base = f"/api/inspections/{inspection['id']}"
    processed = client.post(f"{base}/process")
    assert processed.status_code == 200, processed.json
    detail = processed.json["data"]["inspection"]
    assert detail["food_analysis"]["score"]["stars"] == 3.5
    assert detail["findings"] and detail["overall_result"] == "NEEDS_REVIEW"
    price = detail["product_information"][0]
    corrected = client.put(f"{base}/declarations/{price['declaration_id']}", json={"corrected_value": "₹95.00"})
    assert corrected.json["data"]["inspection"]["food_analysis"] == detail["food_analysis"]
    assert client.post(f"{base}/process", json={"force": True}).status_code == 200
    saved = client.get(f"{base}/results").json["data"]["inspection"]
    assert saved["product_information"][0]["value"] == "₹95.00"
    assert saved["food_analysis"]["revision_id"] == detail["food_analysis"]["revision_id"]
    assert FoodAnalysisRevision.query.count() == 1
    report = client.post(f"/api/reports/inspections/{inspection['id']}/generate")
    assert report.status_code == 201, report.json
    assert client.get(report.json["data"]["report"]["download_url"]).data.startswith(b"%PDF")
    app.config["FOOD_RATINGS_ENABLED"] = False
    assert client.get(f"{base}/results").json["data"]["inspection"]["food_analysis"]["score"] is None
    app.config["FOOD_RATINGS_ENABLED"] = True
    monkeypatch.setattr(ocr_service, "paddle_engine", SimpleNamespace(ensure_ready=lambda _: None,
                        predict=lambda *_: parse_paddle_prediction({"rec_texts": [], "rec_scores": []})))
    assert client.post(f"{base}/process", json={"force": True}).status_code == 422
    failed = client.get(f"{base}/results").json["data"]["inspection"]
    assert failed["food_analysis"]["is_previous_attempt"] is True
    assert failed["food_analysis"]["revision_id"] == saved["food_analysis"]["revision_id"]
    assert failed["extracted_text"] == saved["extracted_text"] and failed["images"] == saved["images"]
