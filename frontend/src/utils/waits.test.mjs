import test from 'node:test';
import assert from 'node:assert/strict';
import { waitingQuote, waitsOf } from './waits.js';

const t = (k, v) => (v ? `${k}:${Object.values(v).join('/')}` : k);
const opts = { unplanned: 0, today: '2027-01-02', now: +new Date('2027-01-02T12:00:00Z'), t, money: (v) => `€${v}` };

test('every kind of waiting item, in order', () => {
  const side = {
    counts: { leads: 4, awaiting_invoice: 1 },
    quotes: [{ status: 'sent', sent_at: '2026-12-23T12:00:00Z', valid_until: '2027-01-20' }, { status: 'draft' }],
    overdue: { invoices: [{}], outstanding: '1188.00' },
  };
  const got = waitsOf(side, { ...opts, unplanned: 2 });
  assert.deepEqual(got.map((w) => w.key), ['leads', 'quotes', 'overdue', 'unplanned', 'bill']);
  assert.equal(got[1].meta, 'h2_w_quotes_m:1/10');
  assert.equal(got[2].meta, 'h2_w_overdue_m:1/€1188.00');
  assert.equal(got[4].meta, 'h2_w_bill_m_one:1');
});

test('nothing waiting, and nothing loaded, give no rows', () => {
  assert.deepEqual(waitsOf({ counts: {}, quotes: [], overdue: { invoices: [] } }, opts), []);
  assert.deepEqual(waitsOf(null, opts), []);
});

test('an expired offer waits for nobody', () => {
  assert.equal(waitingQuote({ status: 'sent', valid_until: '2027-01-01' }, '2027-01-02'), false);
  assert.equal(waitingQuote({ status: 'viewed', valid_until: '2027-01-02' }, '2027-01-02'), true);
});
