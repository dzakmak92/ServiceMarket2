/* node src/pages/admin/sections.test.mjs
   sections.js is ESM without "type": "module"; imported as a data: URL like
   the other *.test.mjs files. */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, 'sections.js'), 'utf8');
const m = await import(`data:text/javascript;base64,${Buffer.from(src).toString('base64')}`);

let n = 0;
const ok = (name, fn) => { fn(); n += 1; console.log(`ok ${n} ${name}`); };

ok('known tabs open their section', () => {
  for (const s of m.SECTIONS) assert.equal(m.sectionFromTab(s), s);
});
ok('verifications opens Gewerke & Freigaben', () => {
  assert.equal(m.sectionFromTab('verifications'), 'trades');
});
ok('unknown, hidden or missing tabs open the overview', () => {
  for (const t of [null, undefined, '', 'billing', 'heatmap', 'support', 'x']) {
    assert.equal(m.sectionFromTab(t), 'overview');
  }
});
ok('privacy notifications lead to Datenschutz, the rest to feedback', () => {
  assert.equal(m.notifSection({ link_to: '/admin?tab=privacy' }), 'privacy');
  assert.equal(m.notifSection({ link_to: '/admin' }), 'feedback');
  assert.equal(m.notifSection({}), 'feedback');
  assert.equal(m.notifSection(null), 'feedback');
});
ok('plan requests lead to Pläne', () => {
  assert.equal(m.notifSection({ link_to: '/admin?tab=plans' }), 'plans');
  assert.ok(m.ADMIN_NOTIF_KINDS.includes('plan_request'));
  assert.equal(m.sectionFromTab('plans'), 'plans');
});
ok('euro amounts', () => {
  assert.equal(m.eur(39), '€ 39');
  assert.equal(m.eur(1290), '€ 1.290');
  assert.equal(m.eur(9.5), '€ 9,50');
  assert.equal(m.eur(null), '');
  assert.equal(m.eur('abc'), '');
});
ok('plan price: free items show their unit, unpriced items nothing', () => {
  assert.equal(m.planPrice({ price: 0, unit: '1 Monat gratis' }), '1 Monat gratis');
  assert.equal(m.planPrice({ price: 49, unit: 'pro Monat' }), '€ 49');
  assert.equal(m.planPrice({ price: null }), '');
  assert.equal(m.planPrice(null), '');
});
ok('plan groups keep the order and skip missing ones', () => {
  const cat = { groups: [{ key: 'zusatz' }, { key: 'pakete' }, { key: 'software' }] };
  assert.deepEqual(m.planGroups(cat).map((g) => g.key), ['software', 'pakete']);
  assert.deepEqual(m.planGroups(null), []);
  assert.equal(m.catalogGroup(cat, 'zusatz').key, 'zusatz');
  assert.equal(m.catalogGroup(cat, 'nope'), null);
});
ok('waiting count and names', () => {
  const tr = [{ business_name: 'A' }, { user_name: 'B' }];
  const ve = [{ business_name: 'A' }, { user_email: 'c@x' }, { business_name: 'D' }];
  assert.equal(m.waitingCount(tr, ve), 5);
  assert.equal(m.waitingCount(null, undefined), 0);
  assert.deepEqual(m.waitingNames(tr, ve), { shown: ['A', 'B', 'c@x'], more: 1 });
  assert.deepEqual(m.waitingNames([], []), { shown: [], more: 0 });
});
ok('business state', () => {
  assert.equal(m.businessState({ banned: true, onboarding_complete: true }), 'banned');
  assert.equal(m.businessState({ onboarding_complete: false }), 'setup');
  assert.equal(m.businessState({ onboarding_complete: true }), 'active');
});
console.log(`${n} passed`);
