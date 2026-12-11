import { X } from 'lucide-react';
import { useApp } from '../context/useApp';

export function ToastContainer() {
  const { toasts, dismissToast } = useApp();

  if (!toasts.length) return null;

  return (
    <div className="toast-stack" aria-live="polite">
      {toasts.map((toast) => (
        <div key={toast.id} className={`toast-item toast-${toast.tone || 'default'}`}>
          <span>{toast.message}</span>
          <button
            type="button"
            onClick={() => dismissToast(toast.id)}
            aria-label="Dismiss notification"
            style={{
              background: 'transparent',
              border: 'none',
              color: '#ffffff',
              padding: 2,
              opacity: 0.8,
            }}
          >
            <X size={14} />
          </button>
        </div>
      ))}
    </div>
  );
}
