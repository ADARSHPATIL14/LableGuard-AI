import { useState, useCallback, useMemo, useEffect } from 'react';
import { api } from '../services/api';
import { AppContext } from './useApp';

const DEFAULT_WORKSPACE = {
  name: 'Adarsh Patil',
  email: 'workspace@labelguard.local',
  accountType: 'Inspector',
  organization: 'LabelGuard Local Workspace',
};

const DEFAULT_SETTINGS = {
  language: 'English (India)',
  emailAlerts: true,
  reviewReminders: true,
  weeklyDigest: false,
  compactTables: false,
  retainSessionPreviews: true,
};

export function AppProvider({ children }) {
  const [workspace, setWorkspace] = useState(DEFAULT_WORKSPACE);
  const [pendingUploadJob, setPendingUploadJob] = useState(null);
  const [globalSearch, setGlobalSearch] = useState('');
  const [toasts, setToasts] = useState([]);
  const [settings, setSettings] = useState(DEFAULT_SETTINGS);
  const [recentActivities, setRecentActivities] = useState([]);

  useEffect(() => () => {
    for (const preview of pendingUploadJob?.previewImages || []) {
      URL.revokeObjectURL(preview.previewUrl);
    }
  }, [pendingUploadJob]);

  const addToast = useCallback((message, tone = 'default') => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    setToasts((prev) => [...prev, { id, message, tone }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((item) => item.id !== id));
    }, 4200);
  }, []);

  const dismissToast = useCallback((id) => {
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const refreshActivities = useCallback(async () => {
    try {
      const res = await api.dashboard.recentActivity();
      setRecentActivities(res.data?.activities || []);
    } catch {
      // ignore background activity fetch failures when API is offline
    }
  }, []);

  useEffect(() => {
    let active = true;
    async function loadWorkspace() {
      try {
        const [settingsRes, activityRes] = await Promise.allSettled([
          api.settings.get(),
          api.dashboard.recentActivity(),
        ]);
        if (!active) return;
        if (settingsRes.status === 'fulfilled') {
          if (settingsRes.value.data?.workspace) setWorkspace(settingsRes.value.data.workspace);
          if (settingsRes.value.data?.settings) setSettings(settingsRes.value.data.settings);
        }
        if (activityRes.status === 'fulfilled') {
          setRecentActivities(activityRes.value.data?.activities || []);
        }
      } catch {
        // Retain default workspace display values if backend is unavailable
      }
    }
    loadWorkspace();
    return () => {
      active = false;
    };
  }, []);

  const updateProfile = useCallback(
    async (profilePayload) => {
      const res = await api.settings.updateProfile(profilePayload);
      setWorkspace(res.data.workspace);
      addToast('Workspace profile saved.');
      return res.data.workspace;
    },
    [addToast]
  );

  const saveSettings = useCallback(
    async (nextSettings) => {
      const res = await api.settings.update(nextSettings);
      setSettings(res.data.settings);
      addToast('Preferences saved.');
      return res.data.settings;
    },
    [addToast]
  );

  const value = useMemo(
    () => ({
      user: workspace,
      workspace,
      pendingUploadJob,
      setPendingUploadJob,
      globalSearch,
      setGlobalSearch,
      toasts,
      settings,
      activities: recentActivities,
      refreshActivities,
      addToast,
      dismissToast,
      updateProfile,
      saveSettings,
    }),
    [
      workspace,
      pendingUploadJob,
      globalSearch,
      toasts,
      settings,
      recentActivities,
      refreshActivities,
      addToast,
      dismissToast,
      updateProfile,
      saveSettings,
    ]
  );

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}
