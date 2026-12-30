/* Locked bookkeeping periods on the screen (W3-BOOKS, migration 108).

   The server decides; these helpers only say which row to mark and which
   periods the lock form offers. A lock is {id, kind, label, start, end,
   active}, with `start` and `end` as inclusive ISO dates. */

const iso = (v) => (v ? String(v).slice(0, 10) : '');

/** The active lock a date (YYYY-MM-DD…) falls in, or null. A quarter wins
    over a month inside it, as on the server. */
export function lockFor(locks, date) {
  const d = iso(date);
  if (!d || !Array.isArray(locks)) return null;
  const hits = locks.filter((l) => l && l.active !== false && iso(l.start) <= d && d <= iso(l.end));
  if (!hits.length) return null;
  return hits.find((l) => l.kind === 'quarter') || hits[0];
}

/** Whether month or quarter `number` of `year` has ended by `today`
    (YYYY-MM-DD): only an ended period can be locked. */
export function periodEnded(kind, year, number, today) {
  const lastMonth = kind === 'quarter' ? number * 3 : number;
  const endYear = lastMonth === 12 ? year + 1 : year;
  const endMonth = lastMonth === 12 ? 1 : lastMonth + 1;
  const firstAfter = `${endYear}-${String(endMonth).padStart(2, '0')}-01`;
  return firstAfter <= iso(today);
}

/** The periods of `year` the lock form offers: ended, and not already
    locked as that kind. [{number, label}] */
export function lockablePeriods(kind, year, today, locks) {
  const count = kind === 'quarter' ? 4 : 12;
  const out = [];
  for (let n = 1; n <= count; n += 1) {
    if (!periodEnded(kind, year, n, today)) continue;
    const label = kind === 'quarter' ? `Q${n}/${year}` : `${String(n).padStart(2, '0')}/${year}`;
    const taken = (locks || []).some((l) => l.active !== false && l.kind === kind && l.label === label);
    if (!taken) out.push({ number: n, label });
  }
  return out;
}

/** The fields an expense history entry shows, in a stable order, without
    the bookkeeping noise (ids, timestamps). */
const SHOWN = ['expense_date', 'vendor', 'category', 'description', 'net_amount', 'vat_rate',
  'vat_amount', 'gross_amount', 'vat_deductible', 'payment_method', 'job_id', 'filename',
  'storage_ref', 'needs_review'];

/* The job link is an id: the history says that it was set, removed or
   changed, never the raw id. */
function jobNote(before, after) {
  if (before && after) return 'changed';
  return after ? 'linked' : 'unlinked';
}

export function historyChanges(entry) {
  if (!entry) return [];
  const before = entry.before || {};
  const after = entry.after || {};
  if (entry.action === 'updated') {
    return SHOWN.filter((k) => k in after || k in before)
      .map((k) => (k === 'job_id'
        ? { field: k, note: jobNote(before[k], after[k]) }
        : { field: k, before: before[k] ?? null, after: after[k] ?? null }));
  }
  const row = entry.action === 'deleted' ? before : after;
  return SHOWN.filter((k) => row[k] !== null && row[k] !== undefined && row[k] !== '')
    .map((k) => (k === 'job_id'
      ? { field: k, note: 'linked' }
      : { field: k, before: entry.action === 'deleted' ? row[k] : null,
        after: entry.action === 'deleted' ? null : row[k] }));
}

/* Which locks a receipt row is judged by. Until the list has loaded the
   answer is "unknown" (no edit or delete offered yet); when loading failed
   the row is not marked, and the screen says the locks are unknown — the
   server still refuses a write into a locked period. */
export function rowLock(state, date) {
  if (!state || state.loading) return { known: false, lock: null };
  if (state.error) return { known: false, lock: null, failed: true };
  return { known: true, lock: lockFor(state.locks, date) };
}

/* The query of an accountant export: {year} plus month or quarter. */
export function exportParams(kind, number, year) {
  const p = { year: Number(year) };
  if (kind === 'month') p.month = Number(number);
  else if (kind === 'quarter') p.quarter = Number(number);
  return p;
}

export function exportFileName(kind, number, year) {
  if (kind === 'month') return `Buchhaltung-${year}-${String(number).padStart(2, '0')}.zip`;
  if (kind === 'quarter') return `Buchhaltung-${year}-Q${number}.zip`;
  return `Buchhaltung-${year}.zip`;
}
