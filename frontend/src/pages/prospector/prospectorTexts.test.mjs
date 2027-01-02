import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import translations from '../../translations/index.js';

const LANGS = ['de', 'en', 'tr', 'es'];
const holes = (s) => (s.match(/\{\w+\}/g) || []).sort().join();

test('tabs, outcomes and the campaign dialog have their texts in all four languages', () => {
  const de = Object.keys(translations.de).filter((k) => /^rsp_out_|^rtab_|^rsp_to_campaign$/.test(k));
  assert.ok(de.length > 90);
  for (const l of LANGS) for (const k of de) {
    assert.ok(translations[l][k]?.trim(), `${l} ${k}`);
    assert.equal(holes(translations[l][k]), holes(translations.de[k]), `${l} ${k}`);
  }
});

test('every text key written in the Prospector files exists', () => {
  for (const f of ['Tabs', 'ProspectDrawer', 'ProspectorPage', 'AddProspectDialog', 'ProspectTable', 'FilterBar', 'ProspectMap']) {
    const src = readFileSync(new URL(`./${f}.jsx`, import.meta.url), 'utf8');
    for (const [, k] of src.matchAll(/\bt\('([a-z0-9_]+)'/g)) assert.ok(translations.de[k], `${f}: ${k}`);
  }
});
