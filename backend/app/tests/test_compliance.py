from app.models import db, User, Inspection, Declaration
from app.services.compliance_service import evaluate_inspection


def test_compliance_engine_handles_partial_coverage_and_small_packs(app):
    with app.app_context():
        user = User(full_name="Tester", email="comp@test.com", account_type="Inspector")
        user.set_password("StrongPass123!")
        db.session.add(user)
        db.session.flush()

        # Case 1: Single-image partial coverage with NOT_DETECTED -> NEEDS_REVIEW (not NON_COMPLIANT)
        ins1 = Inspection(
            user_id=user.id,
            inspection_number="INS-TEST-1",
            product_name="Test Chips",
            product_category="Packaged Food",
            image_count=1,
        )
        db.session.add(ins1)
        db.session.flush()
        db.session.add(
            Declaration(
                inspection_id=ins1.id,
                declaration_key="mrp",
                declaration_name="MRP",
                extracted_value="",
                verification_status="NOT_DETECTED",
            )
        )
        db.session.commit()

        evaluate_inspection(ins1.id)
        assert ins1.overall_result == "NEEDS_REVIEW"

        # Case 2: Unsupported category returns NOT_ASSESSED with honest message
        ins2 = Inspection(
            user_id=user.id,
            inspection_number="INS-TEST-2",
            product_name="LED Bulb",
            product_category="Electronics",
            image_count=2,
        )
        db.session.add(ins2)
        db.session.commit()

        evaluate_inspection(ins2.id)
        assert ins2.overall_result == "NOT_ASSESSED"
        assert any(
            "Category-specific compliance rules are not yet available" in f.message
            for f in ins2.findings
        )

        # Case 3: Small pack <= 10g triggers Rule 26(a) exemption note
        ins3 = Inspection(
            user_id=user.id,
            inspection_number="INS-TEST-3",
            product_name="Spice Sachet",
            product_category="Packaged Food",
            image_count=2,
        )
        db.session.add(ins3)
        db.session.flush()
        db.session.add(
            Declaration(
                inspection_id=ins3.id,
                declaration_key="net_quantity",
                declaration_name="Net Quantity",
                extracted_value="5 g",
                verification_status="DETECTED",
            )
        )
        db.session.commit()

        evaluate_inspection(ins3.id)
        assert any("Rule 26(a)" in f.message for f in ins3.findings)
