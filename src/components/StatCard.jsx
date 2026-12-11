export function StatCard({ label, value, meta, icon: Icon, tone = 'navy' }) {
  return (
    <div className="stat-card">
      <div className="stat-card-top">
        <span className="stat-card-label">{label}</span>
        {Icon && (
          <span className={`stat-card-icon tone-${tone}`} aria-hidden="true">
            <Icon size={16} strokeWidth={1.8} />
          </span>
        )}
      </div>
      <div className="stat-card-value tabular-nums">{value}</div>
      {meta && <div className="stat-card-meta">{meta}</div>}
    </div>
  );
}
