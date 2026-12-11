from flask import Blueprint
from app.models import db
from app.services.workspace_service import get_default_workspace_user
from app.utils.response import api_success, api_error
from app.utils.validators import json_fields, validate_email, validate_account_type

settings_bp = Blueprint("settings", __name__, url_prefix="/api/settings")


@settings_bp.get("")
def get_settings():
    workspace = get_default_workspace_user()
    return api_success(
        {
            "settings": workspace.settings_dict(),
            "workspace": workspace.to_dict(),
        }
    )


@settings_bp.put("")
def update_settings():
    workspace = get_default_workspace_user()
    data = json_fields({"language": 60}, (
        "emailAlerts", "reviewReminders", "weeklyDigest", "compactTables", "retainSessionPreviews",
    ))

    if "language" in data:
        language = (data["language"] or "").strip()
        if not language:
            return api_error("Language must not be empty.", status_code=400)
        workspace.preferred_language = language
    if "emailAlerts" in data:
        workspace.email_alerts = bool(data["emailAlerts"])
    if "reviewReminders" in data:
        workspace.review_reminders = bool(data["reviewReminders"])
    if "weeklyDigest" in data:
        workspace.weekly_digest = bool(data["weeklyDigest"])
    if "compactTables" in data:
        workspace.compact_tables = bool(data["compactTables"])
    if "retainSessionPreviews" in data:
        workspace.retain_session_previews = bool(data["retainSessionPreviews"])

    db.session.commit()
    return api_success(
        {"settings": workspace.settings_dict()},
        message="Preferences saved.",
    )


@settings_bp.put("/profile")
def update_workspace_profile():
    workspace = get_default_workspace_user()
    data = json_fields({
        "full_name": 120, "name": 120, "email": 180, "account_type": 40,
        "accountType": 40, "organization_name": 160, "organization": 160,
    })

    full_name = (data.get("full_name") or data.get("name") or workspace.full_name).strip()
    email = (data.get("email") or workspace.email).strip().lower()
    account_type = (
        data.get("account_type") or data.get("accountType") or workspace.account_type
    ).strip()
    organization_name = (
        data.get("organization_name")
        if "organization_name" in data
        else data.get("organization", workspace.organization_name)
    )

    if not full_name or len(full_name) < 2:
        return api_error("Workspace name must be at least 2 characters.", status_code=400)
    if not validate_email(email):
        return api_error("Please enter a valid contact email address.", status_code=400)
    if not validate_account_type(account_type):
        return api_error("Invalid role / account type.", status_code=400)

    workspace.full_name = full_name
    workspace.email = email
    workspace.account_type = account_type
    workspace.organization_name = (organization_name or "").strip()
    db.session.commit()

    return api_success(
        {"workspace": workspace.to_dict()},
        message="Workspace profile updated.",
    )
