"""Published HSR v9.1 Appendix 1, ordinary solid foods (Category 2)."""

from decimal import Decimal

PROFILE_VERSION = "HSR v9.1 Category 2"
PROFILE_SOURCE = (
    "https://www.healthstarrating.gov.au/sites/default/files/2026-09/"
    "Health%20Star%20Rating%20System%20Implementation%20Guide%20v9.1.pdf"
)

BASELINE_LIMITS = {
    "energy": (335, 670, 1005, 1340, 1675, 2010, 2345, 2680, 3015, 3350, 3685),
    "saturated_fat": (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11.2, 12.5, 13.9, 15.5,
                      17.3, 19.3, 21.6, 24.1, 26.9, 30, 33.5, 37.4, 41.7, 46.6, 52, 58, 64.7, 72.3, 80.6, 90),
    "total_sugars": (5, 8.9, 12.8, 16.8, 20.7, 24.6, 28.5, 32.4, 36.3, 40.3, 44.2,
                     48.1, 52, 55.9, 59.8, 63.8, 67.7, 71.6, 75.5, 79.4, 83.3, 87.3, 91.2, 95.1, 99),
    "sodium": tuple(range(90, 2701, 90)),
}
FIBRE_LIMITS = (0.9, 1.9, 2.8, 3.7, 4.7, 5.4, 6.3, 7.3, 8.4, 9.7, 11.2, 13, 15, 17.3, 20)
PROTEIN_LIMITS = (1.6, 3.2, 4.8, 6.4, 8, 9.6, 11.6, 13.9, 16.7, 20, 24, 28.9, 34.7, 41.6, 50)
STAR_BANDS = ((-11, 5), (-7, 4.5), (-2, 4), (2, 3.5), (6, 3), (11, 2.5),
              (15, 2), (20, 1.5), (24, 1))


def _points(amount, limits, *, inclusive=()):
    amount = Decimal(str(amount))
    return sum(amount > Decimal(str(limit)) or (index in inclusive and amount == Decimal(str(limit)))
               for index, limit in enumerate(limits))


def fvnl_points(composition):
    ordinary = Decimal(composition["ordinary_pct"])
    concentrated = Decimal(composition["concentrated_pct"])
    if ordinary == 0 and concentrated > 0:
        return _points(concentrated, (25, 43, 52, 63, 67, 80, 90, 100), inclusive=range(8))
    weighted = (ordinary + 2 * concentrated) * 100 / (100 + concentrated)
    return _points(weighted, (40, 60, 67, 75, 80, 90, 95, 100), inclusive=(7,))


def score_nutrition(nutrition, composition):
    """Return the auditable calculation, or the exact missing evidence keys."""
    amounts = {key: item["per_100g"] for key, item in nutrition.items() if item["status"] == "VERIFIED"}
    missing = [key for key in (*BASELINE_LIMITS, "fibre") if key not in amounts]
    if composition is None:
        missing.append("fvnl")
    if missing:
        return None, missing

    baseline = {key: _points(amounts[key], limits) for key, limits in BASELINE_LIMITS.items()}
    fvnl = fvnl_points(composition)
    baseline_total = sum(baseline.values())
    protein_eligible = baseline_total < 13 or fvnl >= 5
    if protein_eligible and "protein" not in amounts:
        return None, ["protein"]
    modifiers = {
        "fvnl": fvnl,
        "fibre": _points(amounts["fibre"], FIBRE_LIMITS),
        "protein": _points(amounts["protein"], PROTEIN_LIMITS, inclusive=(1,)) if protein_eligible else 0,
    }
    points = baseline_total - sum(modifiers.values())
    stars = next((stars for upper, stars in STAR_BANDS if points <= upper), 0.5)
    return {
        "stars": stars, "points": points, "baseline": baseline, "modifiers": modifiers,
        "protein_eligible": protein_eligible, "fvnl_composition": composition,
    }, []
