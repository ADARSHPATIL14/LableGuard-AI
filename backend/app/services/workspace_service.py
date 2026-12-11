from app.models import db, User
from sqlalchemy.exc import IntegrityError


def get_default_workspace_user() -> User:
    """
    Return the active default local workspace profile.
    Reuses the earliest existing record if present so existing products,
    inspections, and reports remain intact across restarts/upgrades.
    """
    existing = User.query.order_by(User.id.asc()).first()
    if existing:
        return existing

    workspace = User(
        full_name="Adarsh Patil",
        email="workspace@labelguard.local",
        account_type="Inspector",
        organization_name="LabelGuard Local Workspace",
    )
    workspace.set_password("local-workspace-disabled-auth")
    db.session.add(workspace)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        workspace = User.query.filter_by(email="workspace@labelguard.local").first()
        if workspace is None:
            raise
    return workspace
