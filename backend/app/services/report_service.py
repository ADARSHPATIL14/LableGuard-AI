import uuid
from datetime import datetime, timezone
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from flask import current_app
from PIL import Image, ImageOps
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image as RLImage,
    KeepTogether,
)

from app.models import db, Report, Inspection, User
from app.services.food_analysis_service import food_analysis_for
from app.services.food_label_parser import ingredient_occurrences
from app.services.inspection_service import ASSESSMENT_DISCLAIMER
from app.services.nutrition_parser import NUTRIENT_LABELS
from app.services.product_information import product_information
from app.services.image_service import resolve_safe_image_path


@lru_cache(maxsize=1)
def _body_font():
    for path in (
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/Nirmala.ttc"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ):
        if path.is_file():
            font = TTFont("LabelGuardUnicode", str(path))
            if ord("₹") in font.face.charToGlyph:
                pdfmetrics.registerFont(font)
                pdfmetrics.registerFontFamily(font.fontName, normal=font.fontName,
                                              bold=font.fontName, italic=font.fontName,
                                              boldItalic=font.fontName)
                return font.fontName
    return "Helvetica"


def _report_text(value):
    if _body_font() == "Helvetica":
        value = value.replace("₹", "INR ")
    return escape(value)


def _header_footer(canvas, doc, report_number: str):
    canvas.saveState()
    width, height = A4
    canvas.setFont("Helvetica-Bold", 8)
    canvas.setFillColor(colors.HexColor("#0F294A"))
    canvas.drawString(18 * mm, height - 12 * mm, "LabelGuard AI — Preliminary Label Inspection Report")
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#64748B"))
    canvas.drawRightString(width - 18 * mm, height - 12 * mm, report_number)

    canvas.setStrokeColor(colors.HexColor("#E2E8F0"))
    canvas.line(18 * mm, 14 * mm, width - 18 * mm, 14 * mm)
    canvas.drawString(
        18 * mm,
        9 * mm,
        "Assistance & review prototype — Not an official government certification",
    )
    canvas.drawRightString(width - 18 * mm, 9 * mm, f"Page {doc.page}")
    canvas.restoreState()


def generate_pdf_report(inspection: Inspection, user: User, report_folder: str) -> Report:
    report_dir = Path(report_folder).resolve()
    report_dir.mkdir(parents=True, exist_ok=True)

    now = datetime.now(timezone.utc)
    report_number = f"RPT-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    pdf_path = (report_dir / f"{report_number}.pdf").resolve()
    if not pdf_path.is_relative_to(report_dir):
        raise ValueError("Invalid report output path.")

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "LGTitle",
        parent=styles["Heading1"],
        fontName=_body_font(),
        fontSize=16,
        textColor=colors.HexColor("#0F294A"),
        spaceAfter=4,
    )
    section_style = ParagraphStyle(
        "LGSection",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        textColor=colors.HexColor("#0F294A"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "LGBody",
        parent=styles["Normal"],
        fontName=_body_font(),
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#1E293B"),
    )
    small_style = ParagraphStyle(
        "LGSmall",
        parent=styles["Normal"],
        fontName=_body_font(),
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#475569"),
    )

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"LabelGuard AI Report {report_number}",
    )

    story = []
    story.append(Paragraph(_report_text(inspection.product_name), title_style))
    story.append(
        Paragraph(
            f"Report ID: <b>{escape(report_number)}</b> &nbsp;|&nbsp; "
            f"Inspection ID: <b>{escape(inspection.inspection_number)}</b> &nbsp;|&nbsp; "
            f"Generated: {now.strftime('%Y-%m-%d %H:%M UTC')}",
            small_style,
        )
    )
    story.append(Spacer(1, 10))

    # Product & Inspection Metadata Table
    meta_rows = [
        ["Product Category", inspection.product_category, "Compliance Status", inspection.overall_result],
        ["Brand", inspection.brand_name or "—", "Inspector / User", user.full_name],
        ["Manufacturer", inspection.manufacturer or "—", "Organization", user.organization_name or "—"],
        [
            "Inspection Date",
            inspection.created_at.strftime("%Y-%m-%d") if inspection.created_at else "—",
            "Avg OCR Confidence",
            f"{round((inspection.confidence_score or 0) * 100)}%" if inspection.confidence_score else "N/A",
        ],
    ]
    meta_table = Table(
        [[Paragraph(_report_text(cell), small_style) for cell in row] for row in meta_rows],
        colWidths=[34 * mm, 53 * mm, 36 * mm, 51 * mm],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F1F5F9")),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(meta_table)
    if inspection.error_message:
        story.append(Paragraph(_report_text(inspection.error_message), small_style))

    story.append(Paragraph("Product Information", section_style))
    for field in product_information([declaration.to_dict() for declaration in inspection.declarations]):
        value = field["value"] or "—"
        status = field["status"].replace("_", " ").title()
        story.append(Paragraph(_report_text(f"{field['label']}: {value} ({status})"), body_style))

    analysis = food_analysis_for(inspection, current_app.config)
    story.append(Paragraph("Ingredient Assessment", section_style))
    if analysis.get("is_previous_attempt"):
        story.append(Paragraph("Saved assessment from a previous attempt.", body_style))
    if score := analysis["score"]:
        story.append(Paragraph(_report_text(f"Nutrition rating: {score['stars']} / 5"), body_style))
        factors = {**score["baseline"], **{key: -value for key, value in score["modifiers"].items()}}
        for key, points in factors.items():
            label = NUTRIENT_LABELS.get(key, "Qualifying fruit, vegetables, nuts and legumes")
            story.append(Paragraph(_report_text(f"{label}: {points:+d} points"), small_style))
    story.append(Paragraph(_report_text(analysis["message"]), body_style))
    for reason in analysis["reasons"]:
        if reason["message"] != analysis["message"]:
            story.append(Paragraph(_report_text(reason["message"]), small_style))
    if analysis.get("profile_version"):
        story.append(Paragraph(_report_text(f"Method: {analysis['profile_version']} | "
                                            f"Knowledge base: {analysis['knowledge_version']}"), small_style))
        story.append(Paragraph(_report_text(analysis["profile_url"]), small_style))
    for item in ingredient_occurrences(analysis.get("ingredients", {}).get("items", [])):
        record = item["ingredient"]
        detail = record["description"] if record else item["match_status"].replace("_", " ").title()
        story.append(Paragraph(_report_text(f"{item['printed']} — {detail}"), small_style))
    for key, nutrient in analysis.get("nutrition", {}).items():
        story.append(Paragraph(_report_text(f"{NUTRIENT_LABELS[key]} — {nutrient['printed']}"), small_style))
    allergen_labels = {"CONTAINS": "Label says contains", "MAY_CONTAIN": "Label says may contain",
                       "INGREDIENT": "Identified in ingredients", "UNRESOLVED": "Check the allergen evidence"}
    for allergen in analysis.get("allergens", []):
        names = ", ".join(allergen["names"])
        story.append(Paragraph(_report_text(f"{allergen_labels[allergen['kind']]}: {names}"), body_style))
        if allergen["evidence"]:
            story.append(Paragraph(_report_text(allergen["evidence"][0]["text"]), small_style))
    story.append(Paragraph("The nutrition estimate does not assess allergies, product safety or legal compliance.", small_style))

    story.append(Paragraph("Inspection Details — Extracted Declarations", section_style))
    decl_rows = [["Declaration", "Value", "Status", "Source", "Evidence"]]
    for d in inspection.declarations:
        val_txt = d.effective_value or "—"
        if d.manually_corrected:
            val_txt = f"{val_txt} (Corrected)"
        decl_rows.append(
            [
                Paragraph(escape(d.declaration_name), small_style),
                Paragraph(_report_text(val_txt), small_style),
                Paragraph(escape(d.verification_status.replace("_", " ").title()), small_style),
                Paragraph("Manual correction" if d.manually_corrected else escape(d.extraction_source), small_style),
                Paragraph(_report_text((d.correction_note or d.evidence_text or "—")[:250]), small_style),
            ]
        )

    decl_table = Table(
        decl_rows,
        colWidths=[34 * mm, 38 * mm, 30 * mm, 22 * mm, 50 * mm],
        repeatRows=1,
        splitInRow=1,
    )
    decl_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F294A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(decl_table)

    # Compliance Rules & Findings Section
    story.append(Paragraph("Compliance Findings & Rule References", section_style))
    finding_rows = [["Rule Code / Version", "Finding", "Severity", "Message & Recommendation"]]
    for f in inspection.findings:
        rule_label = (
            f"{f.rule.rule_code} ({f.rule.rule_version})" if f.rule else "General Assessment"
        )
        msg_html = f"<b>{_report_text(f.message)}</b>"
        if f.rule and f.rule.legal_reference:
            msg_html += f"<br/><i>Rule:</i> {_report_text(f.rule.legal_reference)}"
        if f.evidence:
            msg_html += f"<br/><i>Evidence:</i> {_report_text(f.evidence)}"
        if f.recommendation:
            msg_html += f"<br/><i>Recommendation:</i> {escape(f.recommendation)}"
        if f.rule and f.rule.source_url:
            msg_html += f"<br/><i>Source:</i> {escape(f.rule.source_url)}"
        finding_rows.append(
            [
                Paragraph(escape(rule_label), small_style),
                Paragraph(escape(f.finding_type.replace("_", " ").title()), small_style),
                Paragraph(escape(f.severity), small_style),
                Paragraph(msg_html, small_style),
            ]
        )

    if len(finding_rows) == 1:
        finding_rows.append(["—", "INFO", "INFO", "No findings recorded."])

    finding_table = Table(
        finding_rows,
        colWidths=[34 * mm, 24 * mm, 20 * mm, 96 * mm],
        repeatRows=1,
        splitInRow=1,
    )
    finding_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F294A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(finding_table)

    # Uploaded Packaging Images (thumbnails where readable)
    if inspection.images:
        story.append(Paragraph("Uploaded Packaging Evidence Images", section_style))
        for img in inspection.images:
            confidence = f"{round(img.ocr_confidence * 100)}%" if img.ocr_confidence is not None else "N/A"
            photo_section = [
                Paragraph(
                    f"• {_report_text(img.original_filename)} "
                    f"({_report_text(img.ocr_status)}, OCR confidence {confidence})",
                    small_style,
                )
            ]
            p = resolve_safe_image_path(img, current_app.config["UPLOAD_FOLDER"])
            if p:
                try:
                    with Image.open(p) as original:
                        thumb = ImageOps.exif_transpose(original).convert("RGB")
                        thumb.thumbnail((600, 400))
                        buffer = BytesIO()
                        thumb.save(buffer, format="JPEG")
                        buffer.seek(0)
                    rl_img = RLImage(buffer, width=75 * mm, height=48 * mm, kind="proportional")
                    photo_section.extend([Spacer(1, 3), rl_img, Spacer(1, 6)])
                except (OSError, ValueError, Image.DecompressionBombError):
                    photo_section.append(Paragraph("Image thumbnail unavailable.", small_style))
            else:
                photo_section.append(Paragraph("Stored image unavailable.", small_style))
            story.append(KeepTogether(photo_section))

    # Mandatory Disclaimer
    story.append(Spacer(1, 10))
    disclaimer_table = Table(
        [[Paragraph(f"<b>Disclaimer:</b> {escape(ASSESSMENT_DISCLAIMER)}", body_style)]],
        colWidths=[174 * mm],
    )
    disclaimer_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(disclaimer_table)

    report = Report(
        inspection_id=inspection.id,
        user_id=user.id,
        report_number=report_number,
        report_path=str(pdf_path),
    )
    try:
        doc.build(
            story,
            onFirstPage=lambda c, d: _header_footer(c, d, report_number),
            onLaterPages=lambda c, d: _header_footer(c, d, report_number),
        )
        db.session.add(report)
        db.session.commit()
    except Exception:
        pdf_path.unlink(missing_ok=True)
        raise
    return report
