/* The arithmetic behind Wartung (design 14/15): which visit of a contract is
   done, running or still to come, what is billed and what is not, which
   group a contract sits in and the four figures on top.

   Kept free of React so `wartungLogic.test.mjs` runs it under plain node.
   Every amount is the contract's own price per visit or a real invoice;
   nothing is estimated. Dates are local days ("2026-12-28"). */

export const CADENCES = ['weekly', 'fortnightly', 'monthly', 'quarterly', 'every_n_months', 'yearly',
  'seasonal', 'on_demand'];
export const EVERY_N = 'every_n_months';
export const NEEDS_WEEKDAY = new Set(['weekly', 'fortnightly']);
// The API generates nothing for these: they are triggered by conditions, not
// by a calendar.
export const NO_SCHEDULE = new Set(['seasonal', 'on_demand']);

const DAY = 86400000;
const PER_YEAR = { weekly: 52, fortnightly: 26, monthly: 12, quarterly: 4, yearly: 1 };
const DONE = new Set(['completed', 'invoiced', 'closed']);

const num = (v) => Number(v || 0);
const round2 = (v) => Math.round(v * 100) / 100;

/** A `date` column as a local day; null when empty or unreadable. */
export function parseDay(s) {
  if (!s) return null;
  const [y, m, d] = String(s).slice(0, 10).split('-').map(Number);
  if (!y || !m || !d) return null;
  return new Date(y, m - 1, d);
}
export const startOfDay = (v) => { const d = new Date(v); return new Date(d.getFullYear(), d.getMonth(), d.getDate()); };
export const dayKey = (v) => {
  const d = new Date(v);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};
const daysBetween = (a, b) => Math.round((startOfDay(b) - startOfDay(a)) / DAY);

/** Visits a year by the contract's rhythm; null where there is no calendar. */
export function visitsPerYear(c) {
  if (!c) return null;
  if (c.cadence === EVERY_N) {
    const n = num(c.interval_months);
    return n > 0 ? 12 / n : null;
  }
  return PER_YEAR[c.cadence] ?? null;
}

/** Billed with its month or quarter instead of per visit. */
export const isPeriod = (billing) => billing === 'monthly' || billing === 'quarterly';

/** Net value a year: price × visits a year, or null (no price, no rhythm).
 *  Billed by month or quarter: twelve times the monthly price. */
export function yearValue(c) {
  if (isPeriod(c?.billing)) return c.price_per_month == null ? null : round2(num(c.price_per_month) * 12);
  const per = visitsPerYear(c);
  if (per == null || c?.price_per_visit == null) return null;
  return round2(num(c.price_per_visit) * per);
}

/** Invoices of a visit, split into the one that counts and an open draft.
 *  A cancelled invoice or its Storno counts as not billed. */
export function billOf(jobId, invoices) {
  const mine = (invoices || []).filter((i) => i.job_id === jobId && i.type !== 'storno' && !i.cancelled_at);
  const issued = mine.find((i) => i.status !== 'draft') || null;
  const draft = issued ? null : mine.find((i) => i.status === 'draft') || null;
  const paid = !!issued && (issued.payment_state === 'paid' || (num(issued.outstanding) <= 0 && num(issued.gross_total) > 0));
  return { issued, draft, paid };
}

/** The day a visit takes place: where it was moved to in the calendar, else
 *  the day of the contract's rhythm (`visit_date` stays that). */
export function visitDay(v) {
  const s = v?.scheduled_start ? new Date(v.scheduled_start) : null;
  return s && !Number.isNaN(+s) ? startOfDay(s) : parseDay(v?.visit_date);
}

/** done (finished), now (running or today), next (to come), off (cancelled). */
export function visitState(v, today) {
  if (v.status === 'cancelled') return 'off';
  if (DONE.has(v.status)) return 'done';
  if (v.status === 'in_progress') return 'now';
  const d = visitDay(v);
  if (d && daysBetween(today, d) === 0) return 'now';
  return 'next';
}

/**
 * Everything the screens show about one contract, from its visits and the
 * invoices of those visits.
 */
export function summarize(contract, visits, invoices, today) {
  const price = contract?.price_per_visit == null ? null : num(contract.price_per_visit);
  const list = [...(visits || [])]
    .sort((a, b) => String(a.visit_date).localeCompare(String(b.visit_date)))
    .map((v, i) => {
      const bill = billOf(v.id, invoices);
      return { ...v, n: i + 1, state: visitState(v, today), bill, day: visitDay(v) };
    })
    .sort((a, b) => (a.day || 0) - (b.day || 0));
  const live = list.filter((v) => v.state !== 'off');
  const done = live.filter((v) => v.state === 'done');
  // A visit billed with its period is no visit to bill, unless the pro has
  // begun an invoice of its own for it (extra work).
  const own = live.filter((v) => !v.by_period);
  const toBill = done.filter((v) => !v.bill.issued && (!v.by_period || v.bill.draft));
  const billed = done.filter((v) => v.bill.issued);
  const current = live.find((v) => v.state === 'now') || null;
  const upcoming = live.filter((v) => v.state === 'next' && v.day && v.day >= startOfDay(today));
  const next = current || upcoming[0] || null;
  const ends = parseDay(contract?.ends_on);
  const left = ends ? daysBetween(today, ends) : null;
  return {
    list, live, done, toBill, billed, current, next, upcoming,
    total: live.length,
    billedNet: round2(billed.reduce((s, v) => s + num(v.bill.issued.net_total), 0)),
    paidGross: round2(billed.reduce((s, v) => s + num(v.bill.issued.paid_total), 0)),
    toBillNet: price == null ? null : round2(toBill.filter((v) => !v.by_period).length * price),
    openNet: price == null ? null : round2((upcoming.filter((v) => !v.by_period).length + (current && !current.by_period ? 1 : 0)) * price),
    plannedNet: price == null ? null : round2(own.length * price),
    ended: left != null && left < 0,
    endsSoon: left != null && left >= 0 && left <= 60,
  };
}

/** The tag on a row: what needs doing first. */
export function chipOf(contract, s) {
  if (!contract.active) return { tone: 'muted', key: 'rsw_chip_paused' };
  if (s.ended) return { tone: 'muted', key: 'rsw_chip_ended' };
  if (s.toBill.length) return { tone: 'warn', key: 'rsw_chip_bill' };
  if (s.endsSoon) return { tone: 'bad', key: 'rsw_chip_ends', d: parseDay(contract.ends_on) };
  return { tone: 'ok', key: 'rsw_chip_active' };
}

/** Sunday night of the current week, local. */
const weekEnd = (today) => {
  const d = startOfDay(today);
  return new Date(d.getFullYear(), d.getMonth(), d.getDate() + (7 - ((d.getDay() + 6) % 7)));
};

/** week: something this week or to bill · later · paused · ended. */
export function groupOf(contract, s, today) {
  if (!contract.active) return 'paused';
  if (s.ended) return 'ended';
  if (s.toBill.length || s.current) return 'week';
  if (s.next?.day && s.next.day < weekEnd(today)) return 'week';
  return 'later';
}

export const GROUPS = ['week', 'later', 'ended', 'paused'];
export const CHIPS = { active: ['week', 'later', 'ended'], paused: ['paused'], all: GROUPS };

export function filterOf(v) { return Object.prototype.hasOwnProperty.call(CHIPS, v) ? v : 'active'; }

/** Case-insensitive search over title and customer. */
export function matches(c, q) {
  const s = (q || '').trim().toLowerCase();
  if (!s) return true;
  return [c.title, c.customer_name].some((v) => (v || '').toLowerCase().includes(s));
}

/**
 * Contracts into their groups, soonest visit first. `sums` maps a contract
 * id to its summary.
 */
export function groupContracts(contracts, sums, today, chip = 'active', q = '') {
  const want = CHIPS[filterOf(chip)];
  const by = Object.fromEntries(GROUPS.map((g) => [g, []]));
  (contracts || []).forEach((c) => {
    const s = sums[c.id];
    if (!s || !matches(c, q)) return;
    by[groupOf(c, s, today)].push(c);
  });
  const when = (c) => (sums[c.id].next?.day ? dayKey(sums[c.id].next.day) : '9999');
  Object.values(by).forEach((l) => l.sort((a, b) => when(a).localeCompare(when(b)) || String(a.title).localeCompare(String(b.title))));
  return want.map((g) => ({ key: g, rows: by[g] })).filter((g) => g.rows.length);
}

export function chipCounts(contracts, sums, today) {
  const out = { active: 0, paused: 0, all: 0 };
  (contracts || []).forEach((c) => {
    const s = sums[c.id];
    if (!s) return;
    const g = groupOf(c, s, today);
    out.all += 1;
    if (CHIPS.active.includes(g)) out.active += 1;
    if (g === 'paused') out.paused += 1;
  });
  return out;
}

/** The four figures over the list. */
export function figures(contracts, sums, today) {
  const t0 = startOfDay(today);
  const running = (contracts || []).filter((c) => c.active && sums[c.id] && !sums[c.id].ended);
  const paused = (contracts || []).filter((c) => !c.active).length;
  const ending = running.filter((c) => sums[c.id].endsSoon)
    .map((c) => parseDay(c.ends_on)).sort((a, b) => a - b);
  const month = { n: 0, billed: 0, open: 0, today: 0 };
  let toBillNet = 0;
  const toBill = [];
  (contracts || []).forEach((c) => {
    const s = sums[c.id];
    if (!s) return;
    s.live.forEach((v) => {
      if (!v.day || v.day.getMonth() !== t0.getMonth() || v.day.getFullYear() !== t0.getFullYear()) return;
      month.n += 1;
      if (v.bill.issued) month.billed += 1;
      else if (v.state === 'done' && !v.by_period) month.open += 1;
      if (daysBetween(t0, v.day) === 0) month.today += 1;
    });
    if (s.toBillNet) toBillNet += s.toBillNet;
    s.toBill.forEach((v) => toBill.push({ c, v }));
  });
  let worth = 0;
  let visits = 0;
  running.forEach((c) => {
    const y = yearValue(c);
    if (y != null) { worth += y; visits += visitsPerYear(c) || 0; }
  });
  return {
    active: running.length, paused, ending: ending.length, endingFirst: ending[0] || null,
    month, worth: round2(worth), worthVisits: Math.round(visits),
    toBillNet: round2(toBillNet), toBill,
  };
}

/* ── the form's billing fields ─────────────────────────────────────── */

const monthFirst = (today, n = 0) => { const d = startOfDay(today); return dayKey(new Date(d.getFullYear(), d.getMonth() + n, 1)); };

/** Whether the form agrees a new rhythm or monthly price on a contract. */
export function billingChanged(form, contract) {
  if (!contract) return isPeriod(form.billing);
  if (form.billing !== contract.billing) return true;
  if (!isPeriod(form.billing) || form.price_per_month === '' || form.price_per_month == null) return false;
  return contract.price_per_month == null || num(form.price_per_month) !== num(contract.price_per_month);
}

/**
 * The day a new rhythm or price is proposed to count from. A new contract:
 * its start, but never a month already over (that would draft old invoices
 * at once). A contract that never had its monthly price: this month. Every
 * other change: next month, so no month is split without being asked.
 */
export function billingFromDefault(form, contract, today) {
  if (!contract) return form.starts_on > monthFirst(today) ? form.starts_on : monthFirst(today);
  const day = isPeriod(contract.billing) && contract.price_per_month == null
    ? monthFirst(today) : monthFirst(today, 1);
  return form.starts_on > day ? form.starts_on : day;
}

/** Whether drafts for months already over will be due at once. */
export const billsBackwards = (from, today) => !!from && from < monthFirst(today);
