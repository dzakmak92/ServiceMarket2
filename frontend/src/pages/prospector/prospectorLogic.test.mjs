/* node src/pages/prospector/prospectorLogic.test.mjs  (from frontend/) */
import assert from 'node:assert/strict';
import {
  pinGroup, legendCounts, pillValue, moreCount, webFindings, pickedNames, shortDay, HEADER_SORT, PIN_GROUPS,
} from './prospectorLogic.js';

let n = 0;
const ok = (name, fn) => { fn(); n += 1; console.log('ok -', name); };

ok('pins follow the stage, an objection wins', () => {
  assert.equal(pinGroup('new'), 'new');
  assert.equal(pinGroup('researched'), 'new');
  assert.equal(pinGroup('contacted'), 'kon');
  assert.equal(pinGroup('replied'), 'kon');
  assert.equal(pinGroup('demo'), 'demo');
  assert.equal(pinGroup('trial'), 'demo');
  assert.equal(pinGroup('customer'), 'kunde');
  assert.equal(pinGroup('not_interested'), 'off');
  assert.equal(pinGroup('do_not_contact'), 'dnc');
  assert.equal(pinGroup('customer', true), 'dnc');
  assert.equal(pinGroup(undefined), 'new');
});

ok('legend counts every point once', () => {
  const c = legendCounts([{ status: 'new' }, { status: 'contacted' }, { status: 'new', do_not_contact: true }, { status: 'customer' }]);
  assert.deepEqual(c, { new: 1, kon: 1, demo: 0, kunde: 1, off: 0, dnc: 1 });
  assert.deepEqual(Object.keys(legendCounts(null)), PIN_GROUPS);
});

ok('pill value: all, one, weak shorthand, many', () => {
  assert.deepEqual(pillValue([]), ['rsp_all', {}]);
  assert.deepEqual(pillValue(''), ['rsp_all', {}]);
  assert.deepEqual(pillValue(['maler'], (k) => k.toUpperCase()), [null, { text: 'MALER' }]);
  assert.deepEqual(pillValue('Wien'), [null, { text: 'Wien' }]);
  assert.deepEqual(pillValue(['bad', 'none', 'lacking']), ['rsp_web_weak_short', {}]);
  assert.deepEqual(pillValue('Wien,Tirol'), ['rsp_n_picked', { n: 2 }]);
});

ok('more-filters badge counts what is set, false counts', () => {
  assert.equal(moreCount({ has_phone: null, has_email: null, has_website: null, sole: null }), 0);
  assert.equal(moreCount({ has_phone: false, has_email: true, min_fit: 60, city: 'Linz', include_dnc: true }), 5);
});

ok('website findings: wrong and present, by rating', () => {
  const f = webFindings('bad', { https: false, viewport: false, impressum: false, datenschutz: true, copyright_year: 2015 }, 2026);
  assert.deepEqual(f.no.map((x) => x[1]), ['rsp_f_no_https', 'rsp_f_no_mobile', 'rsp_f_copyright', 'rsp_f_no_imprint', 'rsp_f_no_form']);
  assert.deepEqual(f.no[2][2], { year: 2015 });
  assert.deepEqual(f.yes, []);
  const g = webFindings('good', { https: true, viewport: true, impressum: true, datenschutz: true, booking: true, builder: 'Wix' });
  assert.deepEqual(g.no, []);
  assert.deepEqual(g.yes.map((x) => x[1]), ['rsp_f_booking', 'rsp_f_builder', 'rsp_f_https', 'rsp_f_mobile']);
  // Not rated (no site): missing HTTPS etc. is not a finding.
  assert.deepEqual(webFindings('none', null), { no: [], yes: [] });
  assert.deepEqual(webFindings('none', { social_only: true }).no.map((x) => x[1]), ['rsp_f_social_only']);
});

ok('picked names keep order and count unknown ids', () => {
  assert.deepEqual(pickedNames(['b', 'x', 'a'], { a: 'Alpha', b: 'Beta' }), { names: ['Beta', 'Alpha'], unknown: 1 });
  assert.deepEqual(pickedNames(null, {}), { names: [], unknown: 0 });
});

ok('short day: this year without the year', () => {
  const now = new Date(2026, 11, 28);
  assert.equal(shortDay(new Date(2026, 10, 18, 9).toISOString(), now), '18.11.');
  assert.equal(shortDay(new Date(2025, 0, 5, 9).toISOString(), now), '05.01.25');
  assert.equal(shortDay(null, now), '');
  assert.equal(shortDay('nonsense', now), '');
});

ok('header sorts exist on the server', () => {
  const server = ['fit', 'name', 'city', 'rating', 'reviews', 'web', 'follow_up', 'activity', 'newest', 'priority'];
  Object.values(HEADER_SORT).forEach((s) => assert.ok(server.includes(s), s));
});

console.log(`${n} passed`);
