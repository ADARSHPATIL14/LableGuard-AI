from datetime import datetime, timezone
from app.models import db


def _utcnow():
    return datetime.now(timezone.utc)


class ComplianceRule(db.Model):
    __tablename__ = "compliance_rules"

    id = db.Column(db.Integer, primary_key=True)
    rule_code = db.Column(db.String(60), unique=True, nullable=False, index=True)
    rule_name = db.Column(db.String(200), nullable=False)
    product_category = db.Column(db.String(80), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    legal_reference = db.Column(db.String(255), nullable=False)
    source_url = db.Column(db.String(500), nullable=False)
    rule_version = db.Column(db.String(60), nullable=False)
    applicability_conditions = db.Column(db.Text, nullable=True, default="{}")
    validation_type = db.Column(db.String(60), nullable=False)
    expected_declaration = db.Column(db.String(60), nullable=False)
    severity = db.Column(db.String(30), nullable=False, default="MEDIUM")
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    effective_from = db.Column(db.Date, nullable=True)
    effective_until = db.Column(db.Date, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    findings = db.relationship("InspectionFinding", back_populates="rule")

    def to_dict(self):
        return {
            "id": self.id,
            "rule_code": self.rule_code,
            "rule_name": self.rule_name,
            "product_category": self.product_category,
            "description": self.description,
            "legal_reference": self.legal_reference,
            "source_url": self.source_url,
            "rule_version": self.rule_version,
            "applicability_conditions": self.applicability_conditions,
            "validation_type": self.validation_type,
            "expected_declaration": self.expected_declaration,
            "severity": self.severity,
            "is_active": self.is_active,
            "effective_from": self.effective_from.isoformat() if self.effective_from else None,
            "effective_until": self.effective_until.isoformat() if self.effective_until else None,
        }
