import os
from dataclasses import dataclass
from pathlib import Path

from app.config import BACKEND_DIR


DEFAULT_MODEL_CACHE = str(BACKEND_DIR / "instance" / "paddlex")


@dataclass(frozen=True)
class OCRConfig:
    language: str = "en"
    device: str = "cpu"
    detection_model_dir: str | None = None
    recognition_model_name: str | None = None
    recognition_model_dir: str | None = None
    orientation_model_dir: str | None = None
    startup_timeout_seconds: int = 60
    timeout_seconds: int = 75
    min_dimension_px: int = 900
    max_dimension_px: int = 1800
    model_cache_dir: str = DEFAULT_MODEL_CACHE
    geometry_retry: bool = True  # Only the offline benchmark opts out for historical comparisons.
    detection_model_name: str | None = None
    detection_limit_px: int = 1600
    textline_orientation: bool = False


def get_ocr_config(app_config: dict | None = None) -> OCRConfig:
    settings = app_config or {}

    def value(key, default=None):
        result = settings.get(key, os.environ.get(key, default))
        return result.strip() if isinstance(result, str) else result

    def bounded_int(key, default, maximum, minimum=1):
        try:
            return max(minimum, min(maximum, int(value(key, default))))
        except (TypeError, ValueError):
            return default

    def path(key, default=None):
        raw = value(key)
        return str(BACKEND_DIR / Path(raw).expanduser()) if raw else default

    language = value("OCR_LANGUAGE", "en") or "en"
    return OCRConfig(
        language="en" if language == "eng" else language,
        device=value("PADDLE_OCR_DEVICE", "cpu") or "cpu",
        detection_model_dir=path("PADDLE_OCR_DETECTION_MODEL_DIR"),
        recognition_model_name=value("PADDLE_OCR_RECOGNITION_MODEL_NAME") or None,
        recognition_model_dir=path("PADDLE_OCR_RECOGNITION_MODEL_DIR"),
        orientation_model_dir=path("PADDLE_OCR_ORIENTATION_MODEL_DIR"),
        startup_timeout_seconds=bounded_int("PADDLE_OCR_STARTUP_TIMEOUT_SECONDS", 60, 300),
        timeout_seconds=bounded_int("OCR_TIMEOUT_SECONDS", 75, 180),
        max_dimension_px=bounded_int("PADDLE_OCR_MAX_DIMENSION_PX", 1800, 3200, 900),
        model_cache_dir=path("PADDLE_PDX_CACHE_HOME", DEFAULT_MODEL_CACHE),
        detection_model_name=value("PADDLE_OCR_DETECTION_MODEL_NAME") or None,
        detection_limit_px=bounded_int("PADDLE_OCR_DETECTION_LIMIT_PX", 1600, 3200, 640),
        textline_orientation=str(value("PADDLE_OCR_TEXTLINE_ORIENTATION", "")).lower() in {"1", "true"},
    )
