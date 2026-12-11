import re


def clean_ocr_text(raw_text: str) -> str:
    """
    Clean extra whitespace and stray OCR noise lines while preserving line boundaries,
    currency symbols, quantities, units, dates, percentages, emails, and addresses.
    """
    if not raw_text:
        return ""

    normalized = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    cleaned_lines: list[str] = []

    for line in normalized.split("\n"):
        collapsed = re.sub(r"[ \t]+", " ", line).strip()
        if not collapsed:
            if cleaned_lines and cleaned_lines[-1] != "":
                cleaned_lines.append("")
            continue

        # Drop pure punctuation/artifact lines with no alphanumeric content
        alnum_in_line = sum(1 for ch in collapsed if ch.isalnum())
        if alnum_in_line == 0 and "₹" not in collapsed:
            continue
        # Drop isolated 1-char non-digit noise tokens like "|" or "J"
        if len(collapsed) == 1 and not (collapsed.isdigit() or collapsed == "₹"):
            continue

        cleaned_lines.append(collapsed)

    while cleaned_lines and cleaned_lines[-1] == "":
        cleaned_lines.pop()

    return "\n".join(cleaned_lines)


def parse_paddle_prediction(result: dict) -> dict:
    """Normalize PaddleOCR 3.x output while keeping adjacent text on the same line."""
    texts, scores = result["rec_texts"], result["rec_scores"]
    boxes = result.get("rec_boxes")
    if len(texts) != len(scores):
        raise ValueError("Mismatched PaddleOCR text and confidence arrays")
    has_boxes = boxes is not None and len(boxes) == len(texts)
    polygons = result.get("rec_polys")
    has_polygons = polygons is not None and len(polygons) == len(texts)
    regions = []
    lines = []
    previous = None
    confidence_sum = 0.0
    alnum_count = 0

    for index, (text, score) in enumerate(zip(texts, scores)):
        text = text.strip()
        if not text:
            continue
        score = float(score)
        if not 0.0 <= score <= 1.0:
            raise ValueError("Invalid PaddleOCR recognition confidence")
        length = sum(ch.isalnum() for ch in text)
        if has_boxes:
            left, top, right, bottom = map(int, boxes[index])
            polygon = tuple(tuple(map(int, point)) for point in polygons[index]) if has_polygons else ()
            regions.append({"text": text, "confidence": score, "box": (left, top, right, bottom),
                            "polygon": polygon})
            height = max(1, bottom - top)
            center = (top + bottom) / 2
            if previous is not None:
                old_right, old_center, old_height = previous
                gap = left - old_right
                nearby = -4 <= gap <= max(24, 2 * min(height, old_height))
                aligned = abs(center - old_center) <= 0.35 * min(height, old_height)
                if nearby and aligned:
                    lines[-1] += " " + text
                else:
                    lines.append(text)
            else:
                lines.append(text)
            previous = (right, center, height)
        else:
            lines.append(text)

        confidence_sum += score * length
        alnum_count += length

    ratio = confidence_sum / alnum_count if alnum_count else 0.0
    preprocessing = result.get("doc_preprocessor_res") or {}
    output_image = preprocessing.get("output_img")
    detections = []
    for polygon in result.get("dt_polys", ()):
        xs, ys = zip(*polygon)
        detections.append(tuple(map(int, (min(xs), min(ys), max(xs), max(ys)))))
    return {
        "text": clean_ocr_text("\n".join(lines)),
        "confidence_ratio": ratio,
        "alnum_count": alnum_count,
        "quality_score": confidence_sum,
        "regions": regions,
        "orientation": preprocessing.get("angle"),
        "frame": tuple(output_image.shape[:2]) if output_image is not None else None,
        "detections": detections,
    }


def merge_ocr_retry(primary: dict, retry: dict) -> dict:
    """Match passes in the same oriented frame and retain disputed readings."""
    if not primary["alnum_count"]:
        return retry
    if not primary["frame"] or any(primary[key] != retry[key] for key in ("orientation", "frame")):
        return primary

    regions = [dict(region) for region in primary["regions"]]
    changed = False
    for extra in retry["regions"]:
        if extra["confidence"] < 0.6:
            continue
        overlaps = [region for region in regions if _region_overlap(region["box"], extra["box"])]
        if not overlaps:
            regions.append(extra)
            changed = True
        elif len(overlaps) == 1:
            region = overlaps[0]
            if _compact(region["text"]) != _compact(extra["text"]):
                region["alternate"] = extra["text"]
                if region["confidence"] < 0.6 and extra["confidence"] >= 0.8:
                    region["text"], region["alternate"] = extra["text"], region["text"]
                    region["confidence"] = extra["confidence"]
                    changed = True

    if not changed:
        return {**primary, "regions": regions}
    regions.sort(key=lambda region: (region["box"][1], region["box"][0]))
    merged = parse_paddle_prediction({
        "rec_texts": [region["text"] for region in regions],
        "rec_scores": [region["confidence"] for region in regions],
        "rec_boxes": [region["box"] for region in regions],
    })
    return {**merged, "regions": regions, "orientation": primary["orientation"], "frame": primary["frame"],
            "detections": primary["detections"] + retry["detections"]}


def _compact(text: str) -> str:
    return re.sub(r"\s+", "", text).casefold()


def _region_overlap(first: tuple, second: tuple) -> bool:
    width = min(first[2], second[2]) - max(first[0], second[0])
    height = min(first[3], second[3]) - max(first[1], second[1])
    if width <= 0 or height <= 0:
        return False
    areas = [(right - left) * (bottom - top) for left, top, right, bottom in (first, second)]
    return width * height >= 0.25 * min(areas)


def combine_image_texts(per_image_results: list[dict]) -> str:
    """Combine cleaned OCR text from all valid images without discarding label data."""
    sections: list[str] = []
    seen_long_lines: set[str] = set()

    for item in per_image_results:
        text = (item.get("extracted_text") or "").strip()
        if not text:
            continue

        deduped_lines: list[str] = []
        for line in text.split("\n"):
            key = re.sub(r"\s+", " ", line).strip().lower()
            if len(key) >= 36 and key in seen_long_lines:
                continue
            if len(key) >= 36:
                seen_long_lines.add(key)
            deduped_lines.append(line)

        block = "\n".join(deduped_lines).strip()
        if block:
            img_label = item.get("image_id") or "?"
            img_name = item.get("image_name") or "image"
            sections.append(f"[Image {img_label}: {img_name}]\n{block}")

    return "\n\n".join(sections).strip()
