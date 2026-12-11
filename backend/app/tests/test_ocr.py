import sys
from pathlib import Path
from types import SimpleNamespace

from PIL import Image
import pytest

from app.config import BACKEND_DIR
from app.config.ocr_config import OCRConfig, get_ocr_config
from app.services.extraction_service import extract_declarations
from app.services.image_preprocessing import prepare_ocr_variants
from app.services.ocr_service import extract_text_from_images, process_single_image
from app.services.paddle_engine import PaddleEngine, PaddleOCRError, _create_predictor, _worker
from app.services.text_processing import clean_ocr_text, merge_ocr_retry, parse_paddle_prediction
from ocr_benchmark import edit_distance, load_cases, normalize_field
from app.tests.conftest import make_label_image_bytes


def test_opencv_preprocessing_supplies_bgr_variants(tmp_path):
    img_path = tmp_path / "label.png"
    img_path.write_bytes(make_label_image_bytes().getvalue())
    variants = prepare_ocr_variants(img_path)
    assert [name for name, _ in variants] == ["color", "clahe"]
    assert all(image.shape[2] == 3 for _, image in variants)


def test_paddle_lines_and_confidence():
    result = parse_paddle_prediction({
        "rec_texts": ["MRP:", "\u20b9120.00", "Net Weight:", "500 g"],
        "rec_scores": [0.8, 0.8, 0.9, 0.9],
        "rec_boxes": [[0, 1, 45, 22], [50, 2, 110, 21], [0, 45, 100, 65], [109, 45, 150, 65]],
    })
    assert result["text"] == "MRP: \u20b9120.00\nNet Weight: 500 g"
    assert 0.8 < result["confidence_ratio"] < 0.9
    assert clean_ocr_text("  MRP:   Rs. 120.00 \r\n | \r\nNet Weight: 500 g") == "MRP: Rs. 120.00\nNet Weight: 500 g"


def test_paddle_config_preserves_existing_english_setting():
    config = get_ocr_config({
        "OCR_LANGUAGE": "eng", "PADDLE_OCR_DEVICE": "cpu",
        "PADDLE_PDX_CACHE_HOME": "instance/paddlex-local",
        "PADDLE_OCR_DETECTION_MODEL_DIR": "instance/models/det",
    })
    assert config.language == "en"
    assert config.device == "cpu"
    assert Path(config.model_cache_dir) == BACKEND_DIR / "instance/paddlex-local"
    assert Path(config.detection_model_dir) == BACKEND_DIR / "instance/models/det"


def test_default_pipeline_ignores_legacy_preview_flag(monkeypatch):
    monkeypatch.delenv("OCR_TIMEOUT_SECONDS", raising=False)
    monkeypatch.setenv("LABELGUARD_OCR_GEOMETRY_RETRY", "0")
    config = get_ocr_config({"LABELGUARD_OCR_GEOMETRY_RETRY": False})
    assert config.geometry_retry is True
    assert config.timeout_seconds == 75
    assert get_ocr_config({"OCR_TIMEOUT_SECONDS": 45}).timeout_seconds == 45


@pytest.mark.mocked_ocr
def test_paddle_uses_explicit_mobile_models_for_english(monkeypatch, tmp_path):
    monkeypatch.setenv("PADDLE_PDX_CACHE_HOME", str(tmp_path))
    monkeypatch.setitem(sys.modules, "paddle", SimpleNamespace(__version__="3.3.1"))
    monkeypatch.setitem(sys.modules, "paddleocr", SimpleNamespace(PaddleOCR=dict))
    opts = _create_predictor(get_ocr_config({
        "PADDLE_OCR_DETECTION_MODEL_DIR": str(tmp_path / "det"),
        "PADDLE_OCR_RECOGNITION_MODEL_DIR": str(tmp_path / "rec"),
    }))
    assert opts["text_detection_model_name"] == "PP-OCRv5_mobile_det"
    assert opts["text_recognition_model_name"] == "en_PP-OCRv5_mobile_rec"
    assert opts["text_recognition_model_dir"] == str(tmp_path / "rec")
    assert opts["use_doc_orientation_classify"] is True
    assert "lang" not in opts
    language_opts = _create_predictor(get_ocr_config({"OCR_LANGUAGE": "hi"}))
    assert language_opts["lang"] == "hi"


@pytest.mark.mocked_ocr
@pytest.mark.parametrize(("failure", "expected_code"), [
    (PermissionError(13, "Access denied", "private/inference.yml"), "OCR_MODEL_ACCESS_DENIED"),
    (FileNotFoundError(2, "Missing", "private/inference.yml"), "OCR_MODEL_LOAD_FAILED"),
])
def test_worker_logs_model_failure_without_exposing_the_path(monkeypatch, caplog, failure, expected_code):
    from multiprocessing import Pipe

    def fail(_):
        raise failure

    monkeypatch.setattr("app.services.paddle_engine._create_predictor", fail)
    parent, child = Pipe()
    with parent:
        _worker(child, OCRConfig())
        result, (code, message) = parent.recv()
    assert result == "error"
    assert code == expected_code
    assert "private" not in message
    assert "private/inference.yml" in caplog.text
    assert "Traceback" in caplog.text


@pytest.mark.mocked_ocr
def test_empty_ocr_and_partial_failure(tmp_path, paddle_predictions):
    blank_path = tmp_path / "blank.png"
    Image.new("RGB", (600, 400), (255, 255, 255)).save(blank_path)
    good_path = tmp_path / "good.jpeg"
    good_path.write_bytes(make_label_image_bytes(fmt="JPEG").getvalue())
    bad_path = tmp_path / "corrupt.jpeg"
    bad_path.write_bytes(b"not-valid-jpeg-bytes")

    def record(index, path):
        return SimpleNamespace(id=index, file_path=path, original_filename=path.name)

    paddle_predictions([], [])
    blank = extract_text_from_images([record(1, blank_path)])
    assert blank["success"] is False
    assert blank["error_code"] == "NO_MEANINGFUL_TEXT"
    assert blank["per_image"][0]["status"] == "empty"

    paddle_predictions(["Net Weight: 500 g", "Country of Origin: India"])
    progress = []
    partial = extract_text_from_images(
        [record(2, good_path), record(3, bad_path)],
        on_image_done=lambda index, total, item: progress.append((index, total, item["status"])),
    )
    assert partial["ocr_engine"] == "PaddleOCR"
    assert partial["overall_status"] == "partial_failure"
    assert partial["per_image"][1]["error_code"] == "CORRUPTED_IMAGE"
    assert "500 g" in partial["combined_text"]
    assert progress == [(1, 2, "success"), (2, 2, "failed")]

    cancelled = extract_text_from_images([record(4, good_path)], should_cancel=lambda: True)
    assert cancelled["success"] is False
    assert cancelled["error_code"] == "PROCESSING_CANCELLED"


@pytest.mark.mocked_ocr
def test_inference_timeout_recycles_worker(monkeypatch):
    engine = PaddleEngine()
    stopped = []
    engine._connection = SimpleNamespace(poll=lambda _: False)
    monkeypatch.setattr(engine, "_stop", lambda: stopped.append(True))
    with pytest.raises(PaddleOCRError, match="timed out") as failure:
        engine._receive(OCRConfig().timeout_seconds)
    assert failure.value.code == "OCR_TIMEOUT"
    assert stopped == [True]


def test_positioned_quantity_uses_value_from_same_panel_before_heading():
    prediction = parse_paddle_prediction({
        "rec_texts": ["100 g", "840g", "NET QUANTITY:"],
        "rec_scores": [0.99, 0.93, 0.99],
        "rec_boxes": [[60, 500, 112, 530], [659, 1130, 735, 1197], [359, 1173, 612, 1293]],
        "rec_polys": [
            [[60, 500], [112, 500], [112, 530], [60, 530]],
            [[659, 1140], [729, 1130], [735, 1187], [665, 1197]],
            [[359, 1250], [595, 1173], [612, 1216], [376, 1293]],
        ],
    })
    image = {"image_id": 12, **prediction}
    quantity = extract_declarations(prediction["text"], [image], {})["declarations"]["net_quantity"]
    assert quantity["value"] == "840g"
    assert quantity["evidence"] == "NET QUANTITY:\n840g"
    assert quantity["source_image_id"] == 12
    assert quantity["status"] == "DETECTED"


def test_conflicting_prices_and_quantities_remain_in_review():
    def prediction(price, quantity):
        return {
            **parse_paddle_prediction({
                "rec_texts": ["MRP:", price, "Net Wt:", quantity],
                "rec_scores": [0.9] * 4,
                "rec_boxes": [[10, 10, 60, 30], [65, 10, 150, 30],
                              [10, 50, 60, 70], [65, 50, 150, 70]],
            }),
            "orientation": 0, "frame": (100, 200),
        }

    primary = prediction("180.00", "840g")
    contrast = prediction("190.00", "8409")
    merged = merge_ocr_retry(primary, contrast)
    assert merged["text"] == primary["text"]
    assert merge_ocr_retry(primary, {**contrast, "orientation": 180}) == primary
    fields = extract_declarations(merged["text"], [{"image_id": 3, **merged}], {})["declarations"]
    for key, value in (("mrp", ""), ("net_quantity", "840g")):
        assert fields[key]["value"] == value
        assert fields[key]["status"] == "NEEDS_MANUAL_REVIEW"
        assert fields[key]["source_image_id"] == 3


def test_default_pipeline_preserves_color_on_retry_timeout(tmp_path, monkeypatch):
    photo = tmp_path / "label.png"
    photo.write_bytes(make_label_image_bytes().getvalue())
    record = SimpleNamespace(id=1, original_filename=photo.name, file_path=photo)
    budgets = []

    def predict(_pixels, _config, budget):
        budgets.append(budget)
        if len(budgets) == 2:
            raise PaddleOCRError("OCR_TIMEOUT", "PaddleOCR timed out processing the image.")
        return parse_paddle_prediction({"rec_texts": ["NET QUANTITY:", "180,00"], "rec_scores": [0.95, 0.94]})

    monkeypatch.setattr("app.services.ocr_service.paddle_engine.predict", predict)
    outcome = process_single_image(record, get_ocr_config({"OCR_TIMEOUT_SECONDS": 75}))
    assert outcome["status"] == "success"
    assert outcome["variant"] == "color"
    assert outcome["text"] == "NET QUANTITY:\n180,00"
    assert outcome["error_code"] == "OCR_TIMEOUT"
    assert 0 < budgets[1] < budgets[0] <= 75
    assert [item["name"] for item in outcome["passes"]] == ["color", "aligned_contrast"]


def test_benchmark_preserves_meaningful_characters_and_rejects_split_leakage(tmp_path):
    assert edit_distance("180.00", "180,00") == 1
    assert normalize_field("mrp", "₹180.00") != normalize_field("mrp", "180,00")
    assert normalize_field("net_quantity", "840 g") == normalize_field("net_quantity", "840g")
    (tmp_path / "photo.jpg").write_bytes(b"first photo")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        '{"photos":[{"sku":"same","split":"development","image":"photo.jpg"},'
        '{"sku":"same","split":"heldout","image":"second.jpg"}]}',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="appears in both splits"):
        load_cases(manifest)


def test_local_regex_extraction_without_gemini():
    sample_ocr = (
        "SuryaBake Biscuits\n"
        "MRP ₹120.00 (Incl. of all taxes)\n"
        "Net Qty: 500 g\n"
        "Mfg. By: ABC Industries Pvt Ltd, Pune\n"
        "Consumer Care: 1800-111-0148 care@suryabake.in\n"
        "Country of Origin: India\n"
        "PKD 10/2026 Best Before: 9 months\n"
    )
    out = extract_declarations(
        ocr_text=sample_ocr,
        per_image_ocr=[{"image_id": 1, "extracted_text": sample_ocr}],
        metadata={"product_name": "SuryaBake Biscuits"},
        gemini_api_key=None,
    )
    decls = out["declarations"]
    assert out["extraction_mode"] == "local_regex"
    assert decls["mrp"]["value"] == "₹120.00"
    assert decls["net_quantity"]["value"] == "500 g"
    assert decls["country_of_origin"]["value"] == "India"
    assert decls["consumer_care"]["status"] == "DETECTED"


def test_gemini_api_failure_falls_back_to_local_regex(monkeypatch):
    from google import genai

    class InvalidKeyClient:
        def __init__(self, **kwargs):
            assert kwargs["api_key"] == "test-invalid-key"
            assert kwargs["http_options"].timeout == 12000

        def __enter__(self):
            self.models = self
            return self

        def __exit__(self, *args):
            pass

        def generate_content(self, **kwargs):
            raise PermissionError("Rejected credential: test-invalid-key")

    monkeypatch.setattr(genai, "Client", InvalidKeyClient)
    sample_ocr = "MRP Rs. 120.00\nNet Weight: 500 g\nCountry of Origin: India"
    fake_key = "test-invalid-key"
    out = extract_declarations(
        ocr_text=sample_ocr,
        per_image_ocr=[{"image_id": 1, "extracted_text": sample_ocr}],
        metadata={"product_name": "Fallback Test"},
        gemini_api_key=fake_key,
        gemini_model="gemini-3.5-flash-lite",
    )
    assert out["extraction_mode"] == "local_regex"
    assert out["declarations"]["mrp"]["value"] == "₹120.00"
    assert out["fallback_note"]
    assert fake_key not in (out.get("fallback_note") or "")


