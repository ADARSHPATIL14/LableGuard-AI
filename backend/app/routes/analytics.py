from collections import Counter, defaultdict
from flask import Blueprint
from app.models import Inspection, Declaration
from app.utils.response import api_success
from app.utils.decorators import current_user_id

analytics_bp = Blueprint("analytics", __name__, url_prefix="/api/analytics")


@analytics_bp.get("/overview")
def overview():
    uid = current_user_id()
    inspections = Inspection.query.filter_by(user_id=uid).all()
    return api_success(
        {
            "total_inspections": len(inspections),
            "compliant": sum(1 for i in inspections if i.overall_result == "COMPLIANT"),
            "needs_review": sum(1 for i in inspections if i.overall_result == "NEEDS_REVIEW"),
            "non_compliant": sum(1 for i in inspections if i.overall_result == "NON_COMPLIANT"),
            "not_assessed": sum(1 for i in inspections if i.overall_result == "NOT_ASSESSED"),
        }
    )


@analytics_bp.get("/inspections-over-time")
def inspections_over_time():
    uid = current_user_id()
    inspections = Inspection.query.filter_by(user_id=uid).order_by(Inspection.created_at).all()
    buckets = defaultdict(lambda: {"total": 0, "flagged": 0})
    for ins in inspections:
        if not ins.created_at:
            continue
        label = ins.created_at.strftime("%Y-%m")
        buckets[label]["total"] += 1
        if ins.overall_result in ("NEEDS_REVIEW", "NON_COMPLIANT"):
            buckets[label]["flagged"] += 1

    series = [
        {"month": k, "total": v["total"], "flagged": v["flagged"]}
        for k, v in sorted(buckets.items())
    ]
    return api_success({"series": series})


@analytics_bp.get("/category-distribution")
def category_distribution():
    uid = current_user_id()
    inspections = Inspection.query.filter_by(user_id=uid).all()
    counts = Counter(i.product_category for i in inspections)
    data = [{"category": cat, "count": cnt} for cat, cnt in counts.most_common()]
    return api_success({"categories": data})


@analytics_bp.get("/flagged-declarations")
def flagged_declarations():
    uid = current_user_id()
    inspection_ids = [i.id for i in Inspection.query.filter_by(user_id=uid).all()]
    if not inspection_ids:
        return api_success({"declarations": []})

    flagged = Declaration.query.filter(
        Declaration.inspection_id.in_(inspection_ids),
        Declaration.verification_status.in_(
            ["NOT_DETECTED", "UNREADABLE", "NEEDS_MANUAL_REVIEW", "NOT_VERIFIED"]
        ),
    ).all()
    counts = Counter(d.declaration_name for d in flagged)
    data = [{"declaration": name, "flags": cnt} for name, cnt in counts.most_common()]
    return api_success({"declarations": data})


@analytics_bp.get("/review-status")
def review_status():
    uid = current_user_id()
    inspections = Inspection.query.filter_by(user_id=uid).all()
    if not inspections:
        return api_success({"statuses": []})

    counts = Counter(i.overall_result for i in inspections)
    color_map = {
        "COMPLIANT": "#059669",
        "NEEDS_REVIEW": "#D97706",
        "NON_COMPLIANT": "#DC2626",
        "NOT_ASSESSED": "#64748B",
    }
    label_map = {
        "COMPLIANT": "Compliant",
        "NEEDS_REVIEW": "Needs Review",
        "NON_COMPLIANT": "Non-Compliant",
        "NOT_ASSESSED": "Not Assessed",
    }
    data = [
        {"name": label_map.get(k, k), "value": v, "color": color_map.get(k, "#0F294A")}
        for k, v in counts.items()
        if v > 0
    ]
    return api_success({"statuses": data})
