/* Run: node --test src/utils/periodLocks.test.mjs */
import test from 'node:test';
import assert from 'node:assert/strict';
import {
  lockFor, periodEnded, lockablePeriods, historyChanges, rowLock, exportParams, exportFileName,
} from './periodLocks.js';

const NOV = { id: 'm', kind: 'month', label: '11/2026', start: '2026-11-01', end: '2026-11-30', active: true };
const Q3 = { id: 'q', kind: 'quarter', label: 'Q3/2026', start: '2026-07-01', end: '2026-09-30', active: true };
const SEP = { id: 's', kind: 'month', label: '09/2026', start: '2026-09-01', end: '2026-09-30', active: true };
const OLD = { id: 'o', kind: 'month', label: '10/2026', start: '2026-10-01', end: '2026-10-31', active: false };

test('a date in a lock, at both edges', () => {
  assert.equal(lockFor([NOV], '2026-11-01').id, 'm');
  assert.equal(lockFor([NOV], '2026-11-30T00:00:00').id, 'm');
  assert.equal(lockFor([NOV], '2026-12-01'), null);
  assert.equal(lockFor([NOV], '2026-10-31'), null);
});

test('a quarter wins over a month inside it; unlocked ones do not count', () => {
  assert.equal(lockFor([SEP, Q3], '2026-09-15').id, 'q');
  assert.equal(lockFor([OLD], '2026-10-10'), null);
  assert.equal(lockFor(null, '2026-10-10'), null);
  assert.equal(lockFor([NOV], ''), null);
});

test('only ended periods', () => {
  assert.equal(periodEnded('month', 2026, 11, '2026-12-30'), true);
  assert.equal(periodEnded('month', 2026, 12, '2026-12-31'), false);
  assert.equal(periodEnded('month', 2026, 12, '2027-01-01'), true);
  assert.equal(periodEnded('quarter', 2026, 4, '2026-12-31'), false);
  assert.equal(periodEnded('quarter', 2026, 3, '2026-10-01'), true);
});

test('the lock form offers ended, unlocked periods', () => {
  const months = lockablePeriods('month', 2026, '2026-12-30', [NOV, OLD]);
  assert.deepEqual(months.map((m) => m.number), [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
  assert.equal(months[9].label, '10/2026');
  const quarters = lockablePeriods('quarter', 2026, '2026-12-30', [Q3]);
  assert.deepEqual(quarters.map((q) => q.label), ['Q1/2026', 'Q2/2026']);
  assert.deepEqual(lockablePeriods('month', 2027, '2026-12-30', []), []);
});

test('history entries list the fields that moved', () => {
  const upd = historyChanges({ action: 'updated', before: { net_amount: '100.00', gross_amount: '120.00' },
    after: { net_amount: '200.00', gross_amount: '240.00' } });
  assert.deepEqual(upd.map((c) => c.field), ['net_amount', 'gross_amount']);
  assert.equal(upd[0].before, '100.00');
  assert.equal(upd[0].after, '200.00');
  const del = historyChanges({ action: 'deleted', before: { vendor: 'Baumarkt', id: 'x', description: null } });
  assert.deepEqual(del, [{ field: 'vendor', before: 'Baumarkt', after: null }]);
  const cre = historyChanges({ action: 'created', after: { vendor: 'B', gross_amount: '1.00', created_at: 'x' } });
  assert.deepEqual(cre.map((c) => c.field), ['vendor', 'gross_amount']);
  assert.deepEqual(historyChanges(null), []);
});

test('the job link shows as set, removed or changed, never as an id', () => {
  const linked = historyChanges({ action: 'updated', before: { job_id: null }, after: { job_id: 'uuid-1' } });
  assert.deepEqual(linked, [{ field: 'job_id', note: 'linked' }]);
  const changed = historyChanges({ action: 'updated', before: { job_id: 'a' }, after: { job_id: 'b' } });
  assert.deepEqual(changed, [{ field: 'job_id', note: 'changed' }]);
  const gone = historyChanges({ action: 'updated', before: { job_id: 'a' }, after: { job_id: null } });
  assert.deepEqual(gone, [{ field: 'job_id', note: 'unlinked' }]);
  const cre = historyChanges({ action: 'created', after: { vendor: 'B', job_id: 'uuid-2' } });
  assert.ok(!JSON.stringify(cre).includes('uuid-2'));
});

test('a row is not judged unlocked before the locks have loaded', () => {
  assert.deepEqual(rowLock({ loading: true, locks: [] }, '2026-11-02'), { known: false, lock: null });
  assert.equal(rowLock({ loading: false, error: 'x', locks: [] }, '2026-11-02').failed, true);
  assert.equal(rowLock({ loading: false, error: '', locks: [NOV] }, '2026-11-02').lock.id, 'm');
  assert.deepEqual(rowLock({ loading: false, error: '', locks: [NOV] }, '2026-12-02'),
    { known: true, lock: null });
  assert.equal(rowLock(null, '2026-11-02').known, false);
});

test('export query and file name', () => {
  assert.deepEqual(exportParams('month', '3', 2026), { year: 2026, month: 3 });
  assert.deepEqual(exportParams('quarter', 4, '2026'), { year: 2026, quarter: 4 });
  assert.deepEqual(exportParams('year', 1, 2026), { year: 2026 });
  assert.equal(exportFileName('month', 3, 2026), 'Buchhaltung-2026-03.zip');
  assert.equal(exportFileName('quarter', 2, 2026), 'Buchhaltung-2026-Q2.zip');
  assert.equal(exportFileName('year', 1, 2026), 'Buchhaltung-2026.zip');
});
