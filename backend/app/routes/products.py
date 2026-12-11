import uuid
from flask import Blueprint, request
from sqlalchemy import desc, or_
from app.models import db, Product, Inspection, Report
from app.utils.response import api_success, api_error
from app.utils.validators import json_fields, validate_category
from app.utils.decorators import current_user_id

products_bp = Blueprint("products", __name__, url_prefix="/api/products")
PRODUCT_FIELDS = {
    "product_name": 180, "name": 180, "category": 80, "brand_name": 120, "brand": 120,
    "manufacturer": 200, "sku": 80, "description": 10000,
}


@products_bp.get("")
def list_products():
    uid = current_user_id()
    q = (request.args.get("search") or "").strip()
    category = (request.args.get("category") or "").strip()

    query = Product.query.filter_by(user_id=uid)
    if q:
        like_q = f"%{q}%"
        query = query.filter(
            or_(
                Product.product_name.ilike(like_q),
                Product.brand_name.ilike(like_q),
                Product.sku.ilike(like_q),
                Product.manufacturer.ilike(like_q),
            )
        )
    if category and category != "All":
        query = query.filter_by(category=category)

    items = query.order_by(desc(Product.updated_at)).all()
    return api_success({"products": [p.to_dict() for p in items]})


@products_bp.post("")
def create_product():
    uid = current_user_id()
    data = json_fields(PRODUCT_FIELDS)
    name = (data.get("product_name") or data.get("name") or "").strip()
    category = (data.get("category") or "").strip()

    if not name:
        return api_error("Product name is required.", status_code=400)
    if not validate_category(category):
        return api_error("Valid product category is required.", status_code=400)

    product = Product(
        user_id=uid,
        product_name=name,
        brand_name=(data.get("brand_name") or data.get("brand") or "").strip(),
        category=category,
        manufacturer=(data.get("manufacturer") or "").strip(),
        sku=(data.get("sku") or f"SKU-{uuid.uuid4().hex[:6].upper()}").strip(),
        description=(data.get("description") or "").strip(),
    )
    db.session.add(product)
    db.session.commit()
    return api_success({"product": product.to_dict()}, status_code=201)


@products_bp.get("/<int:product_id>")
def get_product(product_id: int):
    uid = current_user_id()
    product = Product.query.filter_by(id=product_id, user_id=uid).first()
    if not product:
        return api_error("Product not found.", status_code=404, code="NOT_FOUND")

    inspections = (
        Inspection.query.filter_by(product_id=product.id, user_id=uid)
        .order_by(desc(Inspection.created_at))
        .all()
    )
    inspection_ids = [i.id for i in inspections]
    reports = (
        Report.query.filter(Report.inspection_id.in_(inspection_ids), Report.user_id == uid)
        .order_by(desc(Report.generated_at))
        .all()
        if inspection_ids
        else []
    )
    latest_images = [img.to_dict() for img in inspections[0].images] if inspections else []

    return api_success(
        {
            "product": product.to_dict(),
            "inspections": [i.to_summary_dict() for i in inspections],
            "reports": [r.to_dict() for r in reports],
            "images": latest_images,
        }
    )


@products_bp.put("/<int:product_id>")
def update_product(product_id: int):
    uid = current_user_id()
    product = Product.query.filter_by(id=product_id, user_id=uid).first()
    if not product:
        return api_error("Product not found.", status_code=404, code="NOT_FOUND")

    data = json_fields(PRODUCT_FIELDS)
    if "product_name" in data or "name" in data:
        new_name = (data.get("product_name") or data.get("name") or "").strip()
        if not new_name:
            return api_error("Product name cannot be empty.", status_code=400)
        product.product_name = new_name
    if "category" in data:
        cat = (data.get("category") or "").strip()
        if not validate_category(cat):
            return api_error("Invalid product category.", status_code=400)
        product.category = cat
    if "brand_name" in data or "brand" in data:
        product.brand_name = (data.get("brand_name") or data.get("brand") or "").strip()
    if "manufacturer" in data:
        product.manufacturer = (data.get("manufacturer") or "").strip()
    if "sku" in data:
        product.sku = (data.get("sku") or "").strip()
    if "description" in data:
        product.description = (data.get("description") or "").strip()

    db.session.commit()
    return api_success({"product": product.to_dict()}, message="Product updated.")


@products_bp.delete("/<int:product_id>")
def delete_product(product_id: int):
    uid = current_user_id()
    product = Product.query.filter_by(id=product_id, user_id=uid).first()
    if not product:
        return api_error("Product not found.", status_code=404, code="NOT_FOUND")

    # Preserve existing inspections cleanly (product_id set NULL)
    db.session.delete(product)
    db.session.commit()
    return api_success({"deleted": True}, message="Product deleted.")


@products_bp.get("/<int:product_id>/inspections")
def product_inspections(product_id: int):
    uid = current_user_id()
    product = Product.query.filter_by(id=product_id, user_id=uid).first()
    if not product:
        return api_error("Product not found.", status_code=404, code="NOT_FOUND")
    rows = (
        Inspection.query.filter_by(product_id=product.id, user_id=uid)
        .order_by(desc(Inspection.created_at))
        .all()
    )
    return api_success({"inspections": [r.to_summary_dict() for r in rows]})
