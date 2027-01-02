/* The arithmetic behind the Angebote desk (design 07/08): which of the three
   piles a quote is in, how long it has been quiet, the four figures on top,
   the list groups, the Ablauf rail and the Akte strip.

   Kept free of React so `angeboteLogic.test.mjs` runs it under plain node.
   Dates are local: a quote sent at 23:50 in Linz was sent that day. */

import { offerWorth } from '../../../utils/moneyFigures.js';

/** The fine status rolled up into the three piles the list is read by.
 *  `superseded` is in none of them: a replaced version or an unchosen tier. */
export const VERDICT_OF = {
  draft: 'open', sent: 'open', viewed: 'open', negotiating: 'open',
  accepted: 'won', converted: 'won',
  rejected: 'lost', expired: 'lost',
};
export const verdictOf = (q) => (q?.status === 'superseded' ? null : (VERDICT_OF[q?.status] || 'open'));

/** Why a quote was lost, as the server keeps it (quotes.lost_reason,
 *  migration 099): a short list, then free text. Labels: w2c_lost_r_<key>. */
export const LOST_REASONS = ['price', 'competitor', 'timing', 'no_reply', 'scope', 'other'];

/** The body of "Als verloren markieren": the reason only when it is one of
 *  the list, the text trimmed and cut to what the server takes. */
export function lostBody(reason, text) {
  const out = { reason: String(text || '').trim().slice(0, 500) };
  if (LOST_REASONS.includes(reason)) out.lost_reason = reason;
  return out;
}

/** The sentence the "verloren" dialog shows when the reject call failed:
 *  `{key}` to translate or `{text}` from the server. An offer that passed its
 *  date while the dialog was open answers 409 quote_expired. */
export function lostError(response) {
  const d = response?.data?.detail;
  if (response?.status === 409 && d && d.code === 'quote_expired') return { key: 'w2c_lost_err_expired' };
  if (typeof d === 'string' && d.trim()) return { text: d };
  if (d && typeof d.message === 'string' && d.message.trim()) return { text: d.message };
  return { key: 'generic_error' };
}

/** What a lost quote says under "Abgelehnt": the reason from the list, the
 *  free text, or both. Keys in the form `say()` in AkteParts translates. */
export function lostSub(q) {
  const text = q?.reject_reason || null;
  const r = LOST_REASONS.includes(q?.lost_reason) ? [`w2c_lost_r_${q.lost_reason}`] : null;
  if (r && text) return ['w2c_lost_sub', { r, x: text }];
  return r || text;
}

export const CHIPS = ['open', 'won', 'lost', 'all'];
export const chipOf = (v) => (CHIPS.includes(v) ? v : 'open');

/** An open quote this many days after it went out, unanswered, wants a call.
 *  The same week the old list washed a card in at (AGE, 7 days). */
export const FOLLOW_UP_DAYS = 7;

const DAY = 86400000;
const midnight = (d) => { const x = new Date(d); x.setHours(0, 0, 0, 0); return x; };
/** Whole local days from `a` to `b` (both dates or ISO strings). */
export function daysBetween(a, b) {
  if (!a || !b) return null;
  return Math.round((+midnight(b) - +midnight(a)) / DAY);
}
export const sameMonth = (a, b) => {
  const x = new Date(a); const y = new Date(b);
  return x.getFullYear() === y.getFullYear() && x.getMonth() === y.getMonth();
};

const num = (v) => Number(v || 0);
const viewedCount = (q) => {
  const n = num(q.viewed_count);
  if (n > 0) return n;
  return q.first_viewed_at || q.status === 'viewed' || q.status === 'negotiating' ? 1 : 0;
};

/** Days since an open, sent quote went out; null for drafts and decided ones. */
export function quietDays(q, now = new Date()) {
  if (verdictOf(q) !== 'open' || q.status === 'draft' || !q.sent_at) return null;
  return daysBetween(q.sent_at, now);
}
export const needsFollowUp = (q, now = new Date()) => (quietDays(q, now) ?? -1) >= FOLLOW_UP_DAYS;

/** The tag on a row and over the Akte: [translation key, tone of arbeit/ui Tag]. */
export function tagOf(q, now = new Date()) {
  switch (q.status) {
    case 'draft': return { key: 'rsq_st_draft', tone: 'muted' };
    case 'sent': return needsFollowUp(q, now) ? { key: 'rsq_st_follow', tone: 'warn' } : { key: 'rsq_st_sent', tone: 'info' };
    case 'viewed': return needsFollowUp(q, now) ? { key: 'rsq_st_follow', tone: 'warn' } : { key: 'rsq_st_viewed', tone: 'info' };
    case 'negotiating': return { key: 'rsq_st_negotiating', tone: 'warn' };
    case 'accepted': return { key: 'rsq_st_accepted', tone: 'ok' };
    case 'converted': return { key: 'rsq_st_converted', tone: 'ok' };
    case 'rejected': return { key: 'rsq_st_rejected', tone: 'bad' };
    case 'expired': return { key: 'rsq_st_expired', tone: 'muted' };
    case 'superseded': return { key: 'rsq_st_superseded', tone: 'muted' };
    default: return { key: 'rsq_st_sent', tone: 'info' };
  }
}

/** The longer tag over the Akte: "Gesendet · 2× angesehen · 6 Tage still". */
export function headTagParts(q, now = new Date()) {
  /* Sent or viewed reads "Gesendet", the views follow as a count. */
  const first = ['sent', 'viewed'].includes(q.status) ? 'rsq_st_sent_head' : tagOf(q, now).key;
  const parts = [[first]];
  const v = viewedCount(q);
  if (verdictOf(q) === 'open' && q.status !== 'draft' && v > 0) parts.push(['rsq_viewed_n', { n: v }]);
  const quiet = quietDays(q, now);
  if (quiet != null && quiet >= FOLLOW_UP_DAYS) parts.push(['rsq_quiet_n', { n: quiet }]);
  return parts;
}

/** What the right-hand column of a row says, and whether it is urgent. */
export function whenOf(q, now = new Date()) {
  const v = verdictOf(q);
  if (v === 'open' && q.status !== 'draft') {
    const quiet = quietDays(q, now);
    if (quiet != null && quiet >= FOLLOW_UP_DAYS) return { key: 'rsq_quiet_n', vars: { n: quiet }, hot: true };
    return { date: q.sent_at, hot: false };
  }
  if (v === 'won' || v === 'lost') return { date: q.decided_at || q.updated_at || q.created_at, hot: false };
  return { date: q.created_at, hot: false };
}

const hay = (q) => [q.title, q.job_title, q.customer_name, q.quote_number, q.job_number]
  .filter(Boolean).join(' ').toLowerCase();
export const matches = (q, search) => {
  const s = (search || '').trim().toLowerCase();
  return !s || s.split(/\s+/).every((w) => hay(q).includes(w));
};

/**
 * The list, as groups: Offen, Angenommen, Abgelehnt. `chip` picks one (or
 * all); `search` narrows by title, customer or number. Open quotes that
 * want a call come first, oldest first; the rest keep the server's order
 * (newest first). Decided ones read by the day they were decided.
 */
export function groupQuotes(quotes, chip = 'open', search = '', now = new Date()) {
  const by = { open: [], won: [], lost: [] };
  (quotes || []).forEach((q) => {
    const v = verdictOf(q);
    if (v && matches(q, search)) by[v].push(q);
  });
  const follow = by.open.filter((q) => needsFollowUp(q, now))
    .sort((a, b) => String(a.sent_at).localeCompare(String(b.sent_at)));
  by.open = [...follow, ...by.open.filter((q) => !needsFollowUp(q, now))];
  const decided = (a, b) => String(b.decided_at || b.updated_at || '').localeCompare(String(a.decided_at || a.updated_at || ''));
  by.won.sort(decided);
  by.lost.sort(decided);
  const keys = chip === 'all' ? ['open', 'won', 'lost'] : [chipOf(chip)];
  return keys.map((k) => ({ key: k, rows: by[k] })).filter((g) => g.rows.length);
}

/** How many quotes each chip holds (superseded in none). */
export function chipCounts(quotes) {
  const c = { open: 0, won: 0, lost: 0, all: 0 };
  (quotes || []).forEach((q) => {
    const v = verdictOf(q);
    if (!v) return;
    c[v] += 1; c.all += 1;
  });
  return c;
}

/**
 * The four figures over the list: open (drafts / with the customer), open
 * worth (gross, each offer once at its dearest tier), accepted this month
 * (count, net) and the acceptance rate over every offer decided so far.
 * Offers, not rows: a tiered offer is one decision.
 */
export function quoteFigures(quotes, now = new Date()) {
  const live = (quotes || []).filter((q) => verdictOf(q));
  const open = live.filter((q) => verdictOf(q) === 'open');
  const drafts = open.filter((q) => q.status === 'draft').length;
  const won = live.filter((q) => verdictOf(q) === 'won');
  const lost = live.filter((q) => verdictOf(q) === 'lost');
  const offers = (list) => new Set(list.map((q) => q.group_id || q.id)).size;
  const wonMonth = won.filter((q) => q.decided_at && sameMonth(q.decided_at, now));
  const wonN = offers(won); const lostN = offers(lost);
  const decided = wonN + lostN;
  return {
    open: open.length,
    drafts,
    out: open.length - drafts,
    openOffers: offers(open),
    openWorth: offerWorth(open),
    monthWon: offers(wonMonth),
    monthNet: wonMonth.reduce((s, q) => s + num(q.net_total), 0),
    won: wonN,
    decided,
    rate: decided ? Math.round((wonN / decided) * 100) : null,
  };
}

/** VAT as a percentage of net, to one place, or null without a net. */
export function vatPct(q) {
  const net = num(q?.net_total);
  if (!net) return null;
  return Math.round((num(q.vat_total) / net) * 1000) / 10;
}

/* ── lines (the rule of the recalc_quote_totals trigger, migration 088) ── */

/** Whether a line is in the price: deselected optional extras,
 *  Bedarfspositionen and alternatives not chosen are offers, not sum. */
export const counts = (l) => (l.contingent ? false
  : l.alt_group ? !!l.is_selected : !(l.is_optional && !l.is_selected));
export const rawNet = (l) => Number(l.qty || 0) * (1 + Number(l.waste_factor || 0))
  * Number(l.unit_price || 0) * (1 - Number(l.discount_pct || 0) / 100);
const typed = (l) => Math.abs(Number(l.discount_pct || 0) * 20 - Math.round(Number(l.discount_pct || 0) * 20)) < 1e-6;
/** A Nachlass given in EUR is kept as a percentage per line that comes to the
 *  cent ("1,62 %", services/estimate_merge.py). Such a line says the amount
 *  instead; `null`: a percentage somebody typed (steps of 0,05,
 *  and no such line beside it). Same rule as quote_model.discount_eur. */
export const discountEur = (l, lines = []) => {
  const d = Number(l.discount_pct || 0);
  if (!(d > 0) || (typed(l) && !lines.some((x) => Number(x.discount_pct) > 0 && !typed(x)
    && Math.abs(Number(x.discount_pct) - d) < 0.15))) return null;
  const cents = (v) => Math.round(v * 100 + 1e-6);
  return (cents(rawNet({ ...l, discount_pct: 0 })) - cents(rawNet(l))) / 100;
};
/** Which line discounts are shown as one "Rabatt" row under the lines instead
 *  of a note on each: an amount given in EUR, a percentage two or more lines
 *  share, or any discount when every line in the price has one. `of(l)` is
 *  the line's amount before its discount, or null when the line keeps its
 *  note; `off` is what they take off together; `pct` the percentage when it
 *  is one. Same rule as quote_model.bottom_discounts, so the screen shows
 *  what the PDF prints. `inPrice` picks the lines that are added up. */
export const bottomDiscounts = (lines = [], inPrice = counts) => {
  const cents = (v) => Math.round(Math.abs(v) * 100 + 1e-6) * Math.sign(v);
  const pctOf = (l) => Number(l.discount_pct || 0);
  const main = lines.filter(inPrice);
  const every = main.length > 0 && main.every((l) => pctOf(l) > 0);
  const full = new Map();
  let off = 0;
  let euros = false;
  main.forEach((l) => {
    if (!(pctOf(l) > 0)) return;
    const eur = discountEur(l, lines);
    if (eur == null && !every && main.filter((x) => pctOf(x) === pctOf(l)).length < 2) return;
    euros = euros || eur != null;
    const gross = cents(rawNet({ ...l, discount_pct: 0 }));
    full.set(l, gross / 100);
    off += gross - cents(rawNet(l));
  });
  const same = every && !euros && main.every((l) => pctOf(l) === pctOf(main[0]));
  return { of: (l) => (full.has(l) ? full.get(l) : null), off: off / 100, pct: same ? pctOf(main[0]) : null };
};
/** What one line contributes. */
export const lineNet = (l) => (counts(l) ? rawNet(l) : 0);

/* ── the Ablauf rail and the Verlauf ─────────────────────────────── */

const JOB_DONE = ['completed', 'invoiced', 'closed'];

/**
 * The Ablauf of one quote, from the enquiry to the work: [{ key, state,
 * title: [key, vars], sub: [key, vars] | string | null, date }]. Only what
 * the data says: no step is invented, a decided quote that was never
 * opened has no "angesehen", a lost one no "Auftrag". The first step not
 * done is "now", the rest "next".
 */
export function quoteSteps(q, job, now = new Date()) {
  const v = verdictOf(q);
  const steps = [];
  if (job) {
    steps.push({ key: 'request', done: true, title: ['rsq_step_request'],
      sub: job.job_number || null, date: job.lead_captured_at || job.created_at });
  }
  steps.push({ key: 'created', done: true, title: ['rsq_step_created'],
    sub: ['rsq_version', { v: q.version || 1 }], date: q.created_at });
  const sent = q.status !== 'draft' || !!q.sent_at;
  steps.push(sent
    ? { key: 'sent', done: true, title: ['rsq_step_sent'], sub: q.quote_number || null, date: q.sent_at }
    : { key: 'sent', done: false, title: ['rsq_step_send'], sub: ['rsq_step_send_sub'], date: null });
  const views = viewedCount(q);
  if (views > 0) {
    steps.push({ key: 'viewed', done: true, title: ['rsq_step_viewed'],
      sub: ['rsq_step_viewed_sub', { n: views }], date: q.first_viewed_at });
  } else if (v === 'open') {
    // Waiting to be opened is not the step to act on: the answer is.
    steps.push({ key: 'viewed', done: false, wait: true, title: ['rsq_step_viewed'], sub: ['rsq_step_not_viewed'], date: null });
  }
  if (v === 'won') {
    steps.push({ key: 'answer', done: true, title: ['rsq_step_accepted'], sub: null, date: q.decided_at });
  } else if (v === 'lost') {
    steps.push({ key: 'answer', done: true,
      title: [q.status === 'expired' ? 'rsq_step_expired' : 'rsq_step_rejected'],
      sub: q.status === 'expired' ? null : lostSub(q), date: q.status === 'expired' ? (q.valid_until || q.decided_at) : q.decided_at });
  } else {
    const quiet = quietDays(q, now);
    steps.push(quiet != null && quiet >= FOLLOW_UP_DAYS
      ? { key: 'answer', done: false, title: ['rsq_step_follow'], sub: ['rsq_quiet_since', { n: quiet }], date: now }
      : { key: 'answer', done: false, title: ['rsq_step_answer'],
        sub: q.valid_until ? ['rsq_valid_until', { d: q.valid_until }] : null, date: null });
  }
  if (v !== 'lost') {
    let st = { done: false, title: ['rsq_step_job'], sub: q.execution_period || null, date: null };
    if (v === 'won' && job) {
      if (JOB_DONE.includes(job.status)) st = { done: true, title: ['rsq_step_job_done'], sub: job.job_number || null, date: job.completed_at };
      else if (job.status === 'in_progress') st = { done: false, title: ['rsq_step_job_running'], sub: job.job_number || null, date: job.started_at };
      else if (job.scheduled_start) st = { done: false, title: ['rsq_step_job_planned'], sub: job.job_number || null, date: job.scheduled_start };
      else st = { done: false, title: ['rsq_step_job_plan'], sub: ['rsq_step_job_nodate'], date: null };
    }
    steps.push({ key: 'job', ...st });
  }
  let seenNow = false;
  return steps.map(({ done, wait, ...s }) => {
    if (done) return { ...s, state: 'done' };
    if (wait) return { ...s, state: 'next' };
    if (!seenNow) { seenNow = true; return { ...s, state: 'now' }; }
    return { ...s, state: 'next' };
  });
}

/**
 * The register strip over the Akte (design 08): Anfrage, Angebot, Auftrag,
 * Abnahme, Rechnung and, if the customer has one on this job, Wartung.
 * [{ key, state: done|now|next|info, title, sub: [key, vars] | string | null,
 *    date }]. Read from the quote and its job only.
 */
export function stripCells(q, job) {
  const v = verdictOf(q);
  const cells = [];
  cells.push({ key: 'request', state: job ? 'done' : 'next', title: 'rsq_cell_request',
    sub: null, date: job ? (job.lead_captured_at || job.created_at) : null });
  cells.push({ key: 'quote', state: v === 'won' ? 'done' : 'now', title: 'rsq_cell_quote',
    sub: q.quote_number ? `${q.quote_number} · v${q.version || 1}` : ['rsq_st_draft'], date: null, on: true });
  const st = job?.status;
  const won = v === 'won';
  cells.push({ key: 'job', title: 'rsq_cell_job',
    state: !won ? 'next' : JOB_DONE.includes(st) ? 'done' : 'now',
    sub: won && job ? (job.job_number || null) : (q.execution_period || null),
    date: won && job ? (job.scheduled_start || null) : null });
  const accepted = job?.abnahme_at || (JOB_DONE.includes(st) ? job?.completed_at : null);
  cells.push({ key: 'abnahme', title: 'rsq_cell_abnahme', state: accepted ? 'done' : 'next', sub: null, date: accepted || null });
  const bills = (job?.invoices || []).filter((i) => i.status !== 'draft' && i.type !== 'storno' && !i.cancelled_at);
  const draftBill = (job?.invoices || []).some((i) => i.status === 'draft');
  cells.push({ key: 'invoice', title: 'rsq_cell_invoice',
    state: bills.length ? 'done' : draftBill ? 'now' : 'next',
    sub: bills[0]?.invoice_number || (draftBill ? ['rsq_st_draft'] : null), date: null });
  if (job?.recurring_contract_id) {
    cells.push({ key: 'recurring', title: 'rsq_cell_recurring', state: 'info', sub: null, date: null });
  }
  // Only one cell can be "now": the quote while it is open, else the job.
  if (!won) cells.forEach((c) => { if (c.key !== 'quote' && c.state === 'now') c.state = 'next'; });
  return cells;
}

/** Which next step the Akte offers: one word the card switches on. */
export function nextStepOf(q, now = new Date()) {
  const v = verdictOf(q);
  if (q.status === 'draft') return 'send';
  if (v === 'open') return needsFollowUp(q, now) ? 'follow' : 'wait';
  if (q.status === 'accepted') return 'plan';
  if (v === 'won') return 'job';
  if (v === 'lost') return 'copy';
  return null;
}

/* ── the editor ──────────────────────────────────────────────────── */

/** Waste as people say it (10 = 10 %), stored as a factor (0.1). */
export const wastePct = (factor) => Math.round(Number(factor || 0) * 10000) / 100;
export const wasteFactor = (pct) => Math.round(Number(pct || 0) * 100) / 10000;

/** The first line that costs something but says nothing, or -1. Saving it
 *  would drop it, and the price with it. */
export const unnamedLine = (lines) => (lines || []).findIndex(
  (l) => !String(l.description || '').trim() && Number(l.unit_price || 0) !== 0);

/* ── tiers and the order of the overview ─────────────────────────── */

export const TIER_KEY = { basic: 'tier_basic', standard: 'tier_standard', premium: 'tier_premium' };

/** The offers written in more than one tier. Every quote has a tier, so the
 *  word only says something when its group holds different ones. */
export function tieredGroups(quotes) {
  const by = new Map();
  (quotes || []).forEach((q) => {
    if (!q.group_id || !q.tier) return;
    if (!by.has(q.group_id)) by.set(q.group_id, new Set());
    by.get(q.group_id).add(q.tier);
  });
  return new Set([...by].filter(([, s]) => s.size > 1).map(([g]) => g));
}

/** Longest waiting first: since it went out, a draft since it was written. */
export const oldestFirst = (rows) => [...(rows || [])].sort((a, b) =>
  String(a.sent_at || a.created_at || '').localeCompare(String(b.sent_at || b.created_at || '')));
