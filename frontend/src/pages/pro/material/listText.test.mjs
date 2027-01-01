import test from 'node:test';
import assert from 'node:assert/strict';
import { articlePatch, groups, listText, packText, searchWords } from './listText.js';

const num = (v) => String(v).replace('.', ',');
const glue = { name: 'Parkettkleber SMP', unit: 'kg', amount: 37.5, supply: 'betrieb',
  packs: [{ count: 2, size: 15, label: 'Eimer', net: 75.55 }, { count: 2, size: 5, label: 'Eimer', net: null }] };
const floor = { name: 'Fertigparkett', unit: 'm2', amount: 39.4, supply: 'kunde', packs: [] };
const wc = { name: 'Wand-WC', unit: 'Stk', amount: 2, supply: 'betrieb', packs: [{ count: 2, size: 1, label: 'Stück' }] };

test('packs, a plain amount and single pieces', () => {
  assert.equal(packText(glue, num), '2 × 15 kg Eimer + 2 × 5 kg Eimer');
  assert.equal(packText(floor, num), '39,4 m2');
  assert.equal(packText(wc, num), '2 × Stück');
});

test('groups keep the buying order and drop empty ones', () => {
  assert.deepEqual(groups([floor, glue]).map((g) => g.supply), ['betrieb', 'kunde']);
  assert.deepEqual(groups(undefined), []);
});

test('the shared text has no price in it', () => {
  const text = listText([glue, floor], num, 'Materialliste', { kunde: 'Bringt der Kunde mit' });
  assert.equal(text, 'Materialliste\n\n- 2 × 15 kg Eimer + 2 × 5 kg Eimer: Parkettkleber SMP\n\nBringt der Kunde mit:\n- 39,4 m2: Fertigparkett');
  assert.ok(!text.includes('75'));
});

test('the search leaves the pack size out, not a size in the name', () => {
  assert.equal(searchWords('Flexkleber C2TE, 25 kg'), 'Flexkleber C2TE');
  assert.equal(searchWords('Gipskartonplatte 12,5 mm, 2,6 m2'), 'Gipskartonplatte 12,5 mm');
  assert.equal(searchWords('Gipskartonplatte 12,5 mm'), 'Gipskartonplatte 12,5 mm');
  assert.equal(searchWords(null), '');
});

test('an article keeps the name of the line', () => {
  const p = articlePatch({ name: 'Kleber X (123)', qty: 2, unit: 'Sack', planned_cost: 9, supplier: 'Y', barcode: null });
  assert.equal(p.brand, 'Kleber X (123)');
  assert.ok(!('name' in p));
});
