/* Admin → Fehler: the small rules of the error list, free of React so node
   can test them (errorsView.test.mjs). The data comes from
   GET /api/admin/errors (backend/routes/error_routes.py). */

export const STATES = ['open', 'muted', 'resolved', 'all'];
export const SOURCES = ['all', 'backend', 'frontend'];

/** The actions a group offers in its state, in display order. */
export function actionsFor(item) {
  const state = item?.state || 'open';
  if (state === 'muted') return ['unmute'];
  if (state === 'resolved') return ['reopen', 'mute'];
  return ['resolve', 'mute'];
}

/** The tag tone of a state. */
export function stateTone(state) {
  return { open: 'bad', muted: 'muted', resolved: 'ok' }[state] || 'neutral';
}

/** "30.12.2026, 14:02" in Vienna time, or '' for nothing. */
export function fmtSeen(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  const parts = new Intl.DateTimeFormat('de-AT', {
    timeZone: 'Europe/Vienna', day: '2-digit', month: '2-digit', year: 'numeric',
    hour: '2-digit', minute: '2-digit', hour12: false,
  }).formatToParts(d);
  const v = (type) => parts.find((p) => p.type === type)?.value || '';
  return `${v('day')}.${v('month')}.${v('year')}, ${v('hour')}:${v('minute')}`;
}

/** "1.234" for counts. */
export function fmtCount(n) {
  const v = Math.max(0, Math.round(Number(n) || 0));
  return String(v).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
}

/** The query for a filter and page. */
export function listParams({ state = 'open', source = 'all', page = 1, perPage = 25 } = {}) {
  const p = { state: STATES.includes(state) ? state : 'open', limit: perPage, offset: Math.max(0, (page - 1) * perPage) };
  if (source && source !== 'all') p.source = source;
  return p;
}

/** The body of "delete every group in this view". */
export function bulkDeleteBody({ state = 'open', source = 'all' } = {}) {
  const b = { state: STATES.includes(state) ? state : 'open' };
  if (source && source !== 'all' && SOURCES.includes(source)) b.source = source;
  return b;
}
