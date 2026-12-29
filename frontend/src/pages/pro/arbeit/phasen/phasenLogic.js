/* The arithmetic behind "Phasen bearbeiten" (design 13): the Bauzeitplan
   rows, the team names on the project's phases and the order moves.

   A phase is a job task (`job_tasks`): title, column (todo/doing/done),
   one end date (`due_date`), the team as text, a note and a sort order. It
   has no start date of its own, so a bar runs from the day after the phase
   before it ends (in the order the phases happen) to its own end date; the
   first phase starts with the project. The screen says so in its legend.

   Kept free of React so `phasenLogic.test.mjs` runs it under plain node. */

import { addDays, startOfDay, mondayOf, isoWeek, parseDay, orderPhases, DAY } from '../arbeitLogic.js';

/** "Lukas, Elif" → ['Lukas', 'Elif'] — the team field is free text. */
export function splitTeam(s) {
  const seen = new Set();
  return String(s || '').split(/[,;/]|\s+und\s+|\s*&\s*/i)
    .map((x) => x.trim()).filter((x) => {
      const k = x.toLowerCase();
      if (!x || seen.has(k)) return false;
      seen.add(k);
      return true;
    });
}
export const joinTeam = (names) => (names || []).filter(Boolean).join(', ');

/** Every name on the given phases, with how many phases each carries,
 *  most phases first. */
export function teamOf(phases) {
  const m = new Map();
  (phases || []).forEach((p) => splitTeam(p.assignee).forEach((n) => {
    const k = n.toLowerCase();
    const cur = m.get(k) || { name: n, phases: 0 };
    cur.phases += 1;
    m.set(k, cur);
  }));
  return [...m.values()].sort((a, b) => b.phases - a.phases || a.name.localeCompare(b.name));
}

/** Two-letter initials for a team chip. */
export function initials(name) {
  const parts = String(name || '').trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return '?';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

/**
 * The rows of the Bauzeitplan, in the order the phases happen. Each row has
 * `from` and `to` (local days) or none when the phase has no end date yet.
 * `projectStart` (a Date or null) opens the first phase.
 */
export function planRows(tasks, projectStart) {
  const ordered = orderPhases(tasks);
  let prevEnd = null;
  return ordered.map((p, i) => {
    const to = parseDay(p.due_date);
    let from = null;
    if (to) {
      const open = prevEnd ? addDays(prevEnd, 1) : (projectStart ? startOfDay(projectStart) : to);
      from = open > to ? to : open;
      prevEnd = to;
    }
    return { task: p, n: i + 1, from, to, after: i > 0 ? ordered[i - 1] : null };
  });
}

/**
 * The weeks across the plan: from the Monday of the earliest day to the
 * Sunday after the latest, at least `min` weeks, starting no later than the
 * week before today so the today line is in view.
 */
export function planWindow(rows, today, min = 8) {
  const days = rows.flatMap((r) => [r.from, r.to]).filter(Boolean);
  const t = startOfDay(today);
  const lo = days.length ? new Date(Math.min(...days, t)) : t;
  const hi = days.length ? new Date(Math.max(...days, t)) : t;
  const start = mondayOf(lo);
  let weeks = Math.max(min, Math.ceil((mondayOf(hi) - start) / (7 * DAY)) + 1);
  weeks = Math.min(weeks, 26);
  const n = weeks * 7;
  const ticks = Array.from({ length: weeks }, (_, i) => {
    const d = addDays(start, i * 7);
    return { kw: isoWeek(d), at: (i * 7) / n, monday: d };
  });
  return { start, end: addDays(start, n), days: n, ticks, todayAt: (t - start) / DAY / n };
}

/** A row's bar as fractions of the plan's width, clipped; null when undated
 *  or outside. */
export function barIn(row, win) {
  if (!row.to) return null;
  const a = startOfDay(row.from || row.to);
  const b = addDays(row.to, 1);
  if (b <= win.start || a >= win.end) return null;
  const clip = (d) => Math.min(Math.max((d - win.start) / DAY / win.days, 0), 1);
  return { left: clip(a), width: Math.max(clip(b) - clip(a), 0.006) };
}

/** Working days (Mon–Fri) from `from` to `to`, both counted. */
export function workDays(from, to) {
  if (!from || !to) return null;
  let n = 0;
  for (let d = startOfDay(from); d <= to; d = addDays(d, 1)) {
    const wd = d.getDay();
    if (wd !== 0 && wd !== 6) n += 1;
  }
  return n;
}

/**
 * Moving a phase up or down the list. The list follows the end dates, so a
 * phase can only change places with a neighbour that ends the same day (or
 * when both have no date): everything else is a date change, made in the
 * Bis field. Returns the PATCHes to send — `{ id, sort_order }` — or null
 * when the move is not possible.
 */
export function moveOrder(tasks, id, dir) {
  const ordered = orderPhases(tasks);
  const i = ordered.findIndex((p) => p.id === id);
  const j = i + dir;
  if (i < 0 || j < 0 || j >= ordered.length) return null;
  if ((ordered[i].due_date || null) !== (ordered[j].due_date || null)) return null;
  const next = [...ordered];
  [next[i], next[j]] = [next[j], next[i]];
  return next.map((p, k) => ({ id: p.id, sort_order: k + 1 }))
    .filter((p, k) => (next[k].sort_order ?? null) !== p.sort_order);
}

export const canMove = (tasks, id, dir) => moveOrder(tasks, id, dir) !== null;
