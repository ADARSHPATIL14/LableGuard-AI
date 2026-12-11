import pytest

from app.tests.conftest import make_label_image_bytes


@pytest.mark.mocked_ocr
def test_pdf_report_generation_and_download(client, monkeypatch):
    monkeypatch.setattr(
        "app.services.inspection_service.extract_text_from_images",
        lambda imgs, **kwargs: {
            "success": True,
            "combined_text": "MRP Rs. 150.00 Net Wt 250 g Country of Origin: India",
            "average_confidence": 0.88,
            "per_image": [
                {
                    "image_id": imgs[0].id,
                    "filename": imgs[0].original_filename,
                    "text": "MRP Rs. 150.00 Net Wt 250 g",
                    "status": "success",
                    "confidence": 0.88,
                    "alnum_count": 40,
                }
            ],
        },
    )

    create_res = client.post(
        "/api/inspections",
        data={
            "category": "Packaged Food",
            "product_name": "Roasted Almonds",
            "images": (make_label_image_bytes(), "pack.png"),
        },
        content_type="multipart/form-data",
    )
    ins_id = create_res.get_json()["data"]["inspection"]["id"]
    assert client.post(f"/api/inspections/{ins_id}/process").status_code == 200

    gen_res = client.post(f"/api/reports/inspections/{ins_id}/generate")
    assert gen_res.status_code == 201
    report = gen_res.get_json()["data"]["report"]

    dl_res = client.get(report["download_url"])
    assert dl_res.status_code == 200
    assert dl_res.mimetype == "application/pdf"
    assert dl_res.data[:4] == b"%PDF"
