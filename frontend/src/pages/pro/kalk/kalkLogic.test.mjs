/* node src/pages/pro/kalk/kalkLogic.test.mjs  (from frontend/) */
import assert from 'node:assert/strict';
import {
  isCalcQuote, draftCounts, draftPositions, draftTitle, draftTag, quoteTag,
  overviewRows, rowMatches, figures, chainOf, segsOf, startTrade, customerName,
} from './kalkLogic.js';

let n = 0;
const ok = (name, fn) => { fn(); n += 1; console.log('ok -', name); };

const jobs = new Map([
  ['maler.wand', { key: 'maler.wand', label: 'Innenanstrich Wände', trade: 'maler' }],
  ['maler.decke', { key: 'maler.decke', label: 'Deckenanstrich', trade: 'maler' }],
]);
const draft = (id, picked, extra = {}) => ({
  id, kind: 'estimate', trade: 'maler', title: 'Maler · 2 Positionen',
  updatedAt: '2026-12-20T10:00:00Z', net: 0, payload: { picked }, ...extra,
});
const priced = { checked: true, est: { qty: 10 } };
const open = { checked: true };

ok('a quote from the estimator is told by its sources', () => {
  assert.equal(isCalcQuote({ ai_sources: ['estimation_catalogue/1', 'maler.decke'] }), true);
  assert.equal(isCalcQuote({ ai_sources: null }), false);
  assert.equal(isCalcQuote({ ai_sources: ['manual'] }), false);
});

ok('draft counts: priced and without quantity; folierung has none', () => {
  const d = draft('d1', { 'maler.wand#1': priced, 'maler.decke#1': open });
  assert.deepEqual(draftCounts(d), { n: 2, priced: 1, unpriced: 1 });
  assert.deepEqual(draftCounts({ kind: 'folierung' }), { n: null, priced: 0, unpriced: 0 });
  assert.deepEqual(draftCounts(draft('d0', {})), { n: 0, priced: 0, unpriced: 0 });
});

ok('positions keep their order and their room label', () => {
  const d = draft('d1', { 'maler.decke#1': priced, 'maler.wand#2': { ...open, label: 'Bad' } });
  const p = draftPositions(d, jobs);
  assert.deepEqual(p.map((x) => x.label), ['Deckenanstrich', 'Innenanstrich Wände · Bad']);
});

ok('title like the quote it becomes: first position + n', () => {
  assert.equal(draftTitle(draft('d', { 'maler.wand#1': priced, 'maler.decke#1': open }), jobs),
    'Innenanstrich Wände + 1');
  assert.equal(draftTitle(draft('d', { 'maler.decke#1': priced }), jobs), 'Deckenanstrich');
  assert.equal(draftTitle(draft('d', {}), jobs), 'Maler · 2 Positionen');
});

ok('tags: ready, quantities missing, empty', () => {
  assert.equal(draftTag(draft('d', { 'maler.wand#1': priced })).key, 'rsk_tag_open');
  assert.equal(draftTag(draft('d', { 'maler.wand#1': open })).key, 'rsk_tag_qty');
  assert.equal(draftTag(draft('d', {})).key, 'rsk_tag_empty');
  assert.equal(quoteTag({ status: 'accepted' }).tone, 'ok');
  assert.equal(quoteTag({ status: 'weird' }).key, 'rsk_q_draft');
});

ok('rows: drafts by last change, only estimator quotes, newest first', () => {
  const r = overviewRows(
    [draft('a', {}, { updatedAt: '2026-12-01T00:00:00Z' }), draft('b', {}, { updatedAt: '2026-12-05T00:00:00Z' })],
    [{ id: 'q1', created_at: '2026-12-01', ai_sources: ['estimation_catalogue/1'] },
     { id: 'q2', created_at: '2026-12-03', ai_sources: ['estimation_catalogue/1'] },
     { id: 'q3', created_at: '2026-12-09', ai_sources: null }],
  );
  assert.deepEqual(r.open.map((x) => x.id), ['d:b', 'd:a']);
  assert.deepEqual(r.quoted.map((x) => x.id), ['q:q2', 'q:q1']);
});

ok('search folds accents and looks at customer, place, number', () => {
  const d = { kind: 'draft', draft: draft('d', {}, { payload: { picked: {}, customer: { name: 'Zoë Müller', city: 'Linz' } } }) };
  assert.equal(rowMatches(d, 'zoe linz'), true);
  assert.equal(rowMatches(d, 'graz'), false);
  assert.equal(rowMatches(d, 'Fassade', 'Fassade streichen'), true);
  const q = { kind: 'quote', quote: { title: 'Decke', customer_name: 'Haider', quote_number: 'AN-2026-0004' } };
  assert.equal(rowMatches(q, '0004'), true);
  assert.equal(rowMatches(q, ''), true);
});

ok('figures: open, with price, value, this month', () => {
  const f = figures(
    [draft('a', { 'maler.wand#1': priced }, { net: 100 }), draft('b', { 'maler.wand#1': open }, { net: 0 }),
     { id: 'f', kind: 'folierung', net: 50 }],
    [{ created_at: '2026-12-02T10:00:00', net_total: 200, ai_sources: ['estimation_catalogue/1'] },
     { created_at: '2026-11-30T10:00:00', net_total: 999, ai_sources: ['estimation_catalogue/1'] },
     { created_at: '2026-12-03T10:00:00', net_total: 50, ai_sources: null }],
    new Date(2026, 11, 28),
  );
  assert.deepEqual(f, { open: 3, withPrice: 2, waiting: 1, value: 150, monthCount: 1, monthNet: 200 });
});

ok('chain of a draft from an enquiry and of an accepted quote', () => {
  const c = chainOf({ kind: 'draft', draft: draft('anf_x', { 'maler.wand#1': open }) });
  assert.deepEqual(c.map((s) => s.state), ['done', 'cur', 'todo', 'todo', 'todo']);
  assert.deepEqual(c[1].sub, ['rsk_ch_qty', { n: 1 }]);
  assert.deepEqual(segsOf({ kind: 'draft', draft: draft('d', {}) }), ['none', 'cur', 'todo', 'todo', 'todo']);
  assert.deepEqual(segsOf({ kind: 'quote', quote: { status: 'accepted' } }), ['none', 'done', 'done', 'cur', 'todo']);
  assert.deepEqual(segsOf({ kind: 'quote', quote: { status: 'sent' } }), ['none', 'done', 'cur', 'todo', 'todo']);
  assert.equal(chainOf({ kind: 'quote', quote: { status: 'rejected' } })[2].state, 'late');
});

ok('start trade: last used if offered, else first chosen, else first', () => {
  const meta = { trades: [{ key: 'maler' }, { key: 'fliesen' }], chosen_trades: ['fliesen'] };
  assert.equal(startTrade(meta, 'maler'), 'maler');
  assert.equal(startTrade(meta, 'elektro'), 'fliesen');
  assert.equal(startTrade({ trades: [{ key: 'maler' }] }, null), 'maler');
  assert.equal(startTrade({ trades: [] }, 'folierung', true), 'folierung');
  assert.equal(startTrade({ trades: [] }, null), null);
});

ok('customer name prefers the company', () => {
  assert.equal(customerName({ name: 'A', company_name: 'B GmbH' }), 'B GmbH');
  assert.equal(customerName(null), '');
});

console.log(`\n${n} passed`);
