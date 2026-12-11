import { useEffect, useRef, useState } from 'react';
import { UploadCloud, Camera, Trash2, AlertCircle, Image as ImageIcon } from 'lucide-react';
import { Modal } from './Modal';

const ACCEPTED_TYPES = ['image/jpeg', 'image/jpg', 'image/png'];
const MAX_FILE_BYTES = 10 * 1024 * 1024;
const MAX_IMAGES = 10;

function formatBytes(bytes) {
  if (!bytes) return '0 KB';
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function UploadZone({ files, onAddFiles, onRemoveFile }) {
  const fileInputRef = useRef(null);
  const cameraInputRef = useRef(null);
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const cameraRequest = useRef(0);

  useEffect(() => () => {
    cameraRequest.current += 1;
    streamRef.current?.getTracks().forEach((track) => track.stop());
  }, []);

  const [isDragOver, setIsDragOver] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [cameraModalOpen, setCameraModalOpen] = useState(false);
  const [cameraError, setCameraError] = useState('');

  const supportsGetUserMedia =
    typeof navigator !== 'undefined' &&
    Boolean(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);

  const processFileList = (fileList) => {
    setErrorMsg('');
    const incoming = Array.from(fileList || []);
    const valid = [];
    const errors = [];
    let totalBytes = files.reduce((total, file) => total + file.size, 0);

    incoming.forEach((file) => {
      if (!/\.(jpe?g|png)$/i.test(file.name) || (file.type && !ACCEPTED_TYPES.includes(file.type))) {
        errors.push(`${file.name}: Only JPG, JPEG, and PNG images are supported.`);
        return;
      }
      if (!file.size || file.size + totalBytes >= MAX_FILE_BYTES || files.length + valid.length >= MAX_IMAGES) {
        errors.push(`${file.name}: Upload up to 10 nonempty images with a combined size under 10 MB.`);
        return;
      }
      totalBytes += file.size;
      valid.push({
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
        file,
        name: file.name,
        size: file.size,
        sizeLabel: formatBytes(file.size),
        type: file.type,
        previewUrl: URL.createObjectURL(file),
      });
    });

    if (errors.length > 0) {
      setErrorMsg(errors[0]);
    }
    if (valid.length > 0) {
      onAddFiles(valid);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragOver(false);
    processFileList(e.dataTransfer.files);
  };

  const stopCameraStream = () => {
    cameraRequest.current += 1;
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
  };

  const openCamera = async () => {
    setCameraError('');
    if (!supportsGetUserMedia) {
      cameraInputRef.current?.click();
      return;
    }
    setCameraModalOpen(true);
    const requestId = ++cameraRequest.current;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'environment' },
      });
      if (requestId !== cameraRequest.current) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
      }
    } catch {
      if (requestId !== cameraRequest.current) return;
      setCameraError(
        'Camera access was unavailable or denied in this browser. You can upload image files from your device instead.'
      );
    }
  };

  const capturePhoto = () => {
    const video = videoRef.current;
    if (!video?.videoWidth || !video.videoHeight) return;
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth || 1280;
    canvas.height = video.videoHeight || 720;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        const captured = new File([blob], `camera-capture-${Date.now()}.png`, {
          type: 'image/png',
        });
        processFileList([captured]);
        stopCameraStream();
        setCameraModalOpen(false);
      },
      'image/png',
      0.92
    );
  };

  return (
    <div>
      <div
        className={`upload-zone ${isDragOver ? 'is-dragover' : ''}`}
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragOver(true);
        }}
        onDragLeave={() => setIsDragOver(false)}
        onDrop={handleDrop}
      >
        <div className="upload-icon-wrap" aria-hidden="true">
          <UploadCloud size={22} strokeWidth={1.75} />
        </div>
        <h3 style={{ fontSize: '0.9375rem', fontWeight: 600 }}>
          Drag and drop packaging label images here
        </h3>
        <p style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)', marginTop: 4 }}>
          JPG, JPEG, PNG • Up to 10 images and under 10 MB total
        </p>

        <div className="upload-actions">
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => fileInputRef.current?.click()}
          >
            <ImageIcon size={16} />
            Upload Images
          </button>

          <button type="button" className="btn btn-secondary" onClick={openCamera}>
            <Camera size={16} />
            Use Camera
          </button>
        </div>

        <input
          ref={fileInputRef}
          type="file"
          accept=".jpg,.jpeg,.png,image/jpeg,image/png"
          multiple
          hidden
          onChange={(e) => {
            processFileList(e.target.files);
            e.target.value = '';
          }}
        />
        <input
          ref={cameraInputRef}
          type="file"
          accept="image/*"
          capture="environment"
          hidden
          onChange={(e) => {
            processFileList(e.target.files);
            e.target.value = '';
          }}
        />
      </div>

      {errorMsg && (
        <div
          role="alert"
          style={{
            marginTop: 10,
            padding: '10px 12px',
            borderRadius: 'var(--radius-sm)',
            backgroundColor: 'var(--status-error-bg)',
            border: '1px solid var(--status-error-border)',
            color: 'var(--status-error-text)',
            fontSize: '0.8125rem',
            display: 'flex',
            alignItems: 'center',
            gap: 8,
          }}
        >
          <AlertCircle size={16} />
          <span>{errorMsg}</span>
        </div>
      )}

      {files.length > 0 && (
        <div style={{ marginTop: 16 }}>
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              fontSize: '0.8125rem',
              color: 'var(--text-secondary)',
            }}
          >
            <span>
              <strong>{files.length}</strong> packaging {files.length === 1 ? 'image' : 'images'} ready for local preview
            </span>
            <span>Ready to upload on submission</span>
          </div>
          <div className="upload-previews-grid">
            {files.map((file) => (
              <div key={file.id} className="upload-preview-card">
                <div className="upload-preview-thumb">
                  <img src={file.previewUrl} alt={file.name} />
                </div>
                <div className="upload-preview-meta">
                  <div style={{ minWidth: 0 }}>
                    <div className="upload-preview-name" title={file.name}>
                      {file.name}
                    </div>
                    <div className="upload-preview-size tabular-nums">{file.sizeLabel}</div>
                  </div>
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    onClick={() => onRemoveFile(file.id)}
                    aria-label={`Remove ${file.name}`}
                    title="Remove image"
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <Modal
        isOpen={cameraModalOpen}
        onClose={() => {
          stopCameraStream();
          setCameraModalOpen(false);
        }}
        title="Capture Packaging Image"
        footer={
          <>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => {
                stopCameraStream();
                setCameraModalOpen(false);
              }}
            >
              Cancel
            </button>
            {!cameraError && (
              <button type="button" className="btn btn-primary" onClick={capturePhoto}>
                Capture Frame
              </button>
            )}
          </>
        }
      >
        {cameraError ? (
          <div className="disclaimer-box">{cameraError}</div>
        ) : (
          <div>
            <video
              ref={videoRef}
              autoPlay
              playsInline
              style={{
                width: '100%',
                borderRadius: 'var(--radius-sm)',
                backgroundColor: '#0f172a',
              }}
            />
            <p className="form-hint" style={{ marginTop: 8 }}>
              Position the label panel clearly within the frame before capturing.
            </p>
          </div>
        )}
      </Modal>
    </div>
  );
}
