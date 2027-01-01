/* node --test src/pages/admin/setupView.test.mjs  (from frontend/) */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');
const m = await import(`data:text/javascript;base64,${Buffer.from(read('./setupView.js')).toString('base64')}`);

test('an open owner decision is not a fault', () => {
  assert.equal(m.isFault({ state: 'open' }), false);
  assert.equal(m.isFault({ state: 'unknown' }), false);
  for (const s of ['missing', 'half', 'different']) assert.equal(m.isFault({ state: s }), true);
});
test('red only for a required setting that is wrong', () => {
  assert.equal(m.settingTone({ state: 'ok', level: 'required' }), 'ok');
  assert.equal(m.settingTone({ state: 'missing', level: 'required' }), 'bad');
  assert.equal(m.settingTone({ state: 'missing', level: 'recommended' }), 'warn');
  assert.equal(m.settingTone({ state: 'open', level: 'owner' }), 'muted');
});
test('groups with a missing required setting come first, the rest keeps its order', () => {
  const g = (key, state, level) => ({ key, items: [{ state, level }] });
  const out = m.sortGroups([g('a', 'ok', 'required'), g('b', 'missing', 'recommended'),
    g('c', 'missing', 'required'), g('d', 'half', 'required')]);
  assert.deepEqual(out.map((x) => x.key), ['c', 'd', 'a', 'b']);
  assert.deepEqual(m.sortGroups(null), []);
});
test('the fix line shows for faults and open decisions only', () => {
  assert.equal(m.needsFix({ items: [{ state: 'ok' }] }), false);
  assert.equal(m.needsFix({ items: [{ state: 'ok' }, { state: 'open' }] }), true);
  assert.equal(m.needsFix({ items: [{ state: 'missing' }] }), true);
});
test('badge count', () => {
  assert.equal(m.setupCount({ missing_required: 3, jobs: { problems: 2 } }), 5);
  assert.equal(m.setupCount(null), 0);
});
test('jobs that are not scheduled are never shown as failing', () => {
  assert.equal(m.jobTone('unscheduled'), 'muted');
  assert.equal(m.jobTone('late'), 'bad');
  assert.equal(m.jobTone('never'), 'bad');
});
test('check results', () => {
  assert.deepEqual(m.mailResult({ status: 'sent', to: 'a@b.at' }), ['b4s_mail_sent', { a: 'a@b.at', d: '–' }]);
  assert.equal(m.mailResult({ status: 'x' })[0], 'b4s_mail_unclear');
  assert.equal(m.storageResult({ ok: true })[0], 'b4s_sto_ok');
  assert.deepEqual(m.storageResult({ ok: false, step: 'read', detail: 'HTTP 403' }), ['b4s_sto_read', { d: 'HTTP 403' }]);
});

test('every setting, group, state and job has its words in all four languages', () => {
  const box = { module: { exports: null } };
  vm.runInNewContext(read('../../translations/index.js').replace(/export default t;\s*$/, 'module.exports = t;'), box);
  const T = box.module.exports;
  const py = read('../../../../backend/services/setup_check.py');
  const jobs = read('../../../../backend/services/cron_jobs.py');
  const items = [...py.matchAll(/^ {4}Item\("(\w+)", "(\w+)"/gm)];
  const names = [...jobs.matchAll(/^ {4}Job\("(\w+)"/gm)].map((x) => x[1]);
  assert.ok(items.length > 20 && names.length > 15, 'the backend lists were read');
  const keys = [
    ...items.map((x) => m.wordKey('i', x[1])),
    ...new Set(items.flatMap((x) => [m.wordKey('g', x[2]), m.wordKey('f', x[2])])),
    ...names.map((n) => `b4s_job_${n}`),
    ...['ok', 'missing', 'open', 'half', 'different', 'unknown'].map((s) => `b4s_s_${s}`),
    ...['required', 'recommended', 'owner'].map((s) => `b4s_l_${s}`),
    ...['ok', 'failed', 'late', 'never', 'waiting', 'unscheduled'].map((s) => `b4s_js_${s}`),
    ...['not_configured', 'no_secret', 'wrong_secret'].map((s) => `b4s_ref_${s}`),
    ...['ok', 'config', 'write', 'read', 'compare', 'delete'].map((s) => `b4s_sto_${s}`),
    ...['sent', 'refused', 'unclear', 'off'].map((s) => `b4s_mail_${s}`),
  ];
  for (const l of ['de', 'en', 'tr', 'es']) {
    for (const k of keys) assert.ok(T[l][k], `${l}.${k}`);
    const own = Object.keys(T[l]).filter((k) => k.startsWith('b4s_')).sort();
    assert.deepEqual(own, Object.keys(T.de).filter((k) => k.startsWith('b4s_')).sort(), l);
  }
});
