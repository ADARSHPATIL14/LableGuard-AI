import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ClipboardList,
  CheckCircle2,
  AlertTriangle,
  AlertOctagon,
  ScanLine,
  History,
  FileText,
  ArrowRight,
  Info,
} from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { StatCard } from '../components/StatCard';
import { InspectionTable } from '../components/InspectionTable';
import { EmptyState } from '../components/EmptyState';
import { api } from '../services/api';
import { useApp } from '../context/useApp';

export function Dashboard() {
  const { user } = useApp();
  const navigate = useNavigate();

  const [summary, setSummary] = useState({
    total_inspections: 0,
    completed: 0,
    needs_review: 0,
    potential_issues: 0,
  });
  const [recentInspections, setRecentInspections] = useState([]);
  const [activities, setActivities] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    async function loadDashboard() {
      setLoading(true);
      setError('');
      try {
        const [sumRes, recRes, actRes] = await Promise.all([
          api.dashboard.summary(),
          api.dashboard.recentInspections(),
          api.dashboard.recentActivity(),
        ]);
        if (!active) return;
        setSummary(sumRes.data || {});
        setRecentInspections(recRes.data?.inspections || []);
        setActivities(actRes.data?.activities || []);
      } catch (err) {
        if (active) setError(err.message || 'Unable to load dashboard metrics.');
      } finally {
        if (active) setLoading(false);
      }
    }
    loadDashboard();
    return () => {
      active = false;
    };
  }, []);

  const firstName = (user?.name || 'Inspector').split(' ')[0];

  return (
    <DashboardLayout title="Overview">
      <div className="page-header">
        <div>
          <h2 className="page-title">Good morning, {firstName}</h2>
          <p className="page-subtitle">Here&apos;s an overview of your product inspections.</p>
        </div>
        <div className="page-actions">
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => navigate('/app/new-inspection')}
          >
            <ScanLine size={16} />
            Analyze a Food Label
          </button>
        </div>
      </div>

      {error && (
        <div className="demo-banner" style={{ backgroundColor: 'var(--status-error-bg)', borderColor: 'var(--status-error-border)', color: 'var(--status-error-text)' }}>
          <div className="demo-banner-left">
            <Info size={16} />
            <span>{error}</span>
          </div>
        </div>
      )}

      {/* Stat Cards */}
      <div className="stats-grid">
        <StatCard
          label="Total Inspections"
          value={loading ? '—' : summary.total_inspections ?? 0}
          meta="Stored in workspace database"
          icon={ClipboardList}
          tone="navy"
        />
        <StatCard
          label="Compliance: Passed"
          value={loading ? '—' : summary.completed ?? 0}
          meta="Passed verified rules"
          icon={CheckCircle2}
          tone="success"
        />
        <StatCard
          label="Inspection Review"
          value={loading ? '—' : summary.needs_review ?? 0}
          meta="Requires manual check"
          icon={AlertTriangle}
          tone="warning"
        />
        <StatCard
          label="Inspection Issues"
          value={loading ? '—' : summary.potential_issues ?? 0}
          meta="Flagged for verification"
          icon={AlertOctagon}
          tone="error"
        />
      </div>

      {/* Quick Actions */}
      <div className="quick-actions-grid">
        <button
          type="button"
          className="quick-action-card"
          onClick={() => navigate('/app/new-inspection')}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <span className="stat-card-icon tone-navy">
              <ScanLine size={16} />
            </span>
            <div>
              <div style={{ fontWeight: 600, fontSize: '0.875rem' }}>Analyze a Food Label</div>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                Upload ingredients and nutrition panels
              </div>
            </div>
          </div>
          <ArrowRight size={16} color="var(--text-muted)" />
        </button>

        <button
          type="button"
          className="quick-action-card"
          onClick={() => navigate('/app/history')}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <span className="stat-card-icon tone-warning">
              <History size={16} />
            </span>
            <div>
              <div style={{ fontWeight: 600, fontSize: '0.875rem' }}>View Inspection History</div>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                Search and filter past checks
              </div>
            </div>
          </div>
          <ArrowRight size={16} color="var(--text-muted)" />
        </button>

        <button
          type="button"
          className="quick-action-card"
          onClick={() => navigate('/app/reports')}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <span className="stat-card-icon tone-success">
              <FileText size={16} />
            </span>
            <div>
              <div style={{ fontWeight: 600, fontSize: '0.875rem' }}>Generate Report</div>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                Download PDF inspection reports
              </div>
            </div>
          </div>
          <ArrowRight size={16} color="var(--text-muted)" />
        </button>
      </div>

      {/* Main Content Split */}
      <div className="dashboard-grid">
        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="section-heading">Recent Inspections</h3>
              <p className="section-subheading">
                Click any product row to inspect extracted declarations and compliance findings.
              </p>
            </div>
            <Link to="/app/history" className="btn btn-secondary btn-sm">
              View All
            </Link>
          </div>
          {loading ? (
            <div className="card-body" style={{ color: 'var(--text-muted)' }}>
              Loading recent inspections...
            </div>
          ) : recentInspections.length > 0 ? (
            <InspectionTable inspections={recentInspections} />
          ) : (
            <EmptyState
              icon={ScanLine}
              title="No inspections recorded yet"
              description="Upload packaging label photographs on New Inspection to run OCR extraction and Legal Metrology checks."
              action={
                <Link to="/app/new-inspection" className="btn btn-primary btn-sm">
                  Start First Inspection
                </Link>
              }
            />
          )}
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="section-heading">Recent Activity</h3>
              <p className="section-subheading">Latest workspace inspection &amp; report events</p>
            </div>
          </div>
          {activities.length === 0 ? (
            <div className="card-body" style={{ fontSize: '0.8125rem', color: 'var(--text-muted)' }}>
              Activity will appear here once you create inspections or generate reports.
            </div>
          ) : (
            <div className="activity-list">
              {activities.slice(0, 5).map((act) => (
                <div key={act.id} className="activity-item">
                  <span className="activity-dot" aria-hidden="true" />
                  <div>
                    <div style={{ fontSize: '0.8125rem', fontWeight: 500 }}>{act.title}</div>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', marginTop: 2 }}>
                      {act.detail}
                    </div>
                    <div style={{ fontSize: '0.6875rem', color: 'var(--text-muted)', marginTop: 4 }}>
                      {act.time}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </DashboardLayout>
  );
}
