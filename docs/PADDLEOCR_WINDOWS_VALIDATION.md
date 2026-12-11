# LabelGuard AI Windows PaddleOCR engineering report

## A. Root cause

The standalone diagnostic reproduced `PermissionError: [Errno 13] Permission denied` when PaddleX opened `C:\Users\ADARSH PATIL\Desktop\safeuard\backend\instance\paddlex\official_models\PP-OCRv5_mobile_det\inference.yml`. The exception occurred after PaddleOCR imported and loaded the orientation model, during initialization of the detector and before inference. The call chain was `PaddleOCR.__init__ → create_pipeline → OCRPipeline.create_model → create_predictor → load_model_config → YAMLReader → open`. The [full traceback](../backend/instance/ocr-validation/native-traceback.log) is saved with the validation evidence.

The local process ran as `LAPTOP-TEQ7C063\CodexSandboxOffline`, a member of `CodexSandboxUsers`. It could list the cache parent and read the orientation model, while PowerShell and `icacls` were denied access to both the detector and recognizer directories. The workspace owner independently verified that the detector's `inference.pdiparams` grants access to SYSTEM, Administrators and OWNER RIGHTS, while the parent directory grants the sandbox group Modify access. The model file lacks a grant for the group. This supports a Windows ACL issue for this process. The detector and recognizer binaries behind the denied directories could not be inspected for integrity. Both package import and the orientation model load succeeded, and `pip check` reported consistent dependencies.

Hugging Face, Baidu BOS, ModelScope and AI Studio connections failed from the restricted session. The workspace owner provided readable copies of the detector and recognizer in the alternate cache. The orientation model was copied separately, with matching SHA-256 hashes for its configuration, graph and weights. The original model cache and its ACLs were preserved.

The follow-up verification recursively enumerated and read all **33 files** under the three alternate model directories as `LAPTOP-TEQ7C063\CodexSandboxOffline`. SHA-256 calculation read every file through EOF. The detector weights were 4,692,937 bytes, the recognizer weights were 7,772,315 bytes, and the orientation weights were 6,754,166 bytes. Native initialization completed in **4,740 ms**. A fresh process then initialized in **4,435 ms** using the persisted `backend/.env` setting alone. The [initialization log](../backend/instance/ocr-validation/native-local-default-init.log) records all three model loads from the alternate cache.

## B. Changes implemented

| File | Change |
|---|---|
| `backend/app/config/ocr_config.py` | Reads `PADDLE_PDX_CACHE_HOME` and resolves relative cache and explicit model paths from `backend/`. |
| `backend/app/services/paddle_engine.py` | Supplies the chosen cache to PaddleX before import. Logs native tracebacks, distinguishes model access from model loading failures, and sends safe messages to clients. Retains the spawned worker and serialized predictor. |
| `backend/app/routes/inspections.py` | Exposes the existing inspection processing code in the synchronous HTTP 422 response. The async status route continues to expose the persisted processing status. |
| `backend/ocr_diagnostic.py` | Provides a standalone model check and actual PaddleOCR inference on supplied photos with per-line confidence and elapsed time. |
| `backend/.env.example`, `README.md` | Document cache location, offline model folders, diagnostics and native tests. |
| `backend/.env` | Sets the verified alternate cache for ordinary local launches. Its other settings were preserved. |
| `backend/pytest.ini`, `backend/app/tests/test_inspections.py`, `test_ocr.py`, `test_audit_regressions.py`, `test_reports.py` | Label native and controlled OCR tests. Add two cases for model failure classification, server logging and path redaction. Assert the structured HTTP error code. |
| `backend/app/tests/conftest.py` | Gives each fixture a temporary file-backed SQLite database. The async route and worker can use separate connections. |
| `index.html` | References the existing SVG favicon and lets the page render while the Inter stylesheet loads. The Inter family, weights and fallback stack are unchanged. |
| `docs/PADDLEOCR_WINDOWS_VALIDATION.md` | Documents the investigation, reproducible commands and verification results. |

## C. OCR environment

| Component | Value |
|---|---|
| Python | 3.13.17, 64-bit, `backend/.venv-paddle` |
| PaddleOCR / PaddlePaddle / PaddleX | 3.5.0 / 3.3.1 / 3.5.2 |
| OpenCV / NumPy / Pillow | 4.10.0.84 (contrib wheel) / 2.3.5 / 13.0.0 |
| Device and language | CPU, 4 inference threads, English, MKL-DNN disabled |
| Model names | `PP-OCRv5_mobile_det`, `en_PP-OCRv5_mobile_rec`, `PP-LCNet_x1_0_doc_ori` |
| Original cache | `backend/instance/paddlex/official_models` |
| Active cache | `backend/instance/paddlex-local/official_models`, selected by `PADDLE_PDX_CACHE_HOME=instance/paddlex-local` in the local `backend/.env` |
| Image handling | Existing EXIF correction, bounded resize and contrast retry with original upload retained |
| Fallbacks | PaddleOCR performed OCR. The packaged-food browser inspection used local declaration extraction after a failed Gemini request. |

## D. Native real-image validation

One native CPU predictor processed all six original photos and three derived variants. The batch initialized in **7,477 ms**. Inference times include image preparation. The first three images ran while other tests were also using the CPU. Average confidence is the arithmetic mean of the returned line scores on a 0–1 scale. The [diagnostic JSONL](../backend/instance/ocr-validation/native-local-results-utf8.jsonl) holds every extracted line and score.

| Image ID | Content | Execution | Time | Lines / mean confidence | Actual OCR excerpt and line confidence |
|---|---|---|---:|---:|---|
| `7452496b` | Food back panel, partial nutrition and small print | Text returned | 25.825 s | 68 / 0.8164 | `STORAGE ADVIC` (0.9631), `. By:Nestlé India Limte` (0.7720) |
| `9a6552ff` | Sideways food panel, net quantity and dot-matrix price | Text returned | 19.541 s | 57 / 0.7049 | `840g` (0.9297), `180,00` (0.9238) |
| `c45bb556` | Wider food back panel with nutrition and ingredients | Text returned | 28.995 s | 148 / 0.8317 | `INGREDIENTS` (0.9946), `Sodium (mg)` (0.9451), `Mfg. By: Nestlé India Limited,` (0.9183) |
| `254f6fdd` | Detergent side panel, consumer care and volume | Text returned | 10.044 s | 38 / 0.9439 | `LEVER.CARE@UNILEVER.COM` (0.9987), `2L` (0.9997) |
| `67fa8257` | Detergent rear panel, manufacturer and directions | Text returned | 7.240 s | 18 / 0.8832 | `MINIMUM THICKNESS OF THE PACKAGING IS 191 MICRON.` (0.9965) |
| `bb34aa20` | Angled detergent rear panel with reflections | Text returned | 8.746 s | 28 / 0.9018 | `UNILEVER LIMITED, NH 45 A, VADAMANGALAM, PUDUCHERY` (0.9720) |
| `derived-rotated-7deg.jpg` | Food back panel rotated 7° | Text returned | 42.249 s | 144 / 0.8301 | `STORAGE ADVICE` (0.9973), `g. By: Nestlé India Limited` (0.8447) |
| `derived-low-contrast.jpg` | Food back panel with reduced contrast | Text returned | 35.462 s | 133 / 0.8040 | `STORAGE ADVICE` (0.9965), `Sodium mg)` (0.9569) |
| `derived-blur.jpg` | Food back panel with Gaussian blur | Empty | 2.060 s | 0 / unavailable | No text returned |

The available photos did not include a clear full package front. The following hand-checked excerpts are observations over selected regions. CER counts character edits including spaces and punctuation. WER uses whitespace-delimited words.

| Image | Printed reference | OCR output | CER | WER |
|---|---|---|---:|---:|
| `7452496b` | `STORAGE ADVICE` | `STORAGE ADVIC` | 1/14 | 1/2 |
| `9a6552ff` | `840 g` | `840g` | 1/5 | 2/2 |
| `9a6552ff` | `180.00` | `180,00` | 1/6 | 1/1 |
| `254f6fdd` | `2 L` | `2L` | 1/3 | 2/2 |
| `67fa8257` | `MINIMUM THICKNESS OF THE PACKAGING IS 191 MICRON.` | `MINIMUM THICKNESS OF THE PACKAGING IS 191 MICRON.` | 0 | 0 |

The two unit examples preserved the numbers and units despite missing spaces. The price example retained the digits but changed the decimal separator. The price and date declarations still needed review in the application. These excerpt scores do not measure page-level OCR or compliance accuracy.

## E. Workflow verification

The native Chrome run used the production Vite build and a fresh, isolated SQLite database with the repository's seeded rules. It created inspection `INS-20261211-B13513` with two real food-label photos. The backend recorded both images as `SUCCESS`, with confidence scores of 86.0% and 80.0% and processing times of 25.875 s and 19.290 s. The [inspection JSON](../backend/instance/ocr-validation/native-browser-inspection.json) records the OCR text, declarations and findings. The browser used the running Flask API and the actual PaddleOCR worker.

| Stage | Observed result |
|---|---|
| Landing, dashboard and catalog | Passed. Created a product, confirmed it through the API and opened a prefilled inspection. |
| Upload and image evidence | Passed. Checked empty and invalid uploads, submitted two genuine JPEGs, verified both downloaded byte for byte, and received HTTP 404 for an unknown image. |
| Native OCR | Passed on both new uploads. Their per-image OCR text and original image evidence were available on the results page. The previous run had verified the access-error message, retry and persisted failed record. |
| Fresh declaration extraction and compliance | The local extractor produced 15 declaration rows and the rules returned seven `NEEDS_REVIEW` findings. The MRP was `UNREADABLE`, several date and origin fields were `NOT_DETECTED`, and manufacturer and marketer candidates needed manual review. OCR read `840g`, but declaration extraction left the net quantity value blank. |
| Unsupported category and unreadable photo | A new household inspection `INS-20261211-44C3DA` completed OCR and remained `NOT_ASSESSED`. A new blurred food inspection `INS-20261211-1ABDEE` recorded `IMAGE_UNREADABLE` and remained `NOT_ASSESSED` with no declarations or findings. |
| Correction and rule recheck | Set the visually verified net quantity to `840 g`. The update and recheck persisted, the evidence text stayed unchanged, and rule references remained available. |
| PDF preview and download | Passed on the new native inspection. The downloaded 155,295-byte, three-page PDF contained the inspection number, product name, corrected value, rule findings, evidence and preliminary inspection-assistance disclaimer. |
| History, analytics, settings and mobile | Passed. History search and reset, charts, settings after reload, and mobile menu and dashboard fit at 390 px. |
| Persistence after Flask restart | Passed. Verified the new product, completed inspection, manual correction and image evidence through the restarted server. |
| Favicon and font loading | Passed. Chrome rendered the landing page with the font stylesheet request deliberately paused, then fetched `/favicon.svg` with HTTP 200 after the request was released. |

## F. Test results

| Run | Result |
|---|---|
| Baseline backend suite with native OCR enabled | 38 passed, 1 failed, 0 skipped |
| First follow-up suite with readable models | 40 passed, 1 failed, 0 skipped. Native OCR passed. The worker and request shared a single in-memory SQLite connection, causing an intermittent database failure in the async test. |
| Final backend suite with native OCR enabled | 41 passed, 0 failed, 0 skipped in 34.57 s |
| Async polling and idempotency regression after the fixture repair | Passed in three additional isolated runs. |
| Native OCR integration subset within the complete suite | 1 passed |
| Controlled OCR subset within the complete suite | 13 passed |
| Frontend lint | Passed |
| Frontend production build | Passed. Vite's existing large-bundle advisory remained. |
| Chrome workflow and Flask restart | 13 checks passed across the new native workflow and restart runs. The earlier failure-path run passed 14 checks with archived downstream review. |
| Additional native API checks | 2 passed, covering an unsupported category and a genuinely unreadable derived photo. |

The checkout has no accessible Git repository metadata. `git status --short` returned “not a git repository.” Before/after file hashes and the generated build artifacts were used to verify the changes. The production CSS and JavaScript bundle hashes matched the baseline.

## G. Remaining issues

- Extraction still needs manual review for missed and incorrect fields. On the new inspection, OCR read the net quantity but it was left blank by extraction, the manufacturer candidate was unreliable, and the price and date fields were unresolved.
- The 7° rotated and reduced-contrast photos took 42.249 s and 35.462 s in the standalone diagnostic. That diagnostic does not apply the Flask worker's per-image timeout. Browser validation used the two original food photos.
- The environment provided no accessible local copy of all four Inter weights. The page keeps the existing Inter stylesheet and uses the existing fallback stack while the stylesheet is unavailable.

## H. Windows PowerShell commands

The three models are provisioned in this checkout. For a second installation that has the same original cache layout, copy all three directories from a Windows terminal that can read them:

```powershell
$source = '.\backend\instance\paddlex\official_models'
$destination = '.\backend\instance\paddlex-local\official_models'
New-Item -ItemType Directory -Path $destination -Force | Out-Null
Copy-Item -LiteralPath "$source\PP-OCRv5_mobile_det","$source\en_PP-OCRv5_mobile_rec",`
    "$source\PP-LCNet_x1_0_doc_ori" `
    -Destination $destination -Recurse
```

In the backend terminal:

```powershell
Set-Location .\backend
# If creating a new environment, first run py -3.13 -m venv .venv-paddle.
. .\.venv-paddle\Scripts\Activate.ps1
# Existing installations can verify dependencies with pip check.
python -m pip check
# On a new environment, install with python -m pip install -r requirements.txt.
$env:PADDLE_PDX_CACHE_HOME = 'instance/paddlex-local'
python ocr_diagnostic.py --check-models
python ocr_diagnostic.py .\uploads\inspection_1\9a6552ff9ffd46069a9e487c5a4200f9.jpeg
$env:LABELGUARD_RUN_PADDLEOCR_TESTS = '1'
python -m pytest -q
python run.py
```

For a fresh database, run `python -m flask --app run db upgrade` and `python -m app.seed.seed_database` before starting Flask. An existing workspace does not need to be reseeded for this change.

In a second terminal at the project root:

```powershell
npm.cmd run dev
```

## I. Final assessment

**END-TO-END VERIFIED.** Real packaged-label photos completed native PaddleOCR, declaration extraction, rule evaluation, manual review and PDF reporting. The tests verified the workflow and recorded the recognition and extraction defects that still need human review.
