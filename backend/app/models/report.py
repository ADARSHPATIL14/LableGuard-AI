from datetime import datetime, timezone
from app.models import db


def _utcnow():
    return datetime.now(timezone.utc)


class Report(db.Model):
    __tablename__ = "reports"

    id = db.Column(db.Integer, primary_key=True)
    inspection_id = db.Column(
        db.Integer, db.ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    report_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    report_path = db.Column(db.String(500), nullable=False)
    generated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)

    inspection = db.relationship("Inspection", back_populates="reports")
    user = db.relationship("User", back_populates="reports")

    def to_dict(self):
        return {
            "id": self.id,
            "report_number": self.report_number,
            "inspection_id": self.inspection_id,
            "inspection_number": self.inspection.inspection_number if self.inspection else None,
            "product_id": self.inspection.product_id if self.inspection else None,
            "product_name": self.inspection.product_name if self.inspection else "Product",
            "category": self.inspection.product_category if self.inspection else "",
            "status": self.inspection.overall_result if self.inspection else "READY",
            "generated_date": (
                self.generated_at.strftime("%Y-%m-%d") if self.generated_at else None
            ),
            "generated_at": self.generated_at.isoformat() if self.generated_at else None,
            "download_url": f"/api/reports/{self.id}/download",
        }
