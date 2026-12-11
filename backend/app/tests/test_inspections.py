from io import BytesIO
import os

import pytest

from app.services.paddle_engine import PaddleOCRError
from app.tests.conftest import make_label_image_bytes


def test_image_upload_validation(client):
    bad = client.post(
        "/api/inspections",
        data={
            "category": "Packaged Food",
            "images": (BytesIO(b"not an image"), "malware.exe"),
        },
        content_type="multipart/form-data",
    )
    assert bad.status_code == 400

    fake_png = client.post(
        "/api/inspections",
        data={
            "category": "Packaged Food",
            "images": (BytesIO(b"plain text content"), "fake.png"),
        },
        content_type="multipart/form-data",
    )
    assert fake_png.status_code == 400


@pytest.mark.parametrize("live", [
    pytest.param(False, id="adapter", marks=pytest.mark.mocked_ocr),
    pytest.param(True, id="native", marks=[
        pytest.mark.native_ocr,
        pytest.mark.skipif(os.getenv("LABELGUARD_RUN_PADDLEOCR_TESTS") != "1",
                           reason="Enable explicitly to initialize local PaddleOCR models"),
    ]),
])
def test_inspection_ocr_workflow_and_persistence(client, paddle_predictions, live):
    front_lines = ["SURYABAKE BUTTER CRUNCH", "Net Weight: 500 g", "MRP: Rs. 120.00"]
    back_lines = [
        "Manufactured by: ABC Industries Pvt Ltd, Pune",
        "Country of Origin: India",
        "PKD 10/2026 Best Before: 9 months",
        "Consumer Care: 1800-111-0148 care@suryabake.in",
    ]
    if not live:
        paddle_predictions(front_lines, back_lines)
    front = make_label_image_bytes(lines=front_lines, fmt="JPEG")
    back = make_label_image_bytes(lines=back_lines, fmt="PNG")

    create_res = client.post(
        "/api/inspections",
        data={
            "category": "Packaged Food",
            "product_name": "SuryaBake Butter Crunch",
            "brand": "SuryaBake",
            "images": [
                (front, "front.jpeg"),
                (back, "back.png"),
            ],
        },
        content_type="multipart/form-data",
    )
    assert create_res.status_code == 201
    inspection_id = create_res.get_json()["data"]["inspection"]["id"]

    proc_res = client.post(f"/api/inspections/{inspection_id}/process")
    assert proc_res.status_code == 200, proc_res.json
    detail = proc_res.get_json()["data"]["inspection"]
    assert detail["inspection_status"] == "COMPLETED"
    assert detail["ocr_summary"]["total_images"] == 2
    assert detail["ocr_summary"]["succeeded_images"] == 2
    assert all(img["ocr_status"] == "SUCCESS" and img["confidence"] > 0 for img in detail["images"])
    assert any(
        d["declaration_key"] == "mrp" and "120" in d["effective_value"]
        for d in detail["declarations"]
    )
    assert any(
        d["declaration_key"] == "net_quantity" and "500" in d["effective_value"]
        for d in detail["declarations"]
    )

    # Re-fetch from DB to verify OCR & declaration persistence
    refetched = client.get(f"/api/inspections/{inspection_id}/results").get_json()["data"]["inspection"]
    assert len(refetched["images"]) == 2
    assert refetched["images"][0]["ocr_text"]
    assert refetched["extracted_text"]

    # Manual correction updates DB and re-evaluates rules
    care_decl = next(
        d for d in refetched["declarations"] if d["declaration_key"] == "consumer_care"
    )
    corr_res = client.put(
        f"/api/inspections/{inspection_id}/declarations/{care_decl['id']}",
        json={
            "corrected_value": "1800-111-0148 | care@suryabake.in",
            "verification_status": "DETECTED",
            "note": "Confirmed on physical pack",
        },
    )
    assert corr_res.status_code == 200
    updated_detail = corr_res.get_json()["data"]["inspection"]

    # Generate & download real PDF report
    gen_res = client.post(f"/api/reports/inspections/{inspection_id}/generate")
    assert gen_res.status_code == 201
    report = gen_res.get_json()["data"]["report"]
    dl_res = client.get(report["download_url"])
    assert dl_res.status_code == 200
    assert dl_res.data[:4] == b"%PDF"

    # Dashboard & Analytics reflect real stored inspection
    dash = client.get("/api/dashboard/summary").get_json()["data"]
    assert dash["total_inspections"] == 1
    ov = client.get("/api/analytics/overview").get_json()["data"]
    assert ov["total_inspections"] == 1
    assert all(f.get("legal_reference") and f.get("source_url") for f in updated_detail["findings"])


@pytest.mark.mocked_ocr
def test_missing_paddleocr_via_api_returns_structured_422(client, monkeypatch):
    def unavailable(_):
        raise PaddleOCRError("OCR_ENGINE_UNAVAILABLE", "PaddleOCR could not load.")

    monkeypatch.setattr("app.services.ocr_service.paddle_engine.ensure_ready", unavailable)

    create_res = client.post(
        "/api/inspections",
        data={
            "category": "Packaged Food",
            "images": (make_label_image_bytes(), "pack.png"),
        },
        content_type="multipart/form-data",
    )
    ins_id = create_res.get_json()["data"]["inspection"]["id"]

    proc_res = client.post(f"/api/inspections/{ins_id}/process")
    assert proc_res.status_code == 422
    body = proc_res.get_json()
    assert body["success"] is False
    assert body["error"]["code"] == "OCR_ENGINE_UNAVAILABLE"
    assert body["error"]["details"]["inspection"]["processing_status"] == "OCR_ENGINE_UNAVAILABLE"


@pytest.mark.mocked_ocr
def test_async_inspection_processing_polling_and_idempotency(client, paddle_predictions):
    import time

    paddle_predictions(["NUTRICRUNCH OATS", "MRP: Rs. 99.00", "Net Weight: 400 g"],
                       ["Country of Origin: India", "PKD 11/2026"])
    img1 = make_label_image_bytes(
        lines=["NUTRICRUNCH OATS", "MRP: Rs. 99.00", "Net Weight: 400 g"],
        fmt="JPEG",
    )
    img2 = make_label_image_bytes(
        lines=["Country of Origin: India", "PKD 11/2026"],
        fmt="PNG",
    )
    create_res = client.post(
        "/api/inspections",
        data={
            "category": "Packaged Food",
            "product_name": "NutriCrunch Oats",
            "images": [(img1, "front.jpeg"), (img2, "back.png")],
        },
        content_type="multipart/form-data",
    )
    assert create_res.status_code == 201
    ins_id = create_res.get_json()["data"]["inspection"]["id"]

    start1 = client.post(f"/api/inspections/{ins_id}/process", json={"async": True})
    assert start1.status_code in (200, 202)

    # Duplicate trigger while in-flight or completed must remain idempotent
    start2 = client.post(f"/api/inspections/{ins_id}/process", json={"async": True})
    assert start2.status_code in (200, 202)

    deadline = time.monotonic() + 30.0
    final_status = None
    while time.monotonic() < deadline:
        st_res = client.get(f"/api/inspections/{ins_id}/status")
        assert st_res.status_code == 200
        st = st_res.get_json()["data"]
        if st["inspection_status"] in ("COMPLETED", "FAILED", "CANCELLED"):
            final_status = st
            break
        time.sleep(0.25)

    assert final_status is not None
    assert final_status["inspection_status"] == "COMPLETED"
    assert final_status["progress_pct"] == 100
    assert final_status["images_completed"] == 2
    assert final_status["total_images"] == 2


def test_stale_processing_job_recovery_and_cancel(client, app):
    from datetime import datetime, timedelta, timezone
    from app.models import db, Inspection

    create_res = client.post(
        "/api/inspections",
        data={
            "category": "Packaged Food",
            "images": (make_label_image_bytes(), "pack.png"),
        },
        content_type="multipart/form-data",
    )
    ins_id = create_res.get_json()["data"]["inspection"]["id"]

    with app.app_context():
        insp = db.session.get(Inspection, ins_id)
        insp.inspection_status = "PROCESSING"
        insp.processing_status = "RUNNING_OCR"
        insp.processing_stage = 2
        insp.created_at = datetime.now(timezone.utc) - timedelta(seconds=120)
        db.session.commit()

    st_res = client.get(f"/api/inspections/{ins_id}/status")
    assert st_res.status_code == 200
    st = st_res.get_json()["data"]
    assert st["inspection_status"] == "FAILED"
    assert st["processing_status"] == "STALE_JOB_RECOVERED"
    assert "Retry Inspection" in (st["error_message"] or "")

    cancel_res = client.post(f"/api/inspections/{ins_id}/cancel")
    assert cancel_res.status_code == 200
    assert cancel_res.get_json()["data"]["inspection_status"] == "CANCELLED"
