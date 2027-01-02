/* The arithmetic behind the Rechnungen list and the Rechnung-Akte: which
   filter a tab sends, what state a row is in, how late it is, the dots of
   the dunning ladder, the footer sums and the steps of the history.

   Nothing here computes money or tax. Every amount is a figure the server
   sent (gross_total, outstanding, paid_total …); this file only sorts,
   adds up what is on screen and words it.

   Kept free of React and of app imports so `rechnungenLogic.test.mjs` runs
   it under plain node. Dates are local calendar days. */

/* ── tabs ─────────────────────────────────────────────────────────────── */

/** The segmented tabs on the desktop list, in order. */
export const MAIN_TABS = ['all', 'unpaid', 'partial', 'overdue', 'paid', 'draft'];
/** The remaining filters, behind "Weitere". */
export const MORE_TABS = ['issued', 'storno', 'cancelled'];
/** The phone tab strip: the same filters, one after the other. */
export const PHONE_TABS = [...MAIN_TABS, ...MORE_TABS];

/**
 * The query a tab sends to GET /api/invoices.
 *
 * The tabs mix three columns — document status, payment state and document
 * type — so each is sent as the filter it actually is. Every tab that is not
 * a status or a type is a payment_state (unpaid, partial, overdue, paid).
 * "Offen" is everything still owed, part-paid and overdue included: the same
 * invoices the tile "Offen" adds up, without credit notes.
 */
export function listFilter(tab) {
  if (tab === 'issued' || tab === 'cancelled' || tab === 'draft') return { status: tab };
  if (tab === 'storno') return { type: 'storno' };
  if (tab === 'unpaid') return { payment_state: 'open' };
  if (tab && tab !== 'all') return { payment_state: tab };
  return {};
}

/** The same for the PDF archive (GET /api/invoices/export.zip), which names
 *  the payment state `payment_status` and has no type filter. */
export function exportFilter(tab) {
  if (tab === 'issued' || tab === 'cancelled' || tab === 'draft') return { status: tab };
  if (tab === 'unpaid') return { payment_status: 'open' };
  if (tab && tab !== 'all' && tab !== 'storno') return { payment_status: tab };
  return {};
}

/* ── the list in the address ──────────────────────────────────────────── */

const LIST_KEYS = { status: 'all', sort: 'invoice_date', order: 'desc', year: '', month: '', q: '' };

/** Filter, sort and search as the address holds them (?status=…&year=…). */
export function readList(search) {
  const p = new URLSearchParams(search);
  const int = (k) => Number.parseInt(p.get(k), 10) || null;
  const year = int('year');
  return {
    status: [...MAIN_TABS, ...MORE_TABS].includes(p.get('status')) ? p.get('status') : 'all',
    sort: p.get('sort') || 'invoice_date',
    order: p.get('order') === 'asc' ? 'asc' : 'desc',
    year,
    month: year ? int('month') : null,
    q: p.get('q') || '',
  };
}

/** The address of a list state; what is the default is left out, and
 *  parameters of others (?new=…) stay. */
export function writeList(search, list) {
  const p = new URLSearchParams(search);
  Object.entries(LIST_KEYS).forEach(([k, d]) => {
    const v = list[k] ?? '';
    if (String(v) === d) p.delete(k); else p.set(k, v);
  });
  const s = p.toString();
  return s ? `?${s}` : '';
}

/* ── one row ──────────────────────────────────────────────────────────── */

/** The frozen counterparty, whatever shape the driver handed it back in. */
export function snapshotName(row) {
  const snap = row.customer_snapshot;
  if (!snap) return '';
  if (typeof snap === 'string') {
    try { return JSON.parse(snap).name || ''; } catch { return ''; }
  }
  return snap.name || '';
}

/** A jsonb column as an object: asyncpg hands it back as a string. */
export function snap(v) {
  if (!v) return {};
  if (typeof v === 'object') return v;
  try { return JSON.parse(v) || {}; } catch { return {}; }
}

/**
 * A row of GET /api/invoices as the screen reads it.
 *
 * The page was written against the Mongo shape and reads brutto_total,
 * invoice_date, payment_due_days, payment_status, is_storno and
 * customer_snapshot.name — the Postgres list returns gross_total, issue_date,
 * payment_terms_days, payment_state, type and customer_name. A draft's header
 * totals are 0.00 until it is issued; the list sends what its lines come to
 * so far as draft_gross / draft_net.
 */
export function normalizeRow(r) {
  return {
    ...r,
    brutto_total: Number((r.status === 'draft' ? r.draft_gross : r.gross_total) || 0),
    netto_total: Number((r.status === 'draft' ? r.draft_net : r.net_total) || 0),
    invoice_date: r.issue_date,
    payment_due_days: r.payment_terms_days,
    payment_status: r.payment_state,
    is_storno: r.type === 'storno',
    // The join's customer_name wins over the frozen snapshot.
    customer_snapshot: { name: r.customer_name || snapshotName(r) },
  };
}

/** 'YYYY-MM-DD' (or a timestamp) as a local calendar day at midnight. */
export function dayOf(v) {
  if (!v) return null;
  if (v instanceof Date) return new Date(v.getFullYear(), v.getMonth(), v.getDate());
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(v));
  if (m) return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  const d = new Date(v);
  return Number.isNaN(d.getTime()) ? null : new Date(d.getFullYear(), d.getMonth(), d.getDate());
}

/** Whole days from `a` to `b` (b − a), on the calendar. */
export function daysBetween(a, b) {
  const x = dayOf(a);
  const y = dayOf(b);
  if (!x || !y) return null;
  return Math.round((Date.UTC(y.getFullYear(), y.getMonth(), y.getDate())
    - Date.UTC(x.getFullYear(), x.getMonth(), x.getDate())) / 864e5);
}

const num = (v) => Number(v || 0);

/** What is still owed on a row: the server's `outstanding`, else gross − paid. */
export function outstandingOf(inv) {
  if (inv.outstanding !== undefined && inv.outstanding !== null) return num(inv.outstanding);
  return Math.max(0, num(inv.brutto_total ?? inv.gross_total) - num(inv.paid_total));
}

/**
 * Where a row stands, for the tag and the next step.
 * key: draft | cancelled | storno | paid | overdue | partial | sent
 * `late`: whole days past the due date (overdue only); `open`: what is owed.
 */
export function rowState(inv, today = new Date()) {
  const brutto = num(inv.brutto_total ?? inv.gross_total);
  const paid = num(inv.paid_total);
  const open = outstandingOf(inv);
  if (inv.status === 'draft') return { key: 'draft', tone: 'muted', open: 0, late: 0, paid };
  if (inv.cancelled_by_storno_id || inv.status === 'cancelled') {
    return { key: 'cancelled', tone: 'muted', open: 0, late: 0, paid };
  }
  if (inv.is_storno || inv.type === 'storno') return { key: 'storno', tone: 'bad', open: 0, late: 0, paid };
  if (open < 0.01 && (brutto > 0 || inv.payment_state === 'paid' || inv.payment_status === 'paid')) {
    return { key: 'paid', tone: 'ok', open: 0, late: 0, paid };
  }
  const d = daysBetween(inv.due_date, today);
  if (open > 0.005 && d !== null && d > 0) return { key: 'overdue', tone: 'bad', open, late: d, paid };
  if (paid > 0.005 && open > 0.005) return { key: 'partial', tone: 'warn', open, late: 0, paid };
  return { key: 'sent', tone: 'info', open, late: 0, paid };
}

/* ── dunning ──────────────────────────────────────────────────────────── */

export const LEVELS = ['reminder', 'first', 'second'];

/**
 * The three dots of the "Mahnstufe" column.
 * `sent`: how many levels have gone out (from the last recorded level).
 * `due`: the next dot is owed now (overdue, and not waiting out the
 * deadline of the last text). `stage`: the number to print, 0 for none.
 */
export function dunningDots(inv, { overdue = false, waiting = false } = {}) {
  const sent = LEVELS.indexOf(inv.last_reminder_level) + 1;
  const due = overdue && !waiting && sent < LEVELS.length;
  return { sent, due, stage: due ? sent + 1 : sent };
}

/* ── typed lines ──────────────────────────────────────────────────────── */

/**
 * What a typed invoice line still lacks before it can be saved:
 * 'desc' | 'qty' | 'price', null when complete, 'blank' when nobody has
 * touched it. Only a blank line may be dropped: every other one is in the
 * total on screen, and dropping it takes money off the invoice unnoticed.
 */
export function lineGap({ description, qty, unit_price: price }) {
  const text = String(description || '').trim();
  if (!text) return !Number(price) && (qty == null || Number(qty) === 1) ? 'blank' : 'desc';
  if (!Number(qty)) return 'qty';
  return price == null || price === '' ? 'price' : null;
}

/** Payment days as typed: 0 is "sofort", only an empty field is the default. */
export function termsOf(v, fallback = 14) {
  const n = Number.parseInt(v, 10);
  return Number.isFinite(n) ? Math.min(180, Math.max(0, n)) : fallback;
}

/* ── sums ─────────────────────────────────────────────────────────────── */

/** The footer of the list: issued documents on screen (no drafts), their
 *  gross, and what of it is still owed (cancelled and credit notes owe
 *  nothing). Rounded to the cent so float dust does not show. */
export function pageSums(rows) {
  let count = 0;
  let gross = 0;
  let open = 0;
  for (const r of rows || []) {
    if (r.status === 'draft') continue;
    count += 1;
    gross += num(r.brutto_total ?? r.gross_total);
    const s = rowState(r);
    if (s.key !== 'cancelled' && s.key !== 'storno') open += outstandingOf(r);
  }
  const c = (v) => Math.round(v * 100) / 100;
  return { count, gross: c(gross), open: c(open) };
}

/** The overdue figure of the value strip, from GET /api/invoices/overdue. */
export function overdueSummary(list) {
  const rows = list || [];
  return {
    count: rows.length,
    sum: Math.round(rows.reduce((s, r) => s + num(r.outstanding), 0) * 100) / 100,
    maxDays: rows.reduce((m, r) => Math.max(m, num(r.days_overdue)), 0),
  };
}

/** What the drafts come to so far (GET /api/invoices?status=draft). */
export function draftSummary(list) {
  const rows = list || [];
  return {
    count: rows.length,
    sum: Math.round(rows.reduce((s, r) => s + num(r.draft_gross), 0) * 100) / 100,
  };
}

/* ── history ──────────────────────────────────────────────────────────── */

/**
 * The steps of an invoice's history, oldest first, for the step rail.
 * Each: { key, state: done|now|late|next, title (i18n key), vars, sub, date }.
 * Read only from what happened: issue date, payments, recorded reminders,
 * the due date and, for an overdue invoice, the level owed next.
 */
export function historySteps(inv, { payments = [], reminders = [], overdueRow = null, today = new Date() } = {}) {
  const s = rowState(inv, today);
  const steps = [];
  if (s.key === 'draft') {
    steps.push({ key: 'draft', state: 'now', title: 'rsr_h_draft' });
    steps.push({ key: 'pay', state: 'next', title: 'rsr_h_payment' });
    return steps;
  }
  steps.push({ key: 'issued', state: 'done', title: 'rsr_h_issued', date: inv.issue_date || inv.invoice_date });
  const pays = [...(payments || [])].sort((a, b) => String(a.paid_on).localeCompare(String(b.paid_on)));
  const due = inv.due_date;
  const dueDay = dayOf(due);
  let dueAdded = false;
  const addDue = () => {
    if (dueAdded || !due || s.key === 'storno' || s.key === 'cancelled') return;
    dueAdded = true;
    const past = daysBetween(due, today) > 0;
    if (past) steps.push({ key: 'due', state: 'done', title: 'rsr_h_due', sub: 'rsr_h_due_unpaid', date: due });
  };
  for (const p of pays) {
    const pd = dayOf(p.paid_on);
    if (dueDay && pd && pd > dueDay) addDue();
    const refund = num(p.amount) < 0;
    steps.push({
      key: `pay-${p.id}`, state: 'done', title: refund ? 'rsr_h_refund' : 'rsr_h_paid_part',
      amount: num(p.amount), method: p.method, date: p.paid_on,
    });
  }
  for (const r of [...(reminders || [])].sort((a, b) => String(a.sent_on).localeCompare(String(b.sent_on)))) {
    addDue();
    steps.push({ key: `rem-${r.id}`, state: 'done', title: `overdue_stage_${r.level}`, date: r.sent_on, channel: r.channel });
  }
  if (s.key === 'cancelled') {
    steps.push({ key: 'cancelled', state: 'done', title: 'rsr_h_cancelled', date: inv.cancelled_at });
    return steps;
  }
  if (s.key === 'storno') return steps;
  if (s.key === 'paid') {
    /* The payment that settled it reads "Bezahlt"; a step of its own after
       it would say the same twice. */
    const last = steps.map((x) => x.key).lastIndexOf(pays.length ? `pay-${pays[pays.length - 1].id}` : '');
    if (last >= 0) steps[last] = { ...steps[last], title: 'rsr_h_paid' };
    else steps.push({ key: 'paid', state: 'done', title: 'rsr_h_paid', date: null });
    return steps;
  }
  addDue();
  if (s.key === 'overdue') {
    const next = overdueRow?.reminder_level_now || overdueRow?.next_reminder_level
      || LEVELS[Math.min(LEVELS.indexOf(inv.last_reminder_level) + 1, LEVELS.length - 1)];
    const waiting = !!overdueRow?.next_reminder_from;
    if (waiting) {
      steps.push({ key: 'next', state: 'next', title: `overdue_stage_${overdueRow.next_reminder_level || next}`,
        sub: 'rsr_h_from', date: overdueRow.next_reminder_from });
    } else {
      steps.push({ key: 'next', state: 'late', title: `overdue_stage_${next}`, sub: 'rsr_h_owed_now', now: true });
    }
    return steps;
  }
  steps.push({ key: 'wait', state: 'now', title: 'rsr_h_waiting', open: s.open, date: due, until: true });
  return steps;
}

/**
 * The one move that takes an invoice on, for the dark card and the main
 * button of the side panel.
 * draft → finish it · overdue → the reminder owed (or wait for its date) ·
 * open → record a payment · paid → the PDF · cancelled with money held →
 * book the repayment · credit note / cancelled → nothing to do.
 */
export function nextMove(inv, { overdueRow = null, today = new Date() } = {}) {
  const s = rowState(inv, today);
  if (s.key === 'draft') return { kind: 'draft' };
  if (s.key === 'cancelled') return { kind: s.paid > 0.005 ? 'refund' : 'cancelled' };
  if (s.key === 'storno') return { kind: Math.abs(s.paid) > 0.005 ? 'storno_paid' : 'storno' };
  if (s.key === 'paid') return { kind: 'paid' };
  if (s.key === 'overdue') {
    if (overdueRow?.next_reminder_from) return { kind: 'remind_wait', from: overdueRow.next_reminder_from };
    return { kind: 'remind' };
  }
  return { kind: 'await' };
}

/**
 * The flow bar across the top of the Akte: the job (when there is one),
 * the invoice, the payment. States as the design draws them:
 * done (green tick), cur (ring), late (red), '' (still to come).
 */
export function flowSteps(inv, { job = null, today = new Date() } = {}) {
  const s = rowState(inv, today);
  const out = [];
  if (inv.job_id) {
    out.push({ key: 'job', st: 'done', label: 'rsr_f_job', sub: job?.completed_at ? 'rsr_f_job_done' : null,
      date: job?.completed_at || null, ref: inv.job_number || job?.job_number || '' });
  }
  const rg = s.key === 'draft' ? 'cur' : s.key === 'overdue' ? 'late' : 'done';
  out.push({ key: 'invoice', st: rg, label: s.key === 'storno' ? 'rsr_f_credit' : 'rsr_f_invoice',
    sub: s.key === 'draft' ? 'myinv_status_draft' : s.key === 'overdue' ? 'rsr_st_overdue'
      : s.key === 'cancelled' ? 'myinv_status_cancelled' : null,
    date: s.key === 'draft' || s.key === 'overdue' || s.key === 'cancelled' ? null : (inv.issue_date || inv.invoice_date) });
  if (s.key !== 'storno' && s.key !== 'cancelled') {
    out.push({ key: 'pay', st: s.key === 'paid' ? 'done' : s.key === 'partial' ? 'cur' : '',
      label: 'rsr_f_payment',
      sub: s.key === 'paid' ? null : s.key === 'partial' ? 'rsr_st_partial' : s.key === 'draft' ? null : 'rsr_f_open',
      date: null });
  }
  return out;
}
