import re
from dataclasses import dataclass
from decimal import Decimal
from statistics import median

from app.services.ingredient_knowledge import identify_ingredient

MAX_REGIONS = 250
MAX_LINES = 180
MAX_ITEMS = 80
INGREDIENT_HEADER = re.compile(r"^\s*(?:list\s+of\s+)?ingred(?:i|l)ents?\b\s*[:.\-]?\s*", re.I)
NUTRITION_HEADER = re.compile(r"^\s*nutrition(?:al)?(?:\s+(?:facts|information|values?|table|declaration)\b|\s*[:.]?\s*$)", re.I)
ALLERGEN_HEADER = re.compile(r"^\s*(?:(?:allergen(?:s|\s+(?:information|advice|statement))?)\s*[:.\-]?\s*)?(may\s+contain|contains?)\b\s*[:.\-]?\s*", re.I)
OTHER_HEADER = re.compile(r"^\s*(?:allergen\b|storage\b|store\b|directions\b|preparation\b|manufactured\b|"
                          r"marketed\b|packed\b|net\s+|batch\b|mrp\b|best\s+before\b|fssai\b|customer\s+care\b)", re.I)
PERCENT = re.compile(r"\s*(?:\(\s*)?(\d{1,3}(?:[.,]\d{1,3})?)\s*%\s*\)?\s*$")
NON_FOOD = re.compile(r"\b(?:detergent|shampoo|dishwash(?:ing)?|toilet cleaner|laundry|for external use|"
                      r"do not ingest|cosmetic|drug facts|dosage instructions|medicinal product)\b", re.I)
SOLID_FOOD = re.compile(r"\b(?:biscuits?|cookies?|crackers?|potato chips|potato crisps|savoury snacks?|savory snacks?)\b", re.I)
ALLERGEN_WORDS = {
    "wheat": "Wheat", "milk": "Milk", "soy": "Soy", "soya": "Soy", "egg": "Egg", "eggs": "Egg",
    "peanut": "Peanuts", "peanuts": "Peanuts", "groundnut": "Peanuts", "groundnuts": "Peanuts",
    "almond": "Almonds", "almonds": "Almonds", "tree nuts": "Tree nuts", "cashew": "Cashews",
    "cashews": "Cashews", "sesame": "Sesame", "fish": "Fish", "crustaceans": "Crustaceans",
}


@dataclass
class LabelLine:
    text: str
    image_id: int
    regions: list
    frame: tuple | None
    orientation: int | None

    @property
    def confidence(self):
        return min((region["confidence"] for region in self.regions), default=None)

    @property
    def disputed(self):
        return any(region.get("alternate") for region in self.regions)

    def evidence(self):
        return {
            "image_id": self.image_id, "text": self.text, "confidence": self.confidence,
            "regions": [{key: region[key] for key in ("text", "box", "confidence", "alternate") if key in region}
                        for region in self.regions],
            "frame": self.frame, "orientation": self.orientation,
        }


def label_lines(item):
    image_id = item["image_id"]
    frame, orientation = item.get("frame"), item.get("orientation")
    regions = item.get("regions", [])
    if not regions:
        return [LabelLine(line.strip()[:700], image_id, [], frame, orientation)
                for line in item.get("extracted_text", "").splitlines()[:MAX_LINES] if line.strip()]
    regions = sorted(regions[:MAX_REGIONS], key=lambda row: (sum(row["box"][1::2]) / 2, row["box"][0]))
    groups = []
    for region in regions:
        _, top, _, bottom = region["box"]
        center = (top + bottom) / 2
        if groups:
            last = groups[-1]
            middle = median(sum(part["box"][1::2]) / 2 for part in last)
            height = median(part["box"][3] - part["box"][1] for part in last)
            if abs(center - middle) <= max(2, min(height, bottom - top) * 0.55):
                last.append(region)
                continue
        groups.append([region])

    lines = []
    for group in groups[:MAX_LINES]:
        ordered = sorted(group, key=lambda row: row["box"][0])
        lines.append(LabelLine(" ".join(row["text"][:400] for row in ordered)[:700], image_id,
                               ordered, frame, orientation))
    return lines


def _ingredient_column(lines, index):
    heading = lines[index]
    anchor = next((part for part in heading.regions if INGREDIENT_HEADER.match(part["text"])), None)
    if not anchor:
        return lines[index:index + 24]
    left, top, right, bottom = anchor["box"]
    height = max(1, bottom - top)
    width = heading.frame[1] if heading.frame else right * 2
    column_end = min(width, left + max(right - left + 4 * height, width * 0.50))
    scoped = []
    for offset, line in enumerate(lines[index:index + 24]):
        regions = []
        for part in line.regions:
            x, y, _, end = part["box"]
            if not left - height <= x < column_end or end <= top:
                continue
            if offset == 0 and part is not anchor and (x < right or abs((y + end) - (top + bottom)) > height):
                continue
            regions.append(part)
        if regions:
            scoped.append(LabelLine(" ".join(part["text"] for part in regions)[:700], line.image_id,
                                    regions, line.frame, line.orientation))
    return scoped


def _section(lines, index):
    lines = _ingredient_column(lines, index)
    if not lines:
        return "", [], False
    heading = lines[0]
    first = INGREDIENT_HEADER.sub("", heading.text, count=1)
    texts = [first] if first else []
    used = [heading]
    for line in lines[1:]:
        same_row_boundary = re.search(r"\s+(?:nutrition(?:al)?\s+(?:facts|information)|allergen\s+information)\b", line.text, re.I)
        if NUTRITION_HEADER.match(line.text) or ALLERGEN_HEADER.match(line.text) or OTHER_HEADER.match(line.text):
            return " ".join(texts), used, True
        if INGREDIENT_HEADER.match(line.text):
            break
        if line.regions and used[-1].regions:
            previous = used[-1]
            previous_bottom = max(part["box"][3] for part in previous.regions)
            next_top = min(part["box"][1] for part in line.regions)
            height = max(part["box"][3] - part["box"][1] for part in previous.regions)
            if next_top - previous_bottom > max(10, 2.5 * height):
                break
        if same_row_boundary:
            texts.append(line.text[:same_row_boundary.start()])
            used.append(line)
            return " ".join(texts), used, True
        texts.append(line.text)
        used.append(line)
    return " ".join(texts), used, False


def _split_ingredients(text):
    groups, stack, start = [], [], 0
    for index, char in enumerate(text):
        if char in "([":
            stack.append(char)
        elif char in ")]":
            if not stack or stack.pop() != {')': '(', ']': '['}[char]:
                return groups + [text[start:]], False
        elif char in ",;•" and not stack:
            if char == "," and index and index + 1 < len(text) and text[index - 1].isdigit() and text[index + 1].isdigit():
                continue
            groups.append(text[start:index])
            start = index + 1
    groups.append(text[start:])
    return groups, not stack and bool(groups[-1].strip())


def _ingredient_tree(text, aliases, budget, depth=0):
    groups, complete = _split_ingredients(text)
    ingredients = []
    for raw in groups:
        raw = raw.strip(" .:•")
        if not raw:
            continue
        budget[0] -= 1
        if budget[0] < 0 or depth > 5:
            return ingredients, False
        match = PERCENT.search(raw)
        pct = match.group(1).replace(",", ".") if match else None
        name = raw[:match.start()].strip() if match else raw
        status, record = identify_ingredient(name, aliases)
        children = []
        compound = re.fullmatch(r"([^([]+?)\s*(?:\((.+)\)|\[(.+)\])", name)
        body = (compound[2] or compound[3]) if compound else ""
        if status == "UNIDENTIFIED" and body and not re.fullmatch(r"[ivx]+", body, re.I):
            children, parsed = _ingredient_tree(body, aliases, budget, depth + 1)
            complete = complete and parsed
            name = compound[1].strip()
            status, record = identify_ingredient(name, aliases)
        if pct is not None and Decimal(pct) > 100:
            complete = False
        ingredients.append({"printed": raw, "name": name, "percentage": pct, "match_status": status,
                            "ingredient": record, "children": children})
    return ingredients, complete


def _overlapping_continuation(section, panels, aliases):
    original = section["text"]
    if section["status"] != "PARTIAL" or len(original) < 12:
        return section
    picture = section["evidence"][0]["image_id"]
    matches = []
    for lines in panels:
        if not lines or lines[0].image_id == picture:
            continue
        for index, line in enumerate(lines[:4]):
            if INGREDIENT_HEADER.match(line.text) or NUTRITION_HEADER.match(line.text):
                break
            for boundary in re.finditer(r"[,;]\s*", line.text):
                overlap = line.text[:boundary.start()].strip()
                if len(overlap) < 12 or not original.rstrip(" ,;").casefold().endswith(overlap.casefold()):
                    continue
                tail = line.text[boundary.end():]
                if not tail or line.disputed or line.confidence is None or line.confidence < 0.90:
                    continue
                following = []
                for next_line in lines[index + 1:index + 8]:
                    if (NUTRITION_HEADER.match(next_line.text) or OTHER_HEADER.match(next_line.text)
                            or ALLERGEN_HEADER.match(next_line.text) or INGREDIENT_HEADER.match(next_line.text)):
                        break
                    following.append(next_line)
                combined = original.rstrip(" ,;") + ", " + " ".join([tail, *(part.text for part in following)])
                if len(combined) <= 3500:
                    matches.append((combined, [line, *following]))
    if len({value.casefold() for value, _ in matches}) != 1:
        return section
    combined, used = matches[0]
    items, _ = _ingredient_tree(combined, aliases, [MAX_ITEMS])
    # An overlap helps transcribe the list but cannot prove both images are of the same SKU.
    return {**section, "text": combined, "items": items,
            "evidence": section["evidence"] + [row.evidence() for row in used]}


def extract_ingredients(panels, aliases):
    candidates = []
    for lines in panels:
        for index, line in enumerate(lines):
            if not INGREDIENT_HEADER.match(line.text):
                continue
            text, used, closed = _section(lines, index)
            items, balanced = _ingredient_tree(text, aliases, [MAX_ITEMS])
            complete = (bool(items) and closed and balanced and len(text) < 3500
                        and all(row.confidence is not None and row.confidence >= 0.85 and not row.disputed for row in used))
            if not complete and len(items) == 1 and not (items[0]["ingredient"] or items[0]["children"]):
                items = []
            candidates.append({"status": "COMPLETE" if complete else "PARTIAL", "items": items,
                               "text": text[:3500], "evidence": [row.evidence() for row in used]})
    if not candidates:
        return {"status": "NOT_DETECTED", "items": [], "text": "", "evidence": []}
    best = max(candidates, key=lambda section: (section["status"] == "COMPLETE", bool(section["items"]), len(section["text"])))
    best_text = best["text"].casefold()
    if any(candidate["text"].casefold() not in best_text for candidate in candidates if candidate is not best):
        best = {**best, "status": "CONFLICT", "alternatives": [candidate["evidence"] for candidate in candidates
                                                               if candidate is not best][:2]}
    return _overlapping_continuation(best, panels, aliases)


def ingredient_occurrences(items):
    for item in items:
        yield item
        yield from ingredient_occurrences(item["children"])


def extract_allergens(panels, section):
    findings = []
    for lines in panels:
        for line in lines:
            marker = ALLERGEN_HEADER.match(line.text)
            if not marker:
                continue
            names = {name for printed, name in ALLERGEN_WORDS.items()
                     if re.search(rf"\b{re.escape(printed)}\b", line.text[marker.end():], re.I)}
            reliable = line.confidence is not None and line.confidence >= 0.85 and not line.disputed
            kind = "MAY_CONTAIN" if marker[1].lower().startswith("may") else "CONTAINS"
            findings.append({"kind": kind if reliable and names else "UNRESOLVED",
                             "names": sorted(names), "evidence": [line.evidence()]})
    names = {item["ingredient"]["allergen"] for item in ingredient_occurrences(section["items"])
             if item["ingredient"] and item["ingredient"].get("allergen")}
    if names:
        kind = "INGREDIENT" if section["status"] == "COMPLETE" else "UNRESOLVED"
        findings.append({"kind": kind, "names": sorted(names), "evidence": section["evidence"]})
    return findings[:20]
