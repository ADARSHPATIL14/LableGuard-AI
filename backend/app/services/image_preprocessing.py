from pathlib import Path
import re
import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
from app.utils.validators import MAX_IMAGE_PIXELS


class CorruptedImageError(ValueError):
    """Raised when an uploaded image file is missing, empty, or unreadable."""


def load_and_validate_image(image_path: str) -> np.ndarray:
    """Load an image via Pillow (fixing EXIF orientation) and return OpenCV BGR array."""
    if not image_path:
        raise CorruptedImageError("Stored image file is unavailable.")
    path = Path(image_path)
    if not path.is_file() or path.stat().st_size == 0:
        raise CorruptedImageError(f"Image file '{path.name}' is missing or empty.")

    try:
        with Image.open(path) as pil_img:
            if pil_img.width * pil_img.height > MAX_IMAGE_PIXELS:
                raise CorruptedImageError("Image dimensions exceed the supported OCR limit.")
            pil_img = ImageOps.exif_transpose(pil_img)
            rgb = np.array(pil_img.convert("RGB"))
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise CorruptedImageError("Stored image could not be decoded.") from exc

    if rgb.size == 0 or rgb.shape[0] < 10 or rgb.shape[1] < 10:
        raise CorruptedImageError(f"Image '{path.name}' dimensions are too small for OCR.")

    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def resize_preserving_aspect(
    bgr: np.ndarray, min_dim: int = 1000, max_dim: int = 2400
) -> np.ndarray:
    """Upscale small label photos and cap oversized photos while preserving aspect ratio."""
    height, width = bgr.shape[:2]
    current_min = min(height, width)
    current_max = max(height, width)

    scale = min(2.5, max(1.0, min_dim / current_min), max_dim / current_max)
    if scale == 1:
        return bgr
    return cv2.resize(
        bgr, (max(1, round(width * scale)), max(1, round(height * scale))),
        interpolation=cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA,
    )


def deskew_if_needed(gray: np.ndarray) -> np.ndarray:
    """Apply subtle deskew only when a clear slight tilt (0.8° to 10°) is detected."""
    try:
        edges = cv2.Canny(gray, 60, 180)
        lines = cv2.HoughLinesP(
            edges, 1, np.pi / 180, threshold=120, minLineLength=120, maxLineGap=15
        )
        if lines is None or len(lines) < 3:
            return gray

        angles = []
        for x1, y1, x2, y2 in lines.reshape(-1, 4)[:40]:
            if x2 == x1:
                continue
            angle = np.degrees(np.arctan2(y2 - y1, x2 - x1))
            if -10.0 <= angle <= 10.0:
                angles.append(angle)

        if len(angles) < 3:
            return gray

        median_angle = float(np.median(angles))
        if abs(median_angle) < 0.8:
            return gray

        h, w = gray.shape[:2]
        center = (w // 2, h // 2)
        matrix = cv2.getRotationMatrix2D(center, median_angle, 1.0)
        return cv2.warpAffine(
            gray,
            matrix,
            (w, h),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_REPLICATE,
        )
    except cv2.error:
        return gray


def prepare_ocr_variants(
    image_path: str, min_dim: int = 900, max_dim: int = 1800
) -> list[tuple[str, np.ndarray]]:
    """
    Prepare the color input and a contrast-enhanced retry in memory
    while leaving the original uploaded file untouched.
    """
    bgr = load_and_validate_image(image_path)
    resized = resize_preserving_aspect(bgr, min_dim=min_dim, max_dim=max_dim)
    gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
    denoised = cv2.bilateralFilter(gray, d=5, sigmaColor=40, sigmaSpace=40)
    deskewed = deskew_if_needed(denoised)

    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(deskewed)
    return [
        ("color", resized),
        ("clahe", cv2.cvtColor(clahe, cv2.COLOR_GRAY2BGR)),
    ]


def prepare_aligned_contrast(bgr: np.ndarray) -> np.ndarray:
    """Enhance local contrast without moving any OCR region."""
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    enhanced = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
    return cv2.cvtColor(enhanced, cv2.COLOR_GRAY2BGR)


def prepare_label_focus(pixels, prediction):
    """Isolate a visible nutrition table or dot-matrix stamp in the oriented frame."""
    if not prediction.get("frame") or prediction.get("orientation") not in (0, 90, 180, 270):
        return None
    angle = prediction["orientation"]
    rotations = {90: cv2.ROTATE_90_COUNTERCLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_CLOCKWISE}
    oriented = cv2.rotate(pixels, rotations[angle]) if angle else pixels
    height, width = oriented.shape[:2]
    if tuple(prediction["frame"]) != (height, width):
        return None
    regions = prediction["regions"]
    heading = next((r for r in regions if re.match(r"^nutrition(?:al)?\b", r["text"], re.I)
                    and r["confidence"] >= 0.65), None)
    if heading:
        mask = cv2.inRange(cv2.cvtColor(oriented, cv2.COLOR_BGR2HSV), (0, 0, 90), (180, 105, 255))
        kernel = np.ones((max(5, height // 45), max(5, width // 64)), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        hx, hy, hr, hb = heading["box"]
        for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:8]:
            x, y, w, h = cv2.boundingRect(contour)
            if not (0.08 <= w * h / (width * height) <= 0.66 and 0.20 <= w / width <= 0.85
                    and x - width * 0.03 <= hx <= x + w * 0.35 and y - height * 0.10 <= hy <= y + h * 0.20):
                continue
            left, top = max(0, min(x, hx) - width // 42), max(0, min(y, hy) - height // 32)
            right, bottom = min(width, max(x + w, hr) + width // 65), min(height, max(y + h, hb) + height // 26)
            return "nutrition", oriented[top:bottom, left:right], (left, top)

    price = next((r for r in regions if re.match(r"^(?:Rs\.?|₹|INR)\s*\d", r["text"], re.I)), None)
    compact_date = next((r for r in regions if re.search(r"[A-Z5][A-Z089]{2}\s*[/.-]\s*\d{2}.*[A-Z]", r["text"], re.I)), None)
    if price and compact_date:
        x, y, right, bottom = price["box"]
        dx, dy, dr, db = compact_date["box"]
        if not (-height * 0.02 <= dy - y <= height * 0.18 and abs(x - dx) <= width * 0.15):
            return None
        left, top = max(0, min(x, dx) - width // 28), max(0, min(y, dy) - height // 22)
        right, bottom = min(width, max(right, dr) + width // 10), min(height, max(bottom, db) + height // 17)
        crop = prepare_aligned_contrast(oriented[top:bottom, left:right])
        return "stamp", cv2.erode(crop, np.ones((3, 3), np.uint8)), (left, top)
    return None


def prepare_nutrition_row(crop, regions):
    """Give a dense panel's sodium figures a second read at row scale."""
    heading = next((region for region in regions if re.match(r"^\s*sodium\b", region["text"], re.I)), None)
    if not heading or crop.shape[0] < 500:
        return None
    _, top, _, bottom = heading["box"]
    row_height = bottom - top
    if row_height < 12:
        return None
    height, width = crop.shape[:2]
    left = width // 70
    row_top = max(0, top - round(row_height * 0.72))
    row_bottom = min(height, bottom + round(row_height * 1.10))
    return crop[row_top:row_bottom, left:width - width // 120], (left, row_top)
