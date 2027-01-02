/**
 * What is on a day: the start page of the phone and of the desk read it here,
 * so a Baustelle from Tuesday to Thursday is on all three days on both.
 *
 * No React and no clock of its own, so dayPlan.test.mjs runs it under node.
 */
import { keyOf, workDays } from './board.js';

export const LIVE = ['accepted', 'scheduled', 'in_progress'];
const HOUR = 3600000;
const two = (n) => String(n).padStart(2, '0');

export const hhmm = (d) => `${two(d.getHours())}:${two(d.getMinutes())}`;
export const startOf = (j) => new Date(j.scheduled_start);
/** The end of an appointment: its own end, or an hour after it starts. */
export const endOf = (j) => {
  const s = startOf(j);
  const e = j.scheduled_end ? new Date(j.scheduled_end) : null;
  return e && +e > +s ? e : new Date(+s + HOUR);
};
const isDated = (j) => !!j.scheduled_start && !Number.isNaN(+startOf(j));

/** The day keys a dated job is worked on; [] without a date. */
export const daysOf = (j) => (isDated(j) ? workDays({ start: startOf(j), end: endOf(j) }) : []);

/** "Tag 2 / 3" of a job over several days: { a: 2, b: 3 }. `a` is 0 on a day
 *  the job is not booked for; null for a job of one day or without a date. */
export function dayNo(j, key) {
  const days = daysOf(j);
  return days.length > 1 ? { a: days.indexOf(key) + 1, b: days.length } : null;
}

/** Monday to Sunday of the week `key` is in. */
export function weekOf(key) {
  const [y, m, d] = key.split('-').map(Number);
  const back = (new Date(y, m - 1, d).getDay() + 6) % 7;
  return Array.from({ length: 7 }, (_, i) => {
    const day = new Date(y, m - 1, d - back + i);
    return { d: day, key: keyOf(day) };
  });
}

/** A day's appointments in order. Work that began on an earlier day comes
 *  first. A job that is running belongs on today's list even when it was
 *  booked for another day: it is what the pro is doing now. */
export function jobsOn(jobs, key, todayKey) {
  const list = jobs.filter((j) => (j.status !== 'cancelled' && daysOf(j).includes(key))
    || (key === todayKey && j.status === 'in_progress'));
  const at = (j) => {
    if (!isDated(j)) return '';
    const s = startOf(j);
    return (keyOf(s) === key ? '1' : '0') + hhmm(s);
  };
  return list.sort((a, b) => (at(a) < at(b) ? -1 : at(a) > at(b) ? 1 : 0));
}

/** From and to on one day's ruler, in hours, or null when the job has no time
 *  that day. Over several days each day is the daily window (07:00–16:00),
 *  or 8 hours from the start when the two times do not give one. A Baustelle
 *  that is running has the same window on a weekend between its dates. */
export function hoursOnDay(j, key) {
  const days = daysOf(j);
  const between = j.status === 'in_progress' && days[0] < key && key < days[days.length - 1];
  if (!days.includes(key) && !between) return null;
  const s = startOf(j);
  const e = endOf(j);
  const from = s.getHours() + s.getMinutes() / 60;
  const to = e.getHours() + e.getMinutes() / 60;
  if (days.length > 1) return { from, to: to > from ? to : Math.min(from + 8, 24) };
  return { from, to: keyOf(e) === keyOf(s) ? to : 24 };
}

/** Its time is over and nobody started it. Counted from the end: a job still
 *  inside its dates is not late. */
export const isOver = (j, now = Date.now()) => isDated(j)
  && !['in_progress', 'completed', 'invoiced', 'closed', 'cancelled'].includes(j.status)
  && +endOf(j) < now - HOUR;

/** Orders whose last day was before today and that never started. */
export const lateBefore = (jobs, todayKey) => jobs.filter((j) => LIVE.includes(j.status)
  && j.status !== 'in_progress' && isDated(j) && daysOf(j).slice(-1)[0] < todayKey);

export const withoutDate = (jobs) => jobs.filter((j) => LIVE.includes(j.status) && !j.scheduled_start);
