/**
 * The three-week board's arithmetic: which kind an appointment is, which days
 * a Baustelle covers, where two of them collide, and how many hours a day
 * holds.
 *
 * Kept apart from the component for the same reason `schedule.js` is: this
 * is the part with edge cases (a job that starts before the window, a weekend
 * in the middle of a run, an end exactly at midnight), and it is easier to
 * test as plain functions than through a rendered grid.
 *
 * No imports on purpose — `node src/utils/board.test.mjs` runs it as is.
 */

const DAY_MS = 86400000;

const toMs = (v) => (v instanceof Date ? v.getTime() : new Date(v).getTime());
const midnight = (v) => { const d = new Date(toMs(v)); d.setHours(0, 0, 0, 0); return d; };
export const keyOf = (v) => {
  const d = new Date(toMs(v));
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};
const isWeekend = (d) => d.getDay() === 0 || d.getDay() === 6;

/** Whole local days from a to b — by calendar date, so a DST night does not
 *  turn into 0.96 of a day. */
const dayDiff = (a, b) => Math.round((midnight(b) - midnight(a)) / DAY_MS);

/** ISO 8601 week number — the KW printed on every Austrian wall calendar. */
export function isoWeek(v) {
  const d = midnight(v);
  d.setDate(d.getDate() + 3 - ((d.getDay() + 6) % 7));
  const jan4 = new Date(d.getFullYear(), 0, 4);
  return 1 + Math.round(((d - jan4) / DAY_MS - 3 + ((jan4.getDay() + 6) % 7)) / 7);
}

/**
 * What an appointment is, as the board colours it.
 *
 *   war   a visit of a maintenance contract (mode recurring)
 *   bes   a date on an enquiry or an open quote — a site visit, not an order
 *         (the API only moves such a job on when the order is confirmed)
 *   proj  a stage of a project
 *   job   everything else: an Auftrag
 */
export function kindOf(a = {}) {
  if (a.mode === 'recurring') return 'war';
  if (a.status === 'lead' || a.status === 'quoted') return 'bes';
  if (a.mode === 'project') return 'proj';
  return 'job';
}

/** Kinds that get a lane of their own (a Baustelle), and kinds that share
 *  one lane per kind as small time chips. */
export const LANE_KINDS = ['job', 'proj'];
export const CHIP_KINDS = ['war', 'bes'];
export const KINDS = ['job', 'proj', 'war', 'bes'];

/** The window: `n` days from `start`, each with what the header needs. */
export function buildDays(start, n = 21, today = new Date()) {
  const first = midnight(start);
  const tk = keyOf(today);
  return Array.from({ length: n }, (_, i) => {
    const d = new Date(first); d.setDate(first.getDate() + i);
    return { i, date: d, key: keyOf(d), we: isWeekend(d), today: keyOf(d) === tk, kw: isoWeek(d),
             mo: d.getDay() === 1 };
  });
}

/** The last calendar day an appointment occupies. An end at exactly
 *  midnight belongs to the day before — 08:00 to 00:00 is one day, not two. */
function lastDay(a) {
  const s = toMs(a.start);
  const e = Math.max(s, toMs(a.end ?? a.start));
  return midnight(e > s ? e - 1 : s);
}

/** Does the appointment cover more than one calendar day? */
export const isMultiDay = (a) => dayDiff(a.start, lastDay(a)) > 0;

/**
 * The days an appointment really works, as a Set of day keys.
 *
 * A Baustelle from Thursday to Tuesday is not worked on Saturday and Sunday
 * unless it says so — it began or ends on one of them. Weekend days in the
 * middle are dropped, which is what lets the board draw a dashed link across
 * the weekend instead of a bar claiming it. A job entirely on a weekend
 * keeps its days.
 */
export function workDays(a) {
  const first = midnight(a.start);
  const last = lastDay(a);
  const n = Math.min(dayDiff(first, last), 400);
  const out = [];
  for (let i = 0; i <= n; i += 1) {
    const d = new Date(first); d.setDate(first.getDate() + i);
    const edge = i === 0 || i === n;
    if (!isWeekend(d) || edge) out.push(keyOf(d));
  }
  return out;
}

/**
 * The bars for one Baustelle inside the window: runs of consecutive worked
 * days, each with its first column, its end column (exclusive) and the
 * worked-day numbers it covers ("Tag 3–5"), counted from the job's real
 * first day even when that is before the window.
 */
export function runsIn(a, days) {
  const worked = workDays(a);
  const pos = new Map(worked.map((k, i) => [k, i + 1]));
  const runs = [];
  let cur = null;
  days.forEach((d) => {
    if (pos.has(d.key)) {
      if (cur && cur.b === d.i) { cur.b = d.i + 1; cur.to = pos.get(d.key); }
      else { cur = { a: d.i, b: d.i + 1, from: pos.get(d.key), to: pos.get(d.key) }; runs.push(cur); }
    }
  });
  const total = worked.length;
  return runs.map((r, i) => ({ ...r, total, first: i === 0, last: i === runs.length - 1,
    /* the job goes on past the window's right edge */
    more: i === runs.length - 1 && worked[worked.length - 1] > days[days.length - 1].key,
    /* and began before its left edge */
    before: i === 0 && worked[0] < days[0].key }));
}

/**
 * An appointment as one block per day it is worked, each with that day's
 * hours. 4 Jan 08:00 to 6 Jan 16:00 is three blocks 08:00–16:00, not one of
 * 56 hours on the 4th: the day, week and month views place, count and check
 * these blocks. An end that is not later in the day than the start says
 * nothing about the hours; then a full 8 h count. Work over one midnight is
 * cut there. Blocks of a longer job carry `multi`, the real `jobStart` and
 * `jobEnd`, and which worked day this is (`dayNo` of `dayTotal`).
 */
export function blocksOf(a) {
  const s = toMs(a.start); const e = Math.max(s, toMs(a.end ?? a.start));
  if (!isMultiDay(a)) return [a];
  const job = { multi: true, jobStart: new Date(s), jobEnd: new Date(e) };
  if (e - s < DAY_MS) {
    const cut = midnight(e);
    return [{ ...a, ...job, start: new Date(s), end: cut, dayNo: 1, dayTotal: 2 },
      { ...a, ...job, start: cut, end: new Date(e), dayNo: 2, dayTotal: 2 }];
  }
  const from = new Date(s); const to = new Date(e);
  const days = workDays(a);
  return days.map((k, i) => {
    const [y, m, d] = k.split('-').map(Number);
    const start = new Date(y, m - 1, d, from.getHours(), from.getMinutes());
    let end = new Date(y, m - 1, d, to.getHours(), to.getMinutes());
    if (end <= start) end = new Date(Math.min(+start + 8 * 3600000, +new Date(y, m - 1, d + 1)));
    return { ...a, ...job, start, end, dayNo: i + 1, dayTotal: days.length };
  });
}

/** The blocks of a list that lie on the `n` days from `from`. */
export function blocksIn(list, from, n = 1) {
  const last = midnight(from); last.setDate(last.getDate() + n - 1);
  const a = keyOf(from); const b = keyOf(last);
  return list.flatMap(blocksOf).filter((x) => keyOf(x.start) >= a && keyOf(x.start) <= b)
    .sort((x, y) => toMs(x.start) - toMs(y.start));
}

/** Blocks of one day that share time stand side by side: which lane of how
 *  many. Blocks that only meet through others share the same lane count. */
export function lanesOf(list) {
  const sorted = [...list].sort((x, y) => toMs(x.start) - toMs(y.start));
  const out = new Map();
  let group = []; let until = -Infinity;
  const close = () => {
    const n = Math.max(0, ...group.map((g) => g.lane + 1));
    group.forEach((g) => out.set(g.id, { lane: g.lane, lanes: n }));
    group = [];
  };
  sorted.forEach((x) => {
    const s = toMs(x.start); const e = toMs(x.end);
    if (s >= until) { close(); until = -Infinity; }
    let lane = 0;
    while (group.some((g) => g.lane === lane && g.end > s)) lane += 1;
    group.push({ id: x.id, lane, end: e });
    until = Math.max(until, e);
  });
  close();
  return out;
}

/** Hours of one appointment on one of its days: its blocks of that day. */
export function hoursOn(a, key) {
  return blocksOf(a).filter((b) => keyOf(b.start) === key)
    .reduce((h, b) => h + Math.max(0, toMs(b.end) - toMs(b.start)) / 3600000, 0);
}

/**
 * Where the pro is booked twice, from today on.
 *
 * Two rules, because a solo business's calendar has two shapes in it:
 *
 *  · two appointments on the same day whose times overlap — one person
 *    cannot be in two kitchens at 15:00;
 *  · two Baustellen that both run over the same working day.
 *
 * A short visit during a long Baustelle is *not* reported: leaving the site
 * at 13:30 for a maintenance call is how the trade works, and warning about
 * every one of them would teach the pro to ignore the warning.
 *
 * Returns [{ a, b, days: [key…] }] — each pair once, earliest first.
 */
export function findClashes(list = [], fromKey = keyOf(new Date())) {
  const out = [];
  const single = list.filter((x) => !isMultiDay(x));
  const multi = list.filter((x) => isMultiDay(x));
  for (let i = 0; i < single.length; i += 1) {
    for (let j = i + 1; j < single.length; j += 1) {
      const x = single[i]; const y = single[j];
      const k = keyOf(x.start);
      if (k < fromKey || k !== keyOf(y.start)) continue;
      if (toMs(x.start) < toMs(y.end) && toMs(y.start) < toMs(x.end)) out.push({ a: x, b: y, days: [k] });
    }
  }
  for (let i = 0; i < multi.length; i += 1) {
    const wi = new Set(workDays(multi[i]));
    for (let j = i + 1; j < multi.length; j += 1) {
      const both = workDays(multi[j]).filter((k) => wi.has(k) && k >= fromKey);
      if (both.length) out.push({ a: multi[i], b: multi[j], days: both });
    }
  }
  return out.sort((p, q) => (p.days[0] < q.days[0] ? -1 : p.days[0] > q.days[0] ? 1 : 0));
}

/** A run of day keys as people say it: "07.–08.01." or "29.12.". */
export function dayRange(keys = []) {
  if (!keys.length) return '';
  const f = (k, withMonth = true) => {
    const [, m, d] = k.split('-');
    return withMonth ? `${d}.${m}.` : `${d}.`;
  };
  const a = keys[0]; const b = keys[keys.length - 1];
  if (a === b) return f(a);
  return a.slice(0, 7) === b.slice(0, 7) ? `${f(a, false)}–${f(b)}` : `${f(a)}–${f(b)}`;
}

/** First to last day as people write it: "4.–6. Jän.", "13. Dez. – 28. Jän.",
 *  and just "4. Jän." for one day. */
export function dateRange(start, end, locale = 'de-AT') {
  const a = midnight(start); const b = lastDay({ start, end });
  const f = (d) => d.toLocaleDateString(locale, { day: 'numeric', month: 'short' });
  if (+a === +b) return f(a);
  if (a.getMonth() !== b.getMonth() || a.getFullYear() !== b.getFullYear()) return `${f(a)} – ${f(b)}`;
  /* "4.–6. Jän.": only where the day comes first and the month after it. */
  return f(b).startsWith(String(b.getDate()))
    ? `${a.getDate()}${f(b).startsWith(`${b.getDate()}.`) ? '.' : ''}–${f(b)}` : `${f(a)} – ${f(b)}`;
}

/** Calendar days from the first to the last, both counted. */
export const daysOf = (start, end) => dayDiff(start, lastDay({ start, end })) + 1;
