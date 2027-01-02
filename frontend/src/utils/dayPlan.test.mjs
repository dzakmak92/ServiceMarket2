import test from 'node:test';
import assert from 'node:assert/strict';
import { dayNo, daysOf, hoursOnDay, isOver, jobsOn, lateBefore, weekOf, withoutDate } from './dayPlan.js';

const job = (id, a, b, status = 'scheduled') => ({ id, status, scheduled_start: a, scheduled_end: b });
const baustelle = job('b', '2026-12-29T07:00:00', '2026-12-31T16:00:00');   // Tue to Thu
const visit = job('v', '2026-12-30T09:00:00', '2026-12-30T10:30:00');

test('a job over three days is on all three, with its day number', () => {
  for (const [key, a] of [['2026-12-29', 1], ['2026-12-30', 2], ['2026-12-31', 3]]) {
    assert.ok(jobsOn([baustelle], key, '2027-01-02').includes(baustelle), key);
    assert.deepEqual(dayNo(baustelle, key), { a, b: 3 });
    assert.deepEqual(hoursOnDay(baustelle, key), { from: 7, to: 16 });
  }
  assert.deepEqual(jobsOn([baustelle], '2026-12-28', '2027-01-02'), []);
  assert.equal(dayNo(visit, '2026-12-30'), null);
});

test('work from an earlier day comes first, then by time', () => {
  const early = job('e', '2026-12-30T06:00:00', '2026-12-30T06:30:00');
  assert.deepEqual(jobsOn([visit, early, baustelle], '2026-12-30', '2026-12-30').map((j) => j.id), ['b', 'e', 'v']);
});

test('a running job is on today once, whatever it was booked for', () => {
  const undated = { id: 'u', status: 'in_progress', scheduled_start: null };
  const old = job('o', '2026-12-01T08:00:00', '2026-12-01T12:00:00', 'in_progress');
  const now = job('n', '2026-12-30T08:00:00', '2026-12-30T12:00:00', 'in_progress');
  assert.deepEqual(jobsOn([undated, old, now], '2026-12-30', '2026-12-30').map((j) => j.id), ['u', 'o', 'n']);
  assert.deepEqual(jobsOn([undated, old, now], '2026-12-31', '2026-12-30'), []);
  assert.equal(hoursOnDay(old, '2026-12-30'), null);
  assert.deepEqual(dayNo(job('x', '2026-12-28T08:00:00', '2026-12-29T12:00:00', 'in_progress'), '2026-12-30'), { a: 0, b: 2 });
});

test('a Baustelle that is running has its daily hours on a weekend between its dates too', () => {
  const site = job('s', '2026-12-13T07:00:00', '2027-01-28T16:00:00', 'in_progress');
  assert.ok(!daysOf(site).includes('2027-01-02'));
  assert.ok(jobsOn([site], '2027-01-02', '2027-01-02').includes(site));
  assert.deepEqual(hoursOnDay(site, '2027-01-02'), { from: 7, to: 16 });
  assert.equal(hoursOnDay({ ...site, status: 'scheduled' }, '2027-01-02'), null);
  assert.equal(hoursOnDay(site, '2027-01-30'), null);
});

test('late counts from the last day, not from the first', () => {
  const weekend = job('w', '2027-01-01T08:00:00', '2027-01-03T16:00:00');   // Fri to Sun
  const sat = +new Date('2027-01-02T12:00:00');
  assert.equal(isOver(weekend, sat), false);
  assert.deepEqual(lateBefore([weekend], '2027-01-02'), []);
  assert.deepEqual(lateBefore([weekend], '2027-01-04'), [weekend]);
  assert.equal(isOver(baustelle, sat), true);
  assert.equal(isOver({ ...baustelle, status: 'in_progress' }, sat), false);
  assert.equal(isOver({ ...baustelle, status: 'completed' }, sat), false);
});

test('an end at midnight belongs to the day before', () => {
  const j = job('m', '2026-12-30T18:00:00', '2026-12-31T00:00:00');
  assert.deepEqual(daysOf(j), ['2026-12-30']);
  assert.deepEqual(hoursOnDay(j, '2026-12-30'), { from: 18, to: 24 });
});

test('week from Monday to Sunday over the new year; orders without a date', () => {
  const w = weekOf('2027-01-02').map((x) => x.key);
  assert.equal(w[0], '2026-12-28');
  assert.equal(w[6], '2027-01-03');
  assert.deepEqual(withoutDate([{ id: 1, status: 'accepted' }, { id: 2, status: 'lead' }, visit]).map((j) => j.id), [1]);
});
