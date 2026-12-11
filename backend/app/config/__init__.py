import os
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BACKEND_DIR / ".env")


def _resolve_folder(env_key: str, default_name: str) -> Path:
    raw = os.getenv(env_key, default_name)
    p = Path(raw)
    if not p.is_absolute():
        p = BACKEND_DIR / p
    p.mkdir(parents=True, exist_ok=True)
    return p


class BaseConfig:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-insecure-secret-change-in-prod")

    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(BACKEND_DIR / 'instance' / 'labelguard_dev.db').as_posix()}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
    }

    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH", 10 * 1024 * 1024))
    UPLOAD_FOLDER = str(_resolve_folder("UPLOAD_FOLDER", "uploads"))
    REPORT_FOLDER = str(_resolve_folder("REPORT_FOLDER", "generated_reports"))

    OCR_LANGUAGE = os.getenv("OCR_LANGUAGE", "en")
    PADDLE_OCR_DEVICE = os.getenv("PADDLE_OCR_DEVICE", "cpu")
    PADDLE_OCR_STARTUP_TIMEOUT_SECONDS = os.getenv("PADDLE_OCR_STARTUP_TIMEOUT_SECONDS", "60")
    PADDLE_OCR_DETECTION_MODEL_DIR = os.getenv("PADDLE_OCR_DETECTION_MODEL_DIR")
    PADDLE_OCR_RECOGNITION_MODEL_NAME = os.getenv("PADDLE_OCR_RECOGNITION_MODEL_NAME")
    PADDLE_OCR_RECOGNITION_MODEL_DIR = os.getenv("PADDLE_OCR_RECOGNITION_MODEL_DIR")
    PADDLE_OCR_ORIENTATION_MODEL_DIR = os.getenv("PADDLE_OCR_ORIENTATION_MODEL_DIR")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    FOOD_ANALYSIS_ENABLED = os.getenv("FOOD_ANALYSIS_ENABLED", "1").lower() in {"1", "true"}
    FOOD_RATINGS_ENABLED = os.getenv("FOOD_RATINGS_ENABLED", "0").lower() in {"1", "true"}

    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if origin.strip()
    ]


class DevelopmentConfig(BaseConfig):
    DEBUG = os.getenv("FLASK_DEBUG", "").lower() in {"1", "true"}


class TestingConfig(BaseConfig):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {}
    GEMINI_API_KEY = ""


class ProductionConfig(BaseConfig):
    DEBUG = False


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
