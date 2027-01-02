import axios from 'axios';
import { refusalFrom } from '../utils/planLogic';
import layers from '../lib/layers';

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

/* A file goes out as multipart. With the JSON default above, axios turned a
   FormData into JSON and the server answered "file: Field required"; without
   any type the browser writes the right one, boundary included. */
api.interceptors.request.use((config) => {
  if (typeof FormData !== 'undefined' && config.data instanceof FormData) config.headers.delete('Content-Type');
  return config;
});

/* Silent session refresh. The access cookie lives 60 minutes; the refresh
   cookie keeps the session going (rotated on every use, ended by the server
   after 30 days or when token_version changes). Without this the app threw
   every pro back to the sign-in form once an hour, mid-invoice.

   One refresh is in flight at a time: when a page fires five requests at
   once and all of them 401, they share the same refresh and are retried
   after it, instead of racing five rotations of the same refresh token. */
const NO_REFRESH = ['/api/auth/login', '/api/auth/register', '/api/auth/refresh',
  '/api/auth/logout', '/api/auth/forgot-password', '/api/auth/reset-password',
  '/api/auth/mfa/login', '/api/auth/staff-invite'];
// 401 reasons a fresh access token can cure. "Session ended" (password
// changed, logged out everywhere) and a ban cannot, so those skip the call.
const REFRESHABLE = new Set(['Not authenticated', 'Token expired', 'Invalid token']);

/* The 401s that mean "signed out". Any other reason (a wrong current
   password, a wrong code from the authenticator app) belongs to the form
   that asked, and threw the person out of the app. */
const SESSION_OVER = new Set([...REFRESHABLE, 'Invalid token type', 'User not found', 'Session ended',
  'Session expired', 'Refresh token expired', 'Invalid refresh token', 'No refresh token',
  'Ihr Zugang ist nicht mehr aktiv. Bitte wenden Sie sich an Ihren Betrieb.']);
const sessionOver = (detail) => typeof detail !== 'string' || SESSION_OVER.has(detail);

let refreshPromise = null;
let lastRefreshAt = Date.now();

/* Resolves true when renewed, false when the server refused (401/403: the
   session is over), and null when the refresh itself could not be answered
   (offline, a 5xx). Only a refusal may end the session: clearing a good
   refresh cookie over a dropped connection signed people out on site. */
export function refreshSession() {
  if (!refreshPromise) {
    refreshPromise = api.post('/api/auth/refresh', null, { _isRefresh: true })
      .then(() => { lastRefreshAt = Date.now(); return true; })
      .catch((e) => ([401, 403].includes(e?.response?.status) ? false : null))
      .finally(() => { setTimeout(() => { refreshPromise = null; }, 0); });
  }
  return refreshPromise;
}

export function msSinceRefresh() { return Date.now() - lastRefreshAt; }

/* Typed on this page since it opened? Then the page must not go away. The
   password in the sign-in window does not count. */
let typedOn = null;
if (typeof document !== 'undefined') {
  document.addEventListener('input', (e) => {
    if (!e.target?.closest?.('[data-testid="session-ended"]')) typedOn = window.location.pathname;
  }, true);
}
export const typedHere = () => typedOn === window.location.pathname;

let redirecting = false;
/** To the sign-in page, and back here afterwards. */
export function goToLogin() {
  const path = window.location.pathname;
  layers?.release();
  window.location.assign(`/auth?ended=1&next=${encodeURIComponent(path + window.location.search)}`);
}

/* The login has ended. Where something was typed or was being saved, the
   page stays and components/SessionEnded.jsx asks for the password on top of
   it; it says so with preventDefault(). Everywhere else: the sign-in page. */
function signInAgain(config) {
  if (redirecting || typeof window === 'undefined') return;
  if (window.location.pathname === '/auth') return;
  redirecting = true;
  // The refresh cookie is stale by now; clear both so the sign-in form
  // starts clean instead of bouncing on a dead session.
  api.post('/api/auth/logout', null, { _isRefresh: true }).catch(() => {}).finally(() => {
    setTimeout(() => {
      redirecting = false;
      const saving = String(config?.method || 'get').toLowerCase() !== 'get';
      const keep = saving || typedOn === window.location.pathname;
      const ask = new CustomEvent('sm:session-ended', { cancelable: true });
      if (keep && !window.dispatchEvent(ask)) return;
      goToLogin();
    }, 50);
  });
}

/* A created document moves the trial's "7 von 10": tell the plan state
   (contexts/PlanContext.jsx) to load again, once per burst of saves. */
const CREATES = /^\/api\/(jobs|quotes|invoices|recurring|tax\/(expenses|receipts)|calc\/drafts|estimate\/quote|templates)(\/|$)/;
let planTimer = null;
function notePlanUse(config) {
  const method = String(config?.method || '').toLowerCase();
  if (typeof window === 'undefined' || (method !== 'post' && method !== 'put')) return;
  if (!CREATES.test(String(config?.url || ''))) return;
  clearTimeout(planTimer);
  planTimer = setTimeout(() => window.dispatchEvent(new Event('sm:plan-refresh')), 800);
}

api.interceptors.response.use(
  (response) => { notePlanUse(response?.config); return response; },
  async (error) => {
    const status = error?.response?.status;
    const config = error?.config || {};
    const url = config.url || '';
    /* 402 from the plan gate (backend/services/plan_guard.py): the trial's
       limit, a feature the plan lacks, or an account that is read-only
       after its trial. The app shell's paywall dialog explains it and the
       plan state is fetched again; the caller still gets the error. */
    if (status === 402 && typeof window !== 'undefined') {
      const refusal = refusalFrom(error);
      if (refusal) {
        window.dispatchEvent(new CustomEvent('sm:paywall', { detail: refusal }));
        window.dispatchEvent(new Event('sm:plan-refresh'));
      }
    }
    /* An admin route refused for two-factor (W3-ADMINSEC, auth.require_admin):
       set it up, or confirm this session with a code. The admin page's
       Sicherheit section does both; the Prospector, Kampagnen and the owner
       screens send the admin there. */
    const mfaCode = error?.response?.data?.detail?.code;
    if (status === 403 && (mfaCode === 'mfa_step_up' || mfaCode === 'mfa_setup_required')
        && typeof window !== 'undefined' && !window.location.pathname.startsWith('/admin')) {
      window.location.assign('/admin?tab=security');
      return Promise.reject(error);
    }
    if (status !== 401 || config._isRefresh) return Promise.reject(error);

    const detail = error?.response?.data?.detail;
    const skip = NO_REFRESH.some((u) => url.includes(u));
    if (!skip && !config._retried && REFRESHABLE.has(detail)) {
      const renewed = await refreshSession();
      if (renewed) {
        config._retried = true;
        return api(config);
      }
      // Not refused, just not reachable: keep the session and let the
      // screen show its error instead of signing the pro out.
      if (renewed === null) return Promise.reject(error);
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
    if (!isAuthBootstrap && config.skipAuthRedirect !== true && sessionOver(detail)) {
      error.asksSignIn = true;   // utils/showError: no message on top of that
      signInAgain(config);
    }
    return Promise.reject(error);
  }
);

/* Server messages a person may see, mapped to the interface language.
   The API answers in English for most errors ("This link is no longer
   valid.", "Invalid email or password") and FastAPI's validation answers in
   Pydantic's words ("String should have at least 8 characters"), which is
   what a German tradesperson was shown. Unknown messages pass through. */
let errLang = 'de';
let errStrings = null;
export function setErrorLang(lang, strings) { errLang = lang; errStrings = strings; }
const tr = (key, vars = {}) => {
  const str = (errStrings && errStrings[key]) || key;
  return Object.entries(vars).reduce((acc, [k, v]) => acc.replace(`{${k}}`, v), str);
};

const SERVER_MESSAGES = {
  'This link is no longer valid.': 'pa_err_link_invalid',
  'Dieser Link ist abgelaufen oder wurde bereits verwendet.': 'pa_err_link_invalid',
  'Dieser Link ist nicht mehr gültig.': 'pa_err_link_invalid',
  'Invitation revoked or invalid': 'pa_err_link_invalid',
  /* services/staff_access.py: an employee's access. */
  'Dafür hat Ihr Zugang keine Berechtigung. Bitte wenden Sie sich an Ihren Betrieb.': 'b5st_err_not_allowed',
  'Ihr Zugang ist nicht mehr aktiv. Bitte wenden Sie sich an Ihren Betrieb.': 'b5st_err_ended',
  'Dieser Link ist abgelaufen oder wurde bereits verwendet. Bitte lassen Sie sich von Ihrem Betrieb einen neuen Link schicken.': 'b5st_inv_invalid',
  'Diese E-Mail-Adresse kann nicht verwendet werden. Bitte verwenden Sie eine andere Adresse oder wenden Sie sich an Ihren Betrieb.': 'b5st_inv_email_taken',
  'Diese E-Mail-Adresse kann nicht eingeladen werden. Bitte verwenden Sie eine andere Adresse.': 'b5st_err_email',
  /* repositories/my_work.py and routes/my_work_routes.py: what an employee records. */
  'In dieser Zeit haben Sie schon einen Eintrag.': 'b5wo_err_overlap',
  'In dieser Zeit gibt es schon einen Eintrag dieser Person.': 'b5wo_err_overlap_of',
  'Ihr Betrieb hat das Ende dieser Zeit schon eingetragen.': 'b5wo_err_ended_by_owner',
  'Das Ende muss nach dem Beginn liegen.': 'b5st_err_order',
  'Die Zeit darf nicht in der Zukunft liegen.': 'b5wo_err_future',
  'Ein Eintrag kann höchstens 24 Stunden lang sein.': 'b5wo_err_24h',
  'Zeiten können nur für die letzten 7 Tage eingetragen oder geändert werden.': 'b5wo_err_7days',
  'Einträge können nur 7 Tage lang geändert werden.': 'b5wo_err_7days',
  'Es läuft gerade keine Zeit.': 'b5wo_err_no_clock',
  'Diesen Auftrag gibt es nicht, oder er ist Ihnen nicht zugeteilt.': 'b5st_job_gone',
  'Diesen Eintrag gibt es nicht.': 'b5wo_err_no_entry',
  'Invalid email or password': 'pa_err_login',
  'Email already registered': 'pa_err_email_taken',
  'Too many failed attempts. Try again in 15 minutes.': 'pa_err_too_many',
  'This account has been suspended.': 'pa_err_suspended',
  'The current password is not correct.': 'pa_err_current_pw',
  'The new password must differ from the current one.': 'pa_err_pw_same',
  'You must accept the Terms of Service and Privacy Policy to create an account.': 'pa_err_accept_terms',
  'Not authenticated': 'pa_err_session', 'Session ended': 'pa_err_session',
  'Session expired': 'pa_err_session', 'Token expired': 'pa_err_session',
  'Forbidden': 'pa_err_forbidden', 'Pro access required': 'pa_err_forbidden',
  'Tradesperson account required': 'pa_err_forbidden', 'Not your file': 'pa_err_forbidden',
  'Job not found': 'pa_err_not_found', 'Quote not found': 'pa_err_not_found',
  'Invoice not found': 'pa_err_not_found', 'Customer not found': 'pa_err_not_found',
  'Task not found': 'pa_err_not_found', 'Material not found': 'pa_err_not_found',
  'Document not found': 'pa_err_not_found', 'Payment not found': 'pa_err_not_found',
  'Entry not found': 'pa_err_not_found', 'Expense not found': 'pa_err_not_found',
  'Storage is not configured on this server.': 'pa_err_storage',
  'File storage is not configured': 'pa_err_storage',
  'scheduled_end must be after scheduled_start': 'pa_err_end_before_start',
  'times must fall on a quarter hour': 'pa_err_quarter',
  'Empty file': 'pa_err_empty_file',
  // routes/pm_pg_routes.py CO_ZERO — a Nachtrag of € 0 refused on create/send.
  'Ein Nachtrag braucht einen Betrag über 0 €. Bitte tragen Sie den Nettobetrag ein (z. B. 450,50).': 'job_co_zero',
};

/* A server's default reason phrase is not a message for a person. FastAPI
   answers a missing route with `detail: "Not Found"`, and several screens
   printed that verbatim — a pro clicking "Claim your badge" was shown the
   words "Not Found" and nothing else. */
const GENERIC = new Set([
  'Not Found', 'Internal Server Error', 'Method Not Allowed', 'Bad Request',
  'Unprocessable Entity', 'Unauthorized', 'Service Unavailable', 'Bad Gateway', 'Gateway Timeout',
]);

const known = (d) => SERVER_MESSAGES[d] || (/^[A-Z][a-z -]* not found$/.test(d) ? 'pa_err_not_found' : null)
  || (GENERIC.has(d) ? 'pa_err_unavailable' : null);

/* Some sixty places print `response.data.detail` themselves. They get the
   sentence in the person's language here, so that none shows "Internal
   Server Error" or "Quote not found". Last in the chain: the code above
   compares the server's own words. */
api.interceptors.response.use(undefined, (error) => {
  const data = error?.response?.data;
  const key = typeof data?.detail === 'string' ? known(data.detail.trim()) : null;
  if (key) { data.server_detail = data.detail; data.detail = tr(key); }
  // axios has English sentences of its own; two screens print `e.message`.
  if (error?.isAxiosError && !axios.isCancel(error)) {
    error.message = tr(isOffline(error) ? 'pa_err_network' : 'pa_err_unavailable');
  }
  return Promise.reject(error);
});

/** No answer at all: no connection, or the server cannot be reached. */
export const isOffline = (e) => !e?.response && (e?.code === 'ERR_NETWORK' || e?.code === 'ECONNABORTED'
  || e?.message === 'Network Error' || (typeof navigator !== 'undefined' && navigator.onLine === false));

const has = (loc, word) => (loc || []).some((p) => String(p).toLowerCase().includes(word));

function validationMessage(items) {
  const out = [];
  for (const d of items) {
    const loc = d?.loc || [];
    const type = d?.type || '';
    let msg;
    if (has(loc, 'token')) msg = tr('pa_err_link_invalid');
    else if (has(loc, 'password') && type === 'string_too_short') {
      msg = tr('pa_err_pw_short', { n: d?.ctx?.min_length ?? 8 });
    } else if (has(loc, 'email')) msg = tr('pa_err_email_invalid');
    else if (type === 'missing') msg = tr('pa_err_required');
    else if (type === 'string_too_short') msg = tr('pa_err_too_short');
    else if (type === 'string_too_long') msg = tr('pa_err_too_long', { n: d?.ctx?.max_length ?? '' });
    else msg = tr('pa_err_check_input');
    if (!out.includes(msg)) out.push(msg);
  }
  return out.join(' ');
}

// Format API error detail (handles string or array)
export function formatError(e) {
  /* A write into a locked bookkeeping period (409 period_locked, W3-BOOKS):
     the server's sentence is German; other languages get their own. */
  const body = e?.response?.data;
  if (body?.code === 'period_locked' && errLang !== 'de' && errStrings?.w3b_err_period_locked) {
    return tr('w3b_err_period_locked', { period: body.period || '' });
  }
  const detail = body?.detail;
  if (!detail) {
    if (e?.response) return tr('pa_err_generic');
    if (e?.name === 'NotKeptError') return tr('b5wo_not_kept');
    if (isOffline(e)) return tr('pa_err_network');
    /* axios writes its own messages in English ("timeout of 0ms exceeded"). */
    return !e?.isAxiosError && e?.message ? e.message : tr('pa_err_generic');
  }
  if (typeof detail === 'string') {
    const key = known(detail.trim());
    return key ? tr(key) : detail;
  }
  if (Array.isArray(detail)) return validationMessage(detail);
  /* A structured refusal ({code, message, …}, e.g. job_already_invoiced)
     carries its sentence in `message`; String() made it "[object Object]". */
  if (typeof detail === 'object' && typeof detail.message === 'string') return detail.message;
  return String(detail);
}

/* For the screens that print the server's reason or their own fallback:
   the reason goes through the same translation as formatError, and a
   validation list no longer reaches React as an array of objects. */
export function errorText(e, fallback) {
  return e?.response?.data?.detail || isOffline(e) ? formatError(e) : fallback;
}

/** A refused save (422) by field: { email: 'Bitte …' }, in the person's
    language. Empty when the server named no field. */
export function fieldErrors(e) {
  const list = e?.response?.data?.detail;
  const out = {};
  if (Array.isArray(list)) {
    for (const d of list) {
      const name = [...(d?.loc || [])].reverse().find((x) => typeof x === 'string' && x !== 'body');
      if (name && !out[name]) out[name] = validationMessage([d]);
    }
  }
  return out;
}

export default api;
