import test from 'node:test';
import assert from 'node:assert/strict';
import { fmtQty, fmtUnit, fmtPct, fmtDateTime } from './money.js';

const t = (k) => ({ sh_unit_pcs: 'Stk', sh_unit_flat: 'pauschal', sh_unit_hour: 'Std.', sh_unit_day: 'Tag' }[k] || k);

test('a quantity has the Austrian comma and its unit in words', () => {
  assert.equal(fmtQty(1234.5, 'm2', t).replace(/[\u00a0\u202f]/g, ' '), '1.234,5 m²');
  assert.equal(fmtUnit('pcs', t), 'Stk');
  assert.equal(fmtUnit('flat', t), 'pauschal');
  assert.equal(fmtUnit('Kübel', t), 'Kübel');
});

test('a percentage keeps its half', () => {
  assert.match(fmtPct(7.5), /^7,5\s%$/);
});

test('a date with time has no seconds', () => {
  assert.doesNotMatch(fmtDateTime('2027-01-02T12:30:00Z'), /:\d\d:\d\d/);
});
