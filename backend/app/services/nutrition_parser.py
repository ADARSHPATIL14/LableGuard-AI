import re
from decimal import Decimal

from app.services.food_label_parser import NUTRITION_HEADER, OTHER_HEADER, ALLERGEN_HEADER, INGREDIENT_HEADER

NUTRIENT_LABELS = {
    "energy": "Energy", "saturated_fat": "Saturated fat", "total_sugars": "Total sugars",
    "sodium": "Sodium", "fibre": "Dietary fibre", "protein": "Protein", "added_sugars": "Added sugars",
    "trans_fat": "Trans fat",
}
NUTRIENT = re.compile(
    r"^\s*[-–•]*\s*(?P<label>energy(?:\s+value)?|saturated\s+fat(?:ty\s+acids)?|total\s+s+ug+ars?|"
    r"sodium|(?:dietary\s+)?fib(?:re|er)|protein|(?:includes?\s+)?added\s+sugars?|trans\s+fat(?:ty\s+acids)?)\b", re.I,
)
BASIS = re.compile(r"(?P<mass>\bper\s*100\s*g(?:m|rams?)?\b)|(?P<serve>\bper\s*serv(?:e|ing)\b)|"
                   r"(?P<volume>\bper\s*100\s*ml\b)|(?P<rda>%\s*(?:rda|dv)\b|\b%?rda\b)", re.I)
SERVING = re.compile(r"\bserving\s+size\s*[:=]?\s*(\d+(?:\.\d+)?)\s*g(?:m|rams?)?\b", re.I)
UNIT = r"kcal|kj|mg|g"
UNIT_DECORATION = re.compile(rf"\(\s*({UNIT})\s*\)", re.I)
AMOUNT = re.compile(rf"(?<![\w.,])(?P<qualifier>[<>≤≥~-])?\s*(?P<number>\d{{1,6}}(?:[.,]\d{{1,4}})?)"
                    rf"(?:\s*(?P<unit>{UNIT})\b)?(?![\d.,])", re.I)
NUMBER_ONLY = re.compile(rf"\s*[<>≤≥~-]?\s*\d{{1,6}}(?:[.,]\d{{1,4}})?\s*(?:{UNIT}|%)?\s*", re.I)
PREPARED = re.compile(r"\b(?:as\s+prepared|as\s+drained|prepared\s+product|after\s+preparation)\b", re.I)
SCORE_CONFIDENCE = 0.90
MASS_HEADER = re.compile(r"(?:per\s*)?100\s*g(?:m|rams?)?", re.I)
TABLE_SERVING = re.compile(r"\(\s*(\d+(?:\.\d+)?)\s*g\s*\)", re.I)


def _nutrient_key(label):
    label = label.lower()
    for prefix, key in (("energy", "energy"), ("saturated", "saturated_fat"), ("total", "total_sugars"),
                        ("sodium", "sodium"), ("protein", "protein"), ("trans", "trans_fat")):
        if label.startswith(prefix):
            return key
    return "fibre" if "fib" in label else "added_sugars"


def _basis(lines):
    for line in lines:
        columns = []
        for region in line.regions:
            matches = list(BASIS.finditer(region["text"]))
            for match in matches:
                left, _, right, _ = region["box"]
                columns.append((match.lastgroup, (left + right) / 2 if len(matches) == 1 else None))
        if not columns:
            columns = [(m.lastgroup, None) for m in BASIS.finditer(line.text)]
        if columns and any(kind in {"mass", "serve", "volume"} for kind, _ in columns):
            return line, columns
    return None, []


def _reliable(line):
    return line.confidence is not None and line.confidence >= SCORE_CONFIDENCE and not line.disputed


def _matches_column(line, columns, index):
    if len(columns) == 1:
        return True
    if any(center is None for _, center in columns):
        return False
    cells = [region for region in line.regions if NUMBER_ONLY.fullmatch(region["text"])]
    if len(cells) != len(columns):
        return False
    centers = [center for _, center in columns]
    for cell_index, cell in enumerate(cells):
        left, _, right, _ = cell["box"]
        location = (left + right) / 2
        if min(range(len(centers)), key=lambda i: abs(centers[i] - location)) != cell_index:
            return False
    return index < len(cells)


def _normalize_value(key, match, fallback_unit, serving):
    unit = (match["unit"] or fallback_unit or "").lower()
    number = match["number"]
    if match["qualifier"] or ("," in number and len(number.rsplit(",", 1)[1]) == 3):
        return None, unit
    amount = Decimal(number.replace(",", "."))
    if key == "energy" and unit in {"kcal", "kj"}:
        normalized = amount * Decimal("4.184") if unit == "kcal" else amount
    elif key != "energy" and unit in {"mg", "g"}:
        normalized = amount * 1000 if key == "sodium" and unit == "g" else amount
        if key != "sodium" and unit == "mg":
            normalized /= 1000
    else:
        return None, unit
    if serving is not None:
        normalized = normalized * 100 / serving
    maximum = 4000 if key == "energy" else 100000 if key == "sodium" else 100
    return (format(normalized.normalize(), "f") if normalized <= maximum else None), unit


def _focused_nutrients(lines, reference=(), refinement=()):
    header = next((line for line in lines[:8] if any(NUTRITION_HEADER.match(r["text"]) for r in line.regions)), None)
    if header is None:
        return {}
    basis_line = mass = None
    for line in lines[:8]:
        mass = next((r for r in line.regions if MASS_HEADER.fullmatch(r["text"].strip()) and r["confidence"] >= 0.75), None)
        if mass:
            basis_line = line
            break
    if mass is None:
        return {}
    x0, top, x1, bottom = mass["box"]
    midpoint = (x0 + x1) / 2
    tolerance = max(10, (x1 - x0) * 0.85)
    if not re.match(r"per\b", mass["text"].strip(), re.I) and not any(
        re.match(r"^per\b", region["text"].strip(), re.I) and abs(region["box"][0] - x0) <= tolerance
        and 0 <= top - region["box"][1] <= 1.5 * (bottom - top)
        for line in lines[:8] for region in line.regions
    ):
        return {}
    header_lines = [*lines[:8], *reference[:8]]
    serving_header = next(((line, region, match) for line in header_lines for region in line.regions
                           if region["box"][0] >= midpoint + (x1 - x0) * 0.35 and region["confidence"] >= 0.75
                           and (match := TABLE_SERVING.search(region["text"]))), None)
    has_serving_column = any(re.search(r"\bserv\w*\b", region["text"], re.I)
                             and region["box"][2] > x1 for line in header_lines for region in line.regions)
    serving_center = serving_ratio = None
    if serving_header:
        serving_line, region, match = serving_header
        serving_center = region["box"][0] + (x1 - x0) * 0.45
        serving_ratio = Decimal(match[1]) / 100
    output = {}
    original_count = len(lines)
    for row_index, line in enumerate([*lines, *refinement]):
        label = next((r for r in line.regions if r["box"][0] < x0 and r["box"][1] >= bottom - 10
                      and NUTRIENT.match(r["text"])), None)
        if not label:
            continue
        nutrient = NUTRIENT.match(label["text"])
        key = _nutrient_key(nutrient["label"])
        refined = row_index >= original_count
        if refined and key != "sodium":
            continue
        unit = UNIT_DECORATION.search(label["text"])
        cells, serving_cells = [], []
        for cell in line.regions:
            left, _, right, _ = cell["box"]
            raw = cell["text"].strip()
            if cell is label or left < x0 - tolerance or "%" in raw:
                continue
            amounts = list(AMOUNT.finditer(raw))
            if not amounts or not re.fullmatch(r"[<>≤≥~\d.,\s]+", raw):
                continue
            for amount in amounts:
                # A single recognition box can span adjacent printed cells.
                center = left + (right - left) * (amount.start() + amount.end()) / (2 * len(raw))
                if abs(center - midpoint) <= tolerance and cell["confidence"] >= 0.65:
                    cells.append((amount, cell, len(amounts)))
                if (serving_center is not None and abs(center - serving_center) <= max(12, (serving_center - midpoint) * 0.45)
                        and cell["confidence"] >= 0.75 and not amount["qualifier"]):
                    serving_cells.append(Decimal(amount["number"].replace(",", ".")))
        if len(cells) != 1:
            continue
        amount, cell, amount_count = cells[0]
        normalized, declared_unit = _normalize_value(key, amount, unit[1] if unit else None, None)
        qualified = bool(re.search(r"not\s*more|nt\s*more|less\s*than|maximum", label["text"], re.I))
        if qualified:
            normalized = None
        qualified_text = label["text"] if qualified else None
        inconsistent = False
        cross_checked = bool(serving_ratio and len(serving_cells) == 1 and not qualified and not amount["qualifier"])
        if cross_checked:
            declared = Decimal(amount["number"].replace(",", "."))
            per_serve = serving_cells[0]
            resolution = (Decimal(1).scaleb(per_serve.as_tuple().exponent)
                          + Decimal(1).scaleb(declared.as_tuple().exponent) * serving_ratio) / 2
            inconsistent = abs(declared * serving_ratio - per_serve) > resolution
        verified = (normalized is not None and amount_count == 1 and mass["confidence"] >= SCORE_CONFIDENCE
                    and label["confidence"] >= SCORE_CONFIDENCE and cell["confidence"] >= SCORE_CONFIDENCE
                    and (cross_checked or not has_serving_column) and not inconsistent
                    and not any(region.get("alternate") for region in (mass, label, cell)))
        evidence = [line.evidence(), basis_line.evidence()]
        if serving_header and serving_line is not basis_line:
            evidence.append(serving_line.evidence())
        withheld = inconsistent or (has_serving_column and serving_ratio and not cross_checked and not qualified)
        candidate = {
            "status": "VERIFIED" if verified else "CONFLICT" if inconsistent else "NEEDS_REVIEW",
            "per_100g": normalized if verified else None,
            "unit": "kJ" if key == "energy" else "mg" if key == "sodium" else "g", "basis": "PER_100_G",
            "declared_value": None if withheld else amount.group().strip(), "printed_unit": declared_unit,
            "printed": line.text, "qualification": qualified_text, "evidence": evidence,
        }
        previous = output.get(key)
        if refined and previous:
            if not cross_checked or inconsistent:
                continue
            if previous["declared_value"] != candidate["declared_value"]:
                candidate["evidence"].append(previous["evidence"][0])
                if previous["status"] == "CONFLICT":
                    candidate.update(status="NEEDS_REVIEW", per_100g=None)
                else:
                    candidate.update(status="CONFLICT", per_100g=None, declared_value=None)
        output[key] = candidate
    return output


def extract_nutrition(panels, focused_panels=(), refined_panels=()):
    original = {lines[0].image_id: lines for lines in panels if lines}
    refined = {lines[0].image_id: lines for lines in refined_panels if lines}
    focused = {}
    for lines in focused_panels:
        if lines:
            image_id = lines[0].image_id
            focused[image_id] = _focused_nutrients(lines, original.get(image_id, ()), refined.get(image_id, ()))
    candidates = {}
    for values in focused.values():
        for key, candidate in values.items():
            candidates.setdefault(key, []).append(candidate)
    for lines in panels:
        heading = next((index for index, line in enumerate(lines) if NUTRITION_HEADER.match(line.text)), None)
        if heading is None:
            continue
        panel = [lines[heading]]
        for line in lines[heading + 1:heading + 32]:
            if OTHER_HEADER.match(line.text) or ALLERGEN_HEADER.match(line.text) or INGREDIENT_HEADER.match(line.text):
                break
            panel.append(line)
        basis_line, columns = _basis(panel[:8])
        serving_line = next((line for line in panel[:8] if SERVING.search(line.text)), None)
        mass_columns = [index for index, (kind, _) in enumerate(columns) if kind == "mass"]
        serve_columns = [index for index, (kind, _) in enumerate(columns) if kind == "serve"]
        serving = None
        column = None
        if len(mass_columns) == 1:
            column = mass_columns[0]
        elif not mass_columns and len(serve_columns) == 1 and serving_line and _reliable(serving_line):
            serving = Decimal(SERVING.search(serving_line.text)[1])
            if serving > 0:
                column = serve_columns[0]
        prepared = any(PREPARED.search(line.text) for line in panel[:8])
        for line in panel:
            nutrient = NUTRIENT.match(line.text)
            if not nutrient:
                continue
            key = _nutrient_key(nutrient["label"])
            if key in focused.get(line.image_id, {}):
                continue
            right = line.text[nutrient.end():]
            unit = UNIT_DECORATION.search(right)
            amounts = list(AMOUNT.finditer(right))
            candidate = {"status": "NEEDS_REVIEW", "printed": line.text, "per_100g": None,
                         "unit": "kJ" if key == "energy" else "mg" if key == "sodium" else "g",
                         "evidence": [line.evidence()]}
            if basis_line:
                candidate["evidence"].append(basis_line.evidence())
            if serving is not None:
                candidate["evidence"].append(serving_line.evidence())
            if (column is not None and len(columns) == len(amounts) and not prepared
                    and _reliable(line) and _reliable(basis_line) and _matches_column(line, columns, column)):
                value, printed_unit = _normalize_value(key, amounts[column], unit[1] if unit else None, serving)
                if value is not None:
                    candidate.update(status="VERIFIED", per_100g=value, printed_unit=printed_unit,
                                     basis="PER_SERVING" if serving is not None else "PER_100_G")
            candidates.setdefault(key, []).append(candidate)

    nutrients = {}
    for key, options in candidates.items():
        verified = [option for option in options if option["status"] == "VERIFIED"]
        if len({Decimal(option["per_100g"]) for option in verified}) > 1:
            nutrients[key] = {**options[0], "status": "CONFLICT", "per_100g": None,
                              "evidence": [ref for option in verified[:3] for ref in option["evidence"]]}
        elif verified and len(verified) != len(options):
            nutrients[key] = {**verified[0], "status": "NEEDS_REVIEW", "per_100g": None,
                              "evidence": [ref for option in options[:3] for ref in option["evidence"]]}
        else:
            nutrients[key] = verified[0] if verified else options[0]
    total, added = nutrients.get("total_sugars"), nutrients.get("added_sugars")
    if total and added and total["status"] == added["status"] == "VERIFIED":
        if Decimal(added["per_100g"]) > Decimal(total["per_100g"]):
            evidence = total["evidence"] + added["evidence"]
            total.update(status="CONFLICT", per_100g=None, evidence=evidence)
            added.update(status="CONFLICT", per_100g=None, evidence=evidence)
    return nutrients
