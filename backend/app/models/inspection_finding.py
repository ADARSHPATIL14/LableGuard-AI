from datetime import datetime, timezone
from app.models import db


def _utcnow():
    return datetime.now(timezone.utc)


class InspectionFinding(db.Model):
    __tablename__ = "inspection_findings"

    id = db.Column(db.Integer, primary_key=True)
    inspection_id = db.Column(
        db.Integer, db.ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    declaration_id = db.Column(
        db.Integer, db.ForeignKey("declarations.id", ondelete="SET NULL"), nullable=True
    )
    rule_id = db.Column(
        db.Integer, db.ForeignKey("compliance_rules.id", ondelete="SET NULL"), nullable=True
    )
    finding_type = db.Column(db.String(40), nullable=False, index=True)
    severity = db.Column(db.String(30), nullable=False, default="INFO")
    message = db.Column(db.Text, nullable=False)
    evidence = db.Column(db.Text, nullable=True, default="")
    recommendation = db.Column(db.Text, nullable=True, default="")
    review_status = db.Column(db.String(40), nullable=False, default="OPEN")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)

    inspection = db.relationship("Inspection", back_populates="findings")
    declaration = db.relationship("Declaration", back_populates="findings")
    rule = db.relationship("ComplianceRule", back_populates="findings")

    def to_dict(self):
        return {
            "id": self.id,
            "inspection_id": self.inspection_id,
            "declaration_id": self.declaration_id,
            "rule_id": self.rule_id,
            "rule_code": self.rule.rule_code if self.rule else None,
            "rule_name": self.rule.rule_name if self.rule else None,
            "legal_reference": self.rule.legal_reference if self.rule else None,
            "source_url": self.rule.source_url if self.rule else None,
            "rule_version": self.rule.rule_version if self.rule else None,
            "finding_type": self.finding_type,
            "severity": self.severity,
            "message": self.message,
            "evidence": self.evidence or "",
            "recommendation": self.recommendation or "",
            "review_status": self.review_status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
