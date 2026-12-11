from datetime import date
from app.models import db, ComplianceRule

DEPARTMENT_RULES = "https://consumeraffairs.gov.in/pages/legal-metrology-act"
FSSAI_DATE_RULES = "https://fssai.gov.in/upload/uploadfiles/files/Comp_Labelling%20Display_Version%20VIII_09_09_2025.pdf"

VERIFIED_PACKAGED_FOOD_RULES = [
    {
        "rule_code": "LM-PC-R6-1A",
        "rule_name": "Manufacturer, Packer, or Importer Name & Address",
        "product_category": "Packaged Food",
        "description": (
            "Every package meant for retail sale shall bear the name and complete address of the "
            "manufacturer, or where the manufacturer is not the packer, the name and address of "
            "both manufacturer and packer; for imported packages, the name and address of the importer."
        ),
        "legal_reference": "Legal Metrology (Packaged Commodities) Rules, 2011 — Rule 6(1)(a)",
        "source_url": DEPARTMENT_RULES,
        "rule_version": "LM(PC) Rules 2011 (Consolidated)",
        "applicability_conditions": '{"exempt_under_rule_26a_le_10g_ml": true}',
        "validation_type": "PRESENCE_AND_LENGTH",
        "expected_declaration": "manufacturer",
        "severity": "HIGH",
        "effective_from": date(2011, 4, 1),
    },
    {
        "rule_code": "LM-PC-R6-1AA",
        "rule_name": "Country of Origin Declaration",
        "product_category": "Packaged Food",
        "description": (
            "Imported packages shall declare the country of origin or manufacture or assembly."
        ),
        "legal_reference": "Legal Metrology (Packaged Commodities) Rules, 2011 — Rule 6(1)(aa)",
        "source_url": DEPARTMENT_RULES,
        "rule_version": "LM(PC) 2017 Amendment",
        "applicability_conditions": '{"requires_imported_package": true}',
        "validation_type": "PRESENCE",
        "expected_declaration": "country_of_origin",
        "severity": "MEDIUM",
        "effective_from": date(2018, 1, 1),
    },
    {
        "rule_code": "LM-PC-R6-1B",
        "rule_name": "Common or Generic Name of Commodity",
        "product_category": "Packaged Food",
        "description": (
            "The common or generic name of the commodity contained in the package must be clearly "
            "declared on the label."
        ),
        "legal_reference": "Legal Metrology (Packaged Commodities) Rules, 2011 — Rule 6(1)(b)",
        "source_url": DEPARTMENT_RULES,
        "rule_version": "LM(PC) Rules 2011",
        "applicability_conditions": '{"exempt_under_rule_26a_le_10g_ml": true}',
        "validation_type": "PRESENCE",
        "expected_declaration": "product_name",
        "severity": "MEDIUM",
        "effective_from": date(2011, 4, 1),
    },
    {
        "rule_code": "LM-PC-R6-1C",
        "rule_name": "Net Quantity in Standard Units",
        "product_category": "Packaged Food",
        "description": (
            "Net quantity of the commodity contained in the package must be declared in standard "
            "metric units of weight (g, kg), volume (ml, l), or number."
        ),
        "legal_reference": "Legal Metrology (Packaged Commodities) Rules, 2011 — Rule 6(1)(c)",
        "source_url": DEPARTMENT_RULES,
        "rule_version": "LM(PC) Rules 2011",
        "applicability_conditions": '{"rule_26a_threshold_note": "Packages <= 10g/10ml may qualify for Rule 26(a) exemption"}',
        "validation_type": "UNIT_FORMAT",
        "expected_declaration": "net_quantity",
        "severity": "HIGH",
        "effective_from": date(2011, 4, 1),
    },
    {
        "rule_code": "LM-PC-R6-1D-FSSAI",
        "rule_name": "Date Declaration (Food Package Harmonization)",
        "product_category": "Packaged Food",
        "description": (
            "Packages must bear month and year of manufacture/packing/import; per Rule 6(1) "
            "Explanation III, food articles are governed by date-marking specifications under the "
            "Food Safety and Standards Act, 2006 (Best Before / Use By / Date of Manufacture)."
        ),
        "legal_reference": "Legal Metrology (PC) Rules, 2011 — Rule 6(1)(d), read with FSSAI Labelling and Display Regulations, 2020, regulation 5(10)",
        "source_url": FSSAI_DATE_RULES,
        "rule_version": "FSSAI Labelling and Display Regulations, 2020",
        "applicability_conditions": '{"food_fssai_governed": true}',
        "validation_type": "DATE_FORMAT",
        "expected_declaration": "date_declaration",
        "severity": "HIGH",
        "effective_from": date(2011, 4, 1),
    },
    {
        "rule_code": "LM-PC-R6-1E",
        "rule_name": "Retail Sale Price (MRP Inclusive of All Taxes)",
        "product_category": "Packaged Food",
        "description": (
            "Every retail package must declare the Maximum Retail Price (MRP) inclusive of all "
            "taxes in Indian currency (₹ / Rs.)."
        ),
        "legal_reference": "Legal Metrology (Packaged Commodities) Rules, 2011 — Rule 6(1)(e)",
        "source_url": DEPARTMENT_RULES,
        "rule_version": "LM(PC) Rules 2011 (Consolidated)",
        "applicability_conditions": '{"exempt_under_rule_26a_le_10g_ml": true}',
        "validation_type": "MRP_NUMERIC",
        "expected_declaration": "mrp",
        "severity": "HIGH",
        "effective_from": date(2011, 4, 1),
    },
    {
        "rule_code": "LM-PC-R6-2",
        "rule_name": "Consumer Care Contact Details",
        "product_category": "Packaged Food",
        "description": (
            "Every package shall bear the name, address, telephone number, and e-mail address of "
            "the person or office who can be contacted in case of consumer complaints."
        ),
        "legal_reference": "Legal Metrology (Packaged Commodities) Rules, 2011 — Rule 6(2)",
        "source_url": DEPARTMENT_RULES,
        "rule_version": "LM(PC) Amendment Rules 2017",
        "applicability_conditions": '{"exempt_under_rule_26a_le_10g_ml": true}',
        "validation_type": "CONTACT_DETAILS",
        "expected_declaration": "consumer_care",
        "severity": "MEDIUM",
        "effective_from": date(2018, 1, 1),
    },
]


def seed_compliance_rules() -> int:
    """Idempotently seed verified Legal Metrology compliance rules without duplicating."""
    inserted = 0
    for rule_data in VERIFIED_PACKAGED_FOOD_RULES:
        existing = ComplianceRule.query.filter_by(rule_code=rule_data["rule_code"]).first()
        if existing:
            continue
        rule = ComplianceRule(**rule_data)
        db.session.add(rule)
        inserted += 1
    if inserted:
        db.session.commit()
    return inserted
