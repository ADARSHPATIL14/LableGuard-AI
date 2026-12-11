from io import BytesIO
from types import SimpleNamespace
from PIL import Image, ImageDraw, ImageFont
import pytest

from app import create_app
from app.models import db
from app.seed.seed_rules import seed_compliance_rules
from app.services.text_processing import parse_paddle_prediction


@pytest.fixture()
def app(tmp_path):
    application = create_app("testing", {
        # The inspection routes and worker use separate database connections.
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
        "UPLOAD_FOLDER": str(tmp_path / "uploads"),
        "REPORT_FOLDER": str(tmp_path / "reports"),
    })

    with application.app_context():
        db.create_all()
        seed_compliance_rules()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture
def paddle_predictions(monkeypatch):
    """Feed controlled recognition output through the real OCR normalization."""
    def install(*panels):
        outputs = iter(panels)

        def predict(pixels, _config, _timeout):
            assert pixels.ndim == 3 and pixels.shape[2] == 3
            lines = next(outputs)
            return parse_paddle_prediction({"rec_texts": lines, "rec_scores": [0.93] * len(lines)})

        monkeypatch.setattr("app.services.ocr_service.paddle_engine",
                            SimpleNamespace(ensure_ready=lambda _: None, predict=predict))
    return install


def make_label_image_bytes(lines=None, fmt="PNG") -> BytesIO:
    """Create a realistic high-resolution synthetic label image for real OCR & upload tests."""
    img = Image.new("RGB", (1400, 760), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=34)
    text_lines = lines or [
        "SURYABAKE BUTTER CRUNCH BISCUITS",
        "Net Weight: 500 g",
        "MRP: Rs. 120.00 (Incl. of all taxes)",
        "Manufactured by: ABC Industries Pvt Ltd, Pune",
        "Country of Origin: India",
        "PKD 10/2026  Best Before: 9 months",
        "Consumer Care: 1800-111-0148 care@suryabake.in",
    ]
    y = 48
    for line in text_lines:
        draw.text((48, y), line, fill=(15, 23, 42), font=font)
        y += 88

    buf = BytesIO()
    img.save(buf, format=fmt)
    buf.seek(0)
    return buf
