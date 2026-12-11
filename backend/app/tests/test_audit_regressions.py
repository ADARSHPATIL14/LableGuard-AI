from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from app.services.extraction_service import _validate_ai_payload, extract_declarations
from app.services.image_preprocessing import load_and_validate_image, resize_preserving_aspect
from app.services.ocr_service import process_single_image
from app.services.paddle_engine import PaddleOCRError
from app.config.ocr_config import OCRConfig
from app.tests.conftest import make_label_image_bytes


def upload(client, count=1, **metadata):
    response = client.post("/api/inspections", data={
        "category": "Packaged Food", **metadata,
        "images": [(make_label_image_bytes(), f"label-{i}.png") for i in range(count)],
    })
    assert response.status_code == 201
    return response.json["data"]["inspection"]["id"]


def mock_ocr(monkeypatch, text, partial=False):
    def run(images, **kwargs):
        return {
            "success": True,
            "combined_text": text,
            "average_confidence_ratio": 0.9,
            "partial_warning": "An image was unreadable." if partial else None,
            "per_image": [{"image_id": images[0].id, "extracted_text": text,
                           "status": "success", "confidence_ratio": 0.9}],
        }
    monkeypatch.setattr("app.services.inspection_service.extract_text_from_images", run)


@pytest.mark.mocked_ocr
def test_multiple_photos_do_not_confirm_absence(client, monkeypatch):
    mock_ocr(monkeypatch, "Net Quantity: 500 g", partial=True)
    inspection_id = upload(client, count=2, product_name="Reference metadata")
    result = client.post(f"/api/inspections/{inspection_id}/process").json["data"]["inspection"]
    assert result["overall_result"] == "NEEDS_REVIEW"
    assert not any(f["finding_type"] in ("FAIL", "PASS") for f in result["findings"])
    common_name = next(d for d in result["declarations"] if d["declaration_key"] == "product_name")
    assert common_name["verification_status"] != "DETECTED"


def test_gemini_cannot_substitute_price_under_valid_evidence():
    result = _validate_ai_payload(
        {"mrp": {"value": "18", "evidence": "MRP Rs. 180.00", "status": "DETECTED"}},
        [{"image_id": 5, "text": "MRP Rs. 180.00"}],
        "MRP Rs. 180.00",
    )
    assert not result or not result.get("mrp", {}).get("value")


def test_regex_separates_label_roles_prices_and_dates():
    lines = ("Biscuits\nServing Size 30 g\nNet Quantity 500 g\nMRP ₹1,180.00\n"
             "Mfg. Date 12/2026\nPKD 12/2026\nBest Before 6 Months\nEXP 30/06/2027\n"
             "Marketed By: Marketing Company\nManufactured By: Factory Company\n"
             "Packed By: Packing Company\nBatch No: A-42\nCountry of Origin: India")
    result = extract_declarations(lines, [{"image_id": 8, "text": lines}], {})
    assert result["fallback_note"]
    declarations = result["declarations"]
    expected = {"mrp": "₹1180.00", "net_quantity": "500 g", "manufacturing_date": "12/2026",
                "packaging_date": "12/2026", "best_before": "6 Months", "expiry_date": "30/06/2027",
                "marketer": "Marketing Company", "manufacturer": "Factory Company",
                "packer": "Packing Company", "batch_number": "A-42", "country_of_origin": "India"}
    for key, value in expected.items():
        assert declarations[key]["value"] == value
        assert declarations[key]["source_image_id"] == 8
    assert declarations["consumer_care"]["source_image_id"] is None


@pytest.mark.parametrize("path,method,body", [
    ("/api/products", "POST", ["invalid"]),
    ("/api/products", "POST", {"product_name": 7}),
    ("/api/settings", "PUT", {"compactTables": "false"}),
    ("/api/settings/profile", "PUT", {"email": 8}),
    ("/api/inspections/1/process", "POST", [1]),
])
def test_json_validation_returns_400(client, path, method, body):
    upload(client)
    response = client.open(path, method=method, json=body)
    assert response.status_code == 400
    assert response.json["success"] is False


def test_image_format_matches_extension_and_file_fully_decodes(client):
    for image, name in ((make_label_image_bytes(fmt="JPEG"), "label.png"),
                        (BytesIO(make_label_image_bytes(fmt="JPEG").getvalue()[:3500]), "label.jpeg")):
        response = client.post("/api/inspections", data={
            "category": "Packaged Food", "images": (image, name)
        })
        assert response.status_code == 400


def test_panorama_resize_respects_maximum_dimension():
    import numpy as np
    assert resize_preserving_aspect(np.zeros((200, 2600, 3), dtype=np.uint8)).shape[:2] == (185, 2400)


@pytest.mark.mocked_ocr
def test_retry_keeps_manual_correction(client, monkeypatch):
    mock_ocr(monkeypatch, "MRP Rs. 180.00")
    inspection_id = upload(client)
    url = f"/api/inspections/{inspection_id}"
    result = client.post(f"{url}/process").json["data"]["inspection"]
    mrp = next(d for d in result["declarations"] if d["declaration_key"] == "mrp")
    assert client.put(f"{url}/declarations/{mrp['id']}", json={"corrected_value": "₹180.00"}).status_code == 200
    result = client.post(f"{url}/process", json={"force": True}).json["data"]["inspection"]
    mrp = next(d for d in result["declarations"] if d["declaration_key"] == "mrp")
    assert mrp["manually_corrected"] and mrp["effective_value"] == "₹180.00"


@pytest.mark.mocked_ocr
def test_pdf_failure_rolls_back_partial_artifact(app, client, monkeypatch):
    mock_ocr(monkeypatch, "MRP Rs. 180.00")
    inspection_id = upload(client)
    url = f"/api/inspections/{inspection_id}"
    assert client.post(f"{url}/process").status_code == 200

    def fail_after_writing(self, *args, **kwargs):
        Path(self.filename).write_bytes(b"partial")
        raise OSError("test write failure")

    monkeypatch.setattr("app.services.report_service.SimpleDocTemplate.build", fail_after_writing)
    assert client.post(f"/api/reports/inspections/{inspection_id}/generate").status_code == 500
    assert list(Path(app.config["REPORT_FOLDER"]).iterdir()) == []
    assert client.get(f"{url}/results").json["data"]["inspection"]["inspection_status"] == "COMPLETED"
    assert client.get("/api/reports").json["data"]["reports"] == []


@pytest.mark.mocked_ocr
def test_benchmark_baseline_timeout_preserves_earlier_usable_text(monkeypatch):
    monkeypatch.setattr("app.services.ocr_service.prepare_ocr_variants",
                        lambda *args, **kwargs: [("first", None), ("second", None)])
    attempts = iter(({"text": "Net Weight: 500 g", "confidence_ratio": 0.72,
                      "alnum_count": 13, "quality_score": 10}, None))

    def run(*args, **kwargs):
        result = next(attempts)
        if result is None:
            raise PaddleOCRError("OCR_TIMEOUT", "PaddleOCR timed out.")
        return result

    monkeypatch.setattr("app.services.ocr_service.paddle_engine.predict", run)
    image = SimpleNamespace(id=3, original_filename="label.png", file_path="unused")
    result = process_single_image(image, OCRConfig(geometry_retry=False))
    assert result["status"] == "success"
    assert result["text"] == "Net Weight: 500 g"
    assert result["error_code"] == "OCR_TIMEOUT"


def test_conflicting_prices_and_unlabelled_contacts_need_review():
    texts = ["MRP Rs. 18.00\nBusiness enquiries: orders@example.org", "MRP Rs. 180.00"]
    panels = [{"image_id": n, "text": text} for n, text in enumerate(texts, 1)]
    result = extract_declarations("\n".join(texts), panels, {})["declarations"]
    assert result["mrp"]["status"] == "NEEDS_MANUAL_REVIEW"
    assert not result["mrp"]["value"]
    assert result["consumer_care"]["status"] == "NOT_DETECTED"


def test_upload_limit_and_failed_inspection_stays_unassessed(client):
    response = client.post("/api/inspections", data={
        "category": "Packaged Food",
        "images": [(make_label_image_bytes(), f"label-{i}.png") for i in range(11)],
    })
    assert response.status_code == 400
    assert client.get("/api/inspections").json["data"]["inspections"] == []
    inspection_id = upload(client)
    assert client.post(f"/api/inspections/{inspection_id}/recheck").status_code == 409


def test_history_month_bounds_and_page_order(client):
    from datetime import datetime
    from app.models import db, Inspection

    ids = [upload(client) for _ in range(3)]
    for inspection_id, date in zip(ids, (
        datetime(2025, 12, 31, 23, 59), datetime(2026, 1, 1), datetime(2026, 1, 1)
    )):
        db.session.get(Inspection, inspection_id).created_at = date
    db.session.commit()
    first = client.get("/api/inspections?month=2026-01&per_page=1").json
    second = client.get("/api/inspections?month=2026-01&per_page=1&page=2").json
    assert first["meta"]["total"] == 2
    assert first["data"]["inspections"][0]["id"] == ids[2]
    assert second["data"]["inspections"][0]["id"] == ids[1]


def test_exif_orientation_preserves_original(tmp_path):
    path = tmp_path / "exif.jpg"
    image = Image.new("RGB", (120, 60))
    exif = image.getexif()
    exif[274] = 6
    image.save(path, exif=exif)
    original = path.read_bytes()
    assert load_and_validate_image(path).shape[:2] == (120, 60)
    assert path.read_bytes() == original


@pytest.mark.parametrize("reply", [
    "not JSON",
    '{"mrp":{"value":27,"confidence":"high","evidence":"MRP Rs. 180.00","status":"DETECTED"}}',
])
def test_bad_gemini_response_retains_local_result(monkeypatch, reply):
    from google import genai

    class FakeClient:
        def __init__(self, **kwargs):
            self.models = self

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def generate_content(self, **kwargs):
            return SimpleNamespace(text=reply)

    monkeypatch.setattr(genai, "Client", FakeClient)
    text = "MRP Rs. 180.00"
    result = extract_declarations(text, [{"image_id": 1, "text": text}], {}, "test-key")
    assert result["extraction_mode"] == "local_regex"
    assert result["fallback_note"]
    assert result["declarations"]["mrp"]["value"] == "₹180.00"
