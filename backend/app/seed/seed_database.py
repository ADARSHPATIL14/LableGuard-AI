from app import create_app
from app.seed.seed_rules import seed_compliance_rules
from app.services.workspace_service import get_default_workspace_user


def run_seed():
    app = create_app()
    with app.app_context():
        inserted_rules = seed_compliance_rules()
        workspace = get_default_workspace_user()
        print(f"Compliance rules seeded: {inserted_rules} new rule(s) inserted.")
        print(f"Default local workspace active: {workspace.full_name} (ID {workspace.id})")


if __name__ == "__main__":
    run_seed()
