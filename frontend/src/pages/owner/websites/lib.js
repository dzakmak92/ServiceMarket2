/* Websites: labels and small helpers for the owner's sites registry and
   minutes log (backend routes/customer_site_routes.py, migration 103).

   German only, like Kampagnen and Mein Katalog: the owner works in German.
   Every number on these screens (allowance, price, billable minutes and the
   amount) comes from the server, which reads the owner catalogue; nothing
   here prices anything. */

export const API = '/api/owner/sites';

export const STATUS = {
  geplant: ['geplant', 't-neutral'],
  in_arbeit: ['in Arbeit', 't-progress'],
  live: ['live', 't-ok'],
  pausiert: ['pausiert', 't-info'],
  beendet: ['beendet', 't-neutral'],
};

export const STATUS_ORDER = ['geplant', 'in_arbeit', 'live', 'pausiert', 'beendet'];

export const HOLDER = { kunde: 'Kunde', servicemarket: 'ServiceMarket', dritte: 'Dritte' };

export const ENTRY_STATE = {
  included: ['inklusive', 't-neutral'],
  billable: ['abrechenbar', 't-info'],
  needs_approval: ['Freigabe fehlt', 't-progress'],
};

const TZ = 'Europe/Vienna';

export function fmtDate(v) {
  if (!v) return '–';
  const x = typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v) ? new Date(`${v}T12:00:00Z`) : new Date(v);
  if (Number.isNaN(+x)) return '–';
  return x.toLocaleDateString('de-AT', { day: '2-digit', month: '2-digit', year: 'numeric', timeZone: TZ });
}

const MONTHS = ['Jänner', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September',
  'Oktober', 'November', 'Dezember'];

/* "2027-01" -> "Jänner 2027" */
export function monthLabel(ym) {
  const m = /^(\d{4})-(\d{2})$/.exec(ym || '');
  if (!m) return ym || '';
  return `${MONTHS[Number(m[2]) - 1]} ${m[1]}`;
}

/* 0 -> "0 Min.", 45 -> "45 Min.", 90 -> "1 Std. 30 Min.", 120 -> "2 Std." */
export function minutesLabel(n) {
  const v = Math.max(0, Math.round(Number(n) || 0));
  const h = Math.floor(v / 60);
  const m = v % 60;
  if (!h) return `${m} Min.`;
  return m ? `${h} Std. ${m} Min.` : `${h} Std.`;
}

/* 20.5 -> "20,50 €"; null -> "–" (no price in the catalogue). */
export function euro(v) {
  if (v == null || Number.isNaN(Number(v))) return '–';
  return `${Number(v).toLocaleString('de-AT', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} €`;
}

/* The minutes choices of an entry: 15-minute steps up to 8 hours. */
export const MINUTE_STEPS = Array.from({ length: 32 }, (_, i) => (i + 1) * 15);

export function siteName(s) {
  return s?.domain || s?.business_name || s?.prospect_name || 'Website';
}

/* Today in Vienna as YYYY-MM-DD, for the date input's default and max. */
export function todayIso(now = new Date()) {
  const p = new Intl.DateTimeFormat('en-CA', { timeZone: TZ, year: 'numeric', month: '2-digit', day: '2-digit' })
    .formatToParts(now);
  const g = (t) => p.find((x) => x.type === t)?.value;
  return `${g('year')}-${g('month')}-${g('day')}`;
}

/* What a month still needs before it can be marked "abgerechnet". The
   running month (Vienna) is billed only after it ended: a billed month takes
   no more entries. */
export function billBlockers(m, today = todayIso()) {
  if (!m || m.billed) return [];
  const out = [];
  if (m.month && m.month >= String(today).slice(0, 7)) out.push('running');
  if (m.problems?.length) out.push('catalogue');
  if (!m.total_minutes) out.push('empty');
  return out;
}

export const BLOCKER_TEXT = {
  running: 'Der laufende Monat wird erst nach seinem Ende abgerechnet',
  catalogue: 'Katalog unvollständig',
  empty: 'Keine Einträge',
};

export function errText(e) {
  const det = e?.response?.data?.detail;
  if (det && typeof det === 'object') {
    if (Array.isArray(det)) return det.map((d) => d.msg?.replace(/^Value error, /, '') || '').filter(Boolean).join(' ') || 'Ungültige Eingabe';
    return det.detail || JSON.stringify(det);
  }
  return det || e?.message || 'Fehler';
}
