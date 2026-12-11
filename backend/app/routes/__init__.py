from app.routes.dashboard import dashboard_bp
from app.routes.products import products_bp
from app.routes.inspections import inspections_bp
from app.routes.reports import reports_bp
from app.routes.analytics import analytics_bp
from app.routes.settings import settings_bp


def register_blueprints(app):
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(products_bp)
    app.register_blueprint(inspections_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(settings_bp)
