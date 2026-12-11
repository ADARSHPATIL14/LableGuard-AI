import { useEffect, useState } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { ArrowLeft, ScanLine, FileText, Trash2 } from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { StatusBadge } from '../components/StatusBadge';
import { LabelEvidencePreview } from '../components/LabelEvidencePreview';
import { api } from '../services/api';
import { useApp } from '../context/useApp';

export function ProductDetails() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { addToast } = useApp();

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!id) return undefined;
    let active = true;
    async function loadProduct() {
      setLoading(true);
      setError('');
      try {
        const res = await api.products.get(id);
        if (active) setData(res.data);
      } catch (err) {
        if (active) setError(err.message || 'Product not found.');
      } finally {
        if (active) setLoading(false);
      }
    }
    loadProduct();
    return () => {
      active = false;
    };
  }, [id]);

  const handleDeleteProduct = async () => {
    if (!data?.product) return;
    try {
      await api.products.remove(data.product.id);
      addToast('Product deleted. Existing inspection records were preserved.');
      navigate('/app/products');
    } catch (err) {
      addToast(err.message || 'Unable to delete product.');
    }
  };

  if (loading) {
    return (
      <DashboardLayout title="Product Details">
        <div className="card card-body">Loading product details...</div>
      </DashboardLayout>
    );
  }

  if (error || !data?.product) {
    return (
      <DashboardLayout title="Product Details">
        <div className="card card-body" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div className="form-error">{error || 'Product not found.'}</div>
          <Link to="/app/products" className="btn btn-secondary btn-sm" style={{ width: 'fit-content' }}>
            Back to Products
          </Link>
        </div>
      </DashboardLayout>
    );
  }

  const { product, inspections, reports, images } = data;
  const latestInspectionId = product.latest_inspection_id;

  const handleStartNewInspection = () => {
    navigate('/app/new-inspection', {
      state: {
        productId: product.id,
        productName: product.name,
        brand: product.brand,
        category: product.category,
        manufacturer: product.manufacturer,
      },
    });
  };

  return (
    <DashboardLayout title="Product Details">
      <div className="page-header">
        <div>
          <Link
            to="/app/products"
            className="btn btn-ghost btn-sm"
            style={{ paddingLeft: 4, marginBottom: 6 }}
          >
            <ArrowLeft size={15} />
            Back to Products
          </Link>
          <h2 className="page-title">{product.name}</h2>
          <p className="page-subtitle">
            {product.brand || 'Unbranded'} • {product.category} • SKU{' '}
            <span className="mono">{product.sku}</span>
          </p>
        </div>

        <div className="page-actions">
          <button type="button" className="btn btn-danger" onClick={handleDeleteProduct}>
            <Trash2 size={15} />
            Delete Product
          </button>
          {latestInspectionId && (
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => navigate(`/app/results/${latestInspectionId}`)}
            >
              <FileText size={16} />
              View Latest Report
            </button>
          )}
          <button type="button" className="btn btn-primary" onClick={handleStartNewInspection}>
            <ScanLine size={16} />
            New Inspection
          </button>
        </div>
      </div>

      <div className="results-split">
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
          {/* Metadata Card */}
          <div className="card">
            <div className="card-header">
              <h3 className="section-heading">Product Metadata</h3>
            </div>
            <div className="card-body">
              <div className="form-grid">
                <div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Brand</div>
                  <div style={{ fontWeight: 500, marginTop: 2 }}>{product.brand || '—'}</div>
                </div>
                <div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Category</div>
                  <div style={{ fontWeight: 500, marginTop: 2 }}>{product.category}</div>
                </div>
                <div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Manufacturer</div>
                  <div style={{ fontWeight: 500, marginTop: 2 }}>{product.manufacturer || '—'}</div>
                </div>
                <div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                    Last Inspected Date
                  </div>
                  <div className="tabular-nums" style={{ fontWeight: 500, marginTop: 2 }}>
                    {product.last_inspected_date || 'Not inspected yet'}
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Inspection History */}
          <div className="card">
            <div className="card-header">
              <h3 className="section-heading">Inspection History ({inspections.length})</h3>
            </div>
            {inspections.length > 0 ? (
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Inspection ID</th>
                      <th>Date</th>
                      <th>Status</th>
                      <th>Issues</th>
                    </tr>
                  </thead>
                  <tbody>
                    {inspections.map((ins) => (
                      <tr
                        key={ins.id}
                        className="clickable-row"
                        onClick={() => navigate(`/app/results/${ins.id}`)}
                      >
                        <td className="mono">{ins.inspection_number}</td>
                        <td className="tabular-nums">{ins.date}</td>
                        <td>
                          <StatusBadge status={ins.overall_result} />
                        </td>
                        <td className="tabular-nums">{ins.issue_count}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="card-body" style={{ fontSize: '0.8125rem', color: 'var(--text-muted)' }}>
                No inspections recorded for this product yet.
              </div>
            )}
          </div>

          {/* Previous Reports */}
          <div className="card">
            <div className="card-header">
              <h3 className="section-heading">Previous Reports ({reports.length})</h3>
            </div>
            <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {reports.length > 0 ? (
                reports.map((rpt) => (
                  <div
                    key={rpt.id}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      padding: '10px 12px',
                      border: '1px solid var(--border-subtle)',
                      borderRadius: 'var(--radius-sm)',
                      gap: 10,
                    }}
                  >
                    <div>
                      <div style={{ fontSize: '0.875rem', fontWeight: 500 }}>
                        {rpt.report_number}
                      </div>
                      <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                        Inspection {rpt.inspection_number} • Generated {rpt.generated_date}
                      </div>
                    </div>
                    <Link to="/app/reports" className="btn btn-secondary btn-sm">
                      Open
                    </Link>
                  </div>
                ))
              ) : (
                <div style={{ fontSize: '0.8125rem', color: 'var(--text-muted)' }}>
                  No PDF reports generated for this product yet.
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Uploaded Packaging Images */}
        <div className="card">
          <div className="card-header">
            <h3 className="section-heading">Packaging Label Images</h3>
          </div>
          <div className="card-body">
            <LabelEvidencePreview uploadedImages={images} />
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
