from datetime import datetime, timezone
from app.models import db


def _utcnow():
    return datetime.now(timezone.utc)


class Inspection(db.Model):
    __tablename__ = "inspections"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id = db.Column(
        db.Integer, db.ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True
    )
    inspection_number = db.Column(db.String(40), unique=True, nullable=False, index=True)
    product_name = db.Column(db.String(180), nullable=False)
    brand_name = db.Column(db.String(120), nullable=True, default="")
    manufacturer = db.Column(db.String(200), nullable=True, default="")
    product_category = db.Column(db.String(80), nullable=False, index=True)
    inspection_status = db.Column(db.String(40), nullable=False, default="QUEUED", index=True)
    overall_result = db.Column(db.String(40), nullable=False, default="NOT_ASSESSED", index=True)
    confidence_score = db.Column(db.Float, nullable=True)
    image_count = db.Column(db.Integer, nullable=False, default=0)
    extracted_text = db.Column(db.Text, nullable=True, default="")
    processing_status = db.Column(db.String(60), nullable=False, default="QUEUED")
    processing_stage = db.Column(db.Integer, nullable=False, default=0)
    error_message = db.Column(db.Text, nullable=True)
    food_analysis_fingerprint = db.Column(db.String(64), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow, index=True)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)

    user = db.relationship("User", back_populates="inspections")
    product = db.relationship("Product", back_populates="inspections")
    images = db.relationship(
        "InspectionImage",
        back_populates="inspection",
        cascade="all, delete-orphan",
        order_by="InspectionImage.id",
    )
    declarations = db.relationship(
        "Declaration",
        back_populates="inspection",
        cascade="all, delete-orphan",
        order_by="Declaration.id",
    )
    findings = db.relationship(
        "InspectionFinding",
        back_populates="inspection",
        cascade="all, delete-orphan",
        order_by="InspectionFinding.id",
    )
    reports = db.relationship(
        "Report",
        back_populates="inspection",
        cascade="all, delete-orphan",
        order_by="desc(Report.generated_at)",
    )
    food_analysis_revisions = db.relationship("FoodAnalysisRevision", cascade="all, delete-orphan")

    def to_summary_dict(self):
        return {
            "id": self.id,
            "inspection_number": self.inspection_number,
            "product_id": self.product_id,
            "product_name": self.product_name,
            "productName": self.product_name,
            "brand": self.brand_name or "",
            "manufacturer": self.manufacturer or "",
            "category": self.product_category,
            "product_category": self.product_category,
            "inspection_status": self.inspection_status,
            "overall_result": self.overall_result,
            "processing_status": self.processing_status,
            "processing_stage": self.processing_stage,
            "confidence_score": self.confidence_score,
            "image_count": self.image_count,
            "issue_count": len(
                [f for f in self.findings if f.finding_type in ("FAIL", "NEEDS_REVIEW", "WARNING")]
            ),
            "issueCount": len(
                [f for f in self.findings if f.finding_type in ("FAIL", "NEEDS_REVIEW", "WARNING")]
            ),
            "date": self.created_at.strftime("%Y-%m-%d") if self.created_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


class InspectionImage(db.Model):
    __tablename__ = "inspection_images"

    id = db.Column(db.Integer, primary_key=True)
    inspection_id = db.Column(
        db.Integer, db.ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), unique=True, nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    file_type = db.Column(db.String(60), nullable=False)
    file_size = db.Column(db.Integer, nullable=False)
    image_hash = db.Column(db.String(64), nullable=False)
    ocr_status = db.Column(db.String(40), nullable=False, default="PENDING", server_default="PENDING")
    ocr_text = db.Column(db.Text, nullable=True, default="")
    ocr_confidence = db.Column(db.Float, nullable=True)
    processing_time_ms = db.Column(db.Integer, nullable=True)
    processed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    error_message = db.Column(db.Text, nullable=True)
    uploaded_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)

    inspection = db.relationship("Inspection", back_populates="images")

    def to_dict(self):
        status = self.ocr_status or "PENDING"
        return {
            "id": self.id,
            "inspection_id": self.inspection_id,
            "original_filename": self.original_filename,
            "name": self.original_filename,
            "image_name": self.original_filename,
            "file_type": self.file_type,
            "file_size": self.file_size,
            "image_hash": self.image_hash,
            "ocr_status": status,
            "status": status.lower(),
            "ocr_outcome": {
                "SUCCESS": "OCR_SUCCESS", "EMPTY": "IMAGE_UNREADABLE",
                "INVALID": "IMAGE_INVALID", "FAILED": "OCR_FAILED",
            }.get(status, status),
            "ocr_text": self.ocr_text or "",
            "extracted_text": self.ocr_text or "",
            "ocr_confidence": self.ocr_confidence,
            "confidence": round((self.ocr_confidence or 0.0) * 100, 1)
            if self.ocr_confidence is not None
            else None,
            "processing_time_ms": self.processing_time_ms,
            "processed_at": self.processed_at.isoformat() if self.processed_at else None,
            "error_message": self.error_message,
            "url": f"/api/inspections/{self.inspection_id}/images/{self.id}",
            "uploaded_at": self.uploaded_at.isoformat() if self.uploaded_at else None,
        }
