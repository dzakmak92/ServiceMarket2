import test from 'node:test';
import assert from 'node:assert/strict';
import { byDay, jobAfter, jobsToPick, planAfter, weekAfter } from './myWorkLogic.js';

const at = (h, m = 0, d = 5) => new Date(2027, 0, d, h, m).toISOString();
const start = (id, job, when) => ({ body: { client_id: id, started_at: when }, meta: { op: 'start', at: when, jobId: job, title: job, jobNumber: null } });
const stop = (body, when) => ({ body: { ...body, stopped_at: when }, meta: { op: 'stop', at: when } });
const days = { start: '2027-01-04', end: '2027-01-10' };
const week = (entries = [], running = null) => ({ entries, running, total_seconds: 0, edit_days: 7 });

test('a clock started without a connection runs, with its real time', () => {
  const p = planAfter({ running: null }, [start('c1', 'A', at(8))]);
  assert.equal(p.running.id, 'c1');
  assert.equal(p.running.started_at, at(8));
  assert.equal(p.running.waiting, true);
  assert.equal(planAfter(p, [stop({ log_id: 'c1' }, at(9))]).running, null);
});

test('stopping one clock does not stop another', () => {
  const p = planAfter({ running: { id: 'x', job_id: 'B' } }, [stop({ log_id: 'c1', job_id: 'A' }, at(9))]);
  assert.equal(p.running.id, 'x');
});

test('the week adds up what still waits: a clock moved from job to job', () => {
  const entries = [start('c1', 'A', at(8)), start('c2', 'B', at(10)), stop({ log_id: 'c2' }, at(11, 30))];
  const w = weekAfter(week(), entries, days);
  assert.deepEqual(w.entries.map((l) => [l.id, l.seconds]), [['c2', 5400], ['c1', 7200]]);
  assert.equal(w.total_seconds, 12600);
  assert.equal(w.running, null);
  // Applied again, as when an entry has just arrived: nothing doubles.
  const again = weekAfter(w, entries, days);
  assert.equal(again.entries.length, 2);
  assert.equal(again.total_seconds, 12600);
});

test('typed, corrected and deleted hours; another week stays as it is', () => {
  const typed = { body: { client_id: 't', started_at: at(7), stopped_at: at(8), note: 'x' }, meta: { op: 'time', jobId: 'A', title: 'A' } };
  let w = weekAfter(week(), [typed], days);
  assert.equal(w.total_seconds, 3600);
  w = weekAfter(w, [{ body: { stopped_at: at(9) }, meta: { op: 'time_edit', logId: 't' } }], days);
  assert.equal(w.total_seconds, 7200);
  assert.equal(weekAfter(w, [{ meta: { op: 'time_delete', logId: 't' } }], days).entries.length, 0);
  assert.equal(weekAfter(week(), [typed], { start: '2027-01-11', end: '2027-01-17' }).entries.length, 0);
});

test('a refused entry is not shown as if it had worked', () => {
  const e = { ...start('c1', 'A', at(8)), rejected: { status: 409 } };
  assert.equal(planAfter({ running: null }, [e]).running, null);
  assert.equal(weekAfter(week(), [e], days).entries.length, 0);
});

test('ticks and notes of this job only, once', () => {
  const job = { id: 'A', tasks: [{ id: 't1', done: false }], diary: [] };
  const tick = { body: { done: true }, meta: { op: 'tick', jobId: 'A', taskId: 't1' } };
  const note = (id, j) => ({ body: { client_id: id, text: 'n', entry_date: '2027-01-05' }, meta: { op: 'note', jobId: j } });
  const one = jobAfter(job, [tick, note('n1', 'A'), note('n2', 'B')], { author: 'Max' });
  assert.deepEqual([one.tasks[0].done, one.tasks[0].waiting], [true, true]);
  assert.deepEqual(one.diary.map((d) => [d.id, d.author]), [['n1', 'Max']]);
  assert.equal(jobAfter(one, [note('n1', 'A')], { waiting: false }).diary.length, 1);
});

test('days: the latest first, each from morning on, with a sum', () => {
  const l = (id, a, s) => ({ id, started_at: a, seconds: s });
  const d = byDay([l('b', at(12), 60), l('a', at(8), 60), l('c', at(8, 0, 6), 30)]);
  assert.deepEqual(d.map((x) => [x.day, x.seconds, x.entries.map((e) => e.id).join('')]), [['2027-01-06', 30, 'c'], ['2027-01-05', 120, 'ab']]);
});

test('jobs to pick: each once, today known', () => {
  const plan = { today: '2027-01-05', appointments: [{ id: 'A', day: '2027-01-05', title: 'a' }, { id: 'A', day: '2027-01-06', title: 'a' }], jobs: [{ id: 'B', title: 'b' }] };
  assert.deepEqual(jobsToPick(plan, week([{ job_id: 'B', title: 'b' }, { job_id: 'C', title: 'c' }])).map((j) => [j.id, j.today]), [['A', true], ['B', false], ['C', false]]);
});
