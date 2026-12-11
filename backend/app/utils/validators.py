import re
from io import BytesIO
from PIL import Image, UnidentifiedImageError
from flask import request
from werkzeug.exceptions import BadRequest

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

VALID_ACCOUNT_TYPES = {"Consumer", "Manufacturer", "Retailer", "Inspector", "Other"}

VALID_PRODUCT_CATEGORIES = {
    "Packaged Food",
    "Cosmetics",
    "Household Products",
    "Electronics",
    "Imported Products",
    "Other Packaged Commodities",
}

ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png"}
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG"}
ALLOWED_MIME_TYPES = {"image/jpeg", "image/jpg", "image/png"}
MAX_IMAGE_PIXELS = 24_000_000
MAX_INSPECTION_IMAGES = 10


def validate_fields(data, text_fields=None, bool_fields=()):
    if not isinstance(data, dict):
        raise BadRequest("Expected a JSON object.")
    for key, limit in (text_fields or {}).items():
        value = data.get(key)
        if value is not None and (not isinstance(value, str) or len(value) > limit):
            raise BadRequest(f"{key} must be text of at most {limit} characters.")
    for key in bool_fields:
        if key in data and not isinstance(data[key], bool):
            raise BadRequest(f"{key} must be a boolean.")
    return data


def json_fields(text_fields=None, bool_fields=()):
    data = request.get_json() if request.is_json else {}
    return validate_fields(data, text_fields, bool_fields)


def validate_email(email: str) -> bool:
    return bool(email and EMAIL_REGEX.match(email.strip()))


def validate_password(password: str):
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    return True, None


def validate_account_type(account_type: str) -> bool:
    return account_type in VALID_ACCOUNT_TYPES


def validate_category(category: str) -> bool:
    return category in VALID_PRODUCT_CATEGORIES


def validate_uploaded_image(file_storage, max_bytes: int):
    """Validate extension, MIME type, size, and actual image bytes with Pillow."""
    filename = (file_storage.filename or "").strip()
    if not filename or "." not in filename:
        return False, "File must have a valid .jpg, .jpeg, or .png extension.", None

    ext = filename.rsplit(".", 1)[-1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        return False, f"Unsupported file extension '.{ext}'. Use JPG, JPEG, or PNG.", None

    mime = (file_storage.mimetype or "").lower()
    if mime and mime not in ALLOWED_MIME_TYPES:
        return False, f"Unsupported MIME type '{mime}'.", None

    raw_bytes = file_storage.read()
    file_storage.seek(0)

    if not raw_bytes:
        return False, f"'{filename}' is empty (0 bytes).", None

    if len(raw_bytes) > max_bytes:
        mb = round(max_bytes / (1024 * 1024), 1)
        return False, f"'{filename}' exceeds the maximum size of {mb} MB.", None

    try:
        with Image.open(BytesIO(raw_bytes)) as img:
            img_format = (img.format or "").upper()
            if img_format not in ALLOWED_IMAGE_FORMATS:
                return False, f"'{filename}' is not a valid JPEG or PNG image.", None
            if img_format != ("PNG" if ext == "png" else "JPEG"):
                return False, f"'{filename}' does not match its image extension.", None
            if img.width * img.height > MAX_IMAGE_PIXELS or min(img.size) < 10:
                return False, f"'{filename}' has unsupported image dimensions.", None
            img.verify()
        with Image.open(BytesIO(raw_bytes)) as img:
            img.load()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError):
        return False, f"'{filename}' appears corrupted or is not a valid image.", None

    return True, None, {
        "ext": ext,
        "mime": "image/png" if ext == "png" else "image/jpeg",
        "size": len(raw_bytes),
        "raw_bytes": raw_bytes,
    }
