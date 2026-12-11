import { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Menu, Search, Bell, User, Settings } from 'lucide-react';
import { useApp } from '../context/useApp';

export function Navbar({ title, onOpenSidebar }) {
  const { workspace, globalSearch, setGlobalSearch, activities } = useApp();
  const navigate = useNavigate();
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const rightRef = useRef(null);

  useEffect(() => {
    const handleOutside = (e) => {
      if (rightRef.current && !rightRef.current.contains(e.target)) {
        setNotifOpen(false);
        setProfileOpen(false);
      }
    };
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, []);

  const initials = (workspace?.name || 'Local Workspace')
    .split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    navigate('/app/history');
  };

  return (
    <header className="topbar">
      <div className="topbar-left">
        <button
          type="button"
          className="topbar-menu-btn"
          onClick={onOpenSidebar}
          aria-label="Open navigation menu"
        >
          <Menu size={18} />
        </button>
        <h1 className="topbar-title">{title}</h1>
      </div>

      <div className="topbar-right" ref={rightRef}>
        <form className="topbar-search" onSubmit={handleSearchSubmit}>
          <Search size={14} className="topbar-search-icon" />
          <input
            type="search"
            className="topbar-search-input"
            placeholder="Search products or IDs..."
            aria-label="Search inspections"
            value={globalSearch}
            onChange={(e) => setGlobalSearch(e.target.value)}
          />
        </form>

        <div className="dropdown-anchor">
          <button
            type="button"
            className="icon-btn"
            aria-label="Notifications"
            onClick={() => {
              setNotifOpen((prev) => !prev);
              setProfileOpen(false);
            }}
          >
            <Bell size={16} />
            <span className="notif-dot" aria-hidden="true" />
          </button>

          {notifOpen && (
            <div className="dropdown-menu" role="menu">
              <div className="dropdown-header">
                <span>Recent Activity</span>
                <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 400 }}>
                  {activities.length} updates
                </span>
              </div>
              {activities.length === 0 ? (
                <div style={{ padding: '14px', fontSize: '0.8125rem', color: 'var(--text-muted)' }}>
                  No recent inspection activity yet.
                </div>
              ) : (
                activities.slice(0, 4).map((act) => (
                  <button
                    key={act.id}
                    type="button"
                    className="dropdown-item"
                    onClick={() => {
                      setNotifOpen(false);
                      navigate('/app/history');
                    }}
                  >
                    <span style={{ fontWeight: 500 }}>{act.title}</span>
                    <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                      {act.detail}
                    </span>
                    <span style={{ fontSize: '0.6875rem', color: 'var(--text-muted)' }}>
                      {act.time}
                    </span>
                  </button>
                ))
              )}
            </div>
          )}
        </div>

        <div className="dropdown-anchor">
          <button
            type="button"
            className="avatar-circle"
            aria-label="Workspace profile menu"
            style={{ border: 'none' }}
            onClick={() => {
              setProfileOpen((prev) => !prev);
              setNotifOpen(false);
            }}
          >
            {initials}
          </button>

          {profileOpen && (
            <div className="dropdown-menu compact" role="menu">
              <div className="dropdown-header" style={{ flexDirection: 'column', alignItems: 'flex-start', gap: 2 }}>
                <span>{workspace?.name || 'Local Workspace'}</span>
                <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 400 }}>
                  {workspace?.organization || 'LabelGuard Local Workspace'}
                </span>
              </div>
              <button
                type="button"
                className="dropdown-item dropdown-action-row"
                onClick={() => {
                  setProfileOpen(false);
                  navigate('/app/settings');
                }}
              >
                <User size={14} />
                <span>Workspace Profile</span>
              </button>
              <button
                type="button"
                className="dropdown-item dropdown-action-row"
                onClick={() => {
                  setProfileOpen(false);
                  navigate('/app/settings');
                }}
              >
                <Settings size={14} />
                <span>Settings</span>
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
