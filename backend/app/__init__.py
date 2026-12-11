import os
from pathlib import Path
from flask import Flask
from flask_cors import CORS
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import BadRequest, RequestEntityTooLarge

from app.config import CONFIG_MAP
from app.models import db, migrate
from app.routes import register_blueprints
from app.utils.response import api_success, api_error


def create_app(config_name: str | None = None, config_overrides: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.url_map.strict_slashes = False
    env_name = config_name or os.getenv("FLASK_ENV", "development")
    cfg_cls = CONFIG_MAP.get(env_name, CONFIG_MAP["development"])
    app.config.from_object(cfg_cls)
    if config_overrides:
        app.config.update(config_overrides)

    # Ensure instance, upload, and report directories exist
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["REPORT_FOLDER"]).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    migrate.init_app(app, db)
    CORS(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=False,
    )

    register_blueprints(app)

    @app.get("/api/health")
    def health():
        return api_success({"status": "ok", "service": "labelguard-api"})

    @app.errorhandler(SQLAlchemyError)
    def _db_error(_err):
        db.session.rollback()
        app.logger.error("Database operation failed (%s)", type(_err).__name__)
        return api_error(
            "Database operation failed. Check the database configuration and server logs.",
            status_code=503,
            code="DATABASE_ERROR",
        )

    @app.errorhandler(BadRequest)
    def _invalid_request(err):
        return api_error(err.description, status_code=400, code="BAD_REQUEST")

    @app.errorhandler(RequestEntityTooLarge)
    def _too_large(_err):
        return api_error(
            f"Upload exceeds the {app.config['MAX_CONTENT_LENGTH'] / 1024**2:g} MB request limit.",
            status_code=413,
            code="PAYLOAD_TOO_LARGE",
        )

    @app.errorhandler(404)
    def _not_found(_err):
        return api_error("Requested API endpoint was not found.", status_code=404, code="NOT_FOUND")

    @app.errorhandler(500)
    def _internal_error(_err):
        return api_error("Internal server error.", status_code=500, code="INTERNAL_ERROR")

    return app
