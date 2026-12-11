import { ShieldCheck } from 'lucide-react';

export function BrandLogo({ toHome = false }) {
  return (
    <span className="brand-lockup">
      <span className="brand-mark" aria-hidden="true">
        <ShieldCheck size={16} strokeWidth={2.1} />
      </span>
      <span>
        LabelGuard <span style={{ color: 'var(--brand-secondary)' }}>AI</span>
      </span>
      {toHome && <span className="sr-only">Home</span>}
    </span>
  );
}
