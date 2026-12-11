import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams, Link } from 'react-router-dom';
import { CheckCircle2, Loader2, Circle, AlertCircle, RotateCcw, XCircle } from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { api } from '../services/api';
import { useApp } from '../context/useApp';

const BACKEND_STAGES = [
  {
    key: 'IMAGES_STORED',
    title: 'Validating & Storing Images',
    description: 'Verifying image integrity and storing packaging photographs securely.',
  },
  {
    key: 'RUNNING_OCR',
    title: 'Processing Label Images & Running OCR',
    description: 'Preprocessing images with OpenCV and extracting text with PaddleOCR.',
  },
  {
    key: 'EXTRACTING_DECLARATIONS',
    title: 'Reading Product and Ingredient Information',
    description: 'Finding prices, dates, ingredients, and nutrition information on the label.',
  },
  {
    key: 'EVALUATING_COMPLIANCE',
    title: 'Preparing Inspection Details',
    description: 'Running the preliminary compliance checks in the background.',
  },
  {
    key: 'COMPLETED',
    title: 'Preparing Inspection Results',
    description: 'Saving the assessment and its label evidence.',
  },
];

export function InspectionProcessing() {
  const { pendingUploadJob, setPendingUploadJob, refreshActivities } = useApp();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const inspectionId = searchParams.get('id') || pendingUploadJob?.inspectionId;
  const [activeStage, setActiveStage] = useState(1);
  const [statusLabel, setStatusLabel] = useState('IMAGES_STORED');
  const [inspectionStatus, setInspectionStatus] = useState('UPLOADED');
  const [progressPct, setProgressPct] = useState(15);
  const [processingDetail, setProcessingDetail] = useState(
    'Preparing uploaded packaging images for OCR...'
  );
  const [processError, setProcessError] = useState('');
  const [isCancelling, setIsCancelling] = useState(false);
  const [runNonce, setRunNonce] = useState(0);

  const errorMsg = !inspectionId
    ? 'No inspection ID specified. Start a new inspection first.'
    : processError;

  useEffect(() => {
    if (!inspectionId) return undefined;

    let disposed = false;
    let timeoutId = null;
    let triggerSent = false;

    const applyStatus = (st) => {
      if (!st || disposed) return;
      if (typeof st.processing_stage === 'number') {
        setActiveStage(st.processing_stage);
      }
      if (st.processing_status) {
        setStatusLabel(st.processing_status);
      }
      if (st.inspection_status) {
        setInspectionStatus(st.inspection_status);
      }
      if (typeof st.progress_pct === 'number') {
        setProgressPct(st.progress_pct);
      }
      if (st.processing_detail) {
        setProcessingDetail(st.processing_detail);
      }
    };

    const scheduleNext = (delayMs = 700) => {
      if (!disposed) {
        timeoutId = setTimeout(pollLoop, delayMs);
      }
    };

    async function pollLoop() {
      if (disposed) return;
      try {
        const res = await api.inspections.status(inspectionId);
        if (disposed) return;
        const st = res.data;
        applyStatus(st);

        if (st.inspection_status === 'COMPLETED') {
          setProgressPct(100);
          setPendingUploadJob(null);
          refreshActivities();
          navigate(`/app/results/${inspectionId}`, { replace: true });
          return;
        }

        if (st.inspection_status === 'FAILED' || st.inspection_status === 'CANCELLED') {
          setProcessError(
            st.error_message ||
              (st.inspection_status === 'CANCELLED'
                ? 'Inspection processing was cancelled.'
                : 'OCR or inspection processing failed. Please retry or upload clearer packaging images.')
          );
          return;
        }

        if (
          (st.inspection_status === 'UPLOADED' || st.inspection_status === 'QUEUED') &&
          !triggerSent
        ) {
          triggerSent = true;
          const procRes = await api.inspections.process(inspectionId, { async: true });
          if (disposed) return;
          if (procRes.data?.status) {
            applyStatus(procRes.data.status);
          }
        }

        scheduleNext(700);
      } catch (err) {
        if (disposed) return;
        setProcessError(
          err.message ||
            'Unable to check inspection status. Click Retry Inspection to try again.'
        );
      }
    }

    pollLoop();

    return () => {
      disposed = true;
      if (timeoutId) {
        clearTimeout(timeoutId);
      }
    };
  }, [inspectionId, runNonce, navigate, setPendingUploadJob, refreshActivities]);

  const handleRetry = async () => {
    if (!inspectionId) return;
    setProcessError('');
    setIsCancelling(false);
    setInspectionStatus('PROCESSING');
    setStatusLabel('RUNNING_OCR');
    setActiveStage(2);
    setProgressPct(20);
    setProcessingDetail('Restarting OCR inspection...');
    try {
      await api.inspections.process(inspectionId, { async: true, force: true });
      setRunNonce((n) => n + 1);
    } catch (err) {
      setProcessError(err.message || 'Unable to restart inspection processing.');
    }
  };

  const handleCancel = async () => {
    if (!inspectionId || isCancelling) return;
    setIsCancelling(true);
    try {
      const res = await api.inspections.cancel(inspectionId);
      const st = res.data;
      if (st?.inspection_status) {
        setInspectionStatus(st.inspection_status);
      }
      if (st?.processing_status) {
        setStatusLabel(st.processing_status);
      }
      setProcessError(st?.error_message || 'Inspection cancelled by user.');
    } catch (err) {
      setProcessError(err.message || 'Could not cancel inspection.');
    } finally {
      setIsCancelling(false);
    }
  };

  const matchedIdx = BACKEND_STAGES.findIndex((s) => s.key === statusLabel);
  const currentStageIdx =
    inspectionStatus === 'COMPLETED'
      ? BACKEND_STAGES.length
      : matchedIdx >= 0
      ? matchedIdx
      : Math.max(0, Math.min(BACKEND_STAGES.length - 1, activeStage - 1));
  const isActivelyRunning =
    Boolean(inspectionId) &&
    !errorMsg &&
    inspectionStatus !== 'COMPLETED' &&
    inspectionStatus !== 'FAILED' &&
    inspectionStatus !== 'CANCELLED';

  return (
    <DashboardLayout title="Inspection Processing">
      <div className="processing-shell">
        <div className="card">
          <div className="card-body" style={{ padding: 28 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
              <div>
                <h2 className="page-title">Analysing Your Product Label</h2>
                <p className="page-subtitle">
                  {errorMsg
                    ? 'Inspection processing stopped before completion.'
                    : processingDetail}
                </p>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <span
                  className="tabular-nums mono"
                  style={{ fontSize: '0.8125rem', fontWeight: 600, color: 'var(--brand-primary)' }}
                >
                  {statusLabel} ({progressPct}%)
                </span>
                {isActivelyRunning && (
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={handleCancel}
                    disabled={isCancelling}
                  >
                    <XCircle size={14} />
                    <span>{isCancelling ? 'Cancelling...' : 'Cancel'}</span>
                  </button>
                )}
              </div>
            </div>

            {!errorMsg && (
              <div className="progress-track" style={{ marginTop: 18 }}>
                <div className="progress-fill" style={{ width: `${progressPct}%` }} />
              </div>
            )}

            {errorMsg && (
              <div
                role="alert"
                style={{
                  marginTop: 18,
                  padding: '14px 16px',
                  borderRadius: 'var(--radius-md)',
                  backgroundColor: 'var(--status-error-bg)',
                  border: '1px solid var(--status-error-border)',
                  color: 'var(--status-error-text)',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 10,
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 600 }}>
                  <AlertCircle size={18} />
                  <span>Processing Error</span>
                </div>
                <p style={{ fontSize: '0.875rem' }}>{errorMsg}</p>
                <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                  {inspectionId && (
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      onClick={handleRetry}
                    >
                      <RotateCcw size={14} />
                      <span>Retry Inspection</span>
                    </button>
                  )}
                  <Link to="/app/new-inspection" className="btn btn-secondary btn-sm">
                    Upload Clearer Images
                  </Link>
                  {inspectionId && (
                    <Link to={`/app/results/${inspectionId}`} className="btn btn-secondary btn-sm">
                      View Inspection Record
                    </Link>
                  )}
                </div>
              </div>
            )}

            <div className="stage-list">
              {BACKEND_STAGES.map((stage, idx) => {
                const isDone = idx < currentStageIdx && !errorMsg;
                const isActive = idx === currentStageIdx && isActivelyRunning;

                return (
                  <div
                    key={stage.key}
                    className={`stage-row ${isDone ? 'done' : ''} ${isActive ? 'active' : ''}`}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                      {isDone ? (
                        <CheckCircle2 size={18} color="var(--status-success-dot)" />
                      ) : isActive ? (
                        <Loader2
                          size={18}
                          color="var(--brand-secondary)"
                          style={{ animation: 'spin 1s linear infinite' }}
                        />
                      ) : (
                        <Circle size={18} color="var(--border-strong)" />
                      )}
                      <div>
                        <div style={{ fontSize: '0.875rem', fontWeight: 600 }}>
                          {idx + 1}. {stage.title}
                        </div>
                        <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                          {stage.description}
                        </div>
                      </div>
                    </div>
                    <span
                      style={{
                        fontSize: '0.75rem',
                        fontWeight: 500,
                        color: isDone
                          ? 'var(--status-success-text)'
                          : isActive
                          ? 'var(--brand-secondary)'
                          : 'var(--text-muted)',
                      }}
                    >
                      {isDone ? 'Completed' : isActive ? 'Running...' : 'Pending'}
                    </span>
                  </div>
                );
              })}
            </div>

            {String(pendingUploadJob?.inspectionId) === String(inspectionId) &&
              pendingUploadJob?.previewImages?.length > 0 && (
              <div style={{ marginTop: 22 }}>
                <div style={{ fontSize: '0.8125rem', fontWeight: 600, marginBottom: 10 }}>
                  Uploaded Packaging Images ({pendingUploadJob.previewImages.length})
                </div>
                <div className="upload-previews-grid" style={{ marginTop: 0 }}>
                  {pendingUploadJob.previewImages.map((img) => (
                    <div key={img.id} className="upload-preview-card">
                      <div className="upload-preview-thumb" style={{ height: 100 }}>
                        <img src={img.previewUrl} alt={img.name} />
                      </div>
                      <div className="upload-preview-meta">
                        <div className="upload-preview-name">{img.name}</div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      <style>{`@keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }`}</style>
    </DashboardLayout>
  );
}
