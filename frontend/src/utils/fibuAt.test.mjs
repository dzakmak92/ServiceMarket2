// node --test src/utils/fibuAt.test.mjs — the BMD/RZL settings form
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { toForm, missing, downloadPath, onlyDigits, KINDS } from './fibuAt.js';

const data = {
  needs: { bank: true, cash: false, collective: true },
  treatments: [
    { key: 'standard', label: '20 %', bmd_default: '3', rzl_default: '%' },
    { key: 'intra_eu', label: 'EU', bmd_default: null, rzl_default: null },
    { key: 'kleinunternehmer', label: 'KU', bmd_default: null, rzl_default: '1' }],
  categories: ['Material'],
};

test('the form does not share its maps with the answer', () => {
  const s = { revenue: { standard: '4000' } };
  const f = toForm(s);
  f.revenue.standard = '1';
  assert.equal(s.revenue.standard, '4000');
  assert.equal(toForm(null).customer_start, '20000');
});

test('names what is missing, per system', () => {
  const f = toForm({ bank: '2800', revenue: { standard: '4000', intra_eu: '4100', kleinunternehmer: '4200' } });
  assert.deepEqual(missing(f, data), [
    { key: 'b5bm_collective' }, { key: 'b5bm_bmd_code', name: 'EU' },
    { key: 'b5bm_bmd_code', name: 'KU' }, { key: 'b5bm_expense', name: 'Material' }]);
  assert.deepEqual(missing({ ...f, system: 'rzl', collective: '20000', expense: { Material: '5000' } }, data),
    [{ key: 'b5bm_rzl_key', name: 'EU' }]);
  assert.deepEqual(missing(toForm(null), { needs: {}, treatments: [], categories: [] }), []);
});

test('download address and digits', () => {
  assert.equal(downloadPath('invoices', 2026, 'Q2'), '/api/tax/exports/fibu/invoices.csv?year=2026&quarter=2');
  assert.equal(downloadPath('customers', 2026, ''), '/api/tax/exports/fibu/customers.csv?year=2026');
  assert.equal(onlyDigits('4a0-00', 3), '400');
});

test('all four languages have the same b5bm_ keys, each used key among them', () => {
  const src = readFileSync(new URL('../translations/index.js', import.meta.url), 'utf8');
  const card = readFileSync(new URL('../components/tax/FibuAtCard.jsx', import.meta.url), 'utf8');
  const count = {};
  for (const m of src.matchAll(/\b(b5bm_\w+):/g)) count[m[1]] = (count[m[1]] || 0) + 1;
  assert.ok(Object.keys(count).length > 20);
  assert.deepEqual(Object.entries(count).filter(([, n]) => n !== 4), []);
  const used = new Set([...card.matchAll(/'(b5bm_\w+)'/g)].map((m) => m[1]));
  KINDS.forEach((k) => used.add(`b5bm_file_${k}`));
  assert.deepEqual([...used].filter((k) => !count[k]), []);
});
