/* node src/pages/pro/arbeit/phasen/phasenLogic.test.mjs  (from frontend/) */
import assert from 'node:assert/strict';
import {
  splitTeam, joinTeam, teamOf, initials, planRows, planWindow, barIn, workDays, moveOrder, canMove,
} from './phasenLogic.js';

let n = 0;
const ok = (name, fn) => { fn(); n += 1; console.log('ok -', name); };
const D = (y, m, d) => new Date(y, m - 1, d);
const T = (id, due, over = {}) => ({ id, title: id, column_key: 'todo', due_date: due, sort_order: 1, assignee: null, ...over });

ok('team text splits into names, once each', () => {
  assert.deepEqual(splitTeam('Lukas, Elif, Jonas'), ['Lukas', 'Elif', 'Jonas']);
  assert.deepEqual(splitTeam('Jonas und Tobias'), ['Jonas', 'Tobias']);
  assert.deepEqual(splitTeam('Anna; anna / Tobias'), ['Anna', 'Tobias']);
  assert.deepEqual(splitTeam(null), []);
  assert.equal(joinTeam(['Elif', 'Tobias']), 'Elif, Tobias');
});

ok('team of a project counts phases per name', () => {
  const t = teamOf([T('a', null, { assignee: 'Lukas, Elif' }), T('b', null, { assignee: 'Elif' }), T('c', null)]);
  assert.deepEqual(t, [{ name: 'Elif', phases: 2 }, { name: 'Lukas', phases: 1 }]);
  assert.equal(initials('Lukas Mayr'), 'LM');
  assert.equal(initials('Elif'), 'EL');
  assert.equal(initials(''), '?');
});

const tasks = [
  T('p2', '2026-12-16', { sort_order: 2 }),
  T('p1', '2026-12-09', { sort_order: 1 }),
  T('p3', '2026-12-18', { sort_order: 3 }),
  T('px', null, { sort_order: 9 }),
];

ok('plan rows: in date order, a phase starts the day after the one before', () => {
  const r = planRows(tasks, D(2026, 12, 7));
  assert.deepEqual(r.map((x) => x.task.id), ['p1', 'p2', 'p3', 'px']);
  assert.deepEqual(r.map((x) => x.n), [1, 2, 3, 4]);
  assert.equal(r[0].from.getTime(), D(2026, 12, 7).getTime());
  assert.equal(r[1].from.getTime(), D(2026, 12, 10).getTime());
  assert.equal(r[2].from.getTime(), D(2026, 12, 17).getTime());
  assert.equal(r[3].from, null);
  assert.equal(r[3].to, null);
  assert.equal(r[1].after.id, 'p1');
});

ok('plan rows: no project start opens the first phase on its own end day', () => {
  const r = planRows([T('a', '2027-01-12')], null);
  assert.equal(r[0].from.getTime(), D(2027, 1, 12).getTime());
});

ok('plan rows: a phase ending the same day as the one before is one day long', () => {
  const r = planRows([T('a', '2027-01-08'), T('b', '2027-01-08', { sort_order: 2 })], D(2027, 1, 4));
  assert.equal(r[1].from.getTime(), D(2027, 1, 8).getTime());
});

ok('plan window: Mondays, today in view, at least 8 weeks', () => {
  const rows = planRows(tasks, D(2026, 12, 7));
  const w = planWindow(rows, D(2026, 12, 28));
  assert.equal(w.start.getTime(), D(2026, 12, 7).getTime());
  assert.equal(w.ticks.length, 8);
  assert.equal(w.ticks[0].kw, 50);
  assert.ok(w.todayAt > 0 && w.todayAt < 1);
  const bar = barIn(rows[1], w);
  assert.ok(Math.abs(bar.left - 3 / 56) < 1e-9);
  assert.ok(Math.abs(bar.width - 7 / 56) < 1e-9);
  assert.equal(barIn(rows[3], w), null);
});

ok('work days skip weekends', () => {
  assert.equal(workDays(D(2027, 1, 13), D(2027, 1, 20)), 6);
  assert.equal(workDays(D(2027, 1, 16), D(2027, 1, 17)), 0);
  assert.equal(workDays(null, D(2027, 1, 17)), null);
});

ok('order moves only between phases ending the same day', () => {
  assert.equal(moveOrder(tasks, 'p2', -1), null);
  assert.equal(moveOrder(tasks, 'p1', -1), null);
  assert.equal(canMove(tasks, 'px', 1), false);
  const same = [T('a', '2027-01-08', { sort_order: 1 }), T('b', '2027-01-08', { sort_order: 1 }), T('c', '2027-01-08', { sort_order: 3 })];
  assert.deepEqual(moveOrder(same, 'c', -1), [{ id: 'c', sort_order: 2 }, { id: 'b', sort_order: 3 }]);
  const undated = [T('a', null, { sort_order: 1 }), T('b', null, { sort_order: 2 })];
  assert.deepEqual(moveOrder(undated, 'a', 1), [{ id: 'b', sort_order: 1 }, { id: 'a', sort_order: 2 }]);
});

console.log(`${n} tests passed`);
