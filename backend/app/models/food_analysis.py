from datetime import datetime, timezone

from app.models import db


class FoodAnalysisRevision(db.Model):
    __tablename__ = "food_analysis_revisions"
    __table_args__ = (db.UniqueConstraint("inspection_id", "fingerprint", name="uq_food_analysis_input"),)

    id = db.Column(db.Integer, primary_key=True)
    inspection_id = db.Column(db.Integer, db.ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False)
    fingerprint = db.Column(db.String(64), nullable=False)
    status = db.Column(db.String(32), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    snapshot = db.Column(db.JSON, nullable=False)
