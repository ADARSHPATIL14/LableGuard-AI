"""Measure OCR and declaration accuracy against manually annotated packaging photos."""

import argparse
import hashlib
import json
import math
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

from app.config.ocr_config import get_ocr_config
from app.services.extraction_service import DECLARATION_LABELS, extract_declarations
from app.services.ocr_service import process_single_image
from app.services.paddle_engine import paddle_engine

REQUIRED_FIELDS = {"mrp", "net_quantity", "batch_number", "manufacturer", "consumer_care"}
DATE_FIELDS = {"manufacturing_date", "packaging_date", "expiry_date", "best_before"}
SAFETY_FIELDS = {"mrp", "net_quantity", *DATE_FIELDS}


def normalize(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def normalize_field(key, text):
    text = normalize(text)
    if key == "net_quantity":
        return re.sub(r"(?<=\d) (?=[A-Za-z])", "", text).casefold()
    if key == "mrp":
        text = re.sub(r"^(?:₹|Rs\.?|INR)\s*", "", text, flags=re.IGNORECASE)
        if re.fullmatch(r"\d{1,3}(?:,\d{2})*,\d{3}(?:\.\d+)?", text):
            text = text.replace(",", "")
    return text


def edit_distance(expected, actual):
    previous = list(range(len(actual) + 1))
    for i, reference in enumerate(expected, 1):
        current = [i]
        for j, observed in enumerate(actual, 1):
            current.append(min(current[-1] + 1, previous[j] + 1,
                               previous[j - 1] + (reference != observed)))
        previous = current
    return previous[-1]


def load_cases(manifest):
    cases = json.loads(manifest.read_text(encoding="utf-8"))["photos"]
    sku_splits = {}
    photo_hashes = set()
    for case in cases:
        split, sku = case["split"], case["sku"]
        if split not in {"development", "heldout"} or not sku:
            raise ValueError("Each photo needs a SKU and a development or heldout split.")
        if sku_splits.setdefault(sku, split) != split:
            raise ValueError(f"SKU {sku} appears in both splits.")
        case["path"] = (manifest.parent / case["image"]).resolve()
        digest = hashlib.sha256(case["path"].read_bytes()).hexdigest()
        if digest in photo_hashes:
            raise ValueError(f"Duplicate photo: {case['image']}")
        photo_hashes.add(digest)
        if case.get("derived") and split == "heldout":
            raise ValueError("Derived photos belong in the development split.")
        for key, target in case.get("fields", {}).items():
            if key not in DECLARATION_LABELS or target.get("state") not in {"visible", "absent", "unreadable"}:
                raise ValueError(f"Invalid annotation for {key} in {case['image']}.")
            if target["state"] == "visible" and not normalize(target.get("value", "")):
                raise ValueError(f"Visible field {key} is missing its reference value.")
        for region in case.get("regions", []):
            x1, y1, x2, y2 = region["box"]
            if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1 and normalize(region["text"])):
                raise ValueError(f"Invalid normalized region in {case['image']}.")
    return cases


def coverage(box, observed):
    x1, y1, x2, y2 = box
    width = max(0, min(x2, observed[2]) - max(x1, observed[0]))
    height = max(0, min(y2, observed[3]) - max(y1, observed[1]))
    area = (x2 - x1) * (y2 - y1)
    return width * height / area if area > 0 else 0


def region_outcomes(case, passes):
    outcomes = []
    for target in case.get("regions", []):
        for run in passes:
            if not run.get("frame") or run["orientation"] != target.get("orientation", 0):
                outcomes.append({"pass": run["name"], "expected": target["text"], "stage": "orientation"})
                continue
            height, width = run["frame"]
            x1, y1, x2, y2 = target["box"]
            box = (x1 * width, y1 * height, x2 * width, y2 * height)
            detected = any(coverage(box, polygon) >= 0.5 for polygon in run["detections"])
            words = [region for region in run["regions"]
                     if coverage(region["box"], box) >= 0.5 and coverage(box, region["box"]) >= 0.1]
            words.sort(key=lambda region: region["box"][0])
            actual = " ".join(region["text"] for region in words)
            stage = ("detection" if not detected and not words else
                     "correct" if normalize(actual) == normalize(target["text"]) else "recognition")
            outcomes.append({"pass": run["name"], "expected": target["text"], "actual": actual, "stage": stage})
    return outcomes


def run_case(index, case, config, trace):
    record = SimpleNamespace(id=index, original_filename=case["path"].name, file_path=case["path"])
    result = process_single_image(record, config, trace=trace or bool(case.get("regions")))
    fields = extract_declarations(result["text"], [result], {})["declarations"] if result["status"] == "success" else {}
    oracle_text = case.get("text")
    oracle_fields = (extract_declarations(oracle_text, [], {})["declarations"]
                     if oracle_text is not None else {})
    row = {"image": case["image"], "sku": case["sku"], "conditions": case.get("conditions", []),
           "status": result["status"], "error_code": result["error_code"],
           "milliseconds": result["processing_time_ms"], "fields": {}}
    if oracle_text is not None:
        expected, actual = normalize(oracle_text), normalize(result["text"])
        row.update(characters=len(expected), character_errors=edit_distance(expected, actual),
                   words=len(expected.split()), word_errors=edit_distance(expected.split(), actual.split()))
    for key, target in case.get("fields", {}).items():
        observed = fields.get(key, {})
        reference = target.get("value", "")
        value = observed.get("value", "")
        exact = bool(reference) and normalize_field(key, reference) == normalize_field(key, value)
        oracle_correct = (bool(reference) and normalize_field(key, reference) ==
                          normalize_field(key, oracle_fields.get(key, {}).get("value", "")))
        row["fields"][key] = {
            "state": target["state"], "expected": reference, "actual": value, "exact": exact,
            "oracle_exact": oracle_correct if oracle_fields else None, "evidence": observed.get("evidence"),
            "status": observed.get("status", "NOT_DETECTED"),
        }
    row["regions"] = region_outcomes(case, result["passes"])
    if trace:
        row.update(text=result["text"], passes=result["passes"])
    return row


def summarize(rows, cases, *, split, timeout):
    totals = Counter()
    per_field = defaultdict(Counter)
    populations = defaultdict(Counter)
    for row in rows:
        for counter in [totals, *(populations[name] for name in row["conditions"])]:
            for name in ("characters", "character_errors", "words", "word_errors"):
                counter[name] += row.get(name, 0)
            for key, field in row["fields"].items():
                if field["state"] == "visible":
                    counter["visible_fields"] += 1
                    counter["exact_fields"] += field["exact"]
                elif key in SAFETY_FIELDS:
                    counter["negative_safety_fields"] += 1
                    counter["false_accepted"] += field["status"] == "DETECTED"
        for key, field in row["fields"].items():
            entry = per_field[key]
            entry[field["state"]] += 1
            entry["exact"] += field["exact"]
            entry["false_accepted"] += field["state"] != "visible" and field["status"] == "DETECTED"
    durations = sorted(row["milliseconds"] for row in rows)
    timed_out = sum(row["error_code"] in {"OCR_TIMEOUT", "OCR_ENGINE_STARTUP_TIMEOUT"} for row in rows)
    transcripts = sum(case["split"] == split and "text" in case for case in cases)
    photos_by_split = Counter(case["split"] for case in cases)
    enough = (split == "heldout" and min(photos_by_split["heldout"], photos_by_split["development"]) >= 60
              and len({case["sku"] for case in cases}) >= 30 and transcripts == len(rows)
              and len({row["sku"] for row in rows}) >= 15
              and REQUIRED_FIELDS <= {key for key, count in per_field.items() if count["visible"] >= 10}
              and sum(per_field[key]["visible"] for key in DATE_FIELDS) >= 10
              and totals["negative_safety_fields"] >= 10 and totals["characters"] > 0)
    scores = rates(totals)
    return {
        "images": len(rows), "complete_transcripts": transcripts, "totals": dict(totals),
        **scores, "per_field": dict(per_field),
        "by_condition": {name: {**count, **rates(count)} for name, count in populations.items()},
        "median_ms": durations[math.ceil(len(durations) / 2) - 1],
        "p95_ms": durations[math.ceil(len(durations) * 0.95) - 1],
        "timeouts": timed_out, "release_dataset_ready": enough,
        "release_gate_passed": (enough and scores["character_accuracy"] >= 0.9
                                and scores["field_accuracy"] >= 0.9 and totals["false_accepted"] == 0
                                and timed_out == 0 and max(durations) <= timeout * 1000),
    }


def rates(count):
    return {
        "character_accuracy": (1 - count["character_errors"] / count["characters"]
                               if count["characters"] else None),
        "word_error_rate": count["word_errors"] / count["words"] if count["words"] else None,
        "field_accuracy": count["exact_fields"] / count["visible_fields"] if count["visible_fields"] else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--split", choices=("development", "heldout"), default="development")
    parser.add_argument("--pipeline", choices=("baseline", "candidate"), default="candidate")
    parser.add_argument("--trace", action="store_true", help="Include OCR text, detections, and recognition regions")
    parser.add_argument("--release-check", action="store_true", help="Exit nonzero unless the release gate passes")
    args = parser.parse_args()
    if args.release_check and (args.split != "heldout" or args.pipeline != "candidate"):
        parser.error("--release-check requires --split heldout --pipeline candidate")
    try:
        all_cases = load_cases(args.manifest)
        cases = [case for case in all_cases if case["split"] == args.split]
        if not cases:
            parser.error(f"the manifest has no {args.split} photos")
        if args.release_check and (len(all_cases) < 120 or len({case["sku"] for case in all_cases}) < 30
                                   or sum(case["split"] == "development" for case in all_cases) < 60):
            parser.error("release check requires at least 60 photos per split and 30 distinct SKUs")
        config = replace(get_ocr_config(), geometry_retry=args.pipeline == "candidate")
        paddle_engine.ensure_ready(config)
        rows = []
        for index, case in enumerate(cases, 1):
            row = run_case(index, case, config, args.trace)
            rows.append(row)
            print(json.dumps({"type": "photo", **row}), flush=True)
        summary = summarize(rows, all_cases, split=args.split, timeout=config.timeout_seconds)
        print(json.dumps({"type": "summary", "split": args.split, "pipeline": args.pipeline, **summary}))
        return int(args.release_check and not summary["release_gate_passed"])
    except (KeyError, OSError, TypeError, ValueError, RuntimeError) as exc:
        print(f"OCR benchmark failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
