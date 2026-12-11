import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { Download, Printer, FileText } from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { StatusBadge } from '../components/StatusBadge';
import { EmptyState } from '../components/EmptyState';
import { api, fetchProtectedBlob } from '../services/api';
import { useApp } from '../context/useApp';

export function Reports() {
  const { addToast } = useApp();
  const [reports, setReports] = useState([]);
  const [selectedReportId, setSelectedReportId] = useState(null);
  const [selectedDetail, setSelectedDetail] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    async function loadReports() {
      setLoading(true);
      try {
        const res = await api.reports.list();
        if (!active) return;
        const list = res.data?.reports || [];
        setReports(list);
        if (list.length > 0) {
          setSelectedReportId((prev) => prev || list[0].id);
        }
      } catch (err) {
        if (active) addToast(err.message || 'Unable to load reports.');
      } finally {
        if (active) setLoading(false);
      }
    }
    loadReports();
    return () => {
      active = false;
    };
  }, [addToast]);

  useEffect(() => {
    if (!selectedReportId) return undefined;
    let active = true;
    api.reports
      .get(selectedReportId)
      .then((res) => {
        if (active) setSelectedDetail(res.data);
      })
      .catch(() => {
        if (active) setSelectedDetail(null);
      });
    return () => {
      active = false;
    };
  }, [selectedReportId]);

  const handleDownloadPdf = async (report) => {
    try {
      const blob = await fetchProtectedBlob(report.download_url);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `${report.report_number}.pdf`;
      link.click();
      URL.revokeObjectURL(url);
      addToast(`Downloaded PDF report ${report.report_number}.`);
    } catch (err) {
      addToast(err.message || 'Unable to download PDF report.');
    }
  };

  const selectedReport = reports.find((r) => r.id === selectedReportId) || reports[0];
  const linkedInspection = selectedReportId ? selectedDetail?.inspection : null;

  return (
    <DashboardLayout title="Reports">
      <div className="page-header no-print">
        <div>
          <h2 className="page-title">Inspection Reports</h2>
          <p className="page-subtitle">
            Review generated compliance assistance reports and download official PDFs.
          </p>
        </div>
        <div className="page-actions">
          {selectedReport && (
            <>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => window.print()}
              >
                <Printer size={16} />
                Print Preview
              </button>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => handleDownloadPdf(selectedReport)}
              >
                <Download size={16} />
                Download PDF
              </button>
            </>
          )}
        </div>
      </div>

      {loading ? (
        <div className="card card-body" style={{ color: 'var(--text-muted)' }}>
          Loading reports...
        </div>
      ) : reports.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={FileText}
            title="No reports generated yet"
            description="Open any completed inspection result and click Download Report to generate a PDF report."
            action={
              <Link to="/app/history" className="btn btn-primary">
                View Inspection History
              </Link>
            }
          />
        </div>
      ) : (
        <div className="results-split">
          {/* Reports List */}
          <div className="card no-print">
            <div className="card-header">
              <h3 className="section-heading">Generated Reports ({reports.length})</h3>
            </div>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Report</th>
                    <th>Inspection ID</th>
                    <th>Date</th>
                    <th>Status</th>
                    <th style={{ textAlign: 'right' }}>PDF</th>
                  </tr>
                </thead>
                <tbody>
                  {reports.map((rpt) => (
                    <tr
                      key={rpt.id}
                      className={`clickable-row ${
                        selectedReport?.id === rpt.id ? 'selected-row' : ''
                      }`}
                      onClick={() => setSelectedReportId(rpt.id)}
                    >
                      <td>
                        <div style={{ fontWeight: 500, display: 'flex', alignItems: 'center', gap: 6 }}>
                          <FileText size={14} color="var(--brand-primary)" />
                          <span>{rpt.product_name}</span>
                        </div>
                        <div className="mono" style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                          {rpt.report_number}
                        </div>
                      </td>
                      <td className="mono" style={{ fontSize: '0.8125rem' }}>
                        {rpt.inspection_number}
                      </td>
                      <td className="tabular-nums" style={{ fontSize: '0.8125rem' }}>
                        {rpt.generated_date}
                      </td>
                      <td>
                        <StatusBadge status={rpt.status} />
                      </td>
                      <td style={{ textAlign: 'right' }}>
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={(e) => {
                            e.stopPropagation();
                            handleDownloadPdf(rpt);
                          }}
                          aria-label={`Download ${rpt.report_number}`}
                        >
                          <Download size={14} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* PDF-Style Preview */}
          {selectedReport && linkedInspection && (
            <div className="report-paper">
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'flex-start',
                  gap: 12,
                  paddingBottom: 16,
                  borderBottom: '2px solid var(--brand-primary)',
                  marginBottom: 18,
                }}
              >
                <div>
                  <div
                    style={{
                      fontSize: '0.6875rem',
                      fontWeight: 700,
                      letterSpacing: '0.07em',
                      color: 'var(--brand-secondary)',
                    }}
                  >
                    LABELGUARD AI • PRELIMINARY INSPECTION REPORT
                  </div>
                  <h3 style={{ fontSize: '1.125rem', fontWeight: 700, marginTop: 4 }}>
                    {linkedInspection.product_name}
                  </h3>
                  <div style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)', marginTop: 2 }}>
                    {linkedInspection.category} • {linkedInspection.manufacturer || 'Manufacturer not specified'}
                  </div>
                </div>
                <div style={{ textAlign: 'right', fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                  <div className="mono" style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                    {selectedReport.report_number}
                  </div>
                  <div className="mono">{selectedReport.inspection_number}</div>
                  <div className="tabular-nums">{selectedReport.generated_date}</div>
                </div>
              </div>

              <div
                style={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(3, minmax(0, 1fr))',
                  gap: 10,
                  marginBottom: 16,
                }}
              >
                <div style={{ padding: '10px', backgroundColor: 'var(--bg-canvas)', borderRadius: 'var(--radius-sm)' }}>
                  <div style={{ fontSize: '0.6875rem', color: 'var(--text-muted)' }}>Detected</div>
                  <div className="tabular-nums" style={{ fontWeight: 700, fontSize: '1rem' }}>
                    {linkedInspection.summary.detected}
                  </div>
                </div>
                <div style={{ padding: '10px', backgroundColor: 'var(--bg-canvas)', borderRadius: 'var(--radius-sm)' }}>
                  <div style={{ fontSize: '0.6875rem', color: 'var(--text-muted)' }}>Manual Review</div>
                  <div className="tabular-nums" style={{ fontWeight: 700, fontSize: '1rem' }}>
                    {linkedInspection.summary.manual_review}
                  </div>
                </div>
                <div style={{ padding: '10px', backgroundColor: 'var(--bg-canvas)', borderRadius: 'var(--radius-sm)' }}>
                  <div style={{ fontSize: '0.6875rem', color: 'var(--text-muted)' }}>Potential Issues</div>
                  <div className="tabular-nums" style={{ fontWeight: 700, fontSize: '1rem' }}>
                    {linkedInspection.summary.potential_issues}
                  </div>
                </div>
              </div>

              <div className="table-wrap" style={{ marginBottom: 16 }}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Declaration</th>
                      <th>Captured Value</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(linkedInspection.declarations || []).map((dec) => (
                      <tr key={dec.id}>
                        <td style={{ fontWeight: 500 }}>{dec.declaration_name}</td>
                        <td>{dec.effective_value || '—'}</td>
                        <td>
                          <StatusBadge status={dec.verification_status} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {linkedInspection.findings?.length > 0 && (
                <div style={{ marginBottom: 16 }}>
                  <div style={{ fontSize: '0.8125rem', fontWeight: 600, marginBottom: 6 }}>
                    Compliance Findings &amp; Recommendations
                  </div>
                  <ul style={{ display: 'flex', flexDirection: 'column', gap: 6, fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>
                    {linkedInspection.findings.map((f) => (
                      <li key={f.id}>
                        • <strong>[{f.finding_type}]</strong> {f.message}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="disclaimer-box">
                <strong>Disclaimer:</strong> {linkedInspection.disclaimer}
              </div>
            </div>
          )}
        </div>
      )}
    </DashboardLayout>
  );
}
