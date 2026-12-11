from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from app.models import db


def _utcnow():
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    account_type = db.Column(db.String(40), nullable=False, default="Consumer")
    organization_name = db.Column(db.String(160), nullable=True, default="")
    preferred_language = db.Column(db.String(60), nullable=False, default="English (India)")
    email_alerts = db.Column(db.Boolean, nullable=False, default=True)
    review_reminders = db.Column(db.Boolean, nullable=False, default=True)
    weekly_digest = db.Column(db.Boolean, nullable=False, default=False)
    compact_tables = db.Column(db.Boolean, nullable=False, default=False)
    retain_session_previews = db.Column(db.Boolean, nullable=False, default=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    products = db.relationship("Product", back_populates="user", lazy="dynamic")
    inspections = db.relationship("Inspection", back_populates="user", lazy="dynamic")
    reports = db.relationship("Report", back_populates="user", lazy="dynamic")

    def set_password(self, raw_password: str):
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    def to_dict(self):
        return {
            "id": self.id,
            "full_name": self.full_name,
            "name": self.full_name,
            "email": self.email,
            "account_type": self.account_type,
            "accountType": self.account_type,
            "organization_name": self.organization_name or "",
            "organization": self.organization_name or "",
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def settings_dict(self):
        return {
            "language": self.preferred_language,
            "emailAlerts": self.email_alerts,
            "reviewReminders": self.review_reminders,
            "weeklyDigest": self.weekly_digest,
            "compactTables": self.compact_tables,
            "retainSessionPreviews": self.retain_session_previews,
        }
