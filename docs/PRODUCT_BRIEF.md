# LabelGuard AI — Product Brief

**Tagline:** Smart Packaging. Transparent Compliance.

## Overview
LabelGuard AI is an AI-powered packaged commodity label inspection platform designed to help users scan product packaging, extract mandatory declarations, surface potential labelling issues, and generate preliminary compliance reports.

> **Current Phase:** Frontend & UI/UX Prototype (mock data and browser-side simulation only; backend, OCR, MySQL, authentication server, and legal verification engine are scoped for a subsequent phase).

## Target Users
- **Consumers:** Verify MRP, net quantity, dates, and manufacturer details on packaged items.
- **Manufacturers & QC Teams:** Pre-screen packaging artwork before print runs.
- **Retailers & Importers:** Audit incoming packaged goods for mandatory label declarations.
- **Compliance Inspectors:** Conduct structured preliminary label reviews with evidence references.

## Primary User Journeys
1. **Discovery & Onboarding:** Landing Page (`/`) -> Explore Features / How It Works -> Login (`/login`) or Register (`/register`) -> Dashboard (`/app`).
2. **Run a New Inspection (Core Flow):** New Inspection (`/app/new-inspection`) -> Upload/Capture Packaging Images & Select Category -> Simulated Processing (`/app/processing`) -> Inspection Results (`/app/results/:id`) -> Inspect Declaration Details & Apply Manual Corrections -> Generate/Preview Report (`/app/reports`).
3. **Audit & Traceability:** Inspection History (`/app/history`) -> Search & Filter -> Results (`/app/results/:id`), or Products (`/app/products`) -> Product Details (`/app/products/:id`) -> Launch New Inspection or View Latest Report.
4. **Insights & Account:** Analytics (`/app/analytics`) for trend/flag inspection and Settings (`/app/settings`) for workspace preferences.
