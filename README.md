# LabelGuard AI

LabelGuard AI reads packaged food labels in a local workspace. Upload product photos to see MRP, manufacturing date, expiry date, ingredient explanations, and allergen statements supported by the label. Preliminary declaration checks and original OCR evidence are available under **Inspection Details**. SQLite is the default, with MySQL available as an alternative.

> **Important Legal Disclaimer:** LabelGuard AI is an inspection-assistance prototype, not an official government certification platform. Never treat OCR output or automated rule checks as legally binding certification. Preliminary results must be verified against applicable regulations and complete physical packaging.

---

## Features
- **Default Local Workspace:** Open the dashboard, history, reports, and settings directly. Local workspace data persists in SQLite or the configured MySQL database.
- **Multi-Image Upload:** Supports JPG, JPEG, and PNG packaging photographs with Pillow byte verification, SHA-256 hashing, UUID filenames, and workspace-scoped image serving.
- **Packaged Food Assessment:** Local ingredient and nutrition parsing with versioned source references and distinct allergen evidence. Nutrition stars use the published HSR v9.1 Category 2 method when enabled and when the photographed label supports it.
- **OpenCV + PaddleOCR Pipeline:** EXIF orientation, bounded resizing, a contrast retry, and PaddleOCR recognition confidence for each image.
- **AI-Assisted & Local Declaration Extraction:** Optional Google Gemini structured JSON extraction (`GEMINI_API_KEY`) validated against a strict backend schema, with a deterministic regex/pattern extraction fallback.
- **Traceable Legal Metrology Compliance Engine:** Versioned, source-linked rules for the initial **Packaged Food** subset under the Legal Metrology (Packaged Commodities) Rules, 2011 (Rule 6 & Rule 26(a) conditional small-pack exemption). Unsupported categories explicitly return `"Category-specific compliance rules are not yet available."`
- **Manual Correction & Audit Trail:** Preserves original OCR text alongside user-corrected values and re-runs rule evaluation automatically.
- **ReportLab PDF Reports:** Multi-section A4 PDF inspection reports with tables, rule references, embedded packaging thumbnails, timestamps, and disclaimers.
- **SQL-Backed Dashboard & Recharts Analytics:** Live workspace metrics, history filtering/pagination, product catalog CRUD, and Recharts charts.

---

## Tech Stack
- **Frontend:** React 19, Vite 8, React Router 7, CSS3, Lucide React, Recharts, Fetch API
- **Backend:** Python 3.14, Flask 3.1, Flask-SQLAlchemy, Flask-Migrate (Alembic), Flask-CORS, Werkzeug
- **Database:** MySQL 8.0 (`PyMySQL` + `cryptography`), with SQLite fallback for local testing/offline evaluation
- **OCR & Imaging:** OpenCV (`opencv-contrib-python`), Pillow, PaddleOCR 3.5, PaddlePaddle 3.3 CPU runtime
- **AI Extraction:** `google-genai` (optional via `GEMINI_API_KEY`) + local regex fallback
- **Reports & Testing:** ReportLab, Pytest

---

## Project Directory Structure
```text
safeuard/
├── backend/
│   ├── app/
│   │   ├── models/          # SQLAlchemy models (User, Product, Inspection, InspectionImage, Declaration, ComplianceRule, InspectionFinding, Report)
│   │   ├── routes/          # Flask blueprints (auth, dashboard, products, inspections, reports, analytics, settings)
│   │   ├── services/        # Business logic (auth, image, ocr, extraction, compliance, inspection, report)
│   │   ├── seed/            # Idempotent rule & database seeders
│   │   ├── tests/           # Pytest suite (auth, products, inspections, ocr, compliance, reports)
│   │   ├── utils/           # Validators, decorators, response helpers
│   │   ├── __init__.py      # Application factory
│   │   └── config.py        # Environment-based configuration
│   ├── migrations/          # Alembic database migrations
│   ├── uploads/             # Stored packaging images (gitignored)
│   ├── generated_reports/   # Generated PDF reports (gitignored)
│   ├── .env.example
│   ├── pytest.ini
│   ├── requirements.txt
│   └── run.py
├── docs/                    # Product brief, design system, UI checklist
├── src/                     # React + Vite frontend
│   ├── components/
│   ├── context/
│   ├── layouts/
│   ├── pages/
│   ├── services/api.js
│   └── styles/
├── .env.example
├── package.json
└── README.md
```

---

## Windows Setup Guide (PowerShell)

### 1. Prerequisites
- **Node.js** (v20+ recommended) & `npm`
- **64-bit Python 3.11 through 3.13** for the pinned Windows PaddlePaddle wheel. Python 3.13 is recommended on a new Windows setup.
- The first OCR run needs access to the official model downloads or the three local model directories described below.

### 2. Database Setup
SQLite is the default and requires no database server. For optional MySQL, create a database and set `DATABASE_URL` in the next step.

### 3. Python Backend Setup
```powershell
cd backend
py -3.13 -m venv .venv-paddle
.\.venv-paddle\Scripts\python.exe -m pip install -r requirements.txt
```

For a new installation, create `backend\.env` from `backend\.env.example`. Keep your existing file if you are upgrading.
```powershell
Copy-Item .env.example .env
```
Edit `backend\.env`:
- `SECRET_KEY`: set a strong random string
- `DATABASE_URL` is optional. Leave it unset for SQLite.
- `OCR_LANGUAGE=en` selects the English recognition model. Existing `eng` settings map to `en`.
- `PADDLE_OCR_DEVICE=cpu` uses the pinned CPU runtime.
- `PADDLE_OCR_STARTUP_TIMEOUT_SECONDS=60` bounds model startup. A cold model download may need a longer startup budget.
- `OCR_TIMEOUT_SECONDS=75` sets the default per-image OCR budget, shared by the color pass and its contrast retry. An explicit value in an existing environment file still takes precedence.
- `GEMINI_API_KEY=` *(optional; if omitted, local regex/pattern extraction runs automatically)*
- `FOOD_ANALYSIS_ENABLED=1` enables local ingredient analysis. `FOOD_RATINGS_ENABLED=0` is the default. The opt-in scoring setting is for controlled pilot use and approved releases. [Methodology, rollout and release requirements](docs/LABELGUARD_PRODUCT_TRANSFORMATION_PLAN.md)

Run database migrations and seed verified Legal Metrology compliance rules:
```powershell
.\.venv-paddle\Scripts\python.exe -m flask --app run db upgrade
.\.venv-paddle\Scripts\python.exe -m app.seed.seed_database
```

### 4. Frontend Setup
From the repository root (`c:\Users\ADARSH PATIL\Desktop\safeuard`):
```powershell
Copy-Item .env.example .env
npm install
```

### 5. Start the Full Application
**Terminal 1 — Start Flask Backend (`http://localhost:5001`):**
```powershell
cd backend
.\.venv-paddle\Scripts\python.exe run.py
```

**Terminal 2 — Start React + Vite Frontend (`http://localhost:5173`):**
```powershell
npm run dev
```

---

## API Endpoints Overview
- **Dashboard:** `GET /api/dashboard/summary`, `GET /api/dashboard/recent-inspections`, `GET /api/dashboard/recent-activity`
- **Products:** `GET /api/products`, `POST /api/products`, `GET /api/products/<id>`, `PUT /api/products/<id>`, `DELETE /api/products/<id>`, `GET /api/products/<id>/inspections`
- **Inspections:** `POST /api/inspections`, `GET /api/inspections`, `GET /api/inspections/<id>`, `POST /api/inspections/<id>/process`, `GET /api/inspections/<id>/status`, `GET /api/inspections/<id>/results`, `GET /api/inspections/<id>/images/<image_id>`, `PUT /api/inspections/<id>/declarations/<declaration_id>`, `POST /api/inspections/<id>/recheck`, `DELETE /api/inspections/<id>`
- **Reports:** `GET /api/reports`, `POST /api/reports/inspections/<id>/generate`, `GET /api/reports/<id>`, `GET /api/reports/<id>/download`
- **Analytics:** `GET /api/analytics/overview`, `GET /api/analytics/inspections-over-time`, `GET /api/analytics/category-distribution`, `GET /api/analytics/flagged-declarations`, `GET /api/analytics/review-status`
- **Settings:** `GET /api/settings`, `PUT /api/settings`, `PUT /api/settings/profile`

---

## Compliance Engine & OCR Workflow
1. **PaddleOCR initialization** loads PP-OCRv5 and the document orientation model in a reusable local worker. The worker starts only when OCR is requested. By default the model cache lives in `backend/instance/paddlex`.
2. **Image preprocessing** corrects EXIF orientation and resizes within a bounded resolution while preserving the original upload. PaddleOCR reads the color image first. Low confidence or ambiguous declaration text can trigger one contrast-enhanced retry that keeps regions in the same frame.
3. **OCR extraction** preserves the color result when a retry fails and passes recognized text and its positions to the declaration parser. The inspection stores per-image text, status, confidence and processing time. A failed image does not stop other images. A prediction timeout recycles the model worker.
4. **Declaration Extraction (`app/services/extraction_service.py`):** Uses local regex and text positions for declaration evidence. If `GEMINI_API_KEY` is configured, the extractor can also validate Gemini suggestions against the OCR text.
5. **Rule Evaluation (`app/services/compliance_service.py`):** Evaluates **Packaged Food** inspections against 7 seeded rules from the Legal Metrology (Packaged Commodities) Rules, 2011 (including Rule 26(a) `<= 10g/10ml` small-pack exemption checks and single-image partial-coverage safeguards). Unreadable text or single-panel absences trigger `NEEDS_REVIEW` rather than false `NON_COMPLIANT` verdicts.

### PaddleOCR models and troubleshooting

With network access, PaddleX downloads missing models into `official_models` under `PADDLE_PDX_CACHE_HOME`. The default cache root is `backend/instance/paddlex`. Relative cache and model settings are resolved from `backend/`. The Windows account that runs Flask needs read access to the model files and write access to the PaddleX cache for downloads and locks.

If the existing cache is inaccessible or incomplete, keep it in place and set `PADDLE_PDX_CACHE_HOME=instance/paddlex-local` in `backend/.env` or the PowerShell session used to launch Flask. For offline setup, put the complete model folders under `backend/instance/paddlex-local/official_models/`:

- `PP-OCRv5_mobile_det`
- `en_PP-OCRv5_mobile_rec`
- `PP-LCNet_x1_0_doc_ori`

Alternatively, set `PADDLE_OCR_DETECTION_MODEL_DIR`, `PADDLE_OCR_RECOGNITION_MODEL_DIR`, and `PADDLE_OCR_ORIENTATION_MODEL_DIR` to the individual model directories. Set `PADDLE_OCR_RECOGNITION_MODEL_NAME` for an explicitly configured non-English recognizer. [PaddleOCR model downloads and pipeline options](https://www.paddleocr.ai/v3.5.0/en/version3.x/pipeline_usage/OCR.html)

From `backend/`, verify the model configuration and run native inference on a photo:

```powershell
.\.venv-paddle\Scripts\python.exe -m pip check
.\.venv-paddle\Scripts\python.exe ocr_diagnostic.py --check-models
.\.venv-paddle\Scripts\python.exe ocr_diagnostic.py 'C:\path\to\label.jpg'
```

The diagnostic prints per-image text, confidence scores, and processing time. `OCR_MODEL_ACCESS_DENIED` points to a filesystem access failure. `OCR_MODEL_LOAD_FAILED` points to a model initialization failure, and `OCR_ENGINE_STARTUP_TIMEOUT` means startup reached its time limit. `OCR_ENGINE_UNAVAILABLE` indicates a runtime or worker startup problem. Flask logs the underlying exception during model loading while the site displays an actionable error and a retry option.

---

## Testing

[Test a real package in the main application or run the accuracy benchmark](docs/OCR_ACCURACY.md).
**Run Backend Automated Tests (isolated temporary SQLite DB):**
```powershell
cd backend
.\.venv-paddle\Scripts\python.exe -m pytest -v
```

The regular suite exercises the PaddleOCR adapter with controlled predictions. To also run the native model through the inspection workflow after installing the runtime and models:

```powershell
$env:LABELGUARD_RUN_PADDLEOCR_TESTS = '1'
.\.venv-paddle\Scripts\python.exe -m pytest -v
```

Use `-m native_ocr` to run only native model tests or `-m mocked_ocr` to run the tests with controlled OCR behavior.

**Run Frontend Lint & Production Build:**
```powershell
npm run lint
npm run build
```

---

## Known Limitations
- **Category Rule Coverage:** Only the **Packaged Food** subset of the Legal Metrology (Packaged Commodities) Rules, 2011 is seeded and active; other categories explicitly report `"Category-specific compliance rules are not yet available."`
- **Local OCR runtime:** OCR requires the supported PaddlePaddle and PaddleOCR packages and their inference models.
- **Food assessment coverage:** Ingredient assessment supports English packaged food labels. Nutrition scoring covers a conservative subset of ordinary solid foods. Missing or conflicting evidence can prevent a rating.
