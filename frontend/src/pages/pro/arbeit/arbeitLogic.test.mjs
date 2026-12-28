/* node src/pages/pro/arbeit/arbeitLogic.test.mjs  (from frontend/) */
import assert from 'node:assert/strict';
import {
  isoWeek, workWeek, onDay, bucketOf, shortRange, bauWindow, barOf,
  orderPhases, phaseProgress, matches, spanOf,
} from './arbeitLogic.js';

let n = 0;
const ok = (name, fn) => { fn(); n += 1; console.log('ok -', name); };
const D = (y, m, d, h = 0, mi = 0) => new Date(y, m - 1, d, h, mi);

ok('ISO weeks around new year', () => {
  assert.equal(isoWeek(D(2026, 12, 21)), 52);
  assert.equal(isoWeek(D(2026, 12, 28)), 53);
  assert.equal(isoWeek(D(2027, 1, 4)), 1);
  assert.equal(isoWeek(D(2026, 1, 1)), 1);
  assert.equal(isoWeek(D(2025, 12, 29)), 1);
});

ok('the working week: weekday stays, weekend moves on', () => {
  const wed = workWeek(D(2026, 12, 23));
  assert.equal(wed.monday.getDate(), 21);
  assert.equal(wed.days.length, 5);
  assert.equal(wed.kw, 52);
  const sun = workWeek(D(2026, 12, 27));
  assert.equal(sun.monday.getDate(), 28);
  assert.equal(sun.kw, 53);
  const sat = workWeek(D(2026, 12, 26), 1);
  assert.equal(sat.monday.getDate(), 4);
  assert.equal(sat.monday.getMonth(), 0);
});

ok('a job is on every day its span touches', () => {
  const j = { scheduled_start: D(2026, 12, 29, 7, 30).toISOString(), scheduled_end: D(2026, 12, 31, 15).toISOString() };
  assert.equal(onDay(j, D(2026, 12, 28)), false);
  assert.equal(onDay(j, D(2026, 12, 29)), true);
  assert.equal(onDay(j, D(2026, 12, 30)), true);
  assert.equal(onDay(j, D(2026, 12, 31)), true);
  assert.equal(onDay(j, D(2027, 1, 1)), false);
  assert.equal(onDay({}, D(2026, 12, 29)), false);
  const bad = { scheduled_start: D(2026, 12, 29, 9).toISOString(), scheduled_end: D(2026, 12, 28).toISOString() };
  assert.equal(spanOf(bad).end.getTime(), spanOf(bad).start.getTime());
});

ok('buckets follow the status', () => {
  assert.equal(bucketOf({ status: 'in_progress' }), 'run');
  assert.equal(bucketOf({ status: 'completed' }), 'done');
  assert.equal(bucketOf({ status: 'scheduled' }), 'plan');
  assert.equal(bucketOf({ status: 'accepted' }), 'plan');
  assert.equal(bucketOf({ status: 'quoted' }), 'ask');
  assert.equal(bucketOf({ status: 'invoiced' }), 'past');
  assert.equal(bucketOf({ status: 'cancelled' }), 'past');
});

ok('short ranges', () => {
  assert.equal(shortRange(D(2027, 1, 7), D(2027, 1, 8)), '07.–08.01.');
  assert.equal(shortRange(D(2026, 12, 28), D(2027, 1, 4)), '28.12.–04.01.');
  assert.equal(shortRange(D(2026, 12, 28, 8), D(2026, 12, 28, 16)), '28.12.');
  assert.equal(shortRange(null), '');
});

ok('Bauzeiten window and bars', () => {
  const today = D(2026, 12, 27);
  const win = bauWindow(today, 8);
  assert.equal(win.start.getDate(), 14);
  assert.equal(win.days, 56);
  assert.equal(win.ticks[0].kw, 51);
  assert.ok(win.todayAt > 0.2 && win.todayAt < 0.25);
  const bar = barOf({ scheduled_start: D(2026, 12, 21).toISOString(), scheduled_end: D(2027, 1, 3).toISOString() }, win, today);
  assert.ok(Math.abs(bar.left - 7 / 56) < 1e-9);
  assert.ok(Math.abs(bar.width - 14 / 56) < 1e-9);
  assert.ok(Math.abs(bar.done - 6 / 56) < 1e-9);
  const cut = barOf({ scheduled_start: D(2026, 11, 1).toISOString(), scheduled_end: D(2026, 12, 20).toISOString() }, win, today);
  assert.equal(cut.left, 0);
  assert.equal(cut.cutLeft, true);
  assert.equal(barOf({ scheduled_start: D(2026, 10, 1).toISOString(), scheduled_end: D(2026, 10, 2).toISOString() }, win, today), null);
  assert.equal(barOf({}, win, today), null);
});

ok('phases in date order, progress counted', () => {
  const ph = orderPhases([
    { title: 'c', due_date: null, column_key: 'todo' },
    { title: 'b', due_date: '2027-01-12', column_key: 'doing' },
    { title: 'a', due_date: '2026-12-09', column_key: 'done' },
  ]);
  assert.deepEqual(ph.map((p) => p.title), ['a', 'b', 'c']);
  assert.deepEqual(phaseProgress(ph), { done: 1, now: 1, next: 1, total: 3, pct: 33 });
  assert.equal(phaseProgress([]).pct, 0);
});

ok('search covers customer, number and title', () => {
  const j = { title: 'Stiegenhaus', customer_name: 'HV Donaublick', job_number: 'A-2026-031' };
  assert.ok(matches(j, 'donau'));
  assert.ok(matches(j, 'a-2026'));
  assert.ok(!matches(j, 'gruber'));
  assert.ok(matches(j, ' '));
});

console.log(`${n} checks passed`);
