const STATUS_LABELS = {
  COMPLIANT: 'Compliant',
  NON_COMPLIANT: 'Non-Compliant',
  NEEDS_REVIEW: 'Needs Review',
  NOT_ASSESSED: 'Not Assessed',
  DETECTED: 'Detected',
  NOT_DETECTED: 'Not Detected',
  UNREADABLE: 'Unreadable',
  NEEDS_MANUAL_REVIEW: 'Needs Manual Review',
  NOT_APPLICABLE: 'Not Applicable',
  NOT_VERIFIED: 'Not Verified',
  COMPLETED: 'Completed',
  SUCCESS: 'Extracted',
  EMPTY: 'No Text',
  INVALID: 'Invalid Image',
  PENDING: 'Pending',
  PROCESSING: 'Processing',
  UPLOADED: 'Uploaded',
  QUEUED: 'Queued',
  FAILED: 'Failed',
  CANCELLED: 'Cancelled',
  PASS: 'Pass',
  FAIL: 'Flagged',
  INFO: 'Info',
};

export function StatusBadge({ status }) {
  const raw = (status || '').trim();
  const upper = raw.toUpperCase();
  const normalized = raw.toLowerCase();
  const display = STATUS_LABELS[upper] || raw || 'Unknown';

  let toneClass = 'status-neutral';
  if (
    upper === 'COMPLIANT' ||
    upper === 'DETECTED' ||
    upper === 'COMPLETED' ||
    upper === 'SUCCESS' ||
    upper === 'PASS' ||
    normalized === 'reviewed' ||
    normalized === 'ready'
  ) {
    toneClass = 'status-success';
  } else if (
    upper === 'NEEDS_REVIEW' ||
    upper === 'NEEDS_MANUAL_REVIEW' ||
    upper === 'UNREADABLE' ||
    upper === 'EMPTY' ||
    normalized === 'needs review' ||
    normalized === 'partially readable'
  ) {
    toneClass = 'status-warning';
  } else if (
    upper === 'NON_COMPLIANT' ||
    upper === 'NOT_DETECTED' ||
    upper === 'NOT_VERIFIED' ||
    upper === 'FAILED' ||
    upper === 'INVALID' ||
    upper === 'FAIL' ||
    normalized === 'potential issues' ||
    normalized === 'not verified' ||
    normalized === 'flagged for review'
  ) {
    toneClass = 'status-error';
  } else if (upper === 'PROCESSING' || upper === 'UPLOADED' || upper === 'QUEUED') {
    toneClass = 'status-info';
  }

  return (
    <span className={`status-badge ${toneClass}`}>
      <span className="status-badge-dot" aria-hidden="true" />
      <span>{display}</span>
    </span>
  );
}
