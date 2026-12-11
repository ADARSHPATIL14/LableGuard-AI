import threading
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from flask import current_app
from app.config.ocr_config import get_ocr_config
from app.models import db, Product, Inspection, Declaration
from app.services.image_service import save_inspection_images, delete_inspection_files, resolve_safe_image_path
from app.services.ocr_service import extract_text_from_images
from app.services.extraction_service import (
    extract_declarations,
    DECLARATION_LABELS,
    VALID_DECLARATION_STATUSES,
)
from app.services.compliance_service import evaluate_inspection
from app.services.food_analysis_service import food_analysis_for, save_food_analysis
from app.services.product_information import product_information
from app.utils.validators import MAX_INSPECTION_IMAGES, validate_category, validate_fields

ASSESSMENT_DISCLAIMER = (
    "LabelGuard AI is an inspection-assistance prototype, not an official government certification "
    "platform. Preliminary results must be verified against applicable regulations and complete physical product packaging."
)

STALE_JOB_TIMEOUT_SECONDS = 90
_PROCESS_BOOT_TIME = datetime.now(timezone.utc)
_JOB_LOCK = threading.RLock()
_ACTIVE_JOBS: dict[int, dict] = {}
_CANCELLED_JOBS: set[int] = set()


def inspection_job_active(inspection_id: int) -> bool:
    with _JOB_LOCK:
        return inspection_id in _ACTIVE_JOBS


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _is_job_cancelled(inspection_id: int) -> bool:
    with _JOB_LOCK:
        return inspection_id in _CANCELLED_JOBS


def _update_job_progress(inspection_id: int, **updates) -> None:
    with _JOB_LOCK:
        job = _ACTIVE_JOBS.get(inspection_id)
        if job is not None:
            job.update(updates)


def _cleanup_job(inspection_id: int) -> None:
    with _JOB_LOCK:
        _ACTIVE_JOBS.pop(inspection_id, None)
        _CANCELLED_JOBS.discard(inspection_id)


def _compute_progress_pct(inspection: Inspection, job: dict | None) -> int:
    if inspection.inspection_status == "COMPLETED":
        return 100
    if job and "progress_pct" in job:
        return max(10, min(95, int(job["progress_pct"])))
    stage_map = {
        0: 10,
        1: 15,
        2: 25,
        3: 70,
        4: 88,
        5: 95,
    }
    if inspection.processing_status == "RUNNING_OCR":
        return 25
    if inspection.processing_status == "EXTRACTING_DECLARATIONS":
        return 70
    if inspection.processing_status == "EVALUATING_COMPLIANCE":
        return 88
    return stage_map.get(int(inspection.processing_stage or 0), 15)


def get_inspection_status_payload(
    inspection: Inspection,
    recover_stale: bool = True,
) -> dict:
    """Return real-time status & progress metrics, recovering orphaned or timed-out jobs."""
    now = datetime.now(timezone.utc)
    with _JOB_LOCK:
        job = dict(_ACTIVE_JOBS[inspection.id]) if inspection.id in _ACTIVE_JOBS else None

    if recover_stale and inspection.inspection_status == "PROCESSING":
        if job is not None:
            started_at = _as_utc(job.get("updated_at") or job.get("started_at")) or now
            elapsed = (now - started_at).total_seconds()
            ocr_config = get_ocr_config(current_app.config)
            stale_after = max(
                STALE_JOB_TIMEOUT_SECONDS,
                ocr_config.startup_timeout_seconds + ocr_config.timeout_seconds + 15,
            )
            if elapsed > stale_after:
                with _JOB_LOCK:
                    _CANCELLED_JOBS.add(inspection.id)
                inspection.inspection_status = "FAILED"
                inspection.processing_status = "TIMEOUT_RECOVERY"
                inspection.error_message = (
                    "Inspection processing stopped reporting progress. "
                    "Click Retry Inspection to run again."
                )
                db.session.commit()
                job = None
        else:
            created_utc = _as_utc(inspection.created_at) or now
            age_seconds = (now - created_utc).total_seconds()
            if age_seconds > STALE_JOB_TIMEOUT_SECONDS or created_utc < _PROCESS_BOOT_TIME:
                inspection.inspection_status = "FAILED"
                inspection.processing_status = "STALE_JOB_RECOVERED"
                inspection.error_message = (
                    "Previous inspection processing was interrupted before completion. "
                    "Click Retry Inspection to run again."
                )
                db.session.commit()

    total_images = (
        int(job["total_images"])
        if job and "total_images" in job
        else int(inspection.image_count or len(inspection.images or []))
    )
    if job and "images_completed" in job:
        images_completed = int(job["images_completed"])
    elif inspection.inspection_status == "COMPLETED":
        images_completed = total_images
    else:
        images_completed = sum(
            1
            for img in (inspection.images or [])
            if str(img.ocr_status or "").upper() in ("SUCCESS", "FAILED")
        )

    started_at = _as_utc(job.get("started_at")) if job else _as_utc(inspection.created_at)
    elapsed_seconds = (
        round(max(0.0, (now - started_at).total_seconds()), 1) if started_at else 0.0
    )

    default_detail = {
        "IMAGES_STORED": "Images stored and queued for OCR.",
        "RUNNING_OCR": (
            f"Processed {images_completed} of {total_images} images..."
            if total_images > 0 and images_completed > 0
            else f"Running PaddleOCR across {total_images} image(s)..."
        ),
        "EXTRACTING_DECLARATIONS": "Reading product details and ingredients from the label...",
        "EVALUATING_COMPLIANCE": "Evaluating Legal Metrology compliance rules...",
        "COMPLETED": "Inspection completed.",
        "CANCELLED": "Inspection cancelled by user.",
    }.get(
        inspection.processing_status,
        inspection.error_message or "Preparing inspection...",
    )
    processing_detail = (job.get("processing_detail") if job else None) or default_detail

    return {
        "id": inspection.id,
        "inspection_number": inspection.inspection_number,
        "inspection_status": inspection.inspection_status,
        "processing_status": inspection.processing_status,
        "processing_stage": inspection.processing_stage,
        "overall_result": inspection.overall_result,
        "error_message": inspection.error_message,
        "images_completed": images_completed,
        "total_images": total_images,
        "processing_detail": processing_detail,
        "progress_pct": _compute_progress_pct(inspection, job),
        "elapsed_seconds": elapsed_seconds,
    }


def _generate_inspection_number() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    suffix = uuid.uuid4().hex[:6].upper()
    return f"INS-{stamp}-{suffix}"


def _find_or_create_product(
    user_id: int,
    product_name: str,
    brand_name: str,
    category: str,
    manufacturer: str,
    product_id: int | None = None,
) -> Product | None:
    if product_id:
        existing = Product.query.filter_by(id=product_id, user_id=user_id).first()
        if existing:
            return existing

    clean_name = (product_name or "").strip()
    if not clean_name:
        clean_name = f"{category} Inspection Item"

    existing_by_name = Product.query.filter_by(
        user_id=user_id, product_name=clean_name, category=category
    ).first()
    if existing_by_name:
        if brand_name and not existing_by_name.brand_name:
            existing_by_name.brand_name = brand_name
        if manufacturer and not existing_by_name.manufacturer:
            existing_by_name.manufacturer = manufacturer
        return existing_by_name

    product = Product(
        user_id=user_id,
        product_name=clean_name,
        brand_name=(brand_name or "").strip(),
        category=category,
        manufacturer=(manufacturer or "").strip(),
        sku=f"SKU-{uuid.uuid4().hex[:6].upper()}",
    )
    db.session.add(product)
    db.session.flush()
    return product


def create_inspection_with_images(
    user_id: int,
    form_data: dict,
    files: list,
    upload_folder: str,
    max_bytes: int,
):
    validate_fields(form_data, {
        "category": 80, "product_category": 80, "product_name": 180, "productName": 180,
        "brand": 120, "brand_name": 120, "manufacturer": 200,
    })
    category = (form_data.get("category") or form_data.get("product_category") or "").strip()
    if not validate_category(category):
        return None, "Please select a valid product category.", 400

    product_name = (form_data.get("product_name") or form_data.get("productName") or "").strip()
    brand_name = (form_data.get("brand") or form_data.get("brand_name") or "").strip()
    manufacturer = (form_data.get("manufacturer") or "").strip()
    raw_product_id = form_data.get("product_id")

    product_id = None
    if raw_product_id:
        try:
            if type(raw_product_id) not in (str, int):
                raise ValueError
            product_id = int(raw_product_id)
            if not 0 < product_id <= 2147483647:
                raise ValueError
        except (TypeError, ValueError, OverflowError):
            return None, "Invalid product reference.", 400
        product = Product.query.filter_by(id=product_id, user_id=user_id).first()
        if product is None:
            return None, "Select an existing workspace product.", 400
        if product.category != category:
            product_id = None

    if not files:
        return None, "Please upload at least one JPG, JPEG, or PNG packaging image.", 400
    if len(files) > MAX_INSPECTION_IMAGES:
        return None, f"Upload at most {MAX_INSPECTION_IMAGES} images per inspection.", 400

    product = _find_or_create_product(
        user_id=user_id,
        product_name=product_name,
        brand_name=brand_name,
        category=category,
        manufacturer=manufacturer,
        product_id=product_id,
    )

    inspection = Inspection(
        user_id=user_id,
        product_id=product.id if product else None,
        inspection_number=_generate_inspection_number(),
        product_name=product_name or product.product_name,
        brand_name=brand_name,
        manufacturer=manufacturer,
        product_category=category,
        inspection_status="UPLOADED",
        overall_result="NOT_ASSESSED",
        processing_status="IMAGES_STORED",
        processing_stage=1,
        image_count=len(files),
    )
    db.session.add(inspection)
    db.session.flush()

    saved_images, img_err = save_inspection_images(
        inspection_id=inspection.id,
        file_storages=files,
        upload_root=upload_folder,
        max_bytes=max_bytes,
    )
    if img_err:
        db.session.rollback()
        return None, img_err, 400

    inspection.image_count = len(saved_images)
    try:
        db.session.commit()
    except Exception:
        delete_inspection_files(saved_images, upload_folder)
        db.session.rollback()
        raise
    return inspection, None, 201


def _store_ocr_results(inspection, result):
    by_image = {item["image_id"]: item for item in result.get("per_image", [])}
    for image in inspection.images:
        item = by_image.get(image.id, {})
        image.ocr_status = ("INVALID" if item.get("error_code") == "CORRUPTED_IMAGE"
                            else str(item.get("status", "failed")).upper() if item else "PENDING")
        image.ocr_text = item.get("extracted_text") or item.get("text") or ""
        image.ocr_confidence = item.get("confidence_ratio", item.get("confidence", 0.0)) if item else None
        image.processing_time_ms = item.get("processing_time_ms")
        image.processed_at = (item.get("processed_at") or datetime.now(timezone.utc)) if item else None
        image.error_message = item.get("error_message")
    inspection.extracted_text = result.get("combined_text", "")
    inspection.confidence_score = result.get("average_confidence_ratio", result.get("average_confidence", 0.0))


def process_inspection_pipeline(
    inspection: Inspection,
    app_config: dict,
    force: bool = False,
    job_reserved: bool = False,
):
    """Execute OCR -> Declaration Extraction -> Compliance Evaluation."""
    inspection_id = inspection.id
    if inspection.inspection_status == "COMPLETED" and not force:
        return inspection, None, 200

    with _JOB_LOCK:
        existing_job = _ACTIVE_JOBS.get(inspection_id)
        if existing_job is not None and not job_reserved:
            return inspection, None, 202
        if existing_job is None:
            _ACTIVE_JOBS[inspection_id] = {
                "started_at": datetime.now(timezone.utc),
                "images_completed": 0,
                "total_images": len(inspection.images or []),
                "processing_detail": f"Preparing OCR for {len(inspection.images or [])} image(s)...",
                "progress_pct": 20,
            }
            _CANCELLED_JOBS.discard(inspection_id)

    try:
        if _is_job_cancelled(inspection_id):
            return inspection, "Inspection processing was cancelled.", 409
        has_saved_ocr = bool(inspection.extracted_text)
        inspection.inspection_status = "PROCESSING"
        inspection.processing_status = "RUNNING_OCR"
        inspection.processing_stage = 2
        inspection.error_message = None
        inspection.completed_at = None
        if not has_saved_ocr:
            inspection.overall_result = "NOT_ASSESSED"
        db.session.commit()

        def _on_image_done(completed_idx: int, total: int, _item: dict) -> None:
            pct = 20 + int((completed_idx / max(1, total)) * 40)
            _update_job_progress(
                inspection_id,
                images_completed=completed_idx,
                updated_at=datetime.now(timezone.utc),
                total_images=total,
                progress_pct=pct,
                processing_detail=f"Processed image {completed_idx} of {total} via PaddleOCR...",
            )

        images = [
            SimpleNamespace(id=image.id, original_filename=image.original_filename,
                            file_path=resolve_safe_image_path(image, app_config["UPLOAD_FOLDER"]))
            for image in inspection.images
        ]
        ocr_res = extract_text_from_images(
            images,
            app_config=app_config,
            on_image_done=_on_image_done,
            should_cancel=lambda: _is_job_cancelled(inspection_id),
        )

        if not has_saved_ocr:
            _store_ocr_results(inspection, ocr_res)

        if _is_job_cancelled(inspection_id) or ocr_res.get("error_code") in (
            "OCR_CANCELLED",
            "PROCESSING_CANCELLED",
        ):
            inspection.inspection_status = "CANCELLED"
            inspection.processing_status = "CANCELLED"
            inspection.error_message = "Inspection cancelled by user."
            db.session.commit()
            return inspection, inspection.error_message, 409

        if not ocr_res.get("success"):
            inspection.inspection_status = "FAILED"
            inspection.processing_status = ocr_res.get("error_code", "OCR_FAILED")
            inspection.error_message = ocr_res.get("error_message")
            db.session.commit()
            return inspection, ocr_res.get("error_message"), 422

        if ocr_res.get("partial_warning"):
            inspection.error_message = ocr_res.get("partial_warning")

        inspection.processing_status = "EXTRACTING_DECLARATIONS"
        inspection.processing_stage = 3
        _update_job_progress(
            inspection_id,
            progress_pct=70,
            updated_at=datetime.now(timezone.utc),
            processing_detail="Structuring product declarations from extracted OCR text...",
        )
        db.session.commit()

        extraction_out = extract_declarations(
            ocr_text=ocr_res["combined_text"],
            per_image_ocr=ocr_res["per_image"],
            metadata={
                "product_name": inspection.product_name,
                "brand_name": inspection.brand_name,
                "manufacturer": inspection.manufacturer,
            },
            gemini_api_key=app_config.get("GEMINI_API_KEY"),
            gemini_model=app_config.get("GEMINI_MODEL"),
        )

        if _is_job_cancelled(inspection_id):
            inspection.inspection_status = "CANCELLED"
            inspection.processing_status = "CANCELLED"
            inspection.error_message = "Inspection cancelled by user."
            db.session.commit()
            return inspection, inspection.error_message, 409

        existing = {d.declaration_key: d for d in inspection.declarations}
        extracted_map = extraction_out["declarations"]

        for key, label in DECLARATION_LABELS.items():
            item = extracted_map.get(key)
            if not item:
                continue
            dec = existing.get(key)
            if dec is None:
                dec = Declaration(inspection=inspection, declaration_key=key, declaration_name=label)
                db.session.add(dec)
            if not dec.manually_corrected:
                dec.extracted_value = item["value"]
                dec.extraction_confidence = item["confidence"]
                dec.extraction_source = item["source"]
                dec.verification_status = item["status"]
                dec.evidence_text = item["evidence"]
                dec.source_image_id = item["source_image_id"]

        # Backfill product/inspection display fields if user left optional metadata blank
        if (inspection.product and inspection.product.product_name.endswith("Inspection Item")
                and extracted_map.get("product_name", {}).get("status") == "DETECTED"):
            cand_name = extracted_map.get("product_name", {}).get("value", "")
            if cand_name:
                inspection.product_name = cand_name[:180]
                inspection.product.product_name = cand_name[:180]
        if not inspection.manufacturer and extracted_map.get("manufacturer", {}).get("status") == "DETECTED":
            cand_mfg = extracted_map.get("manufacturer", {}).get("value", "")
            if cand_mfg:
                inspection.manufacturer = cand_mfg[:200]
                if inspection.product and not inspection.product.manufacturer:
                    inspection.product.manufacturer = cand_mfg[:200]

        if has_saved_ocr:
            _store_ocr_results(inspection, ocr_res)
        save_food_analysis(inspection, ocr_res["per_image"], app_config)
        inspection.processing_status = "EVALUATING_COMPLIANCE"
        inspection.processing_stage = 4
        _update_job_progress(
            inspection_id,
            progress_pct=88,
            updated_at=datetime.now(timezone.utc),
            processing_detail="Evaluating Legal Metrology compliance rules...",
        )
        evaluate_inspection(inspection.id, commit=False)

        if _is_job_cancelled(inspection_id):
            db.session.rollback()
            inspection.inspection_status = "CANCELLED"
            inspection.processing_status = "CANCELLED"
            inspection.error_message = "Inspection cancelled by user."
            db.session.commit()
            return inspection, inspection.error_message, 409

        inspection.processing_status = "COMPLETED"
        inspection.processing_stage = 5
        _update_job_progress(
            inspection_id,
            progress_pct=100,
            processing_detail="Inspection completed.",
        )
        db.session.commit()
        return inspection, None, 200
    except Exception as exc:
        current_app.logger.error("Inspection %s failed (%s)", inspection_id, type(exc).__name__)
        db.session.rollback()
        if _is_job_cancelled(inspection_id):
            inspection.inspection_status = "CANCELLED"
            inspection.processing_status = "CANCELLED"
            inspection.error_message = "Inspection cancelled by user."
            db.session.commit()
            return inspection, inspection.error_message, 409
        inspection.inspection_status = "FAILED"
        inspection.processing_status = "PROCESSING_ERROR"
        inspection.error_message = "An unexpected error occurred while processing the label."
        db.session.commit()
        return inspection, inspection.error_message, 500
    finally:
        _cleanup_job(inspection_id)


def start_async_processing(
    inspection: Inspection,
    app,
    force: bool = False,
) -> tuple[dict, int]:
    """Start inspection processing in a background daemon thread with idempotency."""
    status_payload = get_inspection_status_payload(inspection, recover_stale=True)

    if inspection.inspection_status == "COMPLETED" and not force:
        return status_payload, 200

    already_active = False
    with _JOB_LOCK:
        if inspection.id in _ACTIVE_JOBS:
            already_active = True
        elif inspection.inspection_status == "PROCESSING" and not force:
            already_active = True
        else:
            _CANCELLED_JOBS.discard(inspection.id)
            total_images = len(inspection.images or [])
            _ACTIVE_JOBS[inspection.id] = {
                "started_at": datetime.now(timezone.utc),
                "images_completed": 0,
                "total_images": total_images,
                "processing_detail": f"Running PaddleOCR across {total_images} image(s)...",
                "progress_pct": 20,
            }

    if already_active:
        return get_inspection_status_payload(inspection, recover_stale=False), 202

    inspection.inspection_status = "PROCESSING"
    inspection.processing_status = "RUNNING_OCR"
    inspection.processing_stage = 2
    inspection.error_message = None
    inspection.completed_at = None
    inspection_id = inspection.id

    def _worker():
        with app.app_context():
            try:
                insp = db.session.get(Inspection, inspection_id)
                if insp is None:
                    return
                process_inspection_pipeline(insp, app.config, force=force, job_reserved=True)
            finally:
                _cleanup_job(inspection_id)
                db.session.remove()

    worker = threading.Thread(
        target=_worker,
        name=f"inspection-worker-{inspection_id}",
        daemon=True,
    )
    try:
        db.session.commit()
        worker.start()
    except Exception:
        _cleanup_job(inspection_id)
        raise

    return get_inspection_status_payload(inspection, recover_stale=False), 202


def cancel_inspection_processing(inspection: Inspection) -> dict:
    """Cancel an active or pending inspection job safely."""
    if inspection.inspection_status == "COMPLETED":
        return get_inspection_status_payload(inspection, recover_stale=False)

    with _JOB_LOCK:
        if inspection.id in _ACTIVE_JOBS:
            _CANCELLED_JOBS.add(inspection.id)

    inspection.inspection_status = "CANCELLED"
    inspection.processing_status = "CANCELLED"
    inspection.error_message = "Inspection cancelled by user."
    db.session.commit()
    return get_inspection_status_payload(inspection, recover_stale=False)


def serialize_inspection_detail(inspection: Inspection) -> dict:
    declarations = [d.to_dict() for d in inspection.declarations]
    findings = [f.to_dict() for f in inspection.findings]
    images = [img.to_dict() for img in inspection.images]

    detected_count = sum(1 for d in inspection.declarations if d.verification_status == "DETECTED")
    review_count = sum(
        1
        for d in inspection.declarations
        if d.verification_status in ("NEEDS_MANUAL_REVIEW", "UNREADABLE", "NOT_VERIFIED")
    )
    missing_count = sum(
        1 for d in inspection.declarations if d.verification_status == "NOT_DETECTED"
    )
    summary_payload = inspection.to_summary_dict()
    total_imgs = len(images)
    succeeded_imgs = sum(1 for img in images if img.get("ocr_status") == "SUCCESS")
    failed_imgs = sum(1 for img in images if img.get("ocr_status") in ("FAILED", "EMPTY", "INVALID"))
    avg_conf_pct = (
        round(inspection.confidence_score * 100, 1)
        if inspection.confidence_score is not None
        else 0.0
    )
    summary_payload.update(
        {
            "extracted_text": inspection.extracted_text or "",
            "error_message": inspection.error_message,
            "ocr_status": (
                "OCR_PARTIAL" if succeeded_imgs and failed_imgs else
                "OCR_SUCCESS" if succeeded_imgs else
                "OCR_FAILED" if inspection.inspection_status == "FAILED" else "PENDING"
            ),
            "ocr_summary": {
                "total_images": total_imgs,
                "succeeded_images": succeeded_imgs,
                "failed_or_empty_images": failed_imgs,
                "average_confidence": avg_conf_pct,
                "low_confidence_warning": avg_conf_pct > 0 and avg_conf_pct < 50.0,
            },
            "summary": {
                "detected": detected_count,
                "manual_review": review_count,
                "not_detected": missing_count,
                "potential_issues": summary_payload["issue_count"],
            },
            "images": images,
            "declarations": declarations,
            "product_information": product_information(declarations),
            "food_analysis": food_analysis_for(inspection, current_app.config),
            "findings": findings,
            "reports": [r.to_dict() for r in inspection.reports],
            "disclaimer": ASSESSMENT_DISCLAIMER,
        }
    )
    return summary_payload


def correct_declaration_and_reevaluate(
    inspection: Inspection, declaration_id: int, data: dict
):
    declaration = Declaration.query.filter_by(
        id=declaration_id, inspection_id=inspection.id
    ).first()
    if not declaration:
        return None, "Declaration not found for this inspection.", 404

    corrected_val = (
        data.get("corrected_value")
        if "corrected_value" in data
        else data.get("extractedValue", declaration.effective_value)
    )
    next_status = (
        data.get("verification_status")
        or data.get("status")
        or declaration.verification_status
    ).upper()

    if next_status not in VALID_DECLARATION_STATUSES:
        return None, f"Invalid declaration status '{next_status}'.", 400

    declaration.corrected_value = (corrected_val or "").strip()
    declaration.verification_status = next_status
    declaration.manually_corrected = True
    declaration.correction_note = (data.get("note") or data.get("correction_note") or "").strip()
    evaluate_inspection(inspection.id)
    return serialize_inspection_detail(inspection), None, 200


def delete_inspection_record(inspection: Inspection, upload_folder: str):
    images = list(inspection.images)
    db.session.delete(inspection)
    db.session.commit()
    delete_inspection_files(images, upload_folder)
