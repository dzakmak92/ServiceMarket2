/* The arithmetic behind the Anfragen inbox: which badge a lead carries,
   how old it reads, which day group it sits in, what the price box says,
   and the calculator draft "Kalkulieren" opens.

   Kept free of React so `anfragenLogic.test.mjs` runs it under plain node.
   Dates are local: an enquiry that came in at 23:50 in Linz came in today. */

/** Fired on window whenever a lead was opened, declined or merged, so the
 *  sidebar badge and the phone banner count again without waiting. */
export const LEADS_EVENT = 'sm:leads-changed';

/* 'spam': filed as spam by hand, or on arrival because the same sender is
   already spam at this business; undone from there. */
export const FILTERS = ['new', 'open', 'declined', 'spam'];
export const filterOf = (v) => (FILTERS.includes(v) ? v : 'open');

/* jobs.source, as the database allows it (repositories/jobs.py). Anything
   else reads as "Manuell erfasst" rather than as a raw key. */
const SOURCES = ['manual', 'myhammer', 'phone', 'whatsapp', 'email', 'walk_in', 'referral', 'repeat', 'web'];

/**
 * The badge of a lead: its translation key and tone.
 * A website lead from the calculator is "Website-Rechner", one from the
 * widget's plain contact form "Kontaktformular" (no price); a lead typed in
 * with source "web" stays "Website".
 */
export function sourceBadge(lead) {
  if (lead?.via_calculator) return { key: 'anf_src_calc', tone: 'info' };
  if (lead?.via_contact_form) return { key: 'w1c_src_contact', tone: 'info' };
  const s = SOURCES.includes(lead?.source) ? lead.source : 'manual';
  const tone = s === 'myhammer' ? 'warn' : s === 'web' ? 'info' : 'muted';
  return { key: `source_${s}`, tone };
}

/* ── Paging ──────────────────────────────────────────────────────────
   The list is read PAGE rows at a time ("Weitere laden"), up to the API's
   200 per request. */
export const PAGE = 50;
export const MAX_PAGE = 200;

/** The next page appended to the rows on hand. A lead that came in between
 *  two reads shifts the offsets, so a row may come twice: kept once, where
 *  it first stood. */
export function appendPage(rows, page) {
  const seen = new Set((rows || []).map((l) => l.id));
  return [...(rows || []), ...(page || []).filter((l) => l && !seen.has(l.id) && seen.add(l.id))];
}

/** Whether "Weitere laden" is offered: fewer rows on hand than the total. */
export const hasMore = (rows, total) => (rows || []).length < (Number(total) || 0);

/** How many rows a fresh read of the list asks for: at least a page, and as
 *  many as were on hand, so a reload after a change keeps what was opened. */
export const reloadSize = (onHand) => Math.min(MAX_PAGE, Math.max(PAGE, Number(onHand) || 0));

/* ── Neu / gesehen ─────────────────────────────────────────────────────
   An enquiry loses its "neu" only when the Betrieb opened it on purpose:
   a click or tap on its row, a deep link, the notification. The first row
   a desk opens on its own, so the right half is not empty, stays new. */
export const AUTO_OPENED = 'anfAutoOpened';

/** Whether opening this Akte marks the lead seen. `navState` is the
 *  router's location.state of the visit. */
export function marksSeen(lead, navState) {
  return !!(lead && lead.is_new && !(navState && navState[AUTO_OPENED]));
}

/** When the enquiry came in: captured, else created. */
export const receivedAt = (lead) => lead?.lead_captured_at || lead?.created_at || null;

const startOfDay = (v) => {
  const d = new Date(v);
  return new Date(d.getFullYear(), d.getMonth(), d.getDate());
};
const DAY = 86400000;

/**
 * How old an enquiry is, as a key and a number for the caller to word:
 *   now (under a minute) · min · h · yesterday · d (2–13 days) · date
 * `date` carries the Date itself; the page formats it in its locale.
 */
export function ageOf(iso, now = new Date()) {
  if (!iso) return null;
  const at = new Date(iso);
  if (Number.isNaN(at.getTime())) return null;
  const ms = now.getTime() - at.getTime();
  if (ms < 60000) return { k: 'now', n: 0 };
  if (ms < 3600000) return { k: 'min', n: Math.floor(ms / 60000) };
  const days = Math.round((startOfDay(now) - startOfDay(at)) / DAY);
  if (days <= 0) return { k: 'h', n: Math.max(1, Math.floor(ms / 3600000)) };
  if (days === 1) return { k: 'yesterday', n: 1 };
  if (days < 14) return { k: 'd', n: days };
  return { k: 'date', n: days, date: at };
}

/**
 * The list in day groups, newest first inside each:
 *   today · yesterday · week (the six days before) · older
 * Empty groups are left out. Leads without a date go to "older".
 */
export function groupLeads(leads, now = new Date()) {
  const today = startOfDay(now).getTime();
  const order = ['today', 'yesterday', 'week', 'older'];
  const out = Object.fromEntries(order.map((k) => [k, []]));
  (leads || []).forEach((l) => {
    const at = receivedAt(l);
    const d = at ? startOfDay(at).getTime() : NaN;
    let k = 'older';
    if (!Number.isNaN(d)) {
      const days = Math.round((today - d) / DAY);
      k = days <= 0 ? 'today' : days === 1 ? 'yesterday' : days < 7 ? 'week' : 'older';
    }
    out[k].push(l);
  });
  const t = (l) => new Date(receivedAt(l) || 0).getTime() || 0;
  return order.filter((k) => out[k].length)
    .map((k) => ({ key: k, rows: out[k].sort((a, b) => t(b) - t(a)) }));
}

/**
 * What the price box of the Akte says, from `estimate` of
 * GET /api/jobs/{id}/inquiry:
 *   shown    – the range the visitor saw (and when)
 *   unknown  – the visitor's range is unknown; the server's recomputed one
 *   visit    – could not be priced: "Preis nach Besichtigung"
 *   none     – nothing was priced (a lead typed in by hand)
 * `rough` on shown/unknown: the job is priced only after a site visit, so
 * the range is a rough guide ("grober Richtwert").
 */
export function priceState(estimate) {
  if (!estimate) return { kind: 'none' };
  const rough = !!estimate.site_visit_required;
  const sh = estimate.shown;
  if (sh && sh.low_gross != null && sh.high_gross != null) {
    return { kind: 'shown', low: sh.low_gross, high: sh.high_gross,
             at: sh.iat ? new Date(sh.iat * 1000) : null, rough };
  }
  const rc = estimate.recomputed;
  if (rc && rc.low_gross != null && rc.high_gross != null) {
    return { kind: 'unknown', low: rc.low_gross, high: rc.high_gross, at: null, rough };
  }
  if (estimate.price_available === false) return { kind: 'visit' };
  return { kind: 'none' };
}

/** Whether "Kalkulieren" can open the calculator with this lead's answers. */
export function canPrefill(estimate) {
  return !!(estimate && typeof estimate.job_key === 'string' && estimate.job_key
    && estimate.answers && typeof estimate.answers === 'object'
    && !Array.isArray(estimate.answers) && Object.keys(estimate.answers).length);
}

/** The words a merge suggestion's `match` list stands for. */
export function matchKeys(match) {
  const known = { email: 'anf_match_email', phone: 'anf_match_phone', name: 'anf_match_name' };
  return (match || []).map((m) => known[m]).filter(Boolean);
}

/** "Straße 1, 1100 Wien" from the Akte's contact, blanks left out. */
export function addressLine(c) {
  if (!c) return '';
  const town = [c.zip, c.city].filter(Boolean).join(' ');
  return [c.street, town].filter(Boolean).join(', ');
}

/** A phone number as a tel: link: digits and one leading +. */
export function telHref(phone) {
  const s = String(phone || '').trim();
  if (!s) return '';
  const digits = s.replace(/[^\d+]/g, '').replace(/(?!^)\+/g, '');
  return digits.replace(/\+/g, '').length >= 3 ? `tel:${digits}` : '';
}

/** An e-mail address as a mailto: link, only when it looks like one. */
export function mailHref(email) {
  const s = String(email || '').trim();
  return /^[^\s@<>"]+@[^\s@<>"]+\.[^\s@<>"]+$/.test(s) ? `mailto:${s}` : '';
}

/* ── "Kalkulieren": the calculator draft of a lead ──────────────────────
   The calculator (EstimatePage) restores a calculation from a draft
   (utils/calcDrafts, `?draft=`). A lead with a stored estimate opens through
   that same path: a draft holding one ticked position with the estimator's
   answers, attached to the lead's job. One id per job, so a second
   "Kalkulieren" reopens the calculation the pro has been working on instead
   of starting another one. */

export const anfDraftId = (jobId) => `anf_${String(jobId || '').replace(/[^A-Za-z0-9_-]/g, '').slice(0, 60)}`;

/**
 * The draft entry for a lead. `trade` is the estimator job's trade (from
 * /api/estimate/jobs), `jobLabel` its name for the draft's title.
 */
export function anfrageDraft({ jobId, jobNumber, estimate, trade, tradeLabel }) {
  if (!canPrefill(estimate) || !jobId || !trade) return null;
  const answers = {};
  Object.entries(estimate.answers).forEach(([k, v]) => {
    if (v !== null && v !== undefined && v !== '') answers[k] = v;
  });
  return {
    id: anfDraftId(jobId),
    kind: 'estimate',
    trade,
    jobId,
    title: `${tradeLabel || trade} · 1 Position`,
    sub: jobNumber ? `aus Anfrage ${jobNumber}` : 'aus einer Anfrage',
    step: 2, steps: 2, net: 0,
    payload: {
      picked: { [`${estimate.job_key}#1`]: { checked: true, open: true, answers } },
      meta: {},
      customer: null,          // the job's own customer is taken from ?job=
    },
  };
}

/**
 * The gross range the website calculator shows for an estimate's net range:
 * low rounded down, high rounded up to 10 €, a ±15 % band around a single
 * figure. The same arithmetic as backend/services/calculator_public.py
 * `gross_range`, so the calculator can say whether its figure is the one the
 * visitor saw. Null when there is no positive price.
 */
export function grossRange(totalNet, vatRatePct) {
  if (!Array.isArray(totalNet) || totalNet.length < 2) return null;
  let lo = Number(totalNet[0]);
  let hi = Number(totalNet[1]);
  if (!Number.isFinite(lo) || !Number.isFinite(hi) || hi <= 0) return null;
  [lo, hi] = [Math.min(lo, hi), Math.max(lo, hi)];
  if (hi - lo < 1) {
    const mid = (lo + hi) / 2;
    lo = mid * 0.85;
    hi = mid * 1.15;
  }
  const f = 1 + (Number(vatRatePct) || 0) / 100;
  const low = Math.floor((Math.max(lo, 0) * f) / 10) * 10;
  const high = Math.ceil((hi * f) / 10) * 10;
  return { low, high: Math.max(high, low + 10) };
}
