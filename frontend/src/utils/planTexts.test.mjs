import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { PLAN_TEXTS, planText } from './planTexts.js';
import { PLAN_KEYS } from './planLogic.js';

const cat = JSON.parse(readFileSync(new URL('../../../backend/data/owner_catalog.json', import.meta.url), 'utf8'));
const plans = cat.groups.flatMap((g) => g.items || []).filter((i) => PLAN_KEYS.includes(i.key));

test('every line of a plan card has an English, Turkish and Spanish text', () => {
  assert.equal(plans.length, PLAN_KEYS.length);
  const lines = plans.flatMap((p) => [p.unit, p.term, ...(p.includes || []), ...(p.excludes || [])])
    .filter(Boolean).map((v) => (typeof v === 'string' ? v : v.text || v.name));
  const gaps = lines.filter((l) => ['en', 'tr', 'es'].some((x) => !PLAN_TEXTS[l]?.[x]));
  assert.deepEqual(gaps, []);
});

test('German and a line the owner reworded stay as written', () => {
  assert.equal(planText('pro Monat', 'de'), 'pro Monat');
  assert.equal(planText('pro Monat', 'es'), 'al mes');
  assert.equal(planText('neu vom Inhaber', 'tr'), 'neu vom Inhaber');
});
