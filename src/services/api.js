const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '');

export class ApiError extends Error {
  constructor(message, status = 500, code = 'API_ERROR', details = null) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

async function request(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (options.body && !(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
    });
  } catch {
    throw new ApiError(
      'Unable to reach the LabelGuard API server. Verify Flask is running.',
      0,
      'NETWORK_ERROR'
    );
  }

  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (!response.ok || payload?.success !== true) {
    const errMsg =
      payload?.error?.message ||
      payload?.message ||
      (response.status === 404
        ? 'API endpoint returned 404. Verify the LabelGuard Flask backend is running on port 5001.'
        : response.ok
          ? 'The LabelGuard API returned an unexpected response.'
          : `Request failed with status ${response.status}`);
    const errCode = payload?.error?.code || 'REQUEST_FAILED';
    throw new ApiError(errMsg, response.status, errCode, payload?.error?.details || null);
  }

  return payload;
}

export async function fetchProtectedBlob(path) {
  const cleanPath = path.startsWith('/api') ? path.slice(4) : path;
  const response = await fetch(`${API_BASE}${cleanPath}`);
  if (!response.ok) {
    throw new ApiError('Unable to download file.', response.status);
  }
  return response.blob();
}

export const api = {
  dashboard: {
    summary: () => request('/dashboard/summary'),
    recentInspections: () => request('/dashboard/recent-inspections'),
    recentActivity: () => request('/dashboard/recent-activity'),
  },
  products: {
    list: (params = {}) => {
      const qs = new URLSearchParams(params).toString();
      return request(`/products${qs ? `?${qs}` : ''}`);
    },
    create: (body) => request('/products', { method: 'POST', body: JSON.stringify(body) }),
    get: (id) => request(`/products/${id}`),
    update: (id, body) =>
      request(`/products/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
    remove: (id) => request(`/products/${id}`, { method: 'DELETE' }),
  },
  inspections: {
    create: (formData) => request('/inspections', { method: 'POST', body: formData }),
    list: (params = {}) => {
      const qs = new URLSearchParams(params).toString();
      return request(`/inspections${qs ? `?${qs}` : ''}`);
    },
    get: (id) => request(`/inspections/${id}`),
    process: (id, body = {}) =>
      request(`/inspections/${id}/process`, {
        method: 'POST',
        body: JSON.stringify(body),
      }),
    cancel: (id) => request(`/inspections/${id}/cancel`, { method: 'POST' }),
    status: (id) => request(`/inspections/${id}/status`),
    results: (id) => request(`/inspections/${id}/results`),
    correctDeclaration: (inspectionId, declarationId, body) =>
      request(`/inspections/${inspectionId}/declarations/${declarationId}`, {
        method: 'PUT',
        body: JSON.stringify(body),
      }),
    recheck: (id) => request(`/inspections/${id}/recheck`, { method: 'POST' }),
    remove: (id) => request(`/inspections/${id}`, { method: 'DELETE' }),
  },
  reports: {
    list: () => request('/reports'),
    generate: (inspectionId) =>
      request(`/reports/inspections/${inspectionId}/generate`, { method: 'POST' }),
    get: (id) => request(`/reports/${id}`),
  },
  analytics: {
    overview: () => request('/analytics/overview'),
    overTime: () => request('/analytics/inspections-over-time'),
    categories: () => request('/analytics/category-distribution'),
    flagged: () => request('/analytics/flagged-declarations'),
    reviewStatus: () => request('/analytics/review-status'),
  },
  settings: {
    get: () => request('/settings'),
    update: (body) => request('/settings', { method: 'PUT', body: JSON.stringify(body) }),
    updateProfile: (body) =>
      request('/settings/profile', { method: 'PUT', body: JSON.stringify(body) }),
  },
};
