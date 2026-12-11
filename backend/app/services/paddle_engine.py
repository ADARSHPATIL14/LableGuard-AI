"""Manage a local PaddleOCR worker without blocking Flask on native inference."""

import atexit
import logging
import multiprocessing
import os
import time
from threading import Lock

from app.services.text_processing import parse_paddle_prediction

logger = logging.getLogger(__name__)


class PaddleOCRError(RuntimeError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _create_predictor(config):
    # PaddleX reads the cache directory when it is first imported in this process.
    os.environ["PADDLE_PDX_CACHE_HOME"] = config.model_cache_dir
    from paddleocr import PaddleOCR
    import paddle  # Required native inference runtime.

    if not paddle.__version__.startswith("3."):
        raise ImportError("PaddlePaddle 3.x is required")

    recognition_model = config.recognition_model_name
    if not recognition_model and config.language == "en":
        recognition_model = "en_PP-OCRv5_mobile_rec"
    if recognition_model:
        models = {
            "text_detection_model_name": config.detection_model_name or "PP-OCRv5_mobile_det",
            "text_detection_model_dir": config.detection_model_dir,
            "text_recognition_model_name": recognition_model,
            "text_recognition_model_dir": config.recognition_model_dir,
        }
    elif config.detection_model_name or config.detection_model_dir or config.recognition_model_dir:
        raise PaddleOCRError(
            "OCR_ENGINE_INIT_FAILED",
            "Set PADDLE_OCR_RECOGNITION_MODEL_NAME when using local models for a non-English language.",
        )
    else:
        models = {"lang": config.language, "ocr_version": "PP-OCRv5"}

    return PaddleOCR(
        **models,
        device=config.device,
        doc_orientation_classify_model_name="PP-LCNet_x1_0_doc_ori",
        doc_orientation_classify_model_dir=config.orientation_model_dir,
        use_doc_orientation_classify=True,
        use_doc_unwarping=False,
        use_textline_orientation=config.textline_orientation,
        text_det_limit_side_len=config.detection_limit_px,
        text_det_limit_type="max",
        enable_mkldnn=False,
        cpu_threads=4,
    )


def _worker(connection, config):
    with connection:
        try:
            predictor = _create_predictor(config)
        except PaddleOCRError as exc:
            connection.send(("error", (exc.code, str(exc))))
            return
        except ImportError:
            logger.exception("PaddleOCR dependency unavailable")
            connection.send(("error", (
                "OCR_ENGINE_UNAVAILABLE",
                "PaddleOCR could not load. Install the backend requirements in a supported 64-bit Python environment.",
            )))
            return
        except Exception as exc:
            logger.exception("PaddleOCR initialization failed using cache %s", config.model_cache_dir)
            if isinstance(exc, PermissionError) and getattr(exc, "winerror", None) not in {32, 33}:
                failure = (
                    "OCR_MODEL_ACCESS_DENIED",
                    "PaddleOCR cannot read or write its model files. "
                    "Check the backend account’s access to the configured model folders and cache, then retry.",
                )
            else:
                failure = (
                    "OCR_MODEL_LOAD_FAILED",
                    "PaddleOCR could not load its models. Check the backend logs, model folders, "
                    "and access to model downloads, then retry.",
                )
            connection.send(("error", failure))
            return

        connection.send(("ok", None))
        while True:
            try:
                image, oriented = connection.recv()
            except EOFError:
                return
            try:
                prediction = next(iter(predictor.predict(image, use_doc_orientation_classify=False)
                                       if oriented else predictor.predict(image)), None)
                if prediction is None:
                    raise ValueError("PaddleOCR returned no result for the input image")
                connection.send(("ok", parse_paddle_prediction(prediction)))
            except Exception:
                logger.exception("PaddleOCR inference failed")
                connection.send(("error", (
                    "OCR_PROCESSING_FAILED", "PaddleOCR could not process this image.",
                )))


class PaddleEngine:
    def __init__(self):
        self._lock = Lock()
        self._process = None
        self._connection = None
        self._config = None

    def _stop(self):
        if self._connection is not None:
            self._connection.close()
        if self._process is not None:
            if self._process.is_alive():
                self._process.terminate()
            self._process.join(timeout=1)
            if self._process.is_alive():
                self._process.kill()
                self._process.join()
            self._process.close()
        self._process = self._connection = self._config = None

    def _receive(self, timeout, *, starting=False):
        try:
            if not self._connection.poll(timeout):
                self._stop()
                if starting:
                    raise PaddleOCRError(
                        "OCR_ENGINE_STARTUP_TIMEOUT",
                        "PaddleOCR models did not load in time. Check model download access or model folders.",
                    )
                raise PaddleOCRError("OCR_TIMEOUT", "PaddleOCR timed out processing the image.")
            outcome, payload = self._connection.recv()
        except (EOFError, OSError) as exc:
            self._stop()
            raise PaddleOCRError(
                "OCR_ENGINE_STOPPED", "The PaddleOCR worker stopped. Check the backend logs and try again.",
            ) from exc
        if outcome == "error":
            raise PaddleOCRError(*payload)
        return payload

    def _ensure_ready(self, config, deadline=None):
        if self._process is not None and self._process.is_alive() and self._config == config:
            return
        self._stop()
        context = multiprocessing.get_context("spawn")
        parent, child = context.Pipe()
        process = context.Process(target=_worker, args=(child, config), daemon=True)
        try:
            process.start()
        except (OSError, RuntimeError) as exc:
            parent.close()
            raise PaddleOCRError(
                "OCR_ENGINE_UNAVAILABLE", "The PaddleOCR worker could not start. Check the backend logs.",
            ) from exc
        finally:
            child.close()
        self._process, self._connection = process, parent
        try:
            startup_budget = config.startup_timeout_seconds
            if deadline is not None:
                startup_budget = min(startup_budget, max(0, deadline - time.monotonic()))
            self._receive(startup_budget, starting=True)
        except PaddleOCRError:
            self._stop()
            raise
        self._config = config

    def ensure_ready(self, config):
        with self._lock:
            self._ensure_ready(config)

    def predict(self, image, config, timeout, *, oriented=False):
        deadline = time.monotonic() + timeout
        if not self._lock.acquire(timeout=max(0, timeout)):
            raise PaddleOCRError("OCR_TIMEOUT", "PaddleOCR timed out waiting for the OCR worker.")
        try:
            self._ensure_ready(config, deadline)
            if time.monotonic() >= deadline:
                raise PaddleOCRError("OCR_TIMEOUT", "PaddleOCR timed out processing the image.")
            try:
                self._connection.send((image, oriented))
            except (EOFError, OSError) as exc:
                self._stop()
                raise PaddleOCRError(
                    "OCR_ENGINE_STOPPED", "The PaddleOCR worker stopped. Try processing the inspection again.",
                ) from exc
            return self._receive(max(0, deadline - time.monotonic()))
        finally:
            self._lock.release()

    def close(self):
        with self._lock:
            self._stop()


paddle_engine = PaddleEngine()
atexit.register(paddle_engine.close)
