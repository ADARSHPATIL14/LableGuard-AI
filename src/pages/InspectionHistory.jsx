import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { Search, ScanLine, RotateCcw } from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { InspectionTable } from '../components/InspectionTable';
import { EmptyState } from '../components/EmptyState';
import { PRODUCT_CATEGORIES } from '../data/mockData';
import { api } from '../services/api';
import { useApp } from '../context/useApp';

const STATUS_OPTIONS = [
  { value: 'All', label: 'All Statuses' },
  { value: 'COMPLIANT', label: 'Compliant' },
  { value: 'NEEDS_REVIEW', label: 'Needs Review' },
  { value: 'NON_COMPLIANT', label: 'Non-Compliant' },
  { value: 'NOT_ASSESSED', label: 'Not Assessed' },
  { value: 'FAILED', label: 'Failed' },
];

const PAGE_SIZE = 10;

export function InspectionHistory() {
  const { globalSearch, setGlobalSearch } = useApp();

  const [categoryFilter, setCategoryFilter] = useState('All');
  const [statusFilter, setStatusFilter] = useState('All');
  const [monthFilter, setMonthFilter] = useState('All');
  const [page, setPage] = useState(1);

  const [inspections, setInspections] = useState([]);
  const [meta, setMeta] = useState({ page: 1, total: 0, total_pages: 1 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    async function fetchHistory() {
      setLoading(true);
      setError('');
      try {
        const params = {
          page: String(page),
          per_page: String(PAGE_SIZE),
        };
        if (globalSearch.trim()) params.search = globalSearch.trim();
        if (categoryFilter !== 'All') params.category = categoryFilter;
        if (statusFilter !== 'All') params.status = statusFilter;
        if (monthFilter !== 'All') params.month = monthFilter;

        const res = await api.inspections.list(params);
        if (!active) return;
        setInspections(res.data?.inspections || []);
        setMeta(res.meta || { page: 1, total: 0, total_pages: 1 });
      } catch (err) {
        if (active) setError(err.message || 'Unable to load inspection history.');
      } finally {
        if (active) setLoading(false);
      }
    }
    fetchHistory();
    return () => {
      active = false;
    };
  }, [page, globalSearch, categoryFilter, statusFilter, monthFilter]);

  const resetFilters = () => {
    setGlobalSearch('');
    setCategoryFilter('All');
    setStatusFilter('All');
    setMonthFilter('All');
    setPage(1);
  };

  return (
    <DashboardLayout title="Inspection History">
      <div className="page-header">
        <div>
          <h2 className="page-title">Inspection History</h2>
          <p className="page-subtitle">
            Search and filter saved inspection records. Click any row to open full results.
          </p>
        </div>
        <div className="page-actions">
          <Link to="/app/new-inspection" className="btn btn-primary">
            <ScanLine size={16} />
            New Inspection
          </Link>
        </div>
      </div>

      <div className="card">
        <div className="filters-bar">
          <div style={{ position: 'relative' }}>
            <Search
              size={15}
              style={{
                position: 'absolute',
                left: 11,
                top: '50%',
                transform: 'translateY(-50%)',
                color: 'var(--text-muted)',
              }}
            />
            <input
              type="search"
              className="input"
              style={{ paddingLeft: 34 }}
              placeholder="Search by product name or inspection ID..."
              aria-label="Search by product name"
              value={globalSearch}
              onChange={(e) => {
                setGlobalSearch(e.target.value);
                setPage(1);
              }}
            />
          </div>

          <select
            className="select"
            aria-label="Filter by category"
            value={categoryFilter}
            onChange={(e) => {
              setCategoryFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="All">All Categories</option>
            {PRODUCT_CATEGORIES.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>

          <select
            className="select"
            aria-label="Filter by date"
            value={monthFilter}
            onChange={(e) => {
              setMonthFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="All">All Dates</option>
            <option value="2026-12">December 2026</option>
            <option value="2026-11">November 2026</option>
          </select>

          <select
            className="select"
            aria-label="Filter by status"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
          >
            {STATUS_OPTIONS.map((st) => (
              <option key={st.value} value={st.value}>
                {st.label}
              </option>
            ))}
          </select>

          <button type="button" className="btn btn-secondary" onClick={resetFilters}>
            <RotateCcw size={14} />
            Reset
          </button>
        </div>

        {error && <div className="card-body form-error">{error}</div>}

        {loading ? (
          <div className="card-body" style={{ color: 'var(--text-muted)' }}>
            Loading inspection history...
          </div>
        ) : inspections.length > 0 ? (
          <>
            <InspectionTable inspections={inspections} showIdColumn />
            <div
              style={{
                padding: '12px 16px',
                borderTop: '1px solid var(--border-subtle)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: 12,
                fontSize: '0.8125rem',
                color: 'var(--text-secondary)',
                flexWrap: 'wrap',
              }}
            >
              <span className="tabular-nums">
                Total {meta.total} record{meta.total === 1 ? '' : 's'}
              </span>
              <div style={{ display: 'flex', gap: 6 }}>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  Previous
                </button>
                <span
                  className="tabular-nums"
                  style={{ display: 'inline-flex', alignItems: 'center', padding: '0 8px' }}
                >
                  Page {meta.page} of {meta.total_pages}
                </span>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={page >= meta.total_pages}
                  onClick={() => setPage((p) => Math.min(meta.total_pages, p + 1))}
                >
                  Next
                </button>
              </div>
            </div>
          </>
        ) : (
          <EmptyState
            icon={Search}
            title="No inspections found"
            description="Adjust your search/filters or upload packaging images to create your first inspection."
            action={
              <button type="button" className="btn btn-secondary" onClick={resetFilters}>
                Clear Filters
              </button>
            }
          />
        )}
      </div>
    </DashboardLayout>
  );
}
