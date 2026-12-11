# AGENTS.md — LabelGuard AI Workspace Instructions

## Project Overview
LabelGuard AI is an end-to-end React + Vite + Flask + MySQL + Tesseract OCR + ReportLab packaged commodity label inspection platform.

## Architecture & Conventions
- **Frontend:** React + Vite + plain CSS3 (`src/styles/*.css`), `lucide-react` icons, `recharts` analytics, connected to Flask REST APIs via `src/services/api.js` and `src/context/AppContext.jsx`. Preserve the approved UI/UX design system.
- **Backend:** Flask application factory (`backend/app/__init__.py`) with SQLAlchemy ORM, Flask-Migrate, default local workspace persistence (`workspace_service.py`), OpenCV + Tesseract OCR (`ocr_service.py`), Gemini + local regex extraction (`extraction_service.py`), deterministic Legal Metrology compliance engine (`compliance_service.py`), and ReportLab PDF generation (`report_service.py`).
- **Legal Guardrail:** LabelGuard AI is an inspection-assistance prototype, not an official government certification platform. Never fabricate regulatory rules or claim OCR output is legally binding.
