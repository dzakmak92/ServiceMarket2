import test from 'node:test';
import assert from 'node:assert/strict';
import translations from '../translations/index.js';

const LANGS = ['de', 'en', 'tr', 'es'];
const keysOf = (l) => Object.keys(translations[l]).filter((k) => k.startsWith('b5wo_'));

test('the texts of the employees\' app exist in all four languages, with the same placeholders', () => {
  const de = keysOf('de');
  assert.ok(de.length > 40);
  const holes = (s) => (s.match(/\{\w+\}/g) || []).sort().join();
  for (const l of LANGS) {
    assert.deepEqual(keysOf(l), de, l);
    for (const k of de) {
      assert.ok(translations[l][k].trim(), `${l} ${k}`);
      assert.equal(holes(translations[l][k]), holes(translations.de[k]), `${l} ${k}`);
    }
    const all = Object.keys(translations[l]);
    const first = all.indexOf(de[0]);
    assert.deepEqual(all.slice(first, first + de.length), de, `${l}: one block`);
  }
});
