import axios from 'axios';

export const TOKEN_KEY = 'sims_token';

export const api = axios.create({ baseURL: '/api/v1', timeout: 20000 });

api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

let onUnauthorized = () => {};
export function setUnauthorizedHandler(handler) {
  onUnauthorized = handler;
}

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const isLogin = error.config?.url?.endsWith('/auth/login');
    if (error.response?.status === 401 && !isLogin) onUnauthorized();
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
