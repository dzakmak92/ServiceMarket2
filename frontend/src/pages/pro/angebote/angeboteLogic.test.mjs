/* node src/pages/pro/angebote/angeboteLogic.test.mjs  (from frontend/) */
import assert from 'node:assert/strict';
import {
  verdictOf, chipOf, daysBetween, quietDays, needsFollowUp, tagOf, headTagParts, whenOf,
  matches, groupQuotes, chipCounts, quoteFigures, vatPct, counts, rawNet, lineNet, discountEur, bottomDiscounts,
  quoteSteps, stripCells, nextStepOf, FOLLOW_UP_DAYS, LOST_REASONS, lostBody, lostSub,
  lostError, wastePct, wasteFactor, unnamedLine, tieredGroups, oldestFirst,
} from './angeboteLogic.js';

let n = 0;
const ok = (name, fn) => { fn(); n += 1; console.log('ok -', name); };
const D = (y, m, d, h = 12) => new Date(y, m - 1, d, h).toISOString();
const NOW = new Date(2026, 11, 23, 10);

const q = (o) => ({ id: o.id || Math.random().toString(36).slice(2), status: 'sent', gross_total: 100, net_total: 80, ...o });

ok('verdicts: three piles, superseded in none', () => {
  assert.equal(verdictOf({ status: 'draft' }), 'open');
  assert.equal(verdictOf({ status: 'negotiating' }), 'open');
  assert.equal(verdictOf({ status: 'converted' }), 'won');
  assert.equal(verdictOf({ status: 'expired' }), 'lost');
  assert.equal(verdictOf({ status: 'superseded' }), null);
  assert.equal(chipOf('all'), 'all');
  assert.equal(chipOf('drafts'), 'open');
});

ok('days are local calendar days', () => {
  assert.equal(daysBetween(new Date(2026, 11, 17, 23, 50), new Date(2026, 11, 18, 0, 10)), 1);
  assert.equal(daysBetween(null, NOW), null);
});

ok('quiet days only for open, sent quotes', () => {
  assert.equal(quietDays(q({ sent_at: D(2026, 12, 17) }), NOW), 6);
  assert.equal(quietDays(q({ status: 'draft', sent_at: null }), NOW), null);
  assert.equal(quietDays(q({ status: 'accepted', sent_at: D(2026, 11, 1) }), NOW), null);
  assert.equal(needsFollowUp(q({ sent_at: D(2026, 12, 23 - FOLLOW_UP_DAYS) }), NOW), true);
  assert.equal(needsFollowUp(q({ sent_at: D(2026, 12, 20) }), NOW), false);
});

ok('tags: follow-up wins over sent/viewed, decided by outcome', () => {
  assert.deepEqual(tagOf(q({ sent_at: D(2026, 12, 10) }), NOW), { key: 'rsq_st_follow', tone: 'warn' });
  assert.deepEqual(tagOf(q({ status: 'viewed', sent_at: D(2026, 12, 20) }), NOW), { key: 'rsq_st_viewed', tone: 'info' });
  assert.deepEqual(tagOf(q({ status: 'draft' }), NOW), { key: 'rsq_st_draft', tone: 'muted' });
  assert.deepEqual(tagOf(q({ status: 'converted' }), NOW), { key: 'rsq_st_converted', tone: 'ok' });
  assert.deepEqual(tagOf(q({ status: 'rejected' }), NOW), { key: 'rsq_st_rejected', tone: 'bad' });
});

ok('head tag: status, views, quiet', () => {
  assert.deepEqual(headTagParts(q({ status: 'viewed', viewed_count: 2, sent_at: D(2026, 12, 10) }), NOW),
    [['rsq_st_sent_head'], ['rsq_viewed_n', { n: 2 }], ['rsq_quiet_n', { n: 13 }]]);
  assert.deepEqual(headTagParts(q({ status: 'draft' }), NOW), [['rsq_st_draft']]);
});

ok('row date: quiet text when hot, else the relevant day', () => {
  assert.deepEqual(whenOf(q({ sent_at: D(2026, 12, 1) }), NOW), { key: 'rsq_quiet_n', vars: { n: 22 }, hot: true });
  assert.equal(whenOf(q({ sent_at: D(2026, 12, 21) }), NOW).date, D(2026, 12, 21));
  assert.equal(whenOf(q({ status: 'accepted', decided_at: D(2026, 12, 18) }), NOW).date, D(2026, 12, 18));
  assert.equal(whenOf(q({ status: 'draft', created_at: D(2026, 12, 23) }), NOW).date, D(2026, 12, 23));
});

ok('search: every word somewhere in title, customer or number', () => {
  const x = q({ title: 'Gruppenraum 3', customer_name: 'Kindergarten am Teich', quote_number: 'AN-2026-0021' });
  assert.equal(matches(x, ''), true);
  assert.equal(matches(x, 'teich 0021'), true);
  assert.equal(matches(x, 'garage'), false);
});

const LIST = [
  q({ id: 'a', status: 'draft', created_at: D(2026, 12, 23) }),
  q({ id: 'b', status: 'sent', sent_at: D(2026, 12, 20) }),
  q({ id: 'c', status: 'viewed', sent_at: D(2026, 12, 1), viewed_count: 2 }),
  q({ id: 'd', status: 'sent', sent_at: D(2026, 12, 10) }),
  q({ id: 'e', status: 'accepted', decided_at: D(2026, 12, 18), net_total: 1000, gross_total: 1200 }),
  q({ id: 'f', status: 'converted', decided_at: D(2026, 11, 2), net_total: 500 }),
  q({ id: 'g', status: 'rejected', decided_at: D(2026, 12, 2) }),
  q({ id: 'h', status: 'superseded' }),
];

ok('groups: follow-ups first (oldest first), then server order', () => {
  const g = groupQuotes(LIST, 'open', '', NOW);
  assert.equal(g.length, 1);
  assert.deepEqual(g[0].rows.map((x) => x.id), ['c', 'd', 'a', 'b']);
  assert.deepEqual(groupQuotes(LIST, 'all', '', NOW).map((x) => x.key), ['open', 'won', 'lost']);
  assert.deepEqual(groupQuotes(LIST, 'won', '', NOW)[0].rows.map((x) => x.id), ['e', 'f']);
  assert.deepEqual(groupQuotes(LIST, 'lost', 'nothing-matches', NOW), []);
});

ok('chip counts leave superseded out', () => {
  assert.deepEqual(chipCounts(LIST), { open: 4, won: 2, lost: 1, all: 7 });
});

ok('figures: open, worth once per offer, month, rate over offers', () => {
  const tiers = [
    q({ id: 't1', group_id: 'G', status: 'sent', gross_total: 300 }),
    q({ id: 't2', group_id: 'G', status: 'sent', gross_total: 500 }),
  ];
  const f = quoteFigures([...LIST, ...tiers], NOW);
  assert.equal(f.open, 6);
  assert.equal(f.drafts, 1);
  assert.equal(f.out, 5);
  assert.equal(f.openOffers, 5);
  assert.equal(f.openWorth, 4 * 100 + 500);
  assert.equal(f.monthWon, 1);
  assert.equal(f.monthNet, 1000);
  assert.equal(f.decided, 3);
  assert.equal(f.rate, 67);
  assert.equal(quoteFigures([q({ status: 'draft' })], NOW).rate, null);
});

ok('vat percent', () => {
  assert.equal(vatPct({ net_total: 2597.4, vat_total: 519.48 }), 20);
  assert.equal(vatPct({ net_total: 100, vat_total: 19 }), 19);
  assert.equal(vatPct({ net_total: 0 }), null);
});

ok('line sums: optional, contingent, alternatives', () => {
  const base = { qty: 2, unit_price: 10, waste_factor: 0.1, discount_pct: 50 };
  assert.equal(Math.round(rawNet(base) * 100) / 100, 11);
  assert.equal(lineNet({ ...base, is_optional: true, is_selected: false }), 0);
  assert.equal(counts({ contingent: true }), false);
  assert.equal(counts({ alt_group: 'x', is_selected: true }), true);
  assert.equal(counts({ alt_group: 'x', is_selected: false }), false);
});

ok('a Nachlass in EUR reads as EUR, a typed percentage stays one', () => {
  const a = { qty: 83.4, unit_price: 14.25, discount_pct: 1.62 };
  const b = { qty: 83.4, unit_price: 22.5, discount_pct: 1.6 };
  assert.equal(discountEur(a, [a, b]), 19.25);
  assert.equal(discountEur(b, [a, b]), 30.02);          // beside one, so the same Nachlass
  assert.equal(discountEur(b, [b]), null);
  for (const d of [0, 7.5, 12.25, 10]) assert.equal(discountEur({ ...a, discount_pct: d }), null);
});

ok('one Rabatt under the lines: euros, a shared percentage, or every line', () => {
  const l = (price, d, o = {}) => ({ qty: 1, unit_price: price, discount_pct: d, ...o });
  const eur = [l(640, 4.74), l(420, 4.68), l(50, 0)];
  const c = bottomDiscounts(eur);
  assert.deepEqual([c.off, c.pct, c.of(eur[0]), c.of(eur[2])], [50, null, 640, null]);
  const same = [l(640, 5), l(420, 5)];
  assert.deepEqual([bottomDiscounts(same).off, bottomDiscounts(same).pct], [53, 5]);
  assert.equal(bottomDiscounts([...same, l(50, 0)]).pct, null);   // not 5 % of all of it
  const one = [l(640, 10), l(420, 0)];                            // one position reduced: its own note
  assert.deepEqual([bottomDiscounts(one).off, bottomDiscounts(one).of(one[0])], [0, null]);
  assert.equal(bottomDiscounts([l(640, 10)]).off, 64);
  const opt = [l(640, 5), l(420, 5, { is_optional: true, is_selected: false })];
  assert.deepEqual([bottomDiscounts(opt).off, bottomDiscounts(opt).of(opt[1])], [32, null]);
  assert.equal(bottomDiscounts([]).off, 0);
});

ok('steps: a sent quote six days quiet — follow up is now', () => {
  const job = { job_number: 'A-1', created_at: D(2026, 12, 2), status: 'quoted' };
  const s = quoteSteps(q({ status: 'viewed', created_at: D(2026, 12, 16), sent_at: D(2026, 12, 10), viewed_count: 2, first_viewed_at: D(2026, 12, 11), valid_until: '2027-01-15' }), job, NOW);
  assert.deepEqual(s.map((x) => [x.key, x.state]), [
    ['request', 'done'], ['created', 'done'], ['sent', 'done'], ['viewed', 'done'], ['answer', 'now'], ['job', 'next']]);
  assert.deepEqual(s[4].title, ['rsq_step_follow']);
});

ok('steps: a draft — sending is now; not viewed is next', () => {
  const s = quoteSteps(q({ status: 'draft', created_at: D(2026, 12, 23) }), null, NOW);
  assert.deepEqual(s.map((x) => [x.key, x.state]), [['created', 'done'], ['sent', 'now'], ['viewed', 'next'], ['answer', 'next'], ['job', 'next']]);
  const sent = quoteSteps(q({ status: 'sent', sent_at: D(2026, 12, 21) }), null, NOW);
  assert.deepEqual(sent.map((x) => x.state), ['done', 'done', 'next', 'now', 'next']);
});

ok('steps: rejected never opened — no viewed, no job', () => {
  const s = quoteSteps(q({ status: 'rejected', sent_at: D(2026, 11, 20), decided_at: D(2026, 12, 2), reject_reason: 'zu spät' }), null, NOW);
  assert.deepEqual(s.map((x) => x.key), ['created', 'sent', 'answer']);
  assert.equal(s[2].sub, 'zu spät');
  assert.ok(s.every((x) => x.state === 'done'));
});

ok('lost: reason from the list, free text, or both', () => {
  assert.deepEqual(lostBody('competitor', '  Schwager  '), { reason: 'Schwager', lost_reason: 'competitor' });
  assert.deepEqual(lostBody('bogus', ''), { reason: '' });
  assert.deepEqual(lostBody('', 'x'.repeat(600)).reason.length, 500);
  assert.deepEqual(lostSub({ lost_reason: 'price', reject_reason: 'zu hoch' }), ['w2c_lost_sub', { r: ['w2c_lost_r_price'], x: 'zu hoch' }]);
  assert.deepEqual(lostSub({ lost_reason: 'timing' }), ['w2c_lost_r_timing']);
  assert.equal(lostSub({ reject_reason: 'nur Text' }), 'nur Text');
  assert.equal(lostSub({ lost_reason: 'unknown' }), null);
  const s = quoteSteps(q({ status: 'rejected', sent_at: D(2026, 11, 20), decided_at: D(2026, 12, 2), lost_reason: 'no_reply' }), null, NOW);
  assert.deepEqual(s[2].sub, ['w2c_lost_r_no_reply']);
  assert.ok(LOST_REASONS.length === 6);
});

ok('steps: accepted with a running job', () => {
  const s = quoteSteps(q({ status: 'accepted', sent_at: D(2026, 12, 10), decided_at: D(2026, 12, 18) }),
    { status: 'in_progress', started_at: D(2026, 12, 21), job_number: 'A-31', created_at: D(2026, 12, 8) }, NOW);
  assert.deepEqual(s.at(-1).title, ['rsq_step_job_running']);
  assert.equal(s.at(-1).state, 'now');
});

ok('strip: open quote is the one now; accepted moves it to the job', () => {
  const open = stripCells(q({ status: 'sent', quote_number: 'AN-1', version: 2 }), { created_at: D(2026, 12, 2) });
  assert.deepEqual(open.map((c) => [c.key, c.state]), [['request', 'done'], ['quote', 'now'], ['job', 'next'], ['abnahme', 'next'], ['invoice', 'next']]);
  assert.equal(open[1].sub, 'AN-1 · v2');
  const won = stripCells(q({ status: 'accepted' }), { status: 'scheduled', recurring_contract_id: 'w', invoices: [{ status: 'draft' }] });
  assert.deepEqual(won.map((c) => [c.key, c.state]), [['request', 'done'], ['quote', 'done'], ['job', 'now'], ['abnahme', 'next'], ['invoice', 'now'], ['recurring', 'info']]);
  const billed = stripCells(q({ status: 'converted' }), { status: 'invoiced', completed_at: D(2026, 12, 20), invoices: [{ status: 'sent', invoice_number: 'RE-1' }] });
  assert.deepEqual(billed.slice(2).map((c) => c.state), ['done', 'done', 'done']);
  assert.equal(billed[4].sub, 'RE-1');
});

ok('next step per status', () => {
  assert.equal(nextStepOf(q({ status: 'draft' }), NOW), 'send');
  assert.equal(nextStepOf(q({ sent_at: D(2026, 12, 1) }), NOW), 'follow');
  assert.equal(nextStepOf(q({ sent_at: D(2026, 12, 22) }), NOW), 'wait');
  assert.equal(nextStepOf(q({ status: 'accepted' }), NOW), 'plan');
  assert.equal(nextStepOf(q({ status: 'converted' }), NOW), 'job');
  assert.equal(nextStepOf(q({ status: 'expired' }), NOW), 'copy');
});

ok('the verloren dialog says why it failed', () => {
  assert.deepEqual(lostError({ status: 409, data: { detail: { code: 'quote_expired', message: 'x' } } }),
    { key: 'w2c_lost_err_expired' });
  assert.deepEqual(lostError({ status: 404, data: { detail: 'Quote not found' } }), { text: 'Quote not found' });
  assert.deepEqual(lostError({ status: 409, data: { detail: { code: 'other', message: 'Nein.' } } }), { text: 'Nein.' });
  assert.deepEqual(lostError(undefined), { key: 'generic_error' });
  assert.deepEqual(lostError({ status: 500, data: {} }), { key: 'generic_error' });
});

ok('waste is typed in percent and kept as a factor', () => {
  assert.equal(wasteFactor(10), 0.1);
  assert.equal(wasteFactor(7.5), 0.075);
  assert.equal(wasteFactor(''), 0);
  assert.equal(wastePct(0.07), 7);
  assert.equal(wastePct('0.1250'), 12.5);
});

ok('a line with a price and no text is found, an empty new one is not', () => {
  assert.equal(unnamedLine([{ description: 'A', unit_price: 9 }, { description: ' ', unit_price: 50 }]), 1);
  assert.equal(unnamedLine([{ description: '', unit_price: 0, qty: 1 }]), -1);
  assert.equal(unnamedLine([]), -1);
});

ok('only an offer with different tiers names them', () => {
  const s = tieredGroups([
    { group_id: 'a', tier: 'basic' }, { group_id: 'a', tier: 'premium' },
    { group_id: 'b', tier: 'standard' }, { group_id: 'b', tier: 'standard' }, { tier: 'basic' }]);
  assert.deepEqual([...s], ['a']);
});

ok('the overview reads oldest first, by the day it went out', () => {
  const r = oldestFirst([
    { id: 1, created_at: '2026-12-20' }, { id: 2, created_at: '2026-12-01', sent_at: '2026-12-28' },
    { id: 3, created_at: '2026-12-10', sent_at: '2026-12-12' }]);
  assert.deepEqual(r.map((q) => q.id), [3, 1, 2]);
});

console.log(`\n${n} passed`);
