import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  ScanLine,
  FileSearch,
  Scale,
  FileCheck2,
  CheckCircle2,
  ChevronDown,
  Users,
  Building2,
  Store,
  Ship,
  ClipboardCheck,
  ShieldAlert,
} from 'lucide-react';
import { BrandLogo } from '../components/BrandLogo';
import { StatusBadge } from '../components/StatusBadge';
import { ASSESSMENT_DISCLAIMER } from '../data/mockData';

const FAQS = [
  {
    q: 'What does LabelGuard AI inspect on packaged products?',
    a: 'LabelGuard AI helps teams inspect principal display and back-panel packaging images for key packaged commodity declarations such as MRP, net quantity, manufacturer or importer details, consumer care contact information, country of origin, and applicable date markings.',
  },
  {
    q: 'Is this prototype connected to live OCR, AI APIs, or legal databases?',
    a: 'The workspace runs PaddleOCR and saves inspections to its database. Declaration extraction uses local patterns, with Gemini available when configured. Packaged food checks use the rules bundled with the application.',
  },
  {
    q: 'Does a flagged declaration represent an official legal violation?',
    a: 'No. Preliminary review flags indicate areas where label text may be unclear, cropped, or require manual confirmation against full packaging and applicable regulations.',
  },
  {
    q: 'Who is LabelGuard AI built for?',
    a: 'It is designed for consumers checking product labels, manufacturers and QC teams reviewing print artwork, retailers and importers auditing incoming stock, and compliance inspectors preparing structured inspection reports.',
  },
];

const USER_ROLES = [
  {
    title: 'Consumers',
    desc: 'Quickly verify MRP, net quantity, dates, and manufacturer disclosures on everyday packaged goods.',
    icon: Users,
  },
  {
    title: 'Manufacturers',
    desc: 'Pre-screen packaging artwork proofs before mass printing to catch missing or faint declarations.',
    icon: Building2,
  },
  {
    title: 'Retailers',
    desc: 'Audit shelf-ready packaged inventory across food, cosmetics, household, and electronics SKUs.',
    icon: Store,
  },
  {
    title: 'Importers',
    desc: 'Check importer over-stickering, country of origin, and consumer care fields on imported items.',
    icon: Ship,
  },
  {
    title: 'Quality-Control Teams',
    desc: 'Standardize batch label reviews with manual verification panels and consistent report exports.',
    icon: ClipboardCheck,
  },
  {
    title: 'Compliance Inspectors',
    desc: 'Organize multi-panel packaging evidence and preliminary review notes in one structured workspace.',
    icon: ShieldAlert,
  },
];

export function LandingPage() {
  const [openFaq, setOpenFaq] = useState(0);

  return (
    <div className="landing-page" id="home">
      <div className="public-nav-wrap">
        <header className="public-nav">
          <Link to="/">
            <BrandLogo toHome />
          </Link>

          <nav className="public-nav-links" aria-label="Public navigation">
            <a href="#home">Home</a>
            <a href="#features">Features</a>
            <a href="#how-it-works">How It Works</a>
            <a href="#about">About</a>
          </nav>

          <div className="public-nav-actions">
            <Link to="/app" className="btn btn-primary">
              Get Started
            </Link>
          </div>
        </header>
      </div>

      {/* Hero Section */}
      <section className="hero-section">
        <div>
          <span className="hero-eyebrow">
            Smart Packaging. Transparent Compliance.
          </span>
          <h1 className="hero-title">
            Know What&apos;s On Your Product. Verify What&apos;s Required.
          </h1>
          <p className="hero-description">
            Inspect packaged product labels, identify missing declarations and understand
            potential compliance issues with AI-powered label analysis.
          </p>
          <div className="hero-cta">
            <Link to="/app/new-inspection" className="btn btn-primary btn-lg">
              Start Scanning
              <ArrowRight size={17} />
            </Link>
            <a href="#features" className="btn btn-secondary btn-lg">
              Explore Features
            </a>
          </div>
          <div className="hero-meta-strip">
            <span>Multi-panel packaging upload</span>
            <span>Structured declaration checklist</span>
            <span>Evidence-linked demo reports</span>
          </div>
        </div>

        {/* Product UI Preview */}
        <div className="hero-preview-frame" aria-label="Sample inspection report UI preview">
          <div className="hero-preview-bar">
            <span className="mono" style={{ fontWeight: 500 }}>
              INS-2026-0148 • Sample Inspection Preview
            </span>
            <StatusBadge status="Needs Review" />
          </div>
          <div style={{ padding: 18 }}>
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'flex-start',
                gap: 12,
                marginBottom: 14,
              }}
            >
              <div>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                  Packaged Food • Demo Record
                </div>
                <div style={{ fontSize: '1rem', fontWeight: 600 }}>
                  Packaged Biscuits — Butter Crunch
                </div>
              </div>
              <Link to="/app/reports" className="btn btn-secondary btn-sm">
                Open Report
              </Link>
            </div>

            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(3, minmax(0, 1fr))',
                gap: 8,
                marginBottom: 14,
              }}
            >
              <div
                style={{
                  padding: '8px 10px',
                  border: '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-sm)',
                  backgroundColor: 'var(--bg-canvas)',
                }}
              >
                <div style={{ fontSize: '0.6875rem', color: 'var(--text-muted)' }}>Detected</div>
                <div className="tabular-nums" style={{ fontSize: '1.125rem', fontWeight: 600 }}>
                  4
                </div>
              </div>
              <div
                style={{
                  padding: '8px 10px',
                  border: '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-sm)',
                  backgroundColor: 'var(--bg-canvas)',
                }}
              >
                <div style={{ fontSize: '0.6875rem', color: 'var(--text-muted)' }}>Manual Review</div>
                <div className="tabular-nums" style={{ fontSize: '1.125rem', fontWeight: 600 }}>
                  2
                </div>
              </div>
              <div
                style={{
                  padding: '8px 10px',
                  border: '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-sm)',
                  backgroundColor: 'var(--bg-canvas)',
                }}
              >
                <div style={{ fontSize: '0.6875rem', color: 'var(--text-muted)' }}>Potential Issues</div>
                <div className="tabular-nums" style={{ fontSize: '1.125rem', fontWeight: 600 }}>
                  1
                </div>
              </div>
            </div>

            <div style={{ border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-sm)' }}>
              {[
                { label: 'MRP', val: '₹120', st: 'Detected' },
                { label: 'Net Quantity', val: '500 g', st: 'Detected' },
                { label: 'Manufacturer', val: 'ABC Industries', st: 'Detected' },
                { label: 'Consumer Care', val: 'Partially readable', st: 'Needs Review' },
                { label: 'Applicable Date', val: 'Unclear', st: 'Not Verified' },
              ].map((row, idx, arr) => (
                <div
                  key={row.label}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    padding: '9px 12px',
                    fontSize: '0.8125rem',
                    borderBottom: idx < arr.length - 1 ? '1px solid var(--border-subtle)' : 'none',
                  }}
                >
                  <span style={{ fontWeight: 500 }}>{row.label}</span>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                    <span style={{ color: 'var(--text-secondary)' }}>{row.val}</span>
                    <StatusBadge status={row.st} />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* 1. How It Works */}
      <div className="landing-section-alt" id="how-it-works">
        <section className="landing-section">
          <div className="section-intro">
            <div className="section-kicker">How It Works</div>
            <h2 className="section-title-lg">Four structured steps from packaging photo to preliminary report</h2>
            <p className="section-desc">
              Designed for rapid pre-screening of consumer goods without clutter or guesswork.
            </p>
          </div>

          <div className="grid-4">
            {[
              {
                step: '01',
                title: 'Upload Label Images',
                desc: 'Upload front, back, or batch-stamp photos in JPG or PNG format directly from your workstation or mobile camera.',
                icon: ScanLine,
              },
              {
                step: '02',
                title: 'Extract Declarations',
                desc: 'Structured capture isolates MRP, net weight/volume, manufacturer address, origin, and date declarations.',
                icon: FileSearch,
              },
              {
                step: '03',
                title: 'Review Flagged Items',
                desc: 'Inspect low-contrast or cropped regions side-by-side with packaging evidence and apply manual edits.',
                icon: Scale,
              },
              {
                step: '04',
                title: 'Export Preliminary Report',
                desc: 'Generate a clean, print-ready summary report documenting detected values and review notes.',
                icon: FileCheck2,
              },
            ].map(({ step, title, desc, icon: Icon }) => (
              <div key={step} className="card" style={{ padding: 20 }}>
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    marginBottom: 14,
                  }}
                >
                  <span
                    className="mono"
                    style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--brand-secondary)' }}
                  >
                    STEP {step}
                  </span>
                  <Icon size={18} color="var(--brand-primary)" />
                </div>
                <h3 style={{ fontSize: '0.9375rem', fontWeight: 600, marginBottom: 6 }}>{title}</h3>
                <p style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)', lineHeight: 1.55 }}>
                  {desc}
                </p>
              </div>
            ))}
          </div>
        </section>
      </div>

      {/* 2. Smart Label Scanning & 3. Intelligent Information Extraction */}
      <section className="landing-section" id="features">
        <div className="feature-split" style={{ marginBottom: 56 }}>
          <div>
            <div className="section-kicker">Smart Label Scanning</div>
            <h2 className="section-title-lg">Capture multiple packaging angles in one inspection</h2>
            <p className="section-desc">
              Mandatory product declarations rarely sit on a single face. LabelGuard AI lets you
              attach front display panels, back ingredient blocks, and stamped batch flaps together.
            </p>
            <ul style={{ marginTop: 18, display: 'flex', flexDirection: 'column', gap: 10 }}>
              {[
                'Drag-and-drop multi-image upload with instant local previews',
                'Optional browser camera capture for physical shelf checks',
                'Category-aware metadata for Food, Cosmetics, Household, and Imports',
              ].map((point) => (
                <li
                  key={point}
                  style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: '0.875rem' }}
                >
                  <CheckCircle2 size={16} color="var(--status-success-dot)" />
                  <span>{point}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="card" style={{ padding: 20 }}>
            <div className="section-kicker" style={{ marginBottom: 12 }}>
              Intelligent Information Extraction
            </div>
            <h3 style={{ fontSize: '1.0625rem', fontWeight: 600, marginBottom: 8 }}>
              Normalized declarations ready for human review
            </h3>
            <p style={{ fontSize: '0.875rem', color: 'var(--text-secondary)', marginBottom: 16 }}>
              Instead of dumping raw unformatted text, declarations are mapped into a consistent
              checklist so reviewers can verify every required field in seconds.
            </p>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {[
                ['Maximum Retail Price (MRP)', '₹120 (Incl. of all taxes)'],
                ['Net Quantity', '500 g'],
                ['Manufacturer / Importer', 'ABC Industries Pvt. Ltd.'],
                ['Country of Origin', 'India'],
              ].map(([k, v]) => (
                <div
                  key={k}
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    padding: '9px 12px',
                    backgroundColor: 'var(--bg-canvas)',
                    border: '1px solid var(--border-subtle)',
                    borderRadius: 'var(--radius-sm)',
                    fontSize: '0.8125rem',
                  }}
                >
                  <span style={{ color: 'var(--text-secondary)' }}>{k}</span>
                  <span style={{ fontWeight: 600 }}>{v}</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* 4. Regulatory Rule Verification & 5. Evidence-Based Inspection Reports */}
        <div className="grid-2">
          <div className="card" style={{ padding: 24 }}>
            <div className="section-kicker">Regulatory Rule Verification</div>
            <h3 style={{ fontSize: '1.125rem', fontWeight: 600, marginBottom: 8 }}>
              Clear distinction between detected text and manual review flags
            </h3>
            <p style={{ fontSize: '0.875rem', color: 'var(--text-secondary)', lineHeight: 1.6 }}>
              Every declaration carries an explicit status—Detected, Needs Review, or Not
              Verified—alongside a rule reference placeholder and plain-language explanation rather
              than opaque pass/fail scores.
            </p>
          </div>

          <div className="card" style={{ padding: 24 }}>
            <div className="section-kicker">Evidence-Based Inspection Reports</div>
            <h3 style={{ fontSize: '1.125rem', fontWeight: 600, marginBottom: 8 }}>
              Traceable findings linked to packaging panel regions
            </h3>
            <p style={{ fontSize: '0.875rem', color: 'var(--text-secondary)', lineHeight: 1.6 }}>
              Click any declaration row to inspect its evidence region, review recommendations,
              apply manual corrections, and preview a clean print-friendly report for your records.
            </p>
          </div>
        </div>
      </section>

      {/* 6. Supported Users */}
      <div className="landing-section-alt" id="about">
        <section className="landing-section">
          <div className="section-intro">
            <div className="section-kicker">Supported Users</div>
            <h2 className="section-title-lg">Built for every stakeholder in the packaging lifecycle</h2>
            <p className="section-desc">
              Whether auditing a single retail product or screening hundreds of SKUs, the workflow
              stays fast and consistent.
            </p>
          </div>

          <div className="grid-3">
            {USER_ROLES.map(({ title, desc, icon: Icon }) => (
              <div key={title} className="card" style={{ padding: 20 }}>
                <div
                  style={{
                    width: 36,
                    height: 36,
                    borderRadius: 'var(--radius-sm)',
                    backgroundColor: '#eef2f7',
                    color: 'var(--brand-primary)',
                    display: 'inline-flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    marginBottom: 12,
                  }}
                >
                  <Icon size={18} />
                </div>
                <h3 style={{ fontSize: '0.9375rem', fontWeight: 600, marginBottom: 6 }}>{title}</h3>
                <p style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)', lineHeight: 1.55 }}>
                  {desc}
                </p>
              </div>
            ))}
          </div>
        </section>
      </div>

      {/* 7. FAQ */}
      <section className="landing-section" id="faq">
        <div className="section-intro">
          <div className="section-kicker">Frequently Asked Questions</div>
          <h2 className="section-title-lg">Common questions about LabelGuard AI</h2>
        </div>

        <div className="faq-list">
          {FAQS.map((item, idx) => {
            const isOpen = openFaq === idx;
            return (
              <div key={item.q} className="faq-item">
                <button
                  type="button"
                  className="faq-trigger"
                  aria-expanded={isOpen}
                  onClick={() => setOpenFaq(isOpen ? -1 : idx)}
                >
                  <span>{item.q}</span>
                  <ChevronDown
                    size={17}
                    style={{
                      transform: isOpen ? 'rotate(180deg)' : 'rotate(0deg)',
                      transition: 'transform 150ms ease',
                      flexShrink: 0,
                    }}
                  />
                </button>
                {isOpen && <div className="faq-body">{item.a}</div>}
              </div>
            );
          })}
        </div>

        <div className="disclaimer-box" style={{ marginTop: 28, maxWidth: 820 }}>
          <span>
            <strong>Demonstration Notice:</strong> {ASSESSMENT_DISCLAIMER}
          </span>
        </div>
      </section>

      {/* 8. Footer */}
      <footer className="landing-footer">
        <div className="footer-inner">
          <div>
            <BrandLogo />
            <p style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)', marginTop: 10, maxWidth: 280 }}>
              Packaged commodity label inspection and preliminary compliance review.
            </p>
          </div>
          <div>
            <div style={{ fontSize: '0.75rem', fontWeight: 600, textTransform: 'uppercase', color: 'var(--text-muted)', marginBottom: 10 }}>
              Product
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>
              <Link to="/app">Dashboard</Link>
              <Link to="/app/new-inspection">New Inspection</Link>
              <Link to="/app/history">Inspection History</Link>
              <Link to="/app/reports">Reports</Link>
            </div>
          </div>
          <div>
            <div style={{ fontSize: '0.75rem', fontWeight: 600, textTransform: 'uppercase', color: 'var(--text-muted)', marginBottom: 10 }}>
              Workspace
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>
              <Link to="/app/products">Products</Link>
              <Link to="/app/analytics">Analytics</Link>
              <Link to="/app/settings">Settings</Link>
            </div>
          </div>
          <div>
            <div style={{ fontSize: '0.75rem', fontWeight: 600, textTransform: 'uppercase', color: 'var(--text-muted)', marginBottom: 10 }}>
              Quick Start
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>
              <Link to="/app">Open Workspace</Link>
              <Link to="/app/new-inspection">Start Scanning</Link>
            </div>
          </div>
        </div>
        <div
          style={{
            maxWidth: 'var(--container-max)',
            margin: '28px auto 0',
            paddingTop: 18,
            borderTop: '1px solid var(--border-subtle)',
            display: 'flex',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: 10,
            fontSize: '0.75rem',
            color: 'var(--text-muted)',
          }}
        >
          <span>© 2026 LabelGuard AI</span>
          <span>Preliminary inspection assistance</span>
        </div>
      </footer>
    </div>
  );
}
