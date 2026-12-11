export function EmptyState({ icon: Icon, title, description, action }) {
  return (
    <div className="empty-state">
      {Icon && (
        <div className="empty-state-icon" aria-hidden="true">
          <Icon size={20} strokeWidth={1.75} />
        </div>
      )}
      <h3 style={{ fontSize: '0.9375rem', fontWeight: 600 }}>{title}</h3>
      {description && (
        <p style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)', maxWidth: 420 }}>
          {description}
        </p>
      )}
      {action && <div style={{ marginTop: 6 }}>{action}</div>}
    </div>
  );
}
