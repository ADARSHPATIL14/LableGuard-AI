from app.services.workspace_service import get_default_workspace_user


def current_user_id() -> int:
    return get_default_workspace_user().id
