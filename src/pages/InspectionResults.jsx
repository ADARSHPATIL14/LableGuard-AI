import { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  ArrowLeft,
  Download,
  Edit3,
  Info,
  FileText,
  Save,
  RefreshCw,
} from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { StatusBadge } from '../components/StatusBadge';
import { LabelEvidencePreview } from '../components/LabelEvidencePreview';
import { FoodAssessment } from '../components/FoodAssessment';
import { Modal } from '../components/Modal';
import { api, fetchProtectedBlob } from '../services/api';
import { useApp } from '../context/useApp';

export function InspectionResults() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { addToast, refreshActivities } = useApp();

  const [inspection, setInspection] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedDeclId, setSelectedDeclId] = useState(null);
  const [editing, setEditing] = useState(false);
  const [editValue, setEditValue] = useState('');
  const [editStatus, setEditStatus] = useState('DETECTED');
  const [editNote, setEditNote] = useState('');
  const [savingEdit, setSavingEdit] = useState(false);
  const [generatingReport, setGeneratingReport] = useState(false);
  const [reportModalOpen, setReportModalOpen] = useState(false);
  const [reanalyzing, setReanalyzing] = useState(false);
  const inspectionDetails = useRef(null);

  useEffect(() => {
    if (!id) return undefined;
    let active = true;
    async function loadInspection() {
      setLoading(true);
      setError('');
      try {
        const res = await api.inspections.results(id);
        if (!active) return;
        const data = res.data.inspection;
        setInspection(data);
        if (data.declarations?.length > 0) {
          setSelectedDeclId((prev) => prev || data.declarations[0].id);
        }
      } catch (err) {
        if (active) setError(err.message || 'Unable to load inspection results.');
      } finally {
        if (active) setLoading(false);
      }
    }
    loadInspection();
    return () => {
      active = false;
    };
  }, [id]);

  const selectedDecl =
    inspection?.declarations?.find((d) => d.id === selectedDeclId) ||
    inspection?.declarations?.[0] ||
    null;

  const relatedFinding =
    inspection?.findings?.find((f) => f.declaration_id === selectedDecl?.id) || null;

  const handleSelectDeclaration = (dec) => {
    setSelectedDeclId(dec.id);
    setEditing(false);
  };

  const handleOpenEdit = (declaration) => {
    if (!declaration) return;
    setSelectedDeclId(declaration.id);
    setEditValue(declaration.effective_value || '');
    setEditStatus(declaration.verification_status || 'DETECTED');
    setEditNote(declaration.correction_note || '');
    setEditing(true);
    if (inspectionDetails.current) inspectionDetails.current.open = true;
    requestAnimationFrame(() => document.getElementById('manual-val')?.focus());
  };

  const handleSaveCorrection = async (e) => {
    e.preventDefault();
    if (!selectedDecl || !inspection) return;
    setSavingEdit(true);
    try {
      const res = await api.inspections.correctDeclaration(inspection.id, selectedDecl.id, {
        corrected_value: editValue,
        verification_status: editStatus,
        note: editNote,
      });
      setInspection(res.data.inspection);
      setEditing(false);
      addToast('Manual correction saved and compliance rules re-evaluated.');
    } catch (err) {
      addToast(err.message || 'Failed to save manual correction.');
    } finally {
      setSavingEdit(false);
    }
  };

  const handleGenerateAndDownloadPdf = async () => {
    if (!inspection) return;
    setGeneratingReport(true);
    try {
      const genRes = await api.reports.generate(inspection.id);
      const report = genRes.data.report;
      const blob = await fetchProtectedBlob(report.download_url);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `${report.report_number}.pdf`;
      link.click();
      URL.revokeObjectURL(url);
      refreshActivities();
      addToast(`Generated and downloaded PDF report ${report.report_number}.`);
    } catch (err) {
      addToast(err.message || 'Unable to generate PDF report.');
    } finally {
      setGeneratingReport(false);
    }
  };

  const handleRecheck = async () => {
    if (!inspection) return;
    try {
      const res = await api.inspections.recheck(inspection.id);
      setInspection(res.data.inspection);
      addToast('Compliance evaluation refreshed.');
    } catch (err) {
      addToast(err.message || 'Unable to re-run compliance rules.');
    }
  };

  const handleAnalyze = async () => {
    setReanalyzing(true);
    try {
      await api.inspections.process(inspection.id, { async: true, force: true });
      navigate(`/app/processing?id=${inspection.id}`);
    } catch (err) {
      addToast(err.message || 'Unable to analyze the saved images.');
      setReanalyzing(false);
    }
  };

  if (loading) {
    return (
      <DashboardLayout title="Inspection Results">
        <div className="card card-body">Loading inspection results...</div>
      </DashboardLayout>
    );
  }

  if (error || !inspection) {
    return (
      <DashboardLayout title="Inspection Results">
        <div className="card card-body" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div className="form-error">{error || 'Inspection record not found.'}</div>
          <Link to="/app/history" className="btn btn-secondary btn-sm" style={{ width: 'fit-content' }}>
            Back to Inspection History
          </Link>
        </div>
      </DashboardLayout>
    );
  }

  const actionableFindings = (inspection.findings || []).filter(
    (f) => f.finding_type !== 'PASS'
  );

  return (
    <DashboardLayout title="Inspection Results">
      {/* Header */}
      <div className="page-header">
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 6, flexWrap: 'wrap' }}>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => navigate('/app/history')}
              style={{ paddingLeft: 4 }}
            >
              <ArrowLeft size={15} />
              Back to History
            </button>
            <span className="mono" style={{ fontSize: '0.8125rem', color: 'var(--text-muted)' }}>
              {inspection.inspection_number}
            </span>
          </div>
          <h2 className="page-title">Inspection Results</h2>
          <p className="page-subtitle">
            {inspection.product_name} • {inspection.category} • Inspected on{' '}
            <span className="tabular-nums">{inspection.date}</span>
            {typeof inspection.confidence_score === 'number' && inspection.confidence_score > 0
              ? ` • OCR Avg Confidence: ${Math.round(inspection.confidence_score * 100)}%`
              : ''}
          </p>
        </div>

        <div className="page-actions">
          {inspection.inspection_status === 'FAILED' && (
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => navigate(`/app/processing?id=${inspection.id}`)}
            >
              <RefreshCw size={15} />
              Retry OCR
            </button>
          )}
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => setReportModalOpen(true)}
          >
            <FileText size={16} />
            Preview Report
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={handleGenerateAndDownloadPdf}
            disabled={generatingReport}
          >
            <Download size={16} />
            {generatingReport ? 'Generating PDF...' : 'Download Report'}
          </button>
        </div>
      </div>

      {(inspection.error_message || inspection.ocr_summary?.low_confidence_warning) && (
        <div className="disclaimer-box" style={{ marginBottom: 16 }}>
          <Info size={16} style={{ flexShrink: 0, marginTop: 2 }} />
          <div>
            {inspection.error_message && <div>{inspection.error_message}</div>}
            {inspection.ocr_summary?.low_confidence_warning && (
              <div>
                OCR confidence is below 50% ({inspection.ocr_summary.average_confidence}%). Verify
                declarations manually or upload sharper close-up label images.
              </div>
            )}
          </div>
        </div>
      )}

      <div className="food-results">
        <section className="card card-body food-section">
          <h3 className="section-heading">Product Information</h3>
          <dl className="food-product-fields">
            {(inspection.product_information || []).map((field) => (
              <div key={field.key}>
                <dt>{field.label}</dt>
                <dd className="tabular-nums">{field.value || '—'}</dd>
                <dd><StatusBadge status={field.status} /></dd>
                {field.note && <dd className="food-muted">{field.note}</dd>}
                {field.declaration_id && (
                  <dd><button type="button" className="btn btn-ghost btn-sm"
                    aria-label={`Correct ${field.label}`}
                    onClick={() => handleOpenEdit(inspection.declarations.find((entry) => entry.id === field.declaration_id))}>
                    <Edit3 size={14} /> Manual correction
                  </button></dd>
                )}
              </div>
            ))}
          </dl>
        </section>
        <FoodAssessment analysis={inspection.food_analysis} images={inspection.images}
          onAnalyze={inspection.inspection_status === 'COMPLETED' ? handleAnalyze : undefined} busy={reanalyzing} />
      </div>

      <details ref={inspectionDetails} className="card inspection-details">
      <summary>Inspection Details</summary>
      <div className="inspection-details-actions">
        <StatusBadge status={inspection.overall_result} />
        <button type="button" className="btn btn-secondary" onClick={handleRecheck}>
          <RefreshCw size={15} /> Re-run Rules
        </button>
      </div>
      <div className="results-split">
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
          <div className="card">
            <div className="card-header">
              <div>
                <h3 className="section-heading">Declaration Checklist</h3>
                <p className="section-subheading">
                  Click any declaration row to inspect OCR evidence, rule references, and apply manual corrections.
                </p>
              </div>
            </div>
            {inspection.declarations?.length > 0 ? (
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Declaration</th>
                      <th>Extracted Value</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {inspection.declarations.map((dec) => (
                      <tr
                        key={dec.id}
                        className={`clickable-row ${
                          selectedDecl?.id === dec.id ? 'selected-row' : ''
                        }`}
                        onClick={() => handleSelectDeclaration(dec)}
                      >
                        <td style={{ fontWeight: 600 }}>
                          <button type="button" className="btn btn-ghost btn-sm"
                            onClick={(event) => { event.stopPropagation(); handleSelectDeclaration(dec); }}>
                            {dec.declaration_name}
                          </button>
                          {dec.manually_corrected && (
                            <span
                              style={{
                                display: 'block',
                                fontSize: '0.6875rem',
                                fontWeight: 500,
                                color: 'var(--brand-secondary)',
                              }}
                            >
                              Manually corrected
                            </span>
                          )}
                        </td>
                        <td>{dec.effective_value || '—'}</td>
                        <td>
                          <StatusBadge status={dec.verification_status} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="card-body" style={{ color: 'var(--text-secondary)', fontSize: '0.875rem' }}>
                No declarations were extracted. {inspection.error_message || ''}
              </div>
            )}
          </div>

          {/* Potential Issues & Recommendations */}
          <div className="card">
            <div className="card-header">
              <div>
                <h3 className="section-heading">Potential Issues &amp; Recommendations</h3>
                <p className="section-subheading">
                  Rule-based evaluation findings linked to traceable Legal Metrology provisions
                </p>
              </div>
            </div>
            <div className="card-body">
              {actionableFindings.length === 0 ? (
                <div style={{ fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                  No preliminary findings have been recorded.
                </div>
              ) : (
                <ul style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                  {actionableFindings.map((finding) => (
                    <li
                      key={finding.id}
                      style={{
                        padding: '12px 14px',
                        borderRadius: 'var(--radius-sm)',
                        backgroundColor: 'var(--bg-canvas)',
                        border: '1px solid var(--border-subtle)',
                        fontSize: '0.875rem',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, marginBottom: 4 }}>
                        <span style={{ fontWeight: 600 }}>{finding.message}</span>
                        <StatusBadge status={finding.finding_type} />
                      </div>
                      {finding.recommendation && (
                        <div style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>
                          {finding.recommendation}
                        </div>
                      )}
                      {finding.legal_reference && (
                        <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: 4 }}>
                          {finding.legal_reference} ({finding.rule_version})
                        </div>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          {/* Per-Image OCR & Raw OCR Output */}
          {(inspection.extracted_text || (inspection.images && inspection.images.length > 0)) && (
            <div className="card">
              <div className="card-header">
                <div>
                  <h3 className="section-heading">OCR Extraction</h3>
                  <p className="section-subheading">
                    Per-image OCR status, word confidence, and combined extracted label text
                  </p>
                </div>
              </div>
              {inspection.images && inspection.images.length > 0 && (
                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Image</th>
                        <th>OCR Status</th>
                        <th>Confidence</th>
                        <th>Time</th>
                      </tr>
                    </thead>
                    <tbody>
                      {inspection.images.map((img) => (
                        <tr key={img.id}>
                          <td>
                            <div style={{ fontWeight: 500 }}>{img.original_filename}</div>
                            {img.error_message && (
                              <div style={{ fontSize: '0.75rem', color: 'var(--status-error-text)' }}>
                                {img.error_message}
                              </div>
                            )}
                          </td>
                          <td>
                            <StatusBadge status={img.ocr_status || 'PENDING'} />
                          </td>
                          <td className="tabular-nums">
                            {typeof img.confidence === 'number' ? `${img.confidence}%` : '—'}
                          </td>
                          <td className="tabular-nums" style={{ color: 'var(--text-muted)' }}>
                            {typeof img.processing_time_ms === 'number'
                              ? `${img.processing_time_ms} ms`
                              : '—'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              {inspection.extracted_text && (
                <div className="card-body">
                  <pre
                    className="mono"
                    style={{
                      margin: 0,
                      whiteSpace: 'pre-wrap',
                      fontSize: '0.75rem',
                      color: 'var(--text-secondary)',
                      maxHeight: 220,
                      overflowY: 'auto',
                    }}
                  >
                    {inspection.extracted_text}
                  </pre>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Details & Evidence Panel */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          {selectedDecl && (
            <div className="card">
              <div className="card-header">
                <div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                    Declaration Details Panel
                  </div>
                  <h3 className="section-heading">{selectedDecl.declaration_name}</h3>
                </div>
                <StatusBadge status={selectedDecl.verification_status} />
              </div>

              <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
                <div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                    Current Value ({selectedDecl.extraction_source})
                  </div>
                  <div style={{ fontSize: '1rem', fontWeight: 600, marginTop: 2 }}>
                    {selectedDecl.effective_value || 'Not detected'}
                  </div>
                  {selectedDecl.manually_corrected && selectedDecl.extracted_value && (
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: 3 }}>
                      Original OCR value: {selectedDecl.extracted_value}
                    </div>
                  )}
                  {typeof selectedDecl.extraction_confidence === 'number' && (
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: 2 }}>
                      Extraction confidence: {Math.round(selectedDecl.extraction_confidence * 100)}%
                    </div>
                  )}
                </div>

                {relatedFinding && (
                  <div
                    style={{
                      padding: '10px 12px',
                      borderRadius: 'var(--radius-sm)',
                      backgroundColor: 'var(--bg-canvas)',
                      border: '1px solid var(--border-subtle)',
                      fontSize: '0.8125rem',
                    }}
                  >
                    <div style={{ fontWeight: 600, marginBottom: 2 }}>
                      {relatedFinding.rule_name || 'Compliance Check'}
                    </div>
                    <div style={{ color: 'var(--text-secondary)' }}>
                      {relatedFinding.message}
                    </div>
                    {relatedFinding.legal_reference && (
                      <div style={{ color: 'var(--text-muted)', fontSize: '0.75rem', marginTop: 4 }}>
                        {relatedFinding.legal_reference}
                      </div>
                    )}
                  </div>
                )}

                <LabelEvidencePreview
                  uploadedImages={inspection.images}
                  evidenceText={selectedDecl.evidence_text}
                  sourceImageId={selectedDecl.source_image_id}
                />

                {!editing ? (
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={() => handleOpenEdit(selectedDecl)}
                  >
                    <Edit3 size={15} />
                    Manual Correction
                  </button>
                ) : (
                  <form
                    onSubmit={handleSaveCorrection}
                    style={{
                      padding: 14,
                      borderRadius: 'var(--radius-sm)',
                      backgroundColor: 'var(--bg-canvas)',
                      border: '1px solid var(--border-subtle)',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: 12,
                    }}
                  >
                    <div style={{ fontSize: '0.8125rem', fontWeight: 600 }}>
                      Save the correction and re-evaluate rules
                    </div>
                    <div className="form-field">
                      <label htmlFor="manual-val" className="form-label">
                        Corrected Value
                      </label>
                      <input
                        id="manual-val"
                        type="text"
                        className="input"
                        value={editValue}
                        onChange={(e) => setEditValue(e.target.value)}
                      />
                    </div>
                    <div className="form-field">
                      <label htmlFor="manual-status" className="form-label">
                        Verification Status
                      </label>
                      <select
                        id="manual-status"
                        className="select"
                        value={editStatus}
                        onChange={(e) => setEditStatus(e.target.value)}
                      >
                        <option value="DETECTED">Detected</option>
                        <option value="NEEDS_MANUAL_REVIEW">Needs Manual Review</option>
                        <option value="UNREADABLE">Unreadable</option>
                        <option value="NOT_DETECTED">Not Detected</option>
                        <option value="NOT_APPLICABLE">Not Applicable</option>
                      </select>
                    </div>
                    <div className="form-field">
                      <label htmlFor="manual-note" className="form-label">
                        Reviewer Note <span className="form-label-optional">(optional)</span>
                      </label>
                      <textarea
                        id="manual-note"
                        className="textarea"
                        value={editNote}
                        onChange={(e) => setEditNote(e.target.value)}
                        placeholder="Add observation from physical packaging..."
                      />
                    </div>
                    <div style={{ display: 'flex', gap: 8, justifyContent: 'flex-end' }}>
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        onClick={() => setEditing(false)}
                      >
                        Cancel
                      </button>
                      <button type="submit" className="btn btn-primary btn-sm" disabled={savingEdit}>
                        <Save size={14} />
                        {savingEdit ? 'Saving...' : 'Save Correction'}
                      </button>
                    </div>
                  </form>
                )}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Assessment Disclaimer */}
      <div className="disclaimer-box" style={{ marginTop: 24 }}>
        <Info size={16} style={{ flexShrink: 0, marginTop: 2 }} />
        <div>
          <strong>Assessment Disclaimer:</strong> {inspection.disclaimer}
        </div>
      </div>
      </details>

      <Modal
        isOpen={reportModalOpen}
        onClose={() => setReportModalOpen(false)}
        title={`Preliminary Report Preview — ${inspection.inspection_number}`}
        size="lg"
        footer={
          <>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setReportModalOpen(false)}
            >
              Close
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => window.print()}
            >
              Print View
            </button>
            <button
              type="button"
              className="btn btn-primary"
              onClick={handleGenerateAndDownloadPdf}
              disabled={generatingReport}
            >
              {generatingReport ? 'Generating PDF...' : 'Download PDF Report'}
            </button>
          </>
        }
      >
        <div className="report-paper">
          <div style={{ display: 'flex', justifyContent: 'space-between', borderBottom: '1px solid var(--border-subtle)', paddingBottom: 14, marginBottom: 16 }}>
            <div>
              <div style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--brand-secondary)' }}>
                LABELGUARD AI — PRELIMINARY INSPECTION REPORT
              </div>
              <h4 style={{ fontSize: '1.125rem', fontWeight: 600, marginTop: 4 }}>
                {inspection.product_name}
              </h4>
              <div style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>
                {inspection.category} • {inspection.manufacturer || 'Manufacturer not specified'}
              </div>
            </div>
            <div style={{ textAlign: 'right', fontSize: '0.75rem', color: 'var(--text-muted)' }}>
              <div className="mono">{inspection.inspection_number}</div>
              <div className="tabular-nums">{inspection.date}</div>
            </div>
          </div>

          <table className="data-table" style={{ marginBottom: 16 }}>
            <thead>
              <tr>
                <th>Declaration</th>
                <th>Value</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {(inspection.product_information || []).map((field) => (
                <tr key={field.key}>
                  <td style={{ fontWeight: 500 }}>{field.label}</td>
                  <td>{field.value || '—'}</td>
                  <td>
                    <StatusBadge status={field.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          <FoodAssessment analysis={inspection.food_analysis} />

          <div className="disclaimer-box">{inspection.disclaimer}</div>
        </div>
      </Modal>
    </DashboardLayout>
  );
}
