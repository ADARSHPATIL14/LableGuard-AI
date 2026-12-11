import { Link } from 'react-router-dom';
import { Package, ArrowRight } from 'lucide-react';

export function ProductCard({ product }) {
  const latestId = product.latest_inspection_id ?? product.latestInspectionId;
  const lastDate = product.last_inspected_date ?? product.lastInspectedDate ?? 'Not scanned';
  const totalScans = product.total_inspections ?? product.totalInspections ?? 0;

  return (
    <div className="product-card">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 10 }}>
        <div
          style={{
            width: 38,
            height: 38,
            borderRadius: 'var(--radius-sm)',
            backgroundColor: '#eef2f7',
            color: 'var(--brand-primary)',
            display: 'inline-flex',
            alignItems: 'center',
            justifyContent: 'center',
            flexShrink: 0,
          }}
        >
          <Package size={18} />
        </div>
        <span
          style={{
            fontSize: '0.75rem',
            padding: '2px 8px',
            borderRadius: 'var(--radius-full)',
            backgroundColor: 'var(--bg-subtle)',
            color: 'var(--text-secondary)',
            fontWeight: 500,
          }}
        >
          {product.category}
        </span>
      </div>

      <div>
        <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 500 }}>
          {product.brand || product.brand_name || 'Unbranded'} •{' '}
          <span className="mono">{product.sku}</span>
        </div>
        <h3 style={{ fontSize: '0.9375rem', fontWeight: 600, marginTop: 2 }}>
          {product.name || product.product_name}
        </h3>
        <p style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)', marginTop: 4 }}>
          {product.manufacturer || 'Manufacturer not specified'}
        </p>
      </div>

      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          fontSize: '0.75rem',
          color: 'var(--text-muted)',
          paddingTop: 10,
          borderTop: '1px solid var(--border-subtle)',
        }}
      >
        <span className="tabular-nums">Inspections: {totalScans}</span>
        <span className="tabular-nums">Last scan: {lastDate}</span>
      </div>

      <div style={{ display: 'flex', gap: 8 }}>
        <Link to={`/app/products/${product.id}`} className="btn btn-secondary btn-sm" style={{ flex: 1 }}>
          Product Details
          <ArrowRight size={14} />
        </Link>
        {latestId && (
          <Link to={`/app/results/${latestId}`} className="btn btn-ghost btn-sm">
            Latest Scan
          </Link>
        )}
      </div>
    </div>
  );
}
