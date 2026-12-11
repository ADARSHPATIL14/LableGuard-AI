import { NavLink, Link } from 'react-router-dom';
import {
  LayoutDashboard,
  ScanLine,
  History,
  Package,
  FileText,
  BarChart3,
  Settings,
  X,
} from 'lucide-react';
import { BrandLogo } from './BrandLogo';
import { useApp } from '../context/useApp';

const NAV_ITEMS = [
  { to: '/app', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/app/new-inspection', label: 'New Inspection', icon: ScanLine },
  { to: '/app/history', label: 'Inspection History', icon: History },
  { to: '/app/products', label: 'Products', icon: Package },
  { to: '/app/reports', label: 'Reports', icon: FileText },
  { to: '/app/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/app/settings', label: 'Settings', icon: Settings },
];

export function Sidebar({ isOpen, onClose }) {
  const { workspace } = useApp();

  const initials = (workspace?.name || 'Local Workspace')
    .split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  return (
    <>
      <div
        className={`sidebar-backdrop ${isOpen ? 'is-open' : ''}`}
        onClick={onClose}
        aria-hidden="true"
      />
      <aside className={`sidebar ${isOpen ? 'is-open' : ''}`} aria-label="Application navigation">
        <div className="sidebar-brand">
          <Link to="/" onClick={onClose}>
            <BrandLogo />
          </Link>
          <button
            type="button"
            className="btn btn-ghost btn-sm sidebar-close-btn"
            onClick={onClose}
            aria-label="Close navigation menu"
          >
            <X size={16} />
          </button>
        </div>

        <nav className="sidebar-nav">
          <div className="sidebar-section-label">Workspace</div>
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={onClose}
              className={({ isActive }) => `sidebar-link ${isActive ? 'active' : ''}`}
            >
              <Icon size={17} strokeWidth={1.8} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-footer">
          <Link to="/app/settings" onClick={onClose} className="sidebar-user">
            <div className="avatar-circle">{initials}</div>
            <div className="sidebar-user-meta">
              <div className="sidebar-user-name">{workspace?.name || 'Local Workspace'}</div>
              <div className="sidebar-user-role">
                {workspace?.accountType || 'Inspector'} • Local Workspace
              </div>
            </div>
          </Link>
        </div>
      </aside>
    </>
  );
}
