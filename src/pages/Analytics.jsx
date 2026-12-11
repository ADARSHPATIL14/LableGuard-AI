import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';
import { BarChart3 } from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { EmptyState } from '../components/EmptyState';
import { api } from '../services/api';

export function Analytics() {
  const [overTime, setOverTime] = useState([]);
  const [categories, setCategories] = useState([]);
  const [flagged, setFlagged] = useState([]);
  const [reviewStatus, setReviewStatus] = useState([]);
  const [totalInspections, setTotalInspections] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    async function loadAnalytics() {
      setLoading(true);
      setError('');
      try {
        const [ov, ot, cat, flg, rev] = await Promise.all([
          api.analytics.overview(),
          api.analytics.overTime(),
          api.analytics.categories(),
          api.analytics.flagged(),
          api.analytics.reviewStatus(),
        ]);
        if (!active) return;
        setTotalInspections(ov.data?.total_inspections || 0);
        setOverTime(ot.data?.series || []);
        setCategories(cat.data?.categories || []);
        setFlagged(flg.data?.declarations || []);
        setReviewStatus(rev.data?.statuses || []);
      } catch (err) {
        if (active) setError(err.message || 'Unable to load analytics.');
      } finally {
        if (active) setLoading(false);
      }
    }
    loadAnalytics();
    return () => {
      active = false;
    };
  }, []);

  return (
    <DashboardLayout title="Analytics">
      <div className="page-header">
        <div>
          <h2 className="page-title">Inspection Analytics</h2>
          <p className="page-subtitle">
            Live SQL metrics computed from your stored label inspections.
          </p>
        </div>
      </div>

      {error && <div className="card card-body form-error">{error}</div>}

      {loading ? (
        <div className="card card-body" style={{ color: 'var(--text-muted)' }}>
          Loading analytics...
        </div>
      ) : totalInspections === 0 ? (
        <div className="card">
          <EmptyState
            icon={BarChart3}
            title="No analytics data yet"
            description="Complete at least one label inspection to see category breakdowns, flagged declarations, and compliance trends."
            action={
              <Link to="/app/new-inspection" className="btn btn-primary">
                Start First Inspection
              </Link>
            }
          />
        </div>
      ) : (
        <div className="charts-grid">
          {/* 1. Inspections over time */}
          <div className="card">
            <div className="card-header">
              <div>
                <h3 className="section-heading">Inspections Over Time</h3>
                <p className="section-subheading">Monthly scan vs. flagged volume</p>
              </div>
            </div>
            <div className="card-body">
              <div className="chart-box">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={overTime}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="month" tick={{ fontSize: 12, fill: '#64748B' }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#64748B' }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Area
                      type="monotone"
                      dataKey="total"
                      name="Total Inspections"
                      stroke="#0F294A"
                      fill="#DBEAFE"
                      strokeWidth={2}
                    />
                    <Area
                      type="monotone"
                      dataKey="flagged"
                      name="Needs Review / Flagged"
                      stroke="#D97706"
                      fill="#FEF3C7"
                      strokeWidth={2}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* 2. Category distribution */}
          <div className="card">
            <div className="card-header">
              <div>
                <h3 className="section-heading">Category Distribution</h3>
                <p className="section-subheading">Inspections by commodity category</p>
              </div>
            </div>
            <div className="card-body">
              <div className="chart-box">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={categories}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="category" tick={{ fontSize: 11, fill: '#64748B' }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#64748B' }} />
                    <Tooltip />
                    <Bar
                      dataKey="count"
                      name="Inspections"
                      fill="#0F294A"
                      radius={[4, 4, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* 3. Most frequently flagged declarations */}
          <div className="card">
            <div className="card-header">
              <div>
                <h3 className="section-heading">Most Frequently Flagged Declarations</h3>
                <p className="section-subheading">Fields missing, unreadable, or needing manual review</p>
              </div>
            </div>
            <div className="card-body">
              {flagged.length === 0 ? (
                <div style={{ fontSize: '0.875rem', color: 'var(--text-muted)', paddingTop: 40, textAlign: 'center' }}>
                  No declarations currently flagged across stored inspections.
                </div>
              ) : (
                <div className="chart-box">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart layout="vertical" data={flagged} margin={{ left: 24 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis type="number" allowDecimals={false} tick={{ fontSize: 12, fill: '#64748B' }} />
                      <YAxis
                        type="category"
                        dataKey="declaration"
                        width={130}
                        tick={{ fontSize: 11, fill: '#475569' }}
                      />
                      <Tooltip />
                      <Bar dataKey="flags" name="Flags" fill="#2563EB" radius={[0, 4, 4, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          {/* 4. Review status distribution */}
          <div className="card">
            <div className="card-header">
              <div>
                <h3 className="section-heading">Assessment Outcome Distribution</h3>
                <p className="section-subheading">Breakdown across {totalInspections} inspection(s)</p>
              </div>
            </div>
            <div className="card-body">
              <div className="chart-box">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={reviewStatus}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      innerRadius={58}
                      outerRadius={92}
                      paddingAngle={3}
                    >
                      {reviewStatus.map((entry) => (
                        <Cell key={entry.name} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
}
