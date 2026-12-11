from datetime import datetime, timezone

from flask import Blueprint, request, current_app, send_file
from sqlalchemy import or_
from app.models import Inspection, InspectionImage
from app.services.inspection_service import (
    create_inspection_with_images,
    process_inspection_pipeline,
    start_async_processing,
    cancel_inspection_processing,
    get_inspection_status_payload,
    serialize_inspection_detail,
    correct_declaration_and_reevaluate,
    delete_inspection_record,
    inspection_job_active,
)
from app.services.compliance_service import evaluate_inspection
from app.services.image_service import resolve_safe_image_path
from app.utils.response import api_success, api_error
from app.utils.decorators import current_user_id
from app.utils.validators import json_fields

inspections_bp = Blueprint("inspections", __name__, url_prefix="/api/inspections")


@inspections_bp.post("")
def create_inspection():
    uid = current_user_id()
    files = request.files.getlist("images") or request.files.getlist("files")
    form_data = request.form.to_dict() if request.form else json_fields()

    inspection, err, status = create_inspection_with_images(
        user_id=uid,
        form_data=form_data,
        files=files,
        upload_folder=current_app.config["UPLOAD_FOLDER"],
        max_bytes=current_app.config["MAX_CONTENT_LENGTH"],
    )
    if err:
        return api_error(err, status_code=status, code="INSPECTION_CREATE_FAILED")

    return api_success(
        {"inspection": serialize_inspection_detail(inspection)},
        message="Inspection created and images uploaded.",
        status_code=201,
    )


@inspections_bp.get("")
def list_inspections():
    uid = current_user_id()
    search = (request.args.get("search") or "").strip()
    category = (request.args.get("category") or "").strip()
    status_filter = (request.args.get("status") or "").strip()
    month_filter = (request.args.get("month") or "").strip()
    sort_dir = (request.args.get("sort") or "desc").lower()
    page = max(1, request.args.get("page", default=1, type=int))
    per_page = min(50, max(1, request.args.get("per_page", default=10, type=int)))
    if page > 2147483647:
        return api_error("Page number is out of range.", status_code=400)

    query = Inspection.query.filter_by(user_id=uid)

    if search:
        like_q = f"%{search}%"
        query = query.filter(
            or_(
                Inspection.product_name.ilike(like_q),
                Inspection.inspection_number.ilike(like_q),
                Inspection.brand_name.ilike(like_q),
            )
        )
    if category and category != "All":
        query = query.filter_by(product_category=category)
    if status_filter and status_filter != "All":
        query = query.filter(
            or_(
                Inspection.overall_result == status_filter,
                Inspection.inspection_status == status_filter,
            )
        )

    if month_filter and month_filter != "All":
        try:
            start = datetime.strptime(month_filter, "%Y-%m").replace(tzinfo=timezone.utc)
            month = start.month % 12 + 1
            end = start.replace(year=start.year + (month == 1), month=month)
        except ValueError:
            return api_error("Month must use YYYY-MM format.", status_code=400)
        query = query.filter(Inspection.created_at >= start, Inspection.created_at < end)

    order = (Inspection.created_at.asc(), Inspection.id.asc()) if sort_dir == "asc" else (
        Inspection.created_at.desc(), Inspection.id.desc()
    )
    rows = query.order_by(*order).paginate(page=page, per_page=per_page, error_out=False)

    return api_success(
        {"inspections": [r.to_summary_dict() for r in rows.items]},
        meta={
            "page": page,
            "per_page": per_page,
            "total": rows.total,
            "total_pages": max(1, rows.pages),
        },
    )


@inspections_bp.get("/<int:inspection_id>")
def get_inspection(inspection_id: int):
    uid = current_user_id()
    inspection = Inspection.query.filter_by(id=inspection_id, user_id=uid).first()
    if not inspection:
        return api_error("Inspection not found.", status_code=404, code="NOT_FOUND")
    return api_success({"inspection": serialize_inspection_detail(inspection)})


def _parse_bool_flag(raw_value) -> bool:
    if isinstance(raw_value, bool):
        return raw_value
    return str(raw_value or "").strip().lower() in ("1", "true", "yes")


@inspections_bp.post("/<int:inspection_id>/process")
def process_inspection(inspection_id: int):
    uid = current_user_id()
    inspection = Inspection.query.filter_by(id=inspection_id, user_id=uid).first()
    if not inspection:
        return api_error("Inspection not found.", status_code=404, code="NOT_FOUND")

    payload = json_fields(bool_fields=("async", "force"))
    run_async = _parse_bool_flag(request.args.get("async", payload.get("async")))
    force = _parse_bool_flag(request.args.get("force", payload.get("force")))

    if run_async:
        status_data, status_code = start_async_processing(
            inspection,
            current_app._get_current_object(),
            force=force,
        )
        msg = (
            "Inspection processing already completed."
            if status_code == 200
            else "Inspection processing started."
        )
        return api_success(
            {
                "status": status_data,
                "inspection": serialize_inspection_detail(inspection),
            },
            message=msg,
            status_code=status_code,
        )

    status_data = get_inspection_status_payload(inspection, recover_stale=True)
    if inspection_job_active(inspection_id):
        return api_success(
            {
                "status": status_data,
                "inspection": serialize_inspection_detail(inspection),
            },
            message="Inspection processing is already in progress.",
            status_code=202,
        )

    updated, err, status = process_inspection_pipeline(
        inspection,
        current_app.config,
        force=force,
    )
    if err:
        return api_error(
            err,
            status_code=status,
            code=updated.processing_status if status == 422 else "OCR_OR_PROCESSING_ERROR",
            details={"inspection": serialize_inspection_detail(updated)},
        )

    return api_success(
        {"inspection": serialize_inspection_detail(updated)},
        message="Inspection processing is already in progress." if status == 202 else "Inspection processing completed.",
        status_code=status,
    )


@inspections_bp.post("/<int:inspection_id>/cancel")
def cancel_inspection(inspection_id: int):
    uid = current_user_id()
    inspection = Inspection.query.filter_by(id=inspection_id, user_id=uid).first()
    if not inspection:
        return api_error("Inspection not found.", status_code=404, code="NOT_FOUND")
    status_data = cancel_inspection_processing(inspection)
    return api_success(status_data, message="Inspection cancelled.")


@inspections_bp.get("/<int:inspection_id>/status")
def inspection_status(inspection_id: int):
    uid = current_user_id()
    inspection = Inspection.query.filter_by(id=inspection_id, user_id=uid).first()
    if not inspection:
        return api_error("Inspection not found.", status_code=404, code="NOT_FOUND")
    return api_success(get_inspection_status_payload(inspection, recover_stale=True))


@inspections_bp.get("/<int:inspection_id>/results")
def inspection_results(inspection_id: int):
    uid = current_user_id()
    inspection = Inspection.query.filter_by(id=inspection_id, user_id=uid).first()
    if not inspection:
        return api_error("Inspection not found.", status_code=404, code="NOT_FOUND")
    return api_success({"inspection": serialize_inspection_detail(inspection)})


@inspections_bp.get("/<int:inspection_id>/images/<int:image_id>")
def get_inspection_image(inspection_id: int, image_id: int):
    uid = current_user_id()
    inspection = Inspection.query.filter_by(id=inspection_id, user_id=uid).first()
    if not inspection:
        return api_error("Inspection not found.", status_code=404, code="NOT_FOUND")
    img = InspectionImage.query.filter_by(id=image_id, inspection_id=inspection.id).first()
    if not img:
        return api_error("Image not found.", status_code=404, code="NOT_FOUND")

    safe_path = resolve_safe_image_path(img, current_app.config["UPLOAD_FOLDER"])
    if not safe_path:
        return api_error("Stored image file not available.", status_code=404, code="FILE_MISSING")

    return send_file(safe_path, mimetype=img.file_type)


@inspections_bp.put("/<int:inspection_id>/declarations/<int:declaration_id>")
def update_declaration(inspection_id: int, declaration_id: int):
    uid = current_user_id()
    inspection = Inspection.query.filter_by(id=inspection_id, user_id=uid).first()
    if not inspection:
        return api_error("Inspection not found.", status_code=404, code="NOT_FOUND")

    if inspection_job_active(inspection_id) or inspection.inspection_status != "COMPLETED":
        return api_error("Finish processing before correcting declarations.", status_code=409, code="INSPECTION_NOT_READY")
    data = json_fields({
        "corrected_value": 500, "extractedValue": 500, "verification_status": 40,
        "status": 40, "note": 1000, "correction_note": 1000,
    })
    detail, err, status = correct_declaration_and_reevaluate(inspection, declaration_id, data)
    if err:
        return api_error(err, status_code=status, code="CORRECTION_FAILED")
    return api_success({"inspection": detail}, message="Manual correction saved and rules re-evaluated.")


@inspections_bp.post("/<int:inspection_id>/recheck")
def recheck_inspection(inspection_id: int):
    uid = current_user_id()
    inspection = Inspection.query.filter_by(id=inspection_id, user_id=uid).first()
    if not inspection:
        return api_error("Inspection not found.", status_code=404, code="NOT_FOUND")

    if inspection_job_active(inspection_id) or inspection.inspection_status != "COMPLETED":
        return api_error("Finish processing before rechecking declarations.", status_code=409, code="INSPECTION_NOT_READY")
    evaluate_inspection(inspection.id)
    return api_success(
        {"inspection": serialize_inspection_detail(inspection)},
        message="Compliance evaluation re-run.",
    )


@inspections_bp.delete("/<int:inspection_id>")
def delete_inspection(inspection_id: int):
    uid = current_user_id()
    inspection = Inspection.query.filter_by(id=inspection_id, user_id=uid).first()
    if not inspection:
        return api_error("Inspection not found.", status_code=404, code="NOT_FOUND")

    if inspection_job_active(inspection_id):
        return api_error("Wait for processing to stop before deleting.", status_code=409, code="INSPECTION_BUSY")
    delete_inspection_record(inspection, current_app.config["UPLOAD_FOLDER"])
    return api_success({"deleted": True}, message="Inspection deleted.")
