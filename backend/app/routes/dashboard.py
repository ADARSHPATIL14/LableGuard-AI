from flask import Blueprint
from sqlalchemy import desc
from app.models import Inspection, Report
from app.utils.response import api_success
from app.utils.decorators import current_user_id

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/api/dashboard")


@dashboard_bp.get("/summary")
def summary():
    uid = current_user_id()
    all_inspections = Inspection.query.filter_by(user_id=uid).all()

    total = len(all_inspections)
    completed = sum(1 for i in all_inspections if i.overall_result == "COMPLIANT")
    needs_review = sum(
        1
        for i in all_inspections
        if i.overall_result in ("NEEDS_REVIEW", "NOT_ASSESSED")
        or i.inspection_status in ("UPLOADED", "PROCESSING", "QUEUED")
    )
    potential_issues = sum(
        1
        for i in all_inspections
        if i.overall_result == "NON_COMPLIANT" or i.inspection_status == "FAILED"
    )

    return api_success(
        {
            "total_inspections": total,
            "completed": completed,
            "needs_review": needs_review,
            "potential_issues": potential_issues,
        }
    )


@dashboard_bp.get("/recent-inspections")
def recent_inspections():
    uid = current_user_id()
    rows = (
        Inspection.query.filter_by(user_id=uid)
        .order_by(desc(Inspection.created_at))
        .limit(8)
        .all()
    )
    return api_success({"inspections": [r.to_summary_dict() for r in rows]})


@dashboard_bp.get("/recent-activity")
def recent_activity():
    uid = current_user_id()
    recent_ins = (
        Inspection.query.filter_by(user_id=uid)
        .order_by(desc(Inspection.created_at))
        .limit(5)
        .all()
    )
    recent_rpts = (
        Report.query.filter_by(user_id=uid)
        .order_by(desc(Report.generated_at))
        .limit(3)
        .all()
    )

    events = []
    for r in recent_rpts:
        events.append(
            {
                "id": f"rpt-{r.id}",
                "title": f"PDF report generated ({r.report_number})",
                "detail": f"{r.inspection.product_name if r.inspection else 'Inspection'}",
                "time": r.generated_at.strftime("%Y-%m-%d %H:%M") if r.generated_at else "",
                "sort_ts": r.generated_at.isoformat() if r.generated_at else "",
            }
        )
    for ins in recent_ins:
        events.append(
            {
                "id": f"ins-{ins.id}",
                "title": f"Inspection {ins.inspection_status.lower()} — {ins.overall_result.replace('_', ' ').title()}",
                "detail": f"{ins.product_name} ({ins.inspection_number})",
                "time": ins.created_at.strftime("%Y-%m-%d %H:%M") if ins.created_at else "",
                "sort_ts": ins.created_at.isoformat() if ins.created_at else "",
            }
        )

    events.sort(key=lambda x: x["sort_ts"], reverse=True)
    return api_success({"activities": events[:6]})
