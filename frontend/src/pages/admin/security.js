/* Admin two-factor login and the audit trail (W3-ADMINSEC), the rules
   without React so node can test them (security.test.mjs).

   The server: routes/mfa_routes.py (/api/auth/mfa/*), auth.require_admin
   (403 {code: mfa_step_up | mfa_setup_required}), routes/audit_routes.py
   (/api/admin/audit). */

export const MFA_CODES = ['mfa_step_up', 'mfa_setup_required'];

/** The two-factor refusal behind an axios error, or null. */
export function mfaRefusal(err) {
  const d = err?.response?.data?.detail;
  if (err?.response?.status === 403 && d && typeof d === 'object' && MFA_CODES.includes(d.code)) {
    return d.code;
  }
  return null;
}

/** What the admin page must ask before it shows a section:
 *  'error' (the status could not be loaded: nothing is known, so nothing
 *  opens), 'setup' (ADMIN_MFA_REQUIRED and not set up), 'step_up' (set up,
 *  but this session was not confirmed with a code) or null. */
export function adminGate(status) {
  if (status && status.error) return 'error';
  if (!status || !status.available) return null;
  if (status.enabled && !status.session_verified) return 'step_up';
  if (status.required && !status.enabled) return 'setup';
  return null;
}

/** A six-digit code as typed ("123 456", "123-456"): digits only, at most six. */
export function cleanTotp(v) {
  return String(v || '').replace(/\D/g, '').slice(0, 6);
}

/** The login's second step takes an app code or a recovery code
 *  ("ABCDE-FGHJK"): letters upper-cased, spaces dropped. Digits alone are
 *  an app code and cut at six, unless more than six were entered (pasted):
 *  then they are left as typed rather than silently shortened. */
export function cleanLoginCode(v) {
  const s = String(v || '').toUpperCase().replace(/\s+/g, '');
  if (!/^[\d-]*$/.test(s)) return s.slice(0, 20);
  const digits = s.replace(/\D/g, '');
  return digits.length > 6 ? s.slice(0, 20) : digits;
}

/** Which sentence explains why two-factor is not offered: an admin on a
 *  server without migration 106 is told it is not set up there yet. */
export function mfaUnavailableKey(status) {
  return status && status.is_admin && status.server_ready === false ? 'w3a_not_ready' : 'w3a_unavailable';
}

/** Ready to send: six digits, or a recovery code of ten letters/digits. */
export function codeReady(v) {
  const s = String(v || '');
  if (/^\d{6}$/.test(s)) return true;
  return s.replace(/[^A-Z0-9]/gi, '').length === 10 && /[A-Z]/i.test(s);
}

/** The ten recovery codes as a text file to keep. */
export function recoveryText(codes, issued) {
  const head = [
    'ServiceMarket – Wiederherstellungscodes (Admin, Zwei-Faktor)',
    ...(issued ? [`Erstellt: ${issued}`] : []),
    'Jeder Code gilt einmal. Sicher aufbewahren, nicht im selben Gerät wie die App.',
    '',
  ];
  return [...head, ...(codes || []), ''].join('\n');
}

/* ── the audit trail ─────────────────────────────────────────────────── */

export const AUDIT_PAGE = 100;

/** Query parameters for /api/admin/audit from the filter form: empty
 *  values are left out, dates as YYYY-MM-DD. */
export function auditParams(f = {}, offset = 0) {
  const out = {};
  for (const k of ['actor', 'action', 'target_type', 'target_id']) {
    const v = String(f[k] || '').trim();
    if (v) out[k] = v;
  }
  for (const k of ['from', 'to']) {
    const v = String(f[k] || '').trim();
    if (/^\d{4}-\d{2}-\d{2}$/.test(v)) out[k] = v;
  }
  if (offset) out.offset = offset;
  return out;
}

/** The same filters as a query string, for the CSV link. */
export function auditQuery(f = {}) {
  const p = auditParams(f);
  const qs = Object.keys(p).map((k) => `${encodeURIComponent(k)}=${encodeURIComponent(p[k])}`).join('&');
  return qs ? `?${qs}` : '';
}

/** The families of actions ("prospect", "campaign" …) for the filter: an
 *  action family matches every action that starts with it and a dot. */
export function actionFamilies(actions) {
  const seen = new Set();
  (actions || []).forEach((a) => {
    const name = typeof a === 'string' ? a : a?.action;
    if (name && name.includes('.')) seen.add(name.split('.')[0]);
  });
  return [...seen].sort();
}

/** One line for the details column: the ids beside the target, the values
 *  kept, and the names of the fields that were sent without their value. */
export function detailsLine(d) {
  if (!d || typeof d !== 'object') return '';
  const parts = [];
  const pair = (k, v) => `${k}=${Array.isArray(v) ? v.join(',') : (v && typeof v === 'object' ? JSON.stringify(v) : v)}`;
  Object.entries(d.ids || {}).forEach(([k, v]) => parts.push(pair(k, v)));
  const body = d.body || {};
  Object.entries(body).forEach(([k, v]) => { if (!['_sent', '_undeclared'].includes(k)) parts.push(pair(k, v)); });
  Object.entries(d.note || {}).forEach(([k, v]) => { if (k !== '_sent') parts.push(pair(k, v)); });
  Object.entries(d).forEach(([k, v]) => {
    if (!['ids', 'body', 'note', 'query', 'truncated', 'fields', 'target_ids', 'target_ids_count'].includes(k)) {
      parts.push(pair(k, v));
    }
  });
  /* A bulk change: the first ids and how many in all (the full list is in
     the CSV and found by the target filter). */
  if (Array.isArray(d.target_ids) && d.target_ids.length) {
    const total = Number(d.target_ids_count || d.target_ids.length);
    const shown = d.target_ids.slice(0, 3).join(', ');
    parts.push(`→ ${shown}${total > 3 ? ` … (${total})` : ''}`);
  }
  const sent = [...(body._sent || []), ...((d.note || {})._sent || [])];
  if (sent.length) parts.push(`+ ${sent.join(', ')}`);
  return parts.join(' · ');
}

/** A row's time as the admin reads it (Vienna). */
export function auditTime(iso) {
  if (!iso) return '';
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return '';
  return dt.toLocaleString('de-AT', {
    timeZone: 'Europe/Vienna', day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit',
  });
}
