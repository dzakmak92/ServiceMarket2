/* Own error reporting (go-live wave 2, W2-ERRORS): render crashes caught by
   the ErrorBoundary, uncaught errors and unhandled promise rejections go to
   POST /api/client-errors as a small report. The server scrubs and groups
   them (backend/services/error_log.py); the owner reads them in Admin →
   Fehler. No outside service.

   Kept free of React and of the axios client (whose interceptors refresh
   the session and redirect on 401) so node can test it
   (errorReport.test.mjs) and a report can never start a refresh loop.

   Limits, so a broken page cannot become a report storm: the same error
   once per page load, at most MAX_PER_PAGE reports per page load, and
   chunk-load errors (an open tab asking for files of a build that is gone
   after a deploy) never reported on first sight: the page reloads once
   (the same session flag App.js's lazy pages use); if the new build fails
   too, that is reported once per session. */

export const ENDPOINT = '/api/client-errors';
export const MAX_PER_PAGE = 5;
export const CHUNK_FLAG = 'sm_chunk_reload';
export const CHUNK_REPORTED = 'sm_chunk_reported';

const LIMITS = { type: 120, message: 1000, stack: 4000, route: 300 };

/** True for the errors a deploy causes in a tab still running the old build. */
export function isChunkError(err) {
  if (!err) return false;
  const name = String(err.name || '');
  const msg = String(err.message || err || '');
  return name === 'ChunkLoadError'
    || /Loading (CSS )?chunk [\w-]+ failed/i.test(msg)
    || /Failed to fetch dynamically imported module/i.test(msg)
    || /error loading dynamically imported module/i.test(msg)
    || /Importing a module script failed/i.test(msg);
}

/** The path without query or fragment: those can carry tokens and e-mails. */
export function cleanRoute(pathname) {
  return String(pathname || '/').split(/[?#]/)[0].slice(0, LIMITS.route) || '/';
}

/** Strip query strings and fragments out of URLs in a stack or message. */
export function cleanText(text, limit) {
  return String(text ?? '')
    .replace(/(https?:\/\/[^\s?#)]*)[?#][^\s:)]*/g, '$1')
    .slice(0, limit);
}

/** A rejection value that is not an Error, described by its shape, never
    by its contents (an object can hold a whole customer record). */
export function describeValue(v) {
  if (v === null || v === undefined) return `Non-Error ${String(v)}`;
  if (typeof v === 'object') {
    if (typeof v.message === 'string' && v.message) return v.message;
    const status = v.response && Number(v.response.status);
    if (status) return `HTTP ${status}`;
    let keys = '';
    try { keys = Object.keys(v).slice(0, 8).join(', '); } catch { keys = ''; }
    return `Non-Error ${Array.isArray(v) ? 'array' : 'object'}${keys ? ` with keys: ${keys}` : ''}`;
  }
  return `Non-Error ${typeof v}`;
}

/** The report for one error: { kind, type, message, stack, route }. */
export function buildReport(err, { kind = 'error', route = '/', componentStack } = {}) {
  const e = err instanceof Error ? err : null;
  let message;
  if (e) message = e.message;
  else if (typeof err === 'string') message = err;
  else message = describeValue(err);
  const stack = (e && e.stack) || (componentStack ? String(componentStack) : '');
  return {
    kind,
    type: String((e && e.name) || (kind === 'rejection' ? 'UnhandledRejection' : 'Error')).slice(0, LIMITS.type),
    message: cleanText(message, LIMITS.message),
    stack: cleanText(stack, LIMITS.stack),
    route: cleanRoute(route),
  };
}

/** A key for "the same error on this page". */
export function reportKey(report) {
  return `${report.kind}|${report.type}|${report.message}|${report.route}`;
}

/** The page-load gate: the same error once, at most `max` in all. */
export function makeGate(max = MAX_PER_PAGE) {
  const seen = new Set();
  return (report) => {
    const key = reportKey(report);
    if (seen.has(key) || seen.size >= max) return false;
    seen.add(key);
    return true;
  };
}

function session(storage) {
  try { return storage || (typeof sessionStorage !== 'undefined' ? sessionStorage : null); } catch { return null; }
}

/** What to do with a chunk-load error: 'reload' once (if online), then
    'report' once per session, then 'ignore'. */
export function chunkDecision({ storage, online = true } = {}) {
  const s = session(storage);
  if (!s) return 'report';
  try {
    if (!s.getItem(CHUNK_FLAG) && online) {
      s.setItem(CHUNK_FLAG, '1');
      return 'reload';
    }
    if (s.getItem(CHUNK_REPORTED)) return 'ignore';
    s.setItem(CHUNK_REPORTED, '1');
    return 'report';
  } catch {
    return 'report';
  }
}

let gate = makeGate();
let base = '';

function send(report) {
  if (!gate(report)) return;
  try {
    const body = JSON.stringify(report);
    if (typeof fetch === 'function') {
      fetch(`${base}${ENDPOINT}`, {
        method: 'POST',
        credentials: 'include',
        keepalive: true,
        headers: { 'Content-Type': 'application/json' },
        body,
      }).catch(() => {});
    }
  } catch { /* a report must never throw */ }
}

function currentRoute() {
  try { return window.location.pathname; } catch { return '/'; }
}

/** Report one error. kind: 'boundary' | 'error' | 'rejection'. Never throws. */
export function reportError(err, opts = {}) {
  try {
    if (isChunkError(err)) {
      const what = chunkDecision({ online: typeof navigator === 'undefined' || navigator.onLine !== false });
      if (what === 'reload') { window.location.reload(); return; }
      if (what === 'ignore') return;
      send(buildReport(err, { ...opts, kind: 'chunk', route: currentRoute() }));
      return;
    }
    send(buildReport(err, { ...opts, route: opts.route || currentRoute() }));
  } catch { /* never */ }
}

/** Once, at start-up: window `error` and `unhandledrejection` handlers.
    apiBase: the API origin ('' when same-origin). */
export function installErrorReporting(apiBase = '') {
  if (typeof window === 'undefined' || window.__smErrorReporting) return;
  window.__smErrorReporting = true;
  base = apiBase || '';
  gate = makeGate();
  window.addEventListener('error', (ev) => {
    // A failed <script>/<img> load fires `error` without an Error object.
    if (!ev || (!ev.error && !ev.message)) return;
    reportError(ev.error || ev.message, { kind: 'error' });
  });
  window.addEventListener('unhandledrejection', (ev) => {
    reportError(ev ? ev.reason : null, { kind: 'rejection' });
  });
}
