import { useEffect, useState } from 'react';
import { Image as ImageIcon } from 'lucide-react';
import { fetchProtectedBlob } from '../services/api';

function ProtectedImage({ image }) {
  const [objectUrl, setObjectUrl] = useState('');
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (image.previewUrl || !image.url) return undefined;

    let active = true;
    let createdUrl = '';

    fetchProtectedBlob(image.url)
      .then((blob) => {
        if (!active) return;
        createdUrl = URL.createObjectURL(blob);
        setObjectUrl(createdUrl);
      })
      .catch(() => {
        if (active) setFailed(true);
      });

    return () => {
      active = false;
      if (createdUrl) URL.revokeObjectURL(createdUrl);
    };
  }, [image.previewUrl, image.url]);

  const displayUrl = image.previewUrl || objectUrl;

  if (failed || !displayUrl) {
    return (
      <div
        style={{
          height: 160,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          color: 'var(--text-muted)',
          fontSize: '0.75rem',
        }}
      >
        {failed ? 'Image preview unavailable' : 'Loading image...'}
      </div>
    );
  }

  return (
    <img
      src={displayUrl}
      alt={image.original_filename || image.name || 'Packaging image'}
      style={{ width: '100%', maxHeight: 220, objectFit: 'contain', backgroundColor: '#f8fafc' }}
    />
  );
}

export function LabelEvidencePreview({
  uploadedImages = [],
  evidenceText = '',
  sourceImageId = null,
}) {
  if (!uploadedImages || uploadedImages.length === 0) {
    return (
      <div className="evidence-frame">
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--text-muted)', fontSize: '0.8125rem' }}>
          <ImageIcon size={16} />
          <span>No uploaded packaging photographs attached.</span>
        </div>
        {evidenceText && (
          <div style={{ marginTop: 8, fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>
            OCR Evidence: <span className="mono">{evidenceText}</span>
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="evidence-frame">
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          marginBottom: 10,
          fontSize: '0.75rem',
          color: 'var(--text-muted)',
        }}
      >
        <span>Uploaded Packaging Image Evidence</span>
        <span>
          {uploadedImages.length} {uploadedImages.length === 1 ? 'image' : 'images'}
        </span>
      </div>

      {evidenceText && (
        <div
          style={{
            marginBottom: 10,
            padding: '8px 10px',
            borderRadius: 'var(--radius-sm)',
            backgroundColor: '#ffffff',
            border: '1px solid var(--border-subtle)',
            fontSize: '0.75rem',
          }}
        >
          <span style={{ color: 'var(--text-muted)' }}>OCR Evidence Snippet: </span>
          <span className="mono" style={{ color: 'var(--text-primary)' }}>
            {evidenceText}
          </span>
        </div>
      )}

      <div
        style={{
          display: 'grid',
          gridTemplateColumns: uploadedImages.length > 1 ? 'repeat(2, minmax(0, 1fr))' : '1fr',
          gap: 10,
        }}
      >
        {uploadedImages.map((img) => {
          const isSource = sourceImageId && img.id === sourceImageId;
          return (
            <div
              key={img.id}
              style={{
                border: isSource
                  ? '1.5px solid var(--brand-secondary)'
                  : '1px solid var(--border-subtle)',
                borderRadius: 'var(--radius-sm)',
                overflow: 'hidden',
                backgroundColor: '#fff',
              }}
            >
              <ProtectedImage image={img} />
              <div
                style={{
                  padding: '6px 10px',
                  fontSize: '0.75rem',
                  color: 'var(--text-secondary)',
                  borderTop: '1px solid var(--border-subtle)',
                  display: 'flex',
                  justifyContent: 'space-between',
                  gap: 8,
                }}
              >
                <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {img.original_filename || img.name}
                </span>
                {isSource && (
                  <span style={{ color: 'var(--brand-secondary)', fontWeight: 600 }}>Source</span>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
