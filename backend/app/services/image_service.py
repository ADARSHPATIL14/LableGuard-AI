import hashlib
import logging
import uuid
from pathlib import Path
from app.models import db, InspectionImage
from app.utils.validators import validate_uploaded_image

logger = logging.getLogger(__name__)


def save_inspection_images(
    inspection_id: int,
    file_storages: list,
    upload_root: str,
    max_bytes: int,
):
    """Validate and persist uploaded images safely with UUID filenames."""
    if not file_storages:
        return [], "At least one packaging image is required."

    validated_items = []
    for fs in file_storages:
        ok, err, meta = validate_uploaded_image(fs, max_bytes=max_bytes)
        if not ok:
            return [], err
        validated_items.append((fs, meta))

    base_dir = Path(upload_root).resolve()
    target_dir = (base_dir / f"inspection_{inspection_id}").resolve()
    if not target_dir.is_relative_to(base_dir):
        return [], "Invalid storage directory path."
    target_dir.mkdir(parents=True, exist_ok=True)

    saved_records = []
    try:
        for fs, meta in validated_items:
            stored_name = f"{uuid.uuid4().hex}.{meta['ext']}"
            dest_path = target_dir / stored_name
            record = InspectionImage(
                inspection_id=inspection_id,
                original_filename=(fs.filename or stored_name)[:255],
                stored_filename=stored_name,
                file_path=str(dest_path),
                file_type=meta["mime"],
                file_size=meta["size"],
                image_hash=hashlib.sha256(meta["raw_bytes"]).hexdigest(),
            )
            with dest_path.open("xb") as output:
                saved_records.append(record)
                output.write(meta["raw_bytes"])
            db.session.add(record)
    except Exception:
        delete_inspection_files(saved_records, upload_root)
        db.session.rollback()
        raise

    return saved_records, None


def resolve_safe_image_path(image: InspectionImage, upload_root: str):
    base_dir = Path(upload_root).resolve()
    candidate = Path(image.file_path).resolve()
    expected_dir = base_dir / f"inspection_{image.inspection_id}"
    if candidate.parent != expected_dir or not candidate.is_file():
        return None
    return candidate


def delete_inspection_files(images: list, upload_root: str):
    dirs_to_check = set()
    for img in images:
        p = resolve_safe_image_path(img, upload_root)
        if p:
            dirs_to_check.add(p.parent)
            try:
                p.unlink()
            except OSError as exc:
                logger.warning("Could not remove inspection image (%s)", type(exc).__name__)
    for folder in dirs_to_check:
        try:
            if folder.exists() and not any(folder.iterdir()):
                folder.rmdir()
        except OSError as exc:
            logger.warning("Could not remove empty inspection directory (%s)", type(exc).__name__)
