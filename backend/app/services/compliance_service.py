import re
from datetime import datetime, timezone
from app.models import (
    db,
    Inspection,
    ComplianceRule,
    InspectionFinding,
)


def _parse_small_pack_exemption(net_qty_value: str) -> tuple[bool, str]:
    """
    Check Rule 26(a) conditional exemption for <= 10 g or <= 10 ml packages.
    Returns (is_exempt_candidate, reason).
    """
    if not net_qty_value:
        return False, ""
    match = re.search(r"(\d+(?:\.\d+)?)\s*(g|gm|gms|grams|ml)\b", net_qty_value, re.IGNORECASE)
    if not match:
        return False, ""
    try:
        amount = float(match.group(1))
    except ValueError:
        return False, ""
    unit = match.group(2).lower()
    if 0 < amount <= 10.0:
        return (
            True,
            f"Declared net quantity ({amount:g} {unit}) is <= 10g/10ml; Rule 26(a) small-pack exemption under Legal Metrology (PC) Rules, 2011 may apply (subject to FSSAI food labeling rules).",
        )
    return False, ""


def _validate_value_format(validation_type: str, value: str) -> tuple[bool, str]:
    val = (value or "").strip()
    if not val:
        return False, "Declaration value is empty."

    if validation_type == "MRP_NUMERIC":
        m = re.search(r"([0-9]+(?:\.[0-9]{1,2})?)", val.replace(",", ""))
        if not m or float(m.group(1)) <= 0:
            return False, "MRP must contain a positive numeric price in Indian Rupees."
        return True, ""

    if validation_type == "UNIT_FORMAT":
        if not re.search(
            r"\d+(?:\.\d+)?\s*(?:kg|g|gm|gms|grams|ml|l|ltr|litres|liters|pcs|units|tablets|capsules|N)\b",
            val,
            re.IGNORECASE,
        ):
            return False, "Net quantity should include a standard metric unit (g, kg, ml, l, or unit count)."
        return True, ""

    if validation_type == "CONTACT_DETAILS":
        has_phone = bool(re.search(r"\d{6,}", re.sub(r"[\s\-+()]", "", val)))
        has_email = bool(re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", val))
        if not (has_phone or has_email):
            return False, "Consumer care should include a valid helpline phone number or email address."
        return True, ""

    if validation_type == "PRESENCE_AND_LENGTH":
        if len(val) < 5:
            return False, "Manufacturer/importer declaration appears incomplete; verify full name and address."
        return True, ""

    if validation_type == "DATE_FORMAT":
        if not re.search(r"\d", val):
            return False, "Date declaration does not show recognizable month/year or numeric duration."
        return True, ""

    return True, ""


def evaluate_inspection(inspection_id: int, *, commit: bool = True) -> Inspection:
    """
    Deterministic, rule-based compliance evaluation service.
    Never delegates legal determinations to Gemini.
    Never treats OCR failure or single-angle absence as definitive non-compliance.
    """
    inspection = db.session.get(Inspection, inspection_id)
    if not inspection:
        raise ValueError(f"Inspection {inspection_id} not found.")

    # Clear prior findings before re-evaluating (supports manual correction re-checks)
    InspectionFinding.query.filter_by(inspection_id=inspection.id).delete()
    db.session.flush()

    declarations = {d.declaration_key: d for d in inspection.declarations}
    rules = (
        ComplianceRule.query.filter_by(
            product_category=inspection.product_category, is_active=True
        )
        .order_by(ComplianceRule.id)
        .all()
    )

    if not rules:
        finding = InspectionFinding(
            inspection_id=inspection.id,
            declaration_id=None,
            rule_id=None,
            finding_type="NEEDS_REVIEW",
            severity="INFO",
            message="Category-specific compliance rules are not yet available.",
            evidence="Preliminary declaration checks are available for Packaged Food.",
            recommendation=(
                "Use the extracted declarations panel for manual inspection against regulations applicable to "
                f"'{inspection.product_category}'."
            ),
            review_status="OPEN",
        )
        db.session.add(finding)
        inspection.overall_result = "NOT_ASSESSED"
        inspection.inspection_status = "COMPLETED"
        inspection.completed_at = inspection.completed_at or datetime.now(timezone.utc)
        if commit:
            db.session.commit()
        return inspection

    net_decl = declarations.get("net_quantity")
    is_small_pack, small_pack_reason = _parse_small_pack_exemption(
        net_decl.effective_value if net_decl else ""
    )

    for rule in rules:
        decl = declarations.get(rule.expected_declaration)
        status = decl.verification_status if decl else "NOT_DETECTED"
        value = decl.effective_value if decl else ""
        evidence = (decl.evidence_text or "") if decl else ""
        recommendation = "Check the physical package and record the applicable requirements and evidence."
        finding_type = "NEEDS_REVIEW"

        if rule.rule_code == "LM-PC-R6-1AA":
            reason = "Confirm whether the package is imported before applying the country-of-origin rule."
        elif is_small_pack and rule.expected_declaration != "date_declaration":
            reason = "Potential Rule 26(a) small-package exemption. Verify eligibility, including product exclusions."
            evidence = evidence or small_pack_reason
        elif status == "NOT_APPLICABLE" and decl.manually_corrected and decl.correction_note:
            finding_type = "NOT_APPLICABLE"
            reason = "Reviewer marked this declaration not applicable."
            evidence = decl.correction_note
        elif status == "NOT_DETECTED":
            reason = "Declaration was not detected. The images and OCR do not establish absence on the package."
        elif status != "DETECTED":
            reason = f"Declaration requires review ({status.replace('_', ' ').lower()})."
        else:
            valid, message = _validate_value_format(rule.validation_type, value)
            if valid:
                reason = "Declaration candidate found. Confirm its content, completeness and rule applicability."
            else:
                reason = message
            evidence = f"Reviewer value: {value}" if decl.manually_corrected else evidence or value

        db.session.add(InspectionFinding(
            inspection_id=inspection.id,
            declaration_id=decl.id if decl else None,
            rule_id=rule.id,
            finding_type=finding_type,
            severity=rule.severity if finding_type == "NEEDS_REVIEW" else "INFO",
            message=f"{rule.rule_name}: {reason}",
            evidence=evidence,
            recommendation=recommendation,
            review_status="OPEN" if finding_type == "NEEDS_REVIEW" else "RESOLVED",
        ))

    inspection.overall_result = "NEEDS_REVIEW"
    inspection.inspection_status = "COMPLETED"
    inspection.completed_at = inspection.completed_at or datetime.now(timezone.utc)
    if commit:
        db.session.commit()
    return inspection
