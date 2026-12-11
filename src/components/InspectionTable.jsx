import { useNavigate } from 'react-router-dom';
import { ArrowUpRight } from 'lucide-react';
import { StatusBadge } from './StatusBadge';

export function InspectionTable({ inspections, showIdColumn = false }) {
  const navigate = useNavigate();

  return (
    <div className="table-wrap">
      <table className="data-table">
        <thead>
          <tr>
            <th>Product</th>
            <th>Category</th>
            {showIdColumn && <th>Inspection ID</th>}
            <th>Inspection Date</th>
            <th>Status</th>
            <th>Issues</th>
            <th style={{ textAlign: 'right' }}>Action</th>
          </tr>
        </thead>
        <tbody>
          {inspections.map((item) => {
            const displayName = item.product_name || item.productName;
            const displayBrand = item.brand || '';
            const displayId = item.inspection_number || item.id;
            const displayStatus =
              item.inspection_status === 'FAILED'
                ? 'FAILED'
                : item.overall_result || item.status;
            const issueCount = item.issue_count ?? item.issueCount ?? 0;

            return (
              <tr
                key={item.id}
                className="clickable-row"
                onClick={() => navigate(`/app/results/${item.id}`)}
              >
                <td>
                  <div style={{ fontWeight: 500 }}>{displayName}</div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                    {displayBrand || item.manufacturer || 'Packaged Commodity'}
                  </div>
                </td>
                <td style={{ color: 'var(--text-secondary)' }}>
                  {item.category || item.product_category}
                </td>
                {showIdColumn && (
                  <td className="mono tabular-nums" style={{ fontSize: '0.8125rem' }}>
                    {displayId}
                  </td>
                )}
                <td className="tabular-nums" style={{ color: 'var(--text-secondary)' }}>
                  {item.date}
                </td>
                <td>
                  <StatusBadge status={displayStatus} />
                </td>
                <td className="tabular-nums">
                  {issueCount > 0 ? (
                    <span style={{ fontWeight: 600, color: 'var(--status-error-text)' }}>
                      {issueCount}
                    </span>
                  ) : (
                    <span style={{ color: 'var(--text-muted)' }}>0</span>
                  )}
                </td>
                <td style={{ textAlign: 'right' }}>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={(e) => {
                      e.stopPropagation();
                      navigate(`/app/results/${item.id}`);
                    }}
                  >
                    View
                    <ArrowUpRight size={14} />
                  </button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
