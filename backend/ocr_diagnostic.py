"""Check the configured PaddleOCR models and read photos without running Flask."""

import argparse
import json
import platform
import sys
import traceback
from importlib.metadata import PackageNotFoundError, version
from time import perf_counter

import cv2

from app.config.ocr_config import get_ocr_config
from app.services.image_preprocessing import load_and_validate_image, resize_preserving_aspect
from app.services.paddle_engine import _create_predictor


def emit(**record):
    print(json.dumps(record, ensure_ascii=True), flush=True)


def installed_version(package):
    try:
        return version(package)
    except PackageNotFoundError:
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", nargs="*", help="Paths to packaged-label photos")
    parser.add_argument("--check-models", action="store_true", help="Allow a model-only check")
    parser.add_argument("--rotate", type=int, choices=(0, 90, 180, 270), default=0,
                        help="Rotate the source counterclockwise before a crop test")
    parser.add_argument("--crop", nargs=4, type=float, metavar=("LEFT", "TOP", "RIGHT", "BOTTOM"),
                        help="Crop normalized coordinates from the original, EXIF-corrected photo")
    args = parser.parse_args()
    if not args.images and not args.check_models:
        parser.error("supply at least one image or use --check-models")
    if args.rotate and not args.crop:
        parser.error("--rotate requires --crop")
    if args.crop:
        left, top, right, bottom = args.crop
        if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
            parser.error("crop coordinates must describe a nonempty rectangle within 0 to 1")

    config = get_ocr_config()
    emit(phase="environment", engine="PaddleOCR", python=platform.python_version(),
         versions={package: installed_version(package) for package in
                   ("paddleocr", "paddlepaddle", "paddlex", "opencv-contrib-python", "numpy")},
         cache=config.model_cache_dir, device=config.device, language=config.language,
         detection_model_dir=config.detection_model_dir,
         recognition_model_dir=config.recognition_model_dir,
         orientation_model_dir=config.orientation_model_dir)

    started = perf_counter()
    try:
        predictor = _create_predictor(config)
    except Exception as exc:
        emit(phase="initialization", status="failed", milliseconds=round((perf_counter() - started) * 1000),
             error_type=type(exc).__name__, error=str(exc), images_not_run=args.images)
        traceback.print_exc()
        return 1
    emit(phase="initialization", status="passed", milliseconds=round((perf_counter() - started) * 1000))

    failed = False
    for image in args.images:
        started = perf_counter()
        try:
            pixels = load_and_validate_image(image)
            if args.crop:
                rotations = {90: cv2.ROTATE_90_COUNTERCLOCKWISE, 180: cv2.ROTATE_180,
                             270: cv2.ROTATE_90_CLOCKWISE}
                if args.rotate:
                    pixels = cv2.rotate(pixels, rotations[args.rotate])
                height, width = pixels.shape[:2]
                pixels = pixels[round(top * height):round(bottom * height),
                                round(left * width):round(right * width)]
                if min(pixels.shape[:2]) < 10:
                    raise ValueError("crop is smaller than 10 pixels on one side")
            pixels = resize_preserving_aspect(pixels, config.min_dimension_px, config.max_dimension_px)
            result = next(iter(predictor.predict(pixels, use_doc_orientation_classify=not args.crop)))
            lines = [{"text": text, "confidence": float(score)}
                     for text, score in zip(result["rec_texts"], result["rec_scores"], strict=True)]
        except Exception as exc:
            emit(phase="inference", image=image, status="failed",
                 milliseconds=round((perf_counter() - started) * 1000),
                 error_type=type(exc).__name__, error=str(exc))
            traceback.print_exc()
            failed = True
            continue
        emit(phase="inference", image=image, status="passed" if lines else "empty",
             milliseconds=round((perf_counter() - started) * 1000), lines=lines)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
