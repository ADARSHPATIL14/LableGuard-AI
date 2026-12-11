# LabelGuard AI OCR workflow and accuracy testing

## Test a real package

1. From the project root, run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start-LabelGuard.ps1` or follow the normal README startup commands. Open [the regular app](http://127.0.0.1:5173/app). It uses the promoted PaddleOCR pipeline by default. The existing `-OcrPreview` switch still opens the separate historical workspace on port 15173 with the same OCR pipeline.
2. Choose a package with a clearly printed MRP, net quantity, batch, and date. Write down what the package actually says before uploading, including decimal points, units, date separators, and batch letters.
3. Take one photo of the front, one of the declaration panel, and one close-up of any faint or dot-matrix price, batch, and date stamp. Use the original JPG, JPEG, or PNG files. For a controlled comparison, use the same photos and product details in both workspaces.
4. Open **New Inspection**, enter the package details, select the category, and upload the photos. Click **Start Inspection**. On **Inspection Results**, check **OCR Extraction** against what you wrote down. Open the image evidence to see whether the photographed text is visible. Then compare **Declaration Checklist** values and statuses separately. Count a blank or incorrect value as a miss if you can read it on the photo.
5. Run a second inspection with a blurred or reflective photo. Check that an unreadable price, quantity, or date stays blank or goes to review. To verify corrections and reports, open the declaration row, choose **Manual Correction**, save the printed value, then use **Re-run Rules** and **Download Report**. Record the automated result before making your correction.

## Run the benchmark

From `backend`, using the provisioned Windows PaddleOCR environment:

```powershell
.\.venv-paddle\Scripts\python.exe -B ocr_benchmark.py ../docs/ocr-pilot.json --pipeline baseline
.\.venv-paddle\Scripts\python.exe -B ocr_benchmark.py ../docs/ocr-pilot.json --pipeline candidate --trace
.\.venv-paddle\Scripts\python.exe -B ocr_benchmark.py path/to/manifest.json --split heldout --pipeline candidate --release-check
```

The pilot points to sample uploads in this workspace. The manifest contains a `photos` array. Each item needs an `image` path relative to the manifest, a stable `sku`, and a `split` of `development` or `heldout`. Include a verified `text` transcript in reading order when scoring full-photo OCR. Explicitly use an empty string for a verified blank or fully unreadable photo. Add `fields` keyed by declaration name, each with a `state` of `visible`, `unreadable`, or `absent`. Include the printed `value` for every visible field. Optional `conditions` label lighting, perspective, or print characteristics. Optional `regions` use normalized `[left, top, right, bottom]` coordinates in the specified counterclockwise `orientation` and carry the verified region `text`. Mark derived images with `"derived": true` and keep all photos of a SKU in the same split.

The runner emits one JSON record per photo and a summary with character accuracy, word error rate, visible declaration matches, false detections on negative controls, and processing times. A full-image transcribed-text comparison attributes misses that survive perfect input to declaration extraction. Region annotations distinguish missed boxes from misread text. The release check requires at least 60 photos per split across at least 30 products, fully annotated held-out photos, coverage of the critical fields, and two measured accuracy scores of at least 90%. It also checks for zero automatic detections on negative price, quantity, or date controls and enforces the image deadline.

To compare settings, change one variable on the development split at a time. Use `PADDLE_OCR_MAX_DIMENSION_PX` with `PADDLE_OCR_DETECTION_LIMIT_PX` for resolution tests. Use `PADDLE_OCR_TEXTLINE_ORIENTATION=1` for orientation tests when the model is available. For the server-model comparison, provision readable model files first, then vary `PADDLE_OCR_DETECTION_MODEL_NAME` or `PADDLE_OCR_RECOGNITION_MODEL_NAME` independently along with its matching model directory. Use a fresh process per profile so startup and inference are measured consistently.

The source-resolution crop diagnostic can isolate text recognition from full-panel detection. This command selects the manually identified dot-matrix price area on the sideways test pouch.

```powershell
.\.venv-paddle\Scripts\python.exe -B ocr_diagnostic.py .\uploads\inspection_1\9a6552ff9ffd46069a9e487c5a4200f9.jpeg --rotate 270 --crop 0.21 0.85 0.52 0.906
```

That crop returned `180.00`, while full-frame color OCR returned `180,00`. The crop uses a human-annotated location. The default pipeline uses its bounded contrast retry and only links values to declarations it can ground in the photo. In the offline benchmark, `candidate` is the application pipeline and `baseline` is the historical comparison profile.

## Pilot results

Real package photos can use a focused OCR pass for a detected nutrition table or dot-matrix stamp. The pass shares the existing image deadline and keeps the original photos and full-frame OCR. Nutrition readings that cannot be confirmed stay out of the rating. A stamp linked to a separately photographed pack legend appears as a manual-review candidate.

An isolated native Flask replay of two real WhatsApp photos recovered review candidates of `₹180.00`, `SEP/26`, `MAY/27`, and `1,000 mg sodium per 100 g`. The conflicting total sugars digits were withheld. The ingredient panel was cropped out of the photos, so the assessment issued no rating. Combined per-image OCR time was 33.7 seconds for this replay, compared with 51.8 seconds in the earlier saved inspection. These are timings for this photo pair. Raw OCR and inspection JSON for the replay are stored under `backend/instance/food-validation/whatsapp-4928d75e`.

The baseline returned zero of the three annotated visible declarations. The then-preview pipeline returned both quantities, `840 g` and `2 L`, and left the dot-matrix MRP blank. It retained `840g` for review because the retry read its unit as a digit. Neither pipeline auto-accepted any of the four annotated unreadable price, quantity, or date cases. On this run, median processing time across the three photos was 17.4 seconds for baseline and 20.4 seconds for the preview. The pilot has selected regions and fields, so full-photo character accuracy and the held-out release criteria remain unverified. See the [promotion verification report](OCR_PROMOTION_REPORT.md) for the regular application checks.
