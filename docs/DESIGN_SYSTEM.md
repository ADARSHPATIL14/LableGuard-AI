# LabelGuard AI — Design System

## Visual Direction
Precision enterprise SaaS inspired by Linear, Stripe, Vercel, and Notion. Clean light-neutral surfaces, crisp 1px borders, deep navy primary actions, tabular numeric alignment, and zero visual clutter (no neon, glassmorphism, or decorative illustrations).

## Color Tokens
- **Surfaces:**
  - `--bg-canvas`: `#F8FAFC` (app workspace background)
  - `--bg-surface`: `#FFFFFF` (cards, tables, panels, sidebar)
  - `--bg-subtle`: `#F1F5F9` (secondary fills, hover states, table headers)
- **Borders:**
  - `--border-subtle`: `#E2E8F0`
  - `--border-strong`: `#CBD5E1`
- **Text:**
  - `--text-primary`: `#0F172A`
  - `--text-secondary`: `#475569`
  - `--text-muted`: `#64748B`
- **Brand & Interactive:**
  - `--brand-primary`: `#0F294A` (deep navy)
  - `--brand-primary-hover`: `#173B69`
  - `--brand-secondary`: `#2563EB` (muted/enterprise blue)
  - `--brand-tint`: `#EFF6FF`
- **Semantic Status:**
  - **Success / Reviewed / Detected:** `#059669` text on `#ECFDF5` with `#A7F3D0` border
  - **Warning / Needs Review:** `#B45309` text on `#FFFBEB` with `#FDE68A` border
  - **Error / Potential Issues / Not Verified:** `#DC2626` text on `#FEF2F2` with `#FECACA` border
  - **Info / Processing:** `#1D4ED8` text on `#EFF6FF` with `#BFDBFE` border

## Typography
- **Font Family:** `Inter`, system-ui, -apple-system, sans-serif
- **Scale:**
  - Page Display (Hero): `44px` / `1.12` / `-0.03em`
  - Page Title (App): `24px` / `1.25` / `-0.02em`
  - Section Title: `16px`–`18px` / `1.35`
  - Body: `14px` / `1.5`
  - Caption / Metadata: `12px` / `1.4`
  - Tabular Numbers (`tabular-nums`) for IDs, INR currency, dates, and counts.

## Layout & Spacing
- **Sidebar Width:** `248px` fixed on desktop (`>= 1024px`), collapsible slide-over drawer on tablet/mobile.
- **Top Navbar Height:** `60px` sticky.
- **Radii:** `6px` (buttons/inputs), `8px` (cards/tables), `10px` (modals/panels), `9999px` (status pills).
- **Icons:** `lucide-react` at `16px`–`20px` with `1.75` stroke width.
