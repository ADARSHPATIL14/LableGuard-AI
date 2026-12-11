import { useState } from 'react';
import { Save } from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { ACCOUNT_TYPES } from '../data/mockData';
import { useApp } from '../context/useApp';

export function Settings() {
  const { workspace, updateProfile, settings, saveSettings, addToast } = useApp();

  const [nameDraft, setName] = useState(null);
  const [emailDraft, setEmail] = useState(null);
  const [accountTypeDraft, setAccountType] = useState(null);
  const [organizationDraft, setOrganization] = useState(null);
  const [savingProfile, setSavingProfile] = useState(false);
  const name = nameDraft ?? workspace?.name ?? '';
  const email = emailDraft ?? workspace?.email ?? '';
  const accountType = accountTypeDraft ?? workspace?.accountType ?? 'Inspector';
  const organization = organizationDraft ?? workspace?.organization ?? '';

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      await updateProfile({
        full_name: name,
        email,
        account_type: accountType,
        organization_name: organization,
      });
      setName(null);
      setEmail(null);
      setAccountType(null);
      setOrganization(null);
    } catch (err) {
      addToast(err.message || 'Unable to update workspace profile.');
    } finally {
      setSavingProfile(false);
    }
  };

  const handleToggle = async (key) => {
    const next = { ...settings, [key]: !settings[key] };
    try {
      await saveSettings(next);
    } catch (err) {
      addToast(err.message || 'Unable to save preference.');
    }
  };

  const handleLanguageChange = async (lang) => {
    const next = { ...settings, language: lang };
    try {
      await saveSettings(next);
    } catch (err) {
      addToast(err.message || 'Unable to update language.');
    }
  };

  return (
    <DashboardLayout title="Settings">
      <div className="page-header">
        <div>
          <h2 className="page-title">Settings</h2>
          <p className="page-subtitle">
            Manage your local workspace profile and inspection preferences.
          </p>
        </div>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: 20, maxWidth: 860 }}>
        {/* Workspace Profile & Information */}
        <form className="card" onSubmit={handleSaveProfile}>
          <div className="card-header">
            <div>
              <h3 className="section-heading">Workspace Profile &amp; Information</h3>
              <p className="section-subheading">Changes are persisted to your local workspace database</p>
            </div>
          </div>
          <div className="card-body">
            <div className="form-grid">
              <div className="form-field">
                <label htmlFor="settings-name" className="form-label">
                  Inspector / Workspace Name
                </label>
                <input
                  id="settings-name"
                  type="text"
                  className="input"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                />
              </div>

              <div className="form-field">
                <label htmlFor="settings-email" className="form-label">
                  Contact Email
                </label>
                <input
                  id="settings-email"
                  type="email"
                  className="input"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>

              <div className="form-field">
                <label htmlFor="settings-role" className="form-label">
                  Workspace Role
                </label>
                <select
                  id="settings-role"
                  className="select"
                  value={accountType}
                  onChange={(e) => setAccountType(e.target.value)}
                >
                  {ACCOUNT_TYPES.map((type) => (
                    <option key={type} value={type}>
                      {type}
                    </option>
                  ))}
                </select>
              </div>

              <div className="form-field">
                <label htmlFor="settings-org" className="form-label">
                  Organization
                </label>
                <input
                  id="settings-org"
                  type="text"
                  className="input"
                  value={organization}
                  onChange={(e) => setOrganization(e.target.value)}
                />
              </div>
            </div>

            <div style={{ marginTop: 16, display: 'flex', justifyContent: 'flex-end' }}>
              <button type="submit" className="btn btn-primary" disabled={savingProfile}>
                <Save size={15} />
                {savingProfile ? 'Saving...' : 'Save Workspace Profile'}
              </button>
            </div>
          </div>
        </form>

        {/* Language & Appearance */}
        <div className="card">
          <div className="card-header">
            <h3 className="section-heading">Language &amp; Appearance</h3>
          </div>
          <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <div className="form-grid">
              <div className="form-field">
                <label htmlFor="settings-lang" className="form-label">
                  Preferred Language
                </label>
                <select
                  id="settings-lang"
                  className="select"
                  value={settings.language}
                  onChange={(e) => handleLanguageChange(e.target.value)}
                >
                  <option value="English (India)">English (India)</option>
                  <option value="English (US)">English (US)</option>
                </select>
              </div>

              <div className="form-field">
                <span className="form-label">Workspace Theme</span>
                <div
                  style={{
                    height: 38,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    padding: '0 12px',
                    border: '1px solid var(--border-subtle)',
                    borderRadius: 'var(--radius-sm)',
                    backgroundColor: 'var(--bg-canvas)',
                    fontSize: '0.8125rem',
                  }}
                >
                  <span>Light Neutral (Enterprise Standard)</span>
                  <span style={{ color: 'var(--text-muted)' }}>Active</span>
                </div>
              </div>
            </div>

            <label style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', cursor: 'pointer' }}>
              <div>
                <div style={{ fontWeight: 500 }}>Compact inspection tables</div>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                  Show tighter row padding across dashboard and history views
                </div>
              </div>
              <input
                type="checkbox"
                checked={Boolean(settings.compactTables)}
                onChange={() => handleToggle('compactTables')}
              />
            </label>
          </div>
        </div>

        {/* Notification & Storage Preferences */}
        <div className="card">
          <div className="card-header">
            <h3 className="section-heading">Notifications &amp; Storage Preferences</h3>
          </div>
          <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            {[
              {
                key: 'emailAlerts',
                title: 'Inspection summary alerts',
                desc: 'Track completed inspections in workspace activity',
              },
              {
                key: 'reviewReminders',
                title: 'Manual review reminders',
                desc: 'Highlight declarations marked Needs Manual Review inside results',
              },
              {
                key: 'retainSessionPreviews',
                title: 'Retain uploaded evidence thumbnails',
                desc: 'Keep uploaded packaging images attached to inspection records',
              },
            ].map((item) => (
              <label
                key={item.key}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 16,
                  cursor: 'pointer',
                }}
              >
                <div>
                  <div style={{ fontWeight: 500 }}>{item.title}</div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{item.desc}</div>
                </div>
                <input
                  type="checkbox"
                  checked={Boolean(settings[item.key])}
                  onChange={() => handleToggle(item.key)}
                />
              </label>
            ))}
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
