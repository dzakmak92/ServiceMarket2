/* node --test src/pages/pro/taxLabels.test.mjs  (from frontend/) */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

/* The module imports without file endings (bundler style), so it is read and
   evaluated here with the one helper it needs. */
const src = readFileSync(new URL('./taxLabels.js', import.meta.url), 'utf8')
  .replace(/^import .*$/m, "const fmtPct = (v) => `${String(v).replace('.', ',')} %`;")
  .replace('export function', 'return function');
const treatmentLabel = new Function(src)();
const t = (k, p) => `${k}|${p?.r ?? ''}`;

test('every tax treatment of the database has words', () => {
  const sql = ['standard', 'reduced', 'reduced_alt', 'zero', 'kleinunternehmer',
    'reverse_charge_13b', 'intra_eu', 'export'];
  for (const k of sql) assert.match(treatmentLabel(t, k, 20), /^tax_treat_/, k);
  assert.equal(treatmentLabel(t, 'reduced_alt', 13), 'tax_treat_reduced|13 %');
});

test('an unknown treatment shows its rate, not the internal name', () => {
  assert.equal(treatmentLabel(t, 'something_new', 12.5), '12,5 %');
});
