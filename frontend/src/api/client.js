import axios from 'axios';

export const TOKEN_KEY = 'salesync_token';

// Locally (Docker or `npm run dev`) the API is on the same origin under /api.
// In production on Netlify, VITE_API_URL points to the backend, e.g. https://salesync-api.onrender.com
const API_ORIGIN = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '');

// A free-tier backend can take up to a minute to wake from sleep, so allow for it.
export const api = axios.create({ baseURL: `${API_ORIGIN}/api/v1`, timeout: 75000 });

api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

let onUnauthorized = () => {};
export function setUnauthorizedHandler(handler) {
  onUnauthorized = handler;
}

let onExpired = () => {};
export function setExpiredHandler(handler) {
  onExpired = handler;
}

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const isLogin = error.config?.url?.endsWith('/auth/login');
    if (error.response?.status === 410 && error.response.data?.code === 'app_expired') onExpired();
    else if (error.response?.status === 401 && !isLogin) onUnauthorized();
    return Promise.reject(error);
  },
);

/** Turn any API error into one readable sentence. */
export function errorMessage(error, fallback = 'Something went wrong.') {
  const data = error?.response?.data;
  if (data?.code === 'validation_error' && Array.isArray(data.details)) {
    return data.details.map((d) => (d.field ? `${d.field}: ${d.message}` : d.message)).join('; ');
  }
  if (data?.message) return data.message;
  if (error?.code === 'ECONNABORTED') return 'The server took too long to respond.';
  if (error && !error.response) return 'Cannot reach the server. Check that the backend is running.';
  return fallback;
}

/** GET helper for React Query: returns response.data. */
export const fetcher = (url, params) => api.get(url, { params }).then((r) => r.data);
