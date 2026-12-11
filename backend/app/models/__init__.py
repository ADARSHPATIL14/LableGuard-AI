from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate

db = SQLAlchemy()
migrate = Migrate()

from app.models.user import User  # noqa: E402, F401
from app.models.product import Product  # noqa: E402, F401
from app.models.inspection import Inspection, InspectionImage  # noqa: E402, F401
from app.models.declaration import Declaration  # noqa: E402, F401
from app.models.compliance_rule import ComplianceRule  # noqa: E402, F401
from app.models.inspection_finding import InspectionFinding  # noqa: E402, F401
from app.models.report import Report  # noqa: E402, F401
from app.models.food_analysis import FoodAnalysisRevision  # noqa: E402, F401
