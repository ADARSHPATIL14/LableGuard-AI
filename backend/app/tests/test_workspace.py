def test_default_workspace_and_settings_persistence(client):
    # No auth endpoints or tokens required
    res = client.get("/api/settings")
    assert res.status_code == 200
    data = res.get_json()["data"]
    assert data["workspace"]["name"] == "Adarsh Patil"

    # Update workspace profile & preferences
    prof = client.put(
        "/api/settings/profile",
        json={
            "full_name": "QC Inspection Desk",
            "email": "qc@company.in",
            "account_type": "Manufacturer",
            "organization_name": "Acme Foods Ltd",
        },
    )
    assert prof.status_code == 200
    assert prof.get_json()["data"]["workspace"]["name"] == "QC Inspection Desk"

    prefs = client.put(
        "/api/settings",
        json={"compactTables": True, "language": "English (US)"},
    )
    assert prefs.status_code == 200
    assert prefs.get_json()["data"]["settings"]["compactTables"] is True

    # Auth endpoints are removed
    assert client.post("/api/auth/login", json={}).status_code == 404
    assert client.post("/api/auth/register", json={}).status_code == 404


def test_default_workspace_isolates_foreign_records(app, client):
    from app.models import db, User, Product, Inspection

    # Ensure default workspace is created first (id=1)
    res = client.get("/api/settings")
    assert res.status_code == 200

    with app.app_context():
        other = User(
            full_name="Foreign Workspace",
            email="other@labelguard.local",
            account_type="Retailer",
        )
        other.set_password("NotUsed123!")
        db.session.add(other)
        db.session.flush()

        foreign_prod = Product(
            user_id=other.id,
            product_name="Foreign Product",
            category="Packaged Food",
        )
        db.session.add(foreign_prod)
        db.session.flush()
        foreign_prod_id = foreign_prod.id

        foreign_ins = Inspection(
            user_id=other.id,
            product_id=foreign_prod.id,
            inspection_number="INS-FOREIGN-1",
            product_name="Foreign Product",
            product_category="Packaged Food",
        )
        db.session.add(foreign_ins)
        db.session.commit()
        foreign_ins_id = foreign_ins.id

    assert client.get("/api/products").get_json()["data"]["products"] == []
    assert client.get(f"/api/products/{foreign_prod_id}").status_code == 404
    assert client.get("/api/inspections").get_json()["data"]["inspections"] == []
    assert client.get(f"/api/inspections/{foreign_ins_id}").status_code == 404


def test_records_persist_across_app_restart(tmp_path):
    from app import create_app
    from app.models import db
    from app.seed.seed_rules import seed_compliance_rules

    db_file = (tmp_path / "persist_test.db").as_posix()
    overrides = {
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
        "UPLOAD_FOLDER": str(tmp_path / "uploads"),
        "REPORT_FOLDER": str(tmp_path / "reports"),
    }
    app1 = create_app("testing", overrides)
    with app1.app_context():
        db.create_all()
        seed_compliance_rules()
        assert db.engine.url.database == db_file

    c1 = app1.test_client()
    p_res = c1.post(
        "/api/products",
        json={
            "product_name": "Persisted Tea Pack",
            "brand_name": "AssamLeaf",
            "category": "Packaged Food",
        },
    )
    assert p_res.status_code == 201
    prod_id = p_res.get_json()["data"]["product"]["id"]

    # Simulate application restart with a fresh Flask app instance pointing to same DB
    assert (tmp_path / "persist_test.db").is_file()
    app2 = create_app("testing", overrides)
    c2 = app2.test_client()

    fetched = c2.get(f"/api/products/{prod_id}")
    assert fetched.status_code == 200
    assert fetched.get_json()["data"]["product"]["name"] == "Persisted Tea Pack"
