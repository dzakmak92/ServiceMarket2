/* Speed to lead (go-live W2, migration 100): the small rules behind the
   e-mail confirmation banner, the /verify page and the widget's switch-on
   checklist, kept free of React so node can test them
   (speedToLead.test.mjs). The server decides; these only read its answers. */

/** Whether the signed-in account still has to confirm its address. Admin
 *  accounts never do; only businesses (tradesperson) are asked. */
export function needsEmailVerification(user) {
  if (!user || user.role !== 'tradesperson') return false;
  if (user.is_admin) return false;
  return !user.is_email_verified;
}

/** What POST /api/auth/resend-verification came to:
 *  'sent' | 'already' | 'not_sent' (no mailer, refused) | 'too_many' | 'error'. */
export function resendOutcome(status, data) {
  if (status === 429) return 'too_many';
  if (status !== 200 || !data) return 'error';
  if (data.already_verified) return 'already';
  return data.sent ? 'sent' : 'not_sent';
}

/** The token in a /verify link, or '' (trimmed, plausible characters only). */
export function verifyToken(search) {
  const raw = new URLSearchParams(search || '').get('token') || '';
  const tok = raw.trim();
  return /^[A-Za-z0-9_-]{20,200}$/.test(tok) ? tok : '';
}

/** What the /verify page shows after POST /api/auth/verify-email:
 *  'done' (confirmed now, or already: the link was opened a second time),
 *  'needs_session' (an admin address: sign in with that account first) or
 *  'invalid'. `account` is the refreshed signed-in user, if any: a link that
 *  no longer works for an account that is confirmed is a success, not an
 *  error. */
export function verifyOutcome(status, data, account) {
  if (status === 200 && data && data.verified) return 'done';
  if (status === 403 && data && data.detail && data.detail.code === 'needs_session') return 'needs_session';
  if (account && account.is_email_verified) return 'done';
  return 'invalid';
}

const PRICE_MODES = ['calculator', 'both'];

/** The switch-on checklist for the widget settings page: the confirmed
 *  address always, the licence and confirmed rates only where the widget
 *  shows prices. Each item: {key, done, status?, date?}. */
export function clearanceItems(data) {
  if (!data) return [];
  const c = data.clearance || {};
  const open = new Set(data.clearance_missing || []);
  const items = [{ key: 'email_verified', done: !open.has('email_verified') }];
  if (PRICE_MODES.includes(data.mode || 'calculator')) {
    items.push({ key: 'licence', done: !open.has('licence'), status: c.licence_status || 'missing' });
    items.push({ key: 'rates', done: !open.has('rates'), date: c.rates_confirmed_at || null });
  }
  return items;
}

/** The translation key for the licence line, by its status. */
export function licenceKey(status) {
  if (status === 'verified') return 'w2l_clear_licence';
  if (status === 'pending') return 'w2l_clear_licence_pending';
  if (status === 'rejected') return 'w2l_clear_licence_rejected';
  return 'w2l_clear_licence_missing';
}

/** Whether switching on would be refused for clearance (the server says
 *  `clearance_missing`; a running widget is never refused for it). */
export function clearanceBlocksSwitchOn(data) {
  return !!data && !data.enabled && (data.clearance_missing || []).length > 0;
}

/** "30.12.2026" from an ISO time, or ''. */
export function dateDe(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  const p = (n) => String(n).padStart(2, '0');
  return `${p(d.getDate())}.${p(d.getMonth() + 1)}.${d.getFullYear()}`;
}

/** The admin list's "what is missing" keys, in a fixed order. */
export const FLAG_KEYS = ['email_verified', 'licence', 'rates'];
export function flagLabels(missing) {
  return FLAG_KEYS.filter((k) => (missing || []).includes(k)).map((k) => `w2l_adm_miss_${k}`);
}
