/* node src/pages/pro/einstellungen/sections.test.mjs  (from frontend/) */
import assert from 'node:assert/strict';
import {
  SECTIONS, PROFILE_SECTIONS, SAVE_SECTIONS, SAVE_TESTID, resolveTab, safeReturn, withTab,
} from './sections.js';

let n = 0;
const ok = (name, fn) => { fn(); n += 1; console.log('ok -', name); };

ok('every old tab key still opens its section', () => {
  for (const k of ['about_me', 'services_areas', 'invoice_details', 'notifications', 'account', 'privacy']) {
    assert.equal(resolveTab(k), k);
  }
  assert.equal(resolveTab('plan'), 'plan');
});

ok('old aliases keep working, new ones added', () => {
  assert.equal(resolveTab('services'), 'services_areas');
  assert.equal(resolveTab('area'), 'services_areas');
  assert.equal(resolveTab('invoice'), 'invoice_details');
  assert.equal(resolveTab('bank'), 'invoice_details');
  assert.equal(resolveTab('gewerk'), 'services_areas');
  assert.equal(resolveTab('abo'), 'plan');
  assert.equal(resolveTab('mitarbeiter'), 'team');
});

ok('unknown or empty tab opens nothing', () => {
  assert.equal(resolveTab(''), null);
  assert.equal(resolveTab(null), null);
  assert.equal(resolveTab('portfolio'), null);
  assert.equal(resolveTab('constructor'), null);
});

ok('profile and save sections are sections', () => {
  for (const k of [...PROFILE_SECTIONS, ...SAVE_SECTIONS, ...Object.keys(SAVE_TESTID)]) {
    assert.ok(SECTIONS.includes(k), k);
  }
  assert.ok(!SAVE_SECTIONS.includes('privacy'));
  assert.ok(!SAVE_SECTIONS.includes('plan'));
  // Employees are saved one by one, never with the profile.
  assert.ok(SECTIONS.includes('team') && !SAVE_SECTIONS.includes('team') && !PROFILE_SECTIONS.includes('team'));
});

ok('return path stays inside the app', () => {
  assert.equal(safeReturn('/overdue'), '/overdue');
  assert.equal(safeReturn('/invoices/1/edit?x=1'), '/invoices/1/edit?x=1');
  assert.equal(safeReturn('//evil.example'), '');
  assert.equal(safeReturn('/\\evil.example'), '');
  assert.equal(safeReturn('https://evil.example'), '');
  assert.equal(safeReturn(null), '');
});

ok('switching section keeps the other parameters', () => {
  assert.equal(withTab('', 'privacy'), '?tab=privacy');
  assert.equal(withTab('?tab=invoice_details&return=%2Foverdue', 'account'), '?tab=account&return=%2Foverdue');
  assert.equal(withTab('?return=/x', 'plan'), '?return=%2Fx&tab=plan');
});

console.log(`${n} passed`);
