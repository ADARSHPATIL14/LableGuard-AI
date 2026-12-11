from datetime import datetime, timezone
from app.models import db


def _utcnow():
    return datetime.now(timezone.utc)


class Declaration(db.Model):
    __tablename__ = "declarations"

    id = db.Column(db.Integer, primary_key=True)
    inspection_id = db.Column(
        db.Integer, db.ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    declaration_key = db.Column(db.String(60), nullable=False, index=True)
    declaration_name = db.Column(db.String(120), nullable=False)
    extracted_value = db.Column(db.Text, nullable=True, default="")
    corrected_value = db.Column(db.Text, nullable=True)
    extraction_confidence = db.Column(db.Float, nullable=True)
    extraction_source = db.Column(db.String(40), nullable=False, default="local_regex")
    verification_status = db.Column(
        db.String(40), nullable=False, default="NOT_VERIFIED", index=True
    )
    evidence_text = db.Column(db.Text, nullable=True, default="")
    source_image_id = db.Column(
        db.Integer,
        db.ForeignKey("inspection_images.id", ondelete="SET NULL"),
        nullable=True,
    )
    manually_corrected = db.Column(db.Boolean, nullable=False, default=False)
    correction_note = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    inspection = db.relationship("Inspection", back_populates="declarations")
    findings = db.relationship("InspectionFinding", back_populates="declaration")

    @property
    def effective_value(self):
        if self.manually_corrected and self.corrected_value is not None:
            return self.corrected_value
        return self.extracted_value or ""

    def to_dict(self):
        return {
            "id": self.id,
            "inspection_id": self.inspection_id,
            "declaration_key": self.declaration_key,
            "declaration_name": self.declaration_name,
            "extracted_value": self.extracted_value or "",
            "corrected_value": self.corrected_value,
            "effective_value": self.effective_value,
            "extraction_confidence": self.extraction_confidence,
            "extraction_source": self.extraction_source,
            "verification_status": self.verification_status,
            "evidence_text": self.evidence_text or "",
            "source_image_id": self.source_image_id,
            "manually_corrected": self.manually_corrected,
            "correction_note": self.correction_note or "",
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
