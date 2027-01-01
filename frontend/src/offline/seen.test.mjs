import test from 'node:test';
import assert from 'node:assert/strict';
import { ACCOUNT_KEY, createSeen, DATA_KEY, MAX_AGE_MS } from './seen.js';

function phone() {
  const m = new Map();
  const storage = { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => m.set(k, v), removeItem: (k) => m.delete(k) };
  const clock = { now: 1000 };
  return { m, clock, open: () => createSeen(() => storage, () => clock.now) };
}
const a = { id: 'a', role: 'staff' };
const b = { id: 'b', role: 'staff' };

test('what was seen is there after a restart without a connection', () => {
  const p = phone();
  const s = p.open();
  s.open(a);
  s.set('plan', { jobs: [{ id: '1' }] });
  const later = p.open();
  assert.deepEqual(later.account(), a);
  later.open(later.account());
  assert.equal(later.get('plan').data.jobs[0].id, '1');
});

test('another person on the same phone finds nothing', () => {
  const p = phone();
  const s = p.open();
  s.open(a);
  s.set('job:1', { id: '1', title: 'secret' });
  s.open(b);
  assert.equal(s.get('job:1'), null);
  assert.ok(![...p.m.values()].join().includes('secret'));
});

test('signing out leaves nothing on the phone', () => {
  const p = phone();
  const s = p.open();
  s.open(a);
  s.set('plan', { jobs: [] });
  s.clear();
  assert.equal(p.m.has(DATA_KEY), false);
  assert.equal(p.m.has(ACCOUNT_KEY), false);
  s.set('plan', { jobs: [{ id: '1' }] });          // an answer that comes too late
  assert.equal(s.get('plan'), null);
  assert.equal(p.m.has(DATA_KEY), false);
});

test('a job that was taken away goes, unless it is on screen', () => {
  const s = phone().open();
  s.open(a);
  s.set('job:1', {}); s.set('job:2', {}); s.set('job:3', {});
  const letGo = s.hold('job:3');
  s.set('plan', { appointments: [{ id: '1' }], jobs: [] });
  assert.deepEqual(['job:1', 'job:2', 'job:3'].map((k) => !!s.get(k)), [true, false, true]);
  letGo();
  s.set('plan', { appointments: [{ id: '1' }], jobs: [] });
  assert.equal(s.get('job:3'), null);
});

test('two weeks at most, and four weeks of hours', () => {
  const p = phone();
  const s = p.open();
  s.open(a);
  ['2027-01-04', '2027-01-11', '2027-01-18', '2027-01-25', '2027-02-01'].forEach((d) => s.set(`week:${d}`, {}));
  assert.equal(s.get('week:2027-01-04'), null);
  assert.ok(s.get('week:2027-01-11'));
  p.clock.now += MAX_AGE_MS + 1;
  const later = p.open();
  later.open(a);
  assert.equal(later.get('week:2027-02-01'), null);
});

test('a phone without storage still works until the page closes', () => {
  const s = createSeen(() => { throw new Error('denied'); });
  s.open(a);
  s.set('plan', { jobs: [] });
  assert.ok(s.get('plan'));
  assert.equal(s.account(), null);
});
