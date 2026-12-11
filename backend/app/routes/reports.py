from pathlib import Path
from flask import Blueprint, current_app, send_file
from sqlalchemy import desc
from app.models import db, Report, Inspection, User
from app.services.report_service import generate_pdf_report
from app.services.inspection_service import serialize_inspection_detail
from app.utils.response import api_success, api_error
from app.utils.decorators import current_user_id

reports_bp = Blueprint("reports", __name__, url_prefix="/api/reports")


@reports_bp.get("")
def list_reports():
    uid = current_user_id()
    rows = (
        Report.query.filter_by(user_id=uid)
        .order_by(desc(Report.generated_at))
        .all()
    )
    return api_success({"reports": [r.to_dict() for r in rows]})


@reports_bp.post("/inspections/<int:inspection_id>/generate")
def generate_report(inspection_id: int):
    uid = current_user_id()
    inspection = Inspection.query.filter_by(id=inspection_id, user_id=uid).first()
    if not inspection:
        return api_error("Inspection not found.", status_code=404, code="NOT_FOUND")

    user = db.session.get(User, uid)
    try:
        report = generate_pdf_report(
            inspection=inspection,
            user=user,
            report_folder=current_app.config["REPORT_FOLDER"],
        )
    except Exception:
        db.session.rollback()
        current_app.logger.error("PDF generation failed for inspection %s", inspection_id)
        return api_error("Failed to generate PDF report.", status_code=500, code="REPORT_FAILED")

    return api_success({"report": report.to_dict()}, message="PDF report generated.", status_code=201)


@reports_bp.get("/<int:report_id>")
def get_report(report_id: int):
    uid = current_user_id()
    report = Report.query.filter_by(id=report_id, user_id=uid).first()
    if not report:
        return api_error("Report not found.", status_code=404, code="NOT_FOUND")
    return api_success(
        {
            "report": report.to_dict(),
            "inspection": serialize_inspection_detail(report.inspection),
        }
    )


@reports_bp.get("/<int:report_id>/download")
def download_report(report_id: int):
    uid = current_user_id()
    report = Report.query.filter_by(id=report_id, user_id=uid).first()
    if not report:
        return api_error("Report not found.", status_code=404, code="NOT_FOUND")

    report_dir = Path(current_app.config["REPORT_FOLDER"]).resolve()
    pdf_path = Path(report.report_path).resolve()
    if not pdf_path.is_relative_to(report_dir) or not pdf_path.is_file():
        return api_error("Report PDF file not found on disk.", status_code=404, code="FILE_MISSING")

    return send_file(
        pdf_path,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"{report.report_number}.pdf",
    )
