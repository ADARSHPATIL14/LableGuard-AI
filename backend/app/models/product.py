from datetime import datetime, timezone
from app.models import db


def _utcnow():
    return datetime.now(timezone.utc)


class Product(db.Model):
    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_name = db.Column(db.String(180), nullable=False)
    brand_name = db.Column(db.String(120), nullable=True, default="")
    category = db.Column(db.String(80), nullable=False, index=True)
    manufacturer = db.Column(db.String(200), nullable=True, default="")
    sku = db.Column(db.String(80), nullable=True, default="")
    description = db.Column(db.Text, nullable=True, default="")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    user = db.relationship("User", back_populates="products")
    inspections = db.relationship(
        "Inspection",
        back_populates="product",
        order_by="desc(Inspection.created_at)",
    )

    def to_dict(self):
        latest = self.inspections[0] if self.inspections else None
        return {
            "id": self.id,
            "user_id": self.user_id,
            "name": self.product_name,
            "product_name": self.product_name,
            "brand": self.brand_name or "",
            "brand_name": self.brand_name or "",
            "category": self.category,
            "manufacturer": self.manufacturer or "",
            "sku": self.sku or f"SKU-{self.id:04d}",
            "description": self.description or "",
            "total_inspections": len(self.inspections),
            "totalInspections": len(self.inspections),
            "last_inspected_date": (
                latest.created_at.strftime("%Y-%m-%d") if latest and latest.created_at else None
            ),
            "lastInspectedDate": (
                latest.created_at.strftime("%Y-%m-%d") if latest and latest.created_at else None
            ),
            "latest_inspection_id": latest.id if latest else None,
            "latestInspectionId": latest.id if latest else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
