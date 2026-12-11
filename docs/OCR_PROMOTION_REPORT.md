# LabelGuard AI OCR promotion report

## Implementation and selection

The regular app previously used the PaddleOCR baseline. The `-OcrPreview` launcher set `LABELGUARD_OCR_GEOMETRY_RETRY=1` and a 75-second image budget for a separate workspace. Both profiles already used the same model loader and inspection endpoints.

| Stage | Previous baseline | Manually tested preview, now the default |
|---|---|---|
| Preprocessing | EXIF correction and bounded resize, then color and a prepared denoised, subtly deskewed CLAHE variant | Same EXIF correction and resize, then color first. One conditional CLAHE pass preserves image geometry. |
| Retry and selection | Could stop at quality score 18, otherwise selected the highest-scoring full pass | Retries on weak text, low confidence, a decimal comma, or ambiguous declaration candidates. Merges regions in the same frame and orientation, retains conflicting readings, and passes region evidence to declaration extraction. |
| Models | Local English PP-OCRv5 mobile detector and recognizer, plus PP-LCNet document orientation | Same CPU models, reusable worker, cache, model overrides and inference runtime. |
| Errors and output | Kept an earlier successful pass if a later pass failed. Shared per-image text, confidence, status and error shape. | Keeps usable color text if the retry fails or times out. Uses one image deadline and the same API output fields. Region coordinates and retry conflicts are used internally for evidence-backed extraction. |

`backend/run.py` starts the Flask app factory. The regular synchronous and asynchronous inspection routes in `backend/app/routes/inspections.py` use `process_inspection_pipeline` in `backend/app/services/inspection_service.py`. It passes Flask settings into `extract_text_from_images` in `backend/app/services/ocr_service.py`. `get_ocr_config()` now selects the promoted path across normal, development and production startup. `LABELGUARD_OCR_GEOMETRY_RETRY` is no longer read. Only the offline benchmark can explicitly select the historical baseline. The optional `-OcrPreview` switch still opens the historical workspace with the same OCR pipeline so its stored inspections and reports remain accessible.

The 75-second per-image default is defined in OCR configuration and reflected in `backend/.env.example`. An explicitly configured `OCR_TIMEOUT_SECONDS` still takes precedence. The startup model budget remains 60 seconds by default. This checkout already had a 75-second timeout and `PADDLE_PDX_CACHE_HOME=instance/paddlex-local` in `backend/.env`. The environment file and original model cache were left in place. Fresh installations retain the normal cache default, `backend/instance/paddlex`, and can select the readable alternate cache through the same environment setting.

## Files changed

| File | Change |
|---|---|
| `backend/app/config/ocr_config.py` | Selects the promoted profile by default and drops the obsolete environment switch. |
| `backend/app/config/__init__.py` | Removes the competing 25-second Flask default so all startup paths use the OCR configuration's default. |
| `backend/.env.example` | Sets the 75-second budget and removes the preview-only setting. |
| `Start-LabelGuard.ps1` | Removes OCR profile and timeout overrides from historical workspace startup. |
| `backend/ocr_benchmark.py` | Uses the promoted profile by default and keeps `--pipeline baseline` for comparisons. |
| `backend/app/tests/test_ocr.py` | Verifies default selection despite a stale preview flag and exercises the promoted retry timeout on default configuration. |
| `backend/app/tests/test_audit_regressions.py` | Makes the historical baseline explicit in its timeout regression test. |
| `README.md` | Describes normal operation and the promoted OCR workflow. |
| `docs/OCR_ACCURACY.md` | Points manual checks to the regular application and explains the benchmark profiles. |
| `docs/OCR_PROMOTION_REPORT.md` | Records the implementation comparison and verification. |

## Verification

The regular Flask `run.py` and Vite startup entry points served the normal `/app` page and `/api` endpoints. The isolated run used dedicated loopback ports because the regular ports were occupied, a migrated and seeded SQLite database, separate upload and report folders, and local declaration extraction. The test supplied no OCR profile flags, timeout overrides, model overrides, or cache overrides. Flask logs confirmed all three model loads from the existing `paddlex-local` cache. Verification used the normal multipart upload, asynchronous processing, status polling, results, review, and report APIs.

| Scenario | Observed result |
|---|---|
| Real packaged-food photos and a blurred image in one inspection | `INS-20261211-7BB66F` completed with `OCR_PARTIAL` and `NEEDS_REVIEW`. Two images succeeded at 80.0% and 86.0% recognition confidence. The blurred image was empty. The original image downloads matched the uploaded bytes. |
| Preview behavior via regular API | The sideways food panel yielded `840g` with `NET QUANTITY` as source evidence and 0.930 extraction confidence. The conflicting retry left the quantity in `NEEDS_MANUAL_REVIEW`. The MRP remained blank and `UNREADABLE`. In the already-running baseline instance, the same food uploads left the quantity blank as `UNREADABLE`. |
| Flask configuration | Fresh development and production app instances both selected the promoted pipeline with the legacy flag set to `0` and the image timeout unset. Both resolved to a 75-second image budget and the existing `paddlex-local` cache. |
| Real non-food detergent label | `INS-20261211-9B12A0` returned `2L` next to `NET VOL.` and had 96.9% image recognition confidence. Compliance stayed `NOT_ASSESSED`. |
| Rotated and reduced-contrast food-label photos | Both images in `INS-20261211-980B43` returned usable color-pass OCR with 85.6% and 85.5% recognition confidence. Both contrast retries hit the 75-second budget. Per-image records preserved the usable text and confidence along with the timeout message. |
| Blurred food-label photo on its own | `INS-20261211-6B1C8C` returned HTTP 422 with `NO_MEANINGFUL_TEXT`. The image recorded `IMAGE_UNREADABLE` and the inspection stayed `NOT_ASSESSED` with no declarations or findings. |
| Manual review and PDF | Corrected net quantity to `840 g`, ran the rule recheck, and verified that the original OCR text, declaration evidence, and rule references were available. Report `RPT-20261211-3D8822` downloaded as a 172,418-byte PDF. |
| Invalid upload | A corrupt file advertised as JPEG was rejected with HTTP 400 and `INSPECTION_CREATE_FAILED`. |
| History and restart with test data | A fresh Flask process reopened the same test workspace. All four history entries matched. The corrected declaration, OCR text, evidence, findings, blurred inspection and original image remained accessible. The stored PDF downloaded byte for byte. |
| Normal launcher restart with existing data | Restarted regular Flask on port 5001 using `Start-LabelGuard.ps1` without switches. The page at port 5173 and Flask API responded. The same 18 history entries remained visible. Existing inspection `INS-20261211-8996CB` returned identical OCR results, declarations and findings, and its image download matched byte for byte. |
| Backend suite | **46 passed, 0 failed, 0 skipped** in 33.89 seconds with `LABELGUARD_RUN_PADDLEOCR_TESTS=1`, including native inference and controlled model failure, OCR timeouts, Gemini fallback, and persistence regressions. |
| Frontend lint and production build | Both passed. The emitted CSS and JavaScript SHA-256 hashes matched the previously served build. Vite repeated its large-bundle advisory. |

The first test command encountered Windows permissions on the default pytest temp directory. The rerun used a unique workspace-local `--basetemp` and disabled the inaccessible pytest cache. That run had one failure where a historical timeout test still implicitly selected baseline. The test now chooses the benchmark baseline explicitly, and the promoted path has its own retry deadline test. The final full suite passed.

Two early HTTP checks collided with the running regular instance. They added the validation inspections `INS-20261211-AF37AF` and `INS-20261211-7BBCAE` and their uploads to the regular workspace. Those test entries were left in place. The corrected verification bound both servers to dedicated ports and checked for an empty test workspace before uploading. During this run the regular database hash changed while the second early inspection was completing. The preview database, watched uploads, PDFs and frontend source hashes matched. The isolated restart initially encountered a Windows process-tree permission error and a connection reset while checking the stopped server. A separate run started a fresh Flask process against the same isolated database and verified the saved results.

Local evidence is stored in `backend/instance/ocr-validation/promotion-http-512102cd`. It includes per-inspection JSON, the generated PDF, Flask model logs, the history snapshot, and the two restart checks.

## Scope and limitations

The approved frontend source, API routes and payloads, storage schema, compliance rule engine, and authentication behavior were preserved. OCR supplies evidence and confidence. The existing rule engine handles compliance, and missed or unreadable text remains eligible for review rather than establishing absence. Unsupported categories remain `NOT_ASSESSED`.

The inspected photos include the development pilot and derived images. These checks establish behavior on those samples. A representative, transcribed held-out benchmark for general OCR accuracy is still unavailable. Challenging images can use the full image budget and depend on the color pass when the retry times out. Live Gemini inference was outside the isolated run. The suite exercised its failure and local fallback behavior with a controlled response.
