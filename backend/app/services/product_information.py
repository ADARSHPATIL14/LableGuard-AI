import calendar
import re
from datetime import date


PRODUCT_FIELDS = {
    "mrp": "MRP", "manufacturing_date": "Manufacturing Date", "expiry_date": "Expiry Date",
}
MONTHS = {name.lower(): month for month in range(1, 13) for name in
          (calendar.month_name[month], calendar.month_abbr[month])}
MONTHS["sept"] = 9
PRICE_AMOUNT = re.compile(r"(?:₹|INR\s*|Rs\.?\s*)?(?:\d+|\d{1,3}(?:,\d{2})*,\d{3})(?:\.\d{1,2})?", re.I)


def date_interval(value, evidence=""):
    parts = re.split(r"[\s,./-]+", value.strip())
    if len(parts) not in (2, 3):
        return None
    iso_order = len(parts) == 3 and len(parts[0]) == 4 and parts[0].isdigit()
    year_text = parts[0] if iso_order else parts[-1]
    if not re.fullmatch(r"\d{4}", year_text):
        return None
    year = int(year_text)
    month_text = parts[1] if iso_order else parts[-2]
    named = MONTHS.get(month_text.lower())
    if not named and not month_text.isdigit():
        return None
    month = named or int(month_text)
    day = None
    if len(parts) == 3:
        day_text = parts[2] if iso_order else parts[0]
        if not day_text.isdigit():
            return None
        day = int(day_text)
        if not iso_order and not named:
            order = re.search(r"\b(dd|mm)[/ .-](dd|mm)[/ .-]yyyy\b", evidence, re.I)
            if order and order[1].lower() == "mm":
                month, day = day, month
            elif not order and 1 <= day <= 12 < month:
                month, day = day, month
            elif not order and day <= 12 and month <= 12 and day != month:
                return None
    try:
        first = date(year, month, day if day is not None else 1)
    except ValueError:
        return None
    return first, first if day is not None else date(year, month, calendar.monthrange(year, month)[1])


def product_information(declarations):
    indexed = {item["declaration_key"]: item for item in declarations}
    fields = []
    dates = {}
    for key, label in PRODUCT_FIELDS.items():
        item = indexed.get(key, {})
        value = item.get("effective_value", "")
        status = item.get("verification_status", "NOT_DETECTED")
        if value and key != "mrp":
            dates[key] = date_interval(value, item.get("evidence_text", ""))
        invalid = value and (not PRICE_AMOUNT.fullmatch(value) if key == "mrp" else not dates[key])
        field = {"key": key, "label": label, "value": value, "declaration_id": item.get("id"),
                       "status": "NEEDS_MANUAL_REVIEW" if invalid else status,
                       "evidence": item.get("evidence_text", ""), "image_id": item.get("source_image_id"),
                       "confidence": item.get("extraction_confidence"), "corrected": item.get("manually_corrected", False)}
        if interval := dates.get(key):
            precision = "day" if interval[0] == interval[1] else "month"
            field.update(precision=precision, normalized_value=interval[0].isoformat()[:10 if precision == "day" else 7])
        fields.append(field)
    manufactured, expiry = dates.get("manufacturing_date"), dates.get("expiry_date")
    if manufactured and expiry and expiry[1] < manufactured[0]:
        for field in fields[1:]:
            field.update(status="NEEDS_MANUAL_REVIEW", note="Expiry appears earlier than manufacture.")
    return fields
