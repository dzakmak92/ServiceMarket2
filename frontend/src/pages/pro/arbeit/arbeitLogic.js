/* The arithmetic behind Aufträge and Projekte on the desktop: which week the
   day tiles show, which job lands on which day, which bucket a job sits in,
   and where a project's bar starts and ends on the Bauzeiten strip.

   Kept free of React so `arbeitLogic.test.mjs` runs it under plain node.
   Every date here is local: a job booked for Monday 07:30 in Linz is a
   Monday job, whatever UTC says. */

export const DAY = 86400000;

export const startOfDay = (v) => {
  const d = new Date(v);
  return new Date(d.getFullYear(), d.getMonth(), d.getDate());
};
export const addDays = (v, n) => {
  const d = new Date(v);
  return new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
};
export const mondayOf = (v) => {
  const d = startOfDay(v);
  return addDays(d, -((d.getDay() + 6) % 7));
};
export const sameDay = (a, b) => startOfDay(a).getTime() === startOfDay(b).getTime();
export const dayKeyOf = (v) => {
  const d = new Date(v);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};

/** ISO 8601 week number (Monday weeks, week 1 holds the first Thursday). */
export function isoWeek(v) {
  const d = startOfDay(v);
  const thu = addDays(d, 3 - ((d.getDay() + 6) % 7));
  const jan4 = new Date(thu.getFullYear(), 0, 4);
  const firstThu = addDays(jan4, 3 - ((jan4.getDay() + 6) % 7));
  return 1 + Math.round((thu - firstThu) / (7 * DAY));
}

/**
 * The five working days the Aufträge tiles show.
 *
 * On a Saturday or Sunday the week that is over is no use to plan from, so
 * the tiles move on to the coming Monday. `offset` pages whole weeks.
 */
export function workWeek(today, offset = 0) {
  const t = startOfDay(today);
  const wd = t.getDay();
  const base = wd === 0 || wd === 6 ? addDays(mondayOf(t), 7) : mondayOf(t);
  const monday = addDays(base, offset * 7);
  const days = [0, 1, 2, 3, 4].map((i) => addDays(monday, i));
  return { monday, days, friday: days[4], kw: isoWeek(monday) };
}

/** A job's booked span, or null when it has no date. An end before the
 *  start (or none) collapses to the start. */
export function spanOf(job) {
  if (!job?.scheduled_start) return null;
  const start = new Date(job.scheduled_start);
  if (Number.isNaN(start.getTime())) return null;
  let end = job.scheduled_end ? new Date(job.scheduled_end) : start;
  if (Number.isNaN(end.getTime()) || end < start) end = start;
  return { start, end };
}

/** Whether a job is on site that day: its span touches the day. */
export function onDay(job, day) {
  const s = spanOf(job);
  if (!s) return false;
  const from = startOfDay(day).getTime();
  const to = addDays(day, 1).getTime();
  return s.start.getTime() < to && s.end.getTime() >= from;
}

/** Cancelled and closed jobs are not work anybody turns up for. */
export const ON_SITE = (j) => !['cancelled', 'closed', 'lead', 'quoted'].includes(j?.status);

/**
 * Where a job sits on the Aufträge / Projekte list.
 *   run  – work under way          done – finished, not yet invoiced
 *   plan – agreed, waiting to start ask  – enquiry or open quote
 *   past – invoiced, closed or cancelled
 */
export function bucketOf(job) {
  switch (job?.status) {
    case 'in_progress': return 'run';
    case 'completed': return 'done';
    case 'accepted': case 'scheduled': return 'plan';
    case 'lead': case 'quoted': return 'ask';
    default: return 'past';
  }
}
export const CHIP_OF = { run: 'now', done: 'now', plan: 'now', ask: 'ask', past: 'past' };

/** "07.–08.01.", "28.12.–04.01.", "28.12." — the short date the rows carry. */
export function shortRange(start, end) {
  if (!start) return '';
  const dd = (d) => String(d.getDate()).padStart(2, '0');
  const mm = (d) => String(d.getMonth() + 1).padStart(2, '0');
  const a = new Date(start);
  const b = end ? new Date(end) : a;
  if (sameDay(a, b)) return `${dd(a)}.${mm(a)}.`;
  if (a.getMonth() === b.getMonth() && a.getFullYear() === b.getFullYear()) return `${dd(a)}.–${dd(b)}.${mm(b)}.`;
  return `${dd(a)}.${mm(a)}.–${dd(b)}.${mm(b)}.`;
}

/**
 * The Bauzeiten strip: `weeks` whole weeks starting the Monday a week before
 * the current one, so last week's finished work and the next six are in view.
 */
export function bauWindow(today, weeks = 8) {
  const start = addDays(mondayOf(today), -7);
  const days = weeks * 7;
  const end = addDays(start, days);
  const ticks = Array.from({ length: weeks }, (_, i) => {
    const d = addDays(start, i * 7);
    return { kw: isoWeek(d), at: (i * 7) / days, monday: d };
  });
  const todayAt = (startOfDay(today) - start) / DAY / days;
  return { start, end, days, ticks, todayAt };
}

/**
 * One project's bar on the strip, as fractions of its width. `done` is the
 * part before today, so the bar reads "this much is behind us". Null when the
 * project has no dates or lies wholly outside the window.
 */
export function barOf(job, win, today) {
  const s = spanOf(job);
  if (!s) return null;
  const a = startOfDay(s.start);
  const b = addDays(s.end, 1);
  if (b <= win.start || a >= win.end) return null;
  const clip = (d) => Math.min(Math.max((d - win.start) / DAY / win.days, 0), 1);
  const left = clip(a);
  const right = clip(b);
  const now = clip(startOfDay(today));
  const done = Math.min(Math.max(now - left, 0), right - left);
  return { left, width: right - left, done, cutLeft: a < win.start, cutRight: b > win.end };
}

/** A phase (job task) as a step: done, now or still to come. */
export const phaseState = (task) => (task?.column_key === 'done' ? 'done'
  : task?.column_key === 'doing' ? 'now' : 'next');

/** Phases in the order they happen: by due date, undated last, then as sorted. */
export function orderPhases(tasks) {
  return [...(tasks || [])].sort((x, y) => {
    const a = x.due_date || '9999';
    const b = y.due_date || '9999';
    if (a !== b) return a < b ? -1 : 1;
    return (x.sort_order || 0) - (y.sort_order || 0);
  });
}

export function phaseProgress(tasks) {
  const list = tasks || [];
  const done = list.filter((t) => t.column_key === 'done').length;
  const now = list.filter((t) => t.column_key === 'doing').length;
  return { done, now, next: list.length - done - now, total: list.length,
    pct: list.length ? Math.round((done / list.length) * 100) : 0 };
}

/** Case-insensitive search over the fields a row shows. */
export function matches(job, q) {
  const s = (q || '').trim().toLowerCase();
  if (!s) return true;
  return [job.title, job.customer_name, job.job_number, job.customer_city, job.site_city]
    .some((v) => (v || '').toLowerCase().includes(s));
}

/** A `date` column ("2026-12-09") as a local day — `new Date(str)` reads it
 *  as UTC midnight, which is the previous evening west of Greenwich. */
export function parseDay(s) {
  if (!s) return null;
  const [y, m, d] = String(s).slice(0, 10).split('-').map(Number);
  if (!y || !m || !d) return null;
  return new Date(y, m - 1, d);
}
