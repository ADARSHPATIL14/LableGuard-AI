import logging
import time
from datetime import datetime, timezone

from app.config.ocr_config import OCRConfig, get_ocr_config
from app.services.extraction_service import needs_ocr_retry
from app.services.image_preprocessing import (
    CorruptedImageError, load_and_validate_image, prepare_aligned_contrast, prepare_label_focus, prepare_ocr_variants,
    prepare_nutrition_row, resize_preserving_aspect,
)
from app.services.paddle_engine import PaddleOCRError, paddle_engine
from app.services.text_processing import combine_image_texts, merge_ocr_retry

logger = logging.getLogger(__name__)


def process_single_image(image_record, config: OCRConfig, *, trace=False) -> dict:
    started = time.monotonic()
    image_name = image_record.original_filename or "image"
    best = None
    variant = None
    error_code = None
    error = None
    passes = []
    focus_regions = []
    focus_retry_regions = []
    focus_kind = None

    def predict(name, pixels, **options):
        remaining = config.timeout_seconds - (time.monotonic() - started)
        if remaining <= 0:
            raise PaddleOCRError("OCR_TIMEOUT", "PaddleOCR timed out processing the image.")
        pass_started = time.monotonic()
        try:
            candidate = paddle_engine.predict(pixels, config, remaining, **options)
        except PaddleOCRError as exc:
            passes.append({"name": name, "error_code": exc.code,
                           "milliseconds": round((time.monotonic() - pass_started) * 1000)})
            raise
        passes.append({"name": name, "milliseconds": round((time.monotonic() - pass_started) * 1000),
                       "region_count": len(candidate.get("regions", []))})
        if trace:
            passes[-1].update({key: candidate.get(key) for key in
                               ("regions", "detections", "frame", "orientation", "text")})
        return candidate

    def translated_regions(prediction, left, top):
        regions = []
        for region in prediction["regions"]:
            x1, y1, x2, y2 = region["box"]
            regions.append({**region, "box": (x1 + left, y1 + top, x2 + left, y2 + top),
                            "polygon": [(x + left, y + top) for x, y in region["polygon"]]})
        return regions

    try:
        if config.geometry_retry:
            pixels = resize_preserving_aspect(load_and_validate_image(image_record.file_path),
                                              config.min_dimension_px, config.max_dimension_px)
            best = predict("color", pixels)
            variant = "color"
            focus = prepare_label_focus(pixels, best)
            if focus:
                focus_kind, crop, (left, top) = focus
                focused = predict(f"focused_{focus_kind}", crop, oriented=True)
                focus_regions = translated_regions(focused, left, top)
                if focus_kind == "nutrition" and config.timeout_seconds - (time.monotonic() - started) >= 10:
                    row_focus = prepare_nutrition_row(crop, focused["regions"])
                    if row_focus:
                        strip, (row_left, row_top) = row_focus
                        row = predict("focused_nutrition_row", strip, oriented=True)
                        focus_retry_regions = translated_regions(row, left + row_left, top + row_top)
            if needs_ocr_retry(best) and (not focus_regions or focus_kind != "nutrition"):
                retry = predict("aligned_contrast", prepare_aligned_contrast(pixels))
                best = merge_ocr_retry(best, retry)
                variant = "color_with_retry"
        else:
            variants = prepare_ocr_variants(
                image_record.file_path, config.min_dimension_px, config.max_dimension_px,
            )
            for name, pixels in variants:
                candidate = predict(name, pixels)
                if best is None or candidate["quality_score"] > best["quality_score"]:
                    best, variant = candidate, name
                if candidate["quality_score"] >= 18:
                    break
    except CorruptedImageError as exc:
        error_code, error = "CORRUPTED_IMAGE", str(exc)
    except PaddleOCRError as exc:
        error_code, error = exc.code, str(exc)
    except Exception as exc:
        logger.warning("OCR image preparation failed (%s)", type(exc).__name__)
        error_code, error = "OCR_PROCESSING_FAILED", "OCR could not process this image."

    text = best["text"] if best else ""
    ratio = best["confidence_ratio"] if best else 0.0
    alnum = best["alnum_count"] if best else 0
    if text and alnum >= 4 and best["quality_score"] >= 3:
        status = "success"
    elif error_code:
        status = "failed"
    else:
        status = "empty"
        error_code, error = "NO_MEANINGFUL_TEXT", "No recognizable label text was found."

    return {
        "image_id": image_record.id,
        "image_name": image_name,
        "filename": image_name,
        "status": status,
        "extracted_text": text,
        "text": text,
        "confidence": round(ratio * 100, 1),
        "confidence_ratio": round(ratio, 3),
        "processing_time_ms": round((time.monotonic() - started) * 1000),
        "processed_at": datetime.now(timezone.utc),
        "low_confidence_warning": ratio < 0.5,
        "variant": variant,
        "regions": best.get("regions", []) if best and config.geometry_retry else [],
        "frame": best.get("frame") if best else None,
        "orientation": best.get("orientation") if best else None,
        "focus_kind": focus_kind,
        "focus_regions": focus_regions,
        "focus_retry_regions": focus_retry_regions,
        "passes": passes,
        "alnum_count": alnum,
        "error_code": error_code,
        "error_message": f"{image_name}: {error}" if error else None,
    }


def extract_text_from_images(
    image_records: list,
    app_config: dict | None = None,
    on_image_done=None,
    should_cancel=None,
) -> dict:
    """Run the local OCR engine and preserve outcomes across multiple images."""
    config = get_ocr_config(app_config)
    per_image = []
    error_code = None
    error_message = None

    try:
        if not (should_cancel and should_cancel()):
            paddle_engine.ensure_ready(config)
        for index, image in enumerate(image_records, 1):
            if should_cancel and should_cancel():
                error_code = "PROCESSING_CANCELLED"
                error_message = "Inspection processing was cancelled by the user."
                break
            item = process_single_image(image, config)
            per_image.append(item)
            if on_image_done:
                on_image_done(index, len(image_records), item)
    except PaddleOCRError as exc:
        error_code, error_message = exc.code, str(exc)

    successful = [item for item in per_image if item["status"] == "success"]
    first_error = next((item for item in per_image if item["error_code"]), None)
    success = bool(successful) and error_code is None
    if not success and error_code is None:
        error_code = first_error["error_code"] if first_error else "NO_MEANINGFUL_TEXT"
        error_message = (
            first_error["error_message"] if first_error else "No recognizable label text was found."
        )
    failed = [item["image_name"] for item in per_image if item["status"] != "success"]
    warning = None
    if success and failed:
        warning = (
            f"Completed OCR on {len(successful)} of {len(image_records)} image(s). "
            f"Unreadable or failed images: {', '.join(failed)}."
        )
    ratio = (
        sum(item["confidence_ratio"] for item in successful) / len(successful) if successful else 0.0
    )

    return {
        "success": success,
        "overall_status": (
            "partial_failure" if success and failed else
            "success" if success else
            "cancelled" if error_code == "PROCESSING_CANCELLED" else "failed"
        ),
        "ocr_engine": "PaddleOCR",
        "combined_text": combine_image_texts(successful),
        "average_confidence": round(ratio * 100, 1),
        "average_confidence_ratio": round(ratio, 3),
        "low_confidence_warning": ratio < 0.5,
        "partial_warning": warning,
        "error_code": error_code,
        "error_message": error_message,
        "per_image": per_image,
    }
