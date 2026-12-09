const API_BASE = '/api';

export function getPlayerToken() {
  return localStorage.getItem('fb_player_token') || '';
}

export function setPlayerToken(token) {
  if (token) {
    localStorage.setItem('fb_player_token', token);
  } else {
    localStorage.removeItem('fb_player_token');
  }
}

export function getAdminToken() {
  return localStorage.getItem('fb_admin_token') || '';
}

export function setAdminToken(token) {
  if (token) {
    localStorage.setItem('fb_admin_token', token);
  } else {
    localStorage.removeItem('fb_admin_token');
  }
}

export async function apiFetch(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (!(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }

  if (options.auth === 'player') {
    const token = getPlayerToken();
    if (token) headers['X-Player-Token'] = token;
  } else if (options.auth === 'admin') {
    const token = getAdminToken();
    if (token) headers['Authorization'] = `Token ${token}`;
  } else if (options.auth === 'optional-player') {
    const token = getPlayerToken();
    if (token) headers['X-Player-Token'] = token;
  }

  const response = await fetch(`${API_BASE}${path}`, {
    method: options.method || 'GET',
    body: options.body,
    headers,
  });

  const contentType = response.headers.get('content-type') || '';
  const data = contentType.includes('application/json')
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const message =
      (data && (data.detail || data.error || data.message || Object.values(data).flat?.()?.[0])) ||
      `Request failed (${response.status})`;
    const error = new Error(typeof message === 'string' ? message : `Request failed (${response.status})`);
    error.status = response.status;
    error.data = data;
    throw error;
  }

  return data;
}

export async function downloadAdminCsv(path, filename) {
  const token = getAdminToken();
  const response = await fetch(`${API_BASE}${path}`, {
    headers: token ? { Authorization: `Token ${token}` } : {},
  });
  if (!response.ok) {
    throw new Error('Failed to export CSV');
  }
  const blob = await response.blob();
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}
