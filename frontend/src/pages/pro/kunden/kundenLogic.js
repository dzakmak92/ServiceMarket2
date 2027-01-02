/* The arithmetic behind Kunden and the Kundenakte: names and letters, the
   tax ring, which customers a tab shows, the four figures on top, the one
   "next step" a row carries, and the customer's file as a list of dated
   events.

   Kept free of React so `kundenLogic.test.mjs` runs it under plain node.
   Figures come from GET /api/customers/figures (backend
   repositories/customer_figures.py); everything here only reads them. */

export const AZ = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('');

/** The name a customer is shown by. */
export const nameOf = (c) => (c?.company_name || c?.name || '').trim();

/** Two letters off the name that will be shown, so the ring matches the card. */
export const initials = (c) => ((c?.company_name || c?.name || '?')
  .split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join('') || '?').toUpperCase();

export const firstLetter = (c) => {
  const ch = nameOf(c)[0];
  if (!ch) return '#';
  const up = ch.toUpperCase();
  return AZ.includes(up) ? up : '#';
};

/* The tax treatment the quote will resolve for this customer.
   `quotes_repo._tax_context` decides it from the record, and the two facts it
   turns on are on the row: a Bauleister, and whether the UID was validated —
   which the schema is explicit about ("A business customer without a validated
   UID is NOT eligible"). Anything unsettled is worth seeing before the tap. */
export const taxOf = (c) => {
  if (c?.is_bauleister) {
    return c.vat_id_validated_at
      ? { label: '§ 13b', warn: true } : { label: '§ 13b ?', warn: true };
  }
  if (c?.type === 'business' && c.vat_id && !c.vat_id_validated_at) {
    return { label: 'UID ?', warn: true };
  }
  return { label: '20 %', warn: false };
};

/** "heute", "vor 12 Tagen", "vor 3 Monaten", "nie" — as translation calls. */
export const ago = (iso, t, now = Date.now()) => {
  if (!iso) return t('contacts_never');
  const days = Math.round((now - new Date(iso).getTime()) / 86400000);
  if (days <= 1) return t('contacts_today');
  if (days < 60) return t('contacts_days', { n: days });
  return t('contacts_months', { n: Math.round(days / 30) });
};

export const yearOf = (iso) => (iso ? new Date(iso).getFullYear() : null);

/** A blank figures record: a customer with nothing booked. */
export const BLANK = Object.freeze({
  paid_year: 0, open: 0, open_n: 0, overdue: 0, overdue_n: 0, running: 0, running_n: 0,
  pay_days: null, pay_n: 0, recurring_n: 0, lead_n: 0, invoice: null, job: null, quote: null,
});
export const figOf = (figs, id) => (figs && figs[id]) || BLANK;

/* ── tabs ─────────────────────────────────────────────────────────── */

export const TABS = ['all', 'open', 'running', 'recurring', 'new'];
export const tabOf = (v) => (TABS.includes(v) ? v : 'all');

export function inTab(tab, c, fig, year) {
  switch (tab) {
    case 'open': return fig.open > 0;
    case 'running': return fig.running_n > 0;
    case 'recurring': return fig.recurring_n > 0;
    case 'new': return yearOf(c.created_at) === year;
    default: return true;
  }
}

export function tabCounts(rows, figs, year) {
  const n = Object.fromEntries(TABS.map((k) => [k, 0]));
  for (const c of rows) {
    const f = figOf(figs, c.id);
    for (const k of TABS) if (inTab(k, c, f, year)) n[k] += 1;
  }
  return n;
}

/** A–Z by the shown name, German collation. */
export const byName = (a, b) => nameOf(a).localeCompare(nameOf(b), 'de');

/** Every postcode in the rows with a count, commonest first. */
export function plzOptions(rows) {
  const counts = new Map();
  rows.forEach((c) => {
    const p = (c.postal_code || '').trim();
    if (p) counts.set(p, (counts.get(p) || 0) + 1);
  });
  return [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
}

/** Sums over the rows on screen, for the table's footer. */
export function sums(rows, figs) {
  return rows.reduce((s, c) => {
    const f = figOf(figs, c.id);
    return { paid: s.paid + f.paid_year, open: s.open + f.open, running: s.running + f.running };
  }, { paid: 0, open: 0, running: 0 });
}

/**
 * The four figures over the top of the list, over every customer of the
 * business (not only the ones a search leaves).
 */
export function headline(figs, counts) {
  const all = Object.values(figs || {});
  const k = { paid: 0, paidN: 0, open: 0, openN: 0, overdueN: 0, running: 0, runningN: 0 };
  for (const f of all) {
    if (f.paid_year > 0) { k.paid += f.paid_year; k.paidN += 1; }
    if (f.open > 0) { k.open += f.open; k.openN += 1; }
    if (f.overdue > 0) k.overdueN += 1;
    if (f.running_n > 0) { k.running += f.running; k.runningN += f.running_n; }
  }
  return { ...k, total: counts?.total ?? 0, business: counts?.business ?? 0,
    private: counts?.private ?? 0, newYear: counts?.new_year ?? 0 };
}

/**
 * The one thing next for a customer, most pressing first: money overdue,
 * work under way, work done but not billed, a bill open, work planned, an
 * offer out, an offer half-written, an enquiry, a service contract.
 * `{ kind, tone, item }` or null; the screen words it.
 */
export function nextStep(fig) {
  const f = fig || BLANK;
  const j = f.job;
  if (f.invoice?.overdue) return { kind: 'overdue', tone: 'bad', item: f.invoice };
  if (j?.status === 'in_progress') return { kind: j.mode === 'project' ? 'run_project' : 'run', tone: 'now', item: j };
  if (j?.status === 'completed') return { kind: 'done', tone: 'warn', item: j };
  if (f.invoice) return { kind: 'invoice', tone: 'info', item: f.invoice };
  if (j && (j.status === 'scheduled' || j.status === 'accepted')) return { kind: 'plan', tone: 'info', item: j };
  if (f.quote && f.quote.status !== 'draft') return { kind: 'quote', tone: 'info', item: f.quote };
  if (f.quote) return { kind: 'quote_draft', tone: 'warn', item: f.quote };
  if (j?.status === 'quoted') return { kind: 'calc', tone: 'warn', item: j };
  if (j?.status === 'lead') return { kind: 'lead', tone: 'muted', item: j };
  if (f.recurring_n > 0) return { kind: 'recurring', tone: 'outline', item: null };
  return null;
}

/* ── the customer's file ──────────────────────────────────────────── */

export const FILE_TABS = ['all', 'anf', 'ang', 'auf', 'rg', 'war'];
export const fileTabOf = (v) => (FILE_TABS.includes(v) ? v : 'all');
const RG = new Set(['rg', 'rgb', 'pay']);
export const inFileTab = (tab, e) => tab === 'all' || e.kind === tab || (tab === 'rg' && RG.has(e.kind));

const at = (...vals) => {
  for (const v of vals) if (v) { const d = new Date(v); if (!Number.isNaN(+d)) return d; }
  return null;
};
const num = (v) => Number(v) || 0;

const JOB_TAG = {
  lead: ['muted', 'lead'], quoted: ['warn', 'quoted'], accepted: ['info', 'accepted'],
  scheduled: ['info', 'scheduled'], in_progress: ['now', 'in_progress'], completed: ['warn', 'completed'],
  invoiced: ['ok', 'invoiced'], closed: ['ok', 'closed'], cancelled: ['muted', 'cancelled'],
};
const QUOTE_TAG = {
  draft: 'muted', sent: 'info', viewed: 'info', negotiating: 'warn', accepted: 'ok',
  rejected: 'bad', expired: 'muted',
};

/** What an invoice's tag says: `{ tone, key }`, key under `rsc_inv_`. */
export function invoiceState(i) {
  if (i.type === 'storno') return { tone: 'muted', key: 'storno' };
  if (i.status === 'draft') return { tone: 'muted', key: 'draft' };
  if (i.status === 'cancelled' || i.cancelled_at) return { tone: 'muted', key: 'cancelled' };
  if (i.payment_state === 'paid') return { tone: 'ok', key: 'paid' };
  if (i.payment_state === 'written_off') return { tone: 'muted', key: 'written_off' };
  if (i.payment_state === 'overdue') return { tone: 'bad', key: 'overdue' };
  if (i.payment_state === 'partial') return { tone: 'warn', key: 'partial' };
  return { tone: 'info', key: 'open' };
}

const receivable = (i) => i.status !== 'draft' && !i.cancelled_at && i.status !== 'cancelled'
  && i.type !== 'storno' && ['unpaid', 'partial', 'overdue'].includes(i.payment_state)
  && num(i.outstanding) > 0;

/**
 * Everything about the customer as dated events, newest first.
 * kinds: anf (enquiry), ang (quote), auf (job), rg (invoice), rgb (invoice
 * still owed), pay (payment), war (service contract or visit).
 * Recurring visits: the ones done and the next one of each contract, not a
 * year of future dates.
 */
export function buildFile({ jobs = [], invoices = [], quotes = [], payments = [], contracts = [] }, today = new Date()) {
  const ev = [];
  const nextVisit = {};
  const midnight = new Date(today); midnight.setHours(0, 0, 0, 0);
  for (const j of jobs) {
    if (j.mode === 'recurring') {
      const d = at(j.visit_date, j.scheduled_start, j.created_at);
      if (d && d >= midnight && !['closed', 'cancelled'].includes(j.status)) {
        const key = j.recurring_contract_id || j.id;
        if (!nextVisit[key] || d < at(nextVisit[key].visit_date, nextVisit[key].scheduled_start)) nextVisit[key] = j;
        continue;
      }
      ev.push({ id: `v-${j.id}`, kind: 'war', date: d, title: j.title, sub: j.job_number,
        tag: JOB_TAG[j.status] || ['muted', j.status], tagKind: 'job', href: `/projects/${j.id}` });
      continue;
    }
    const [tone, st] = JOB_TAG[j.status] || ['muted', j.status];
    if (j.status === 'lead') {
      ev.push({ id: `l-${j.id}`, kind: 'anf', date: at(j.lead_captured_at, j.created_at), title: j.title,
        sub: j.job_number, tag: [tone, st], tagKind: 'job', href: `/anfragen/${j.id}` });
      continue;
    }
    ev.push({ id: `j-${j.id}`, kind: 'auf', date: at(j.started_at, j.scheduled_start, j.created_at),
      title: j.title, sub: j.job_number, amount: num(j.order_value ?? j.contract_amount) || null, gross: true,
      tag: [tone, st], tagKind: 'job', href: `/projects/${j.id}`, hi: j.status === 'in_progress' });
  }
  for (const v of Object.values(nextVisit)) {
    ev.push({ id: `v-${v.id}`, kind: 'war', date: at(v.visit_date, v.scheduled_start), title: v.title,
      sub: v.job_number, tag: ['info', 'next_visit'], tagKind: 'rsc', href: `/projects/${v.id}`, hi: true });
  }
  for (const q of quotes) {
    ev.push({ id: `q-${q.id}`, kind: 'ang', date: at(q.decided_at, q.sent_at, q.created_at),
      title: [q.quote_number, q.title].filter(Boolean).join(' · '), sub: q.job_number,
      amount: num(q.gross_total), gross: true, views: q.viewed_count || 0,
      tag: [QUOTE_TAG[q.status] || 'muted', q.status], tagKind: 'quote', href: `/quotes/${q.id}` });
  }
  for (const i of invoices) {
    const s = invoiceState(i);
    const draft = i.status === 'draft';
    ev.push({ id: `i-${i.id}`, kind: receivable(i) ? 'rgb' : 'rg', date: at(i.issue_date, i.created_at),
      title: i.invoice_number || null, draft, sub: [i.job_number, i.job_title].filter(Boolean).join(' · '),
      amount: num(draft ? (i.draft_gross ?? i.gross_total) : i.gross_total), gross: true,
      due: receivable(i) ? i.due_date : null, outstanding: receivable(i) ? num(i.outstanding) : 0,
      tag: [s.tone, s.key], tagKind: 'inv',
      href: draft ? `/invoices/${i.id}/edit` : `/my-invoices?q=${encodeURIComponent(i.invoice_number || '')}` });
  }
  for (const p of payments) {
    ev.push({ id: `p-${p.id}`, kind: 'pay', date: at(p.paid_on), title: p.invoice_number, method: p.method,
      amount: num(p.amount), tag: ['ok', 'payment'], tagKind: 'rsc',
      href: `/my-invoices?q=${encodeURIComponent(p.invoice_number || '')}` });
  }
  for (const c of contracts) {
    ev.push({ id: `c-${c.id}`, kind: 'war', contract: true, date: at(c.starts_on, c.created_at), title: c.title,
      cadence: c.cadence, amount: (c.billing && c.billing !== 'per_visit') ? null : num(c.price_per_visit) || null,
      tag: c.active ? ['ok', 'active'] : ['muted', 'ended'], tagKind: 'rsc', href: '/recurring' });
  }
  return ev.filter((e) => e.date).sort((a, b) => b.date - a.date);
}

/** Events in month groups, newest first: [{ key: '2026-12', date, items }]. */
export function byMonth(events) {
  const out = [];
  for (const e of events) {
    const key = `${e.date.getFullYear()}-${String(e.date.getMonth() + 1).padStart(2, '0')}`;
    const last = out[out.length - 1];
    if (last && last.key === key) last.items.push(e);
    else out.push({ key, date: new Date(e.date.getFullYear(), e.date.getMonth(), 1), items: [e] });
  }
  return out;
}

/**
 * Offene Punkte: what still wants doing for this customer, the most
 * pressing first. Each `{ id, kind, ... , href }`; the screen words it.
 */
export function openPoints({ jobs = [], invoices = [], quotes = [], contracts = [] }, limit = 5) {
  const out = [];
  const owed = invoices.filter(receivable)
    .sort((a, b) => (a.due_date || '9999').localeCompare(b.due_date || '9999'));
  const today = new Date(); today.setHours(0, 0, 0, 0);
  for (const i of owed) {
    const late = i.due_date && new Date(i.due_date) < today;
    out.push({ id: `i-${i.id}`, kind: late ? 'overdue' : 'invoice', rank: late ? 0 : 3, number: i.invoice_number,
      amount: num(i.outstanding), due: i.due_date,
      href: `/my-invoices?q=${encodeURIComponent(i.invoice_number || '')}` });
  }
  for (const j of jobs) {
    if (j.mode === 'recurring') continue;
    const rank = { in_progress: 1, completed: 2, scheduled: 4, accepted: 4 }[j.status];
    if (rank == null) continue;
    out.push({ id: `j-${j.id}`, kind: `job_${j.status}`, rank, title: j.title, number: j.job_number,
      start: j.scheduled_start, href: `/projects/${j.id}` });
  }
  for (const q of quotes) {
    if (!['sent', 'viewed', 'negotiating'].includes(q.status)) continue;
    out.push({ id: `q-${q.id}`, kind: 'quote', rank: 5, number: q.quote_number, title: q.title,
      at: q.sent_at, views: q.viewed_count || 0, href: `/quotes/${q.id}` });
  }
  for (const c of contracts) {
    if (!c.active || !c.next_visit) continue;
    out.push({ id: `c-${c.id}`, kind: 'visit', rank: 6, title: c.title, at: c.next_visit, href: '/schedule' });
  }
  return out.sort((a, b) => a.rank - b.rank).slice(0, limit);
}

/** Money in by year, oldest first, empty years filled: from the first year
 *  anything was paid, at most the last four. */
export function yearBars(paidByYear = [], year = new Date().getFullYear(), n = 4) {
  const m = new Map(paidByYear.map((r) => [Number(r.year), num(r.paid)]));
  /* From the first year money came in, at most n years back. */
  const first = Math.max(Math.min(year, ...m.keys()), year - n + 1);
  const out = [];
  for (let y = first; y <= year; y += 1) out.push({ year: y, paid: m.get(y) || 0 });
  return out;
}
