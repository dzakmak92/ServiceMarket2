import axios from 'axios';

// On Vercel the API is same-origin under /api, so the base must be ''. A
// plain `||` would treat '' as falsy and fall back to localhost, which is
// exactly the bug that only shows up once deployed.
const RAW_BASE = process.env.REACT_APP_BACKEND_URL;
const API_BASE = RAW_BASE !== undefined && RAW_BASE !== null
  ? RAW_BASE
  : (process.env.NODE_ENV === 'production' ? '' : 'http://localhost:8001');

/* Exported, because several pages build download and preview URLs by hand
   and were reading `process.env.REACT_APP_BACKEND_URL` directly. There is no
   .env in this repo, so that is `undefined`, and every one of those hrefs
   came out as the literal string "undefined/api/..." — about ten dead
   controls, including the invoice preview, which rendered a blank pane. The
   resolution above is the one that has to be used. */
export const apiBase = API_BASE;

const api = axios.create({
  baseURL: API_BASE,
  withCredentials: true,
  headers: { 'Content-Type': 'application/json' },
});

/* Silent session refresh. The access cookie lives 60 minutes; the refresh
   cookie keeps the session going (rotated on every use, ended by the server
   after 30 days or when token_version changes). Without this the app threw
   every pro back to the sign-in form once an hour, mid-invoice.

   One refresh is in flight at a time: when a page fires five requests at
   once and all of them 401, they share the same refresh and are retried
   after it, instead of racing five rotations of the same refresh token. */
const NO_REFRESH = ['/api/auth/login', '/api/auth/register', '/api/auth/refresh',
  '/api/auth/logout', '/api/auth/forgot-password', '/api/auth/reset-password'];
// 401 reasons a fresh access token can cure. "Session ended" (password
// changed, logged out everywhere) and a ban cannot, so those skip the call.
const REFRESHABLE = new Set(['Not authenticated', 'Token expired', 'Invalid token']);

let refreshPromise = null;
let lastRefreshAt = Date.now();

export function refreshSession() {
  if (!refreshPromise) {
    refreshPromise = api.post('/api/auth/refresh', null, { _isRefresh: true })
      .then(() => { lastRefreshAt = Date.now(); return true; })
      .catch(() => false)
      .finally(() => { setTimeout(() => { refreshPromise = null; }, 0); });
  }
  return refreshPromise;
}

export function msSinceRefresh() { return Date.now() - lastRefreshAt; }

let redirecting = false;
function redirectToLogin() {
  if (redirecting || typeof window === 'undefined') return;
  const path = window.location.pathname;
  if (path === '/auth') return;
  redirecting = true;
  // The refresh cookie is stale by now; clear both so the sign-in form
  // starts clean instead of bouncing on a dead session.
  api.post('/api/auth/logout', null, { _isRefresh: true }).catch(() => {}).finally(() => {
    setTimeout(() => {
      redirecting = false;
      window.location.assign(`/auth?next=${encodeURIComponent(path + window.location.search)}`);
    }, 50);
  });
}

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const status = error?.response?.status;
    const config = error?.config || {};
    const url = config.url || '';
    if (status !== 401 || config._isRefresh) return Promise.reject(error);

    const detail = error?.response?.data?.detail;
    const skip = NO_REFRESH.some((u) => url.includes(u));
    if (!skip && !config._retried && REFRESHABLE.has(detail)) {
      if (await refreshSession()) {
        config._retried = true;
        return api(config);
      }
    }

    /* Some calls are best-effort mirrors that a logged-out visitor is
       expected to fail: the cookie banner writes its choice to localStorage
       and then tries to mirror it to the server for the GDPR audit trail.
       That POST 401s for anonymous visitors, and redirecting on it threw
       every logged-out visitor onto the sign-in form, from the privacy
       policy, forgot-password, and the payment, quote and accountant links
       sent to people who have no account at all. The /auth/me bootstrap is
       left to the AuthContext for the same reason. */
    const isAuthBootstrap = url.includes('/api/auth/me') || skip;
    if (!isAuthBootstrap && config.skipAuthRedirect !== true) redirectToLogin();
    return Promise.reject(error);
  }
);

// Format API error detail (handles string or array)
/* A server's default reason phrase is not a message for a person. FastAPI
   answers a missing route with `detail: "Not Found"`, and several screens
   printed that verbatim — a pro clicking "Claim your badge" was shown the
   words "Not Found" and nothing else. */
const GENERIC = new Set([
  'Not Found', 'Internal Server Error', 'Method Not Allowed', 'Bad Request',
  'Unprocessable Entity', 'Forbidden', 'Unauthorized', 'Service Unavailable',
]);

export function formatError(e) {
  const detail = e?.response?.data?.detail;
  if (!detail) return e?.message || 'Something went wrong. Please try again.';
  if (typeof detail === 'string') {
    return GENERIC.has(detail.trim())
      ? 'This is not available right now. Please try again later.'
      : detail;
  }
  if (Array.isArray(detail)) return detail.map(d => d?.msg || String(d)).filter(Boolean).join(' ');
  return String(detail);
}

export default api;
