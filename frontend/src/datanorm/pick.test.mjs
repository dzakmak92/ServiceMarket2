/* node --test src/datanorm/pick.test.mjs  (from frontend/) */
import test from 'node:test';
import assert from 'node:assert/strict';
import { costOf, quoteLine, jobMaterial, ekPer, sameUnit } from './pick.js';

const A = { name: 'Muster Rohr', article_no: 'MU1', unit: 'm', price_unit: 1, ek: 7.2, supplier: 'Muster', ean: '99' };

test('a price per 100 stays exact', () => {
  assert.deepEqual(costOf({ ...A, unit: 'Stk', price_unit: 100, ek: 0.034 }), { ek: 3.4, unit: '× 100 Stk', packed: true });
  assert.deepEqual(costOf({ ...A, price_unit: 100, ek: 2.38 }), { ek: 2.38, unit: 'm', packed: false });
  assert.deepEqual(costOf({ ...A, price_unit: 100, ek: 12.345 }), { ek: 12.35, unit: 'm', packed: false });
  assert.deepEqual(costOf({ ...A, ek: null }), { ek: null, unit: 'm', packed: false });
});

test('a cheap piece without a price unit in the file is never rounded away', () => {
  assert.deepEqual(costOf({ ...A, unit: 'Stk', ek: 0.004 }), { ek: 0.04, unit: '× 10 Stk', packed: true });
  assert.deepEqual(costOf({ ...A, unit: 'Stk', ek: 0.034 }), { ek: 0.34, unit: '× 10 Stk', packed: true });
  assert.deepEqual(costOf({ ...A, unit: 'Stk', ek: 0.01234 }), { ek: 1.23, unit: '× 100 Stk', packed: true });
  assert.deepEqual(costOf({ ...A, ek: 0 }), { ek: 0, unit: 'm', packed: false });
});

test('the quote line: own markup, purchase price beside it, no trace of the catalogue', () => {
  const l = quoteLine(A, { qty: 5, pct: 20 });
  assert.equal(l.unit_price, 8.64); assert.equal(l.ek_net, 7.2); assert.equal(l.kind, 'material'); assert.equal(l.qty, 5);
  assert.ok(!('detail' in l) && !('article_no' in l) && !('supplier' in l));
  assert.equal(quoteLine({ ...A, long_text: 'x' }, { qty: 1, pct: 0, long: true }).detail, 'x');
  const none = quoteLine({ ...A, ek: null }, { qty: 1, pct: 20 });
  assert.equal(none.unit_price, 0); assert.ok(!('ek_net' in none));
});

test('the job material carries number and supplier', () => {
  const m = jobMaterial({ ...A, name: 'x'.repeat(300) }, 3);
  assert.equal(m.name.length, 200); assert.ok(m.name.endsWith(' (MU1)'));
  assert.deepEqual({ q: m.qty, p: m.planned_cost, s: m.supplier, b: m.barcode }, { q: 3, p: 7.2, s: 'Muster', b: '99' });
});

test('another unit', () => {
  assert.equal(ekPer({ ek: 80 }, 40), 2); assert.equal(ekPer({ ek: 1 }, 3), 0.3333);
  assert.equal(ekPer({ ek: 1 }, 0), null); assert.equal(ekPer({ ek: null }, 1), null);
  assert.ok(sameUnit('m2', 'm²') && sameUnit('pcs', 'Stk') && !sameUnit('m', 'm²'));
});
