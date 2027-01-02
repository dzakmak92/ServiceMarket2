/* node src/pages/pro/wartung/wartungLogic.test.mjs  (from frontend/) */
import assert from 'node:assert/strict';
import {
  visitsPerYear, yearValue, billOf, visitState, summarize, chipOf, groupOf,
  groupContracts, chipCounts, figures, filterOf, matches, parseDay,
  isPeriod, billingChanged, billingFromDefault, billsBackwards,
} from './wartungLogic.js';

let n = 0;
const ok = (name, fn) => { fn(); n += 1; console.log('ok -', name); };
const TODAY = new Date(2026, 11, 28, 10, 0); // Monday 28.12.2026

const C = (over = {}) => ({
  id: 'c1', title: 'Fensterläden ölen', customer_name: 'Kindergarten am Teich', cadence: 'weekly',
  weekday: 0, price_per_visit: 240, active: true, starts_on: '2026-12-01', ends_on: null, ...over,
});
const V = (id, date, status = 'scheduled') => ({ id, visit_date: date, status, job_number: `A-${id}` });
const INV = (job, over = {}) => ({
  id: `i-${job}`, job_id: job, type: 'standard', status: 'issued', net_total: 240, gross_total: 288,
  paid_total: 0, outstanding: 288, payment_state: 'unpaid', cancelled_at: null, ...over,
});

ok('visits a year per cadence', () => {
  assert.equal(visitsPerYear(C()), 52);
  assert.equal(visitsPerYear(C({ cadence: 'fortnightly' })), 26);
  assert.equal(visitsPerYear(C({ cadence: 'quarterly' })), 4);
  assert.equal(visitsPerYear(C({ cadence: 'yearly' })), 1);
  assert.equal(visitsPerYear(C({ cadence: 'every_n_months', interval_months: 6 })), 2);
  assert.equal(visitsPerYear(C({ cadence: 'every_n_months', interval_months: null })), null);
  assert.equal(visitsPerYear(C({ cadence: 'seasonal' })), null);
  assert.equal(visitsPerYear(C({ cadence: 'on_demand' })), null);
});

ok('year value needs a price and a rhythm', () => {
  assert.equal(yearValue(C({ cadence: 'monthly', price_per_visit: 180 })), 2160);
  assert.equal(yearValue(C({ cadence: 'monthly', price_per_visit: null })), null);
  assert.equal(yearValue(C({ cadence: 'on_demand' })), null);
});

ok('bill of a visit: issued counts, draft is open, storno and cancelled do not count', () => {
  assert.equal(billOf('v1', [INV('v1')]).issued.id, 'i-v1');
  assert.equal(billOf('v1', [INV('v1', { status: 'draft' })]).issued, null);
  assert.equal(billOf('v1', [INV('v1', { status: 'draft' })]).draft.id, 'i-v1');
  assert.equal(billOf('v1', [INV('v1', { cancelled_at: '2026-12-20' }), INV('v1', { id: 's', type: 'storno' })]).issued, null);
  assert.equal(billOf('v1', [INV('v1', { payment_state: 'paid', outstanding: 0, paid_total: 288 })]).paid, true);
  assert.equal(billOf('v1', [INV('v2')]).issued, null);
});

ok('visit state: done, running, today, to come, cancelled', () => {
  assert.equal(visitState(V('a', '2026-12-21', 'completed'), TODAY), 'done');
  assert.equal(visitState(V('a', '2026-12-21', 'closed'), TODAY), 'done');
  assert.equal(visitState(V('a', '2027-01-04', 'in_progress'), TODAY), 'now');
  assert.equal(visitState(V('a', '2026-12-28'), TODAY), 'now');
  assert.equal(visitState(V('a', '2027-01-04'), TODAY), 'next');
  assert.equal(visitState(V('a', '2027-01-04', 'cancelled'), TODAY), 'off');
});

ok('a moved visit counts on the day it was moved to', () => {
  const moved = { ...V('a', '2026-12-28'), scheduled_start: new Date(2027, 0, 7, 10, 0).toISOString() };
  assert.equal(visitState(moved, TODAY), 'next');
  const s = summarize(C(), [moved, V('b', '2027-01-04')], [], TODAY);
  assert.deepEqual(s.list.map((v) => v.id), ['b', 'a']);
  assert.equal(s.list[1].day.getDate(), 7);
  assert.equal(s.next.id, 'b');
  assert.equal(visitState({ ...V('c', '2027-01-04'), scheduled_start: new Date(2026, 11, 28, 15, 0).toISOString() }, TODAY), 'now');
});

const visits = [V('v3', '2027-01-04'), V('v1', '2026-12-14', 'closed'), V('v2', '2026-12-21', 'completed'),
  V('v4', '2027-01-11'), V('vx', '2026-12-28', 'cancelled')];
const invoices = [INV('v1', { payment_state: 'paid', paid_total: 288, outstanding: 0 }), INV('v2', { status: 'draft', net_total: 0 })];

ok('summary numbers visits by date and splits the money', () => {
  const s = summarize(C(), visits, invoices, TODAY);
  assert.deepEqual(s.list.map((v) => v.id), ['v1', 'v2', 'vx', 'v3', 'v4']);
  assert.deepEqual(s.list.map((v) => v.n), [1, 2, 3, 4, 5]);
  assert.equal(s.total, 4);
  assert.deepEqual(s.toBill.map((v) => v.id), ['v2']);
  assert.equal(s.toBill[0].bill.draft.id, 'i-v2');
  assert.equal(s.billedNet, 240);
  assert.equal(s.paidGross, 288);
  assert.equal(s.toBillNet, 240);
  assert.equal(s.openNet, 480);
  assert.equal(s.plannedNet, 960);
  assert.equal(s.next.id, 'v3');
  assert.equal(s.current, null);
});

ok('summary without a price leaves the money empty', () => {
  const s = summarize(C({ price_per_visit: null }), visits, invoices, TODAY);
  assert.equal(s.toBillNet, null);
  assert.equal(s.openNet, null);
});

ok('ending: soon within 60 days, ended before today', () => {
  assert.equal(summarize(C({ ends_on: '2026-12-31' }), [], [], TODAY).endsSoon, true);
  assert.equal(summarize(C({ ends_on: '2027-06-30' }), [], [], TODAY).endsSoon, false);
  assert.equal(summarize(C({ ends_on: '2026-12-01' }), [], [], TODAY).ended, true);
});

ok('chip: paused, ended, to bill, ends, active', () => {
  const s = summarize(C(), visits, invoices, TODAY);
  assert.equal(chipOf(C({ active: false }), s).key, 'rsw_chip_paused');
  assert.equal(chipOf(C(), s).key, 'rsw_chip_bill');
  const clean = summarize(C({ ends_on: '2027-01-31' }), [V('a', '2027-01-04')], [], TODAY);
  assert.equal(chipOf(C({ ends_on: '2027-01-31' }), clean).key, 'rsw_chip_ends');
  assert.equal(chipOf(C(), summarize(C(), [V('a', '2027-01-04')], [], TODAY)).key, 'rsw_chip_active');
  const over = summarize(C({ ends_on: '2026-11-30' }), [], [], TODAY);
  assert.equal(chipOf(C({ ends_on: '2026-11-30' }), over).key, 'rsw_chip_ended');
});

ok('group: this week, later, paused, ended', () => {
  const week = summarize(C(), [V('a', '2027-01-03')], [], TODAY);
  assert.equal(groupOf(C(), week, TODAY), 'week');
  const later = summarize(C(), [V('a', '2027-01-04')], [], TODAY);
  assert.equal(groupOf(C(), later, TODAY), 'later');
  assert.equal(groupOf(C(), summarize(C(), visits, invoices, TODAY), TODAY), 'week');
  assert.equal(groupOf(C({ active: false }), later, TODAY), 'paused');
  assert.equal(groupOf(C({ ends_on: '2026-12-01' }), summarize(C({ ends_on: '2026-12-01' }), [], [], TODAY), TODAY), 'ended');
});

ok('grouped list follows the chip and the search, soonest first', () => {
  const cs = [C({ id: 'a', title: 'B-Vertrag' }), C({ id: 'b', title: 'A-Vertrag', customer_name: 'Huber' }),
    C({ id: 'c', title: 'Pause', active: false })];
  const sums = {
    a: summarize(cs[0], [V('x', '2027-02-01')], [], TODAY),
    b: summarize(cs[1], [V('y', '2027-01-11')], [], TODAY),
    c: summarize(cs[2], [], [], TODAY),
  };
  const g = groupContracts(cs, sums, TODAY, 'active');
  assert.deepEqual(g.map((x) => x.key), ['later']);
  assert.deepEqual(g[0].rows.map((c) => c.id), ['b', 'a']);
  assert.deepEqual(groupContracts(cs, sums, TODAY, 'paused').map((x) => x.key), ['paused']);
  assert.deepEqual(groupContracts(cs, sums, TODAY, 'all').map((x) => x.key), ['later', 'paused']);
  assert.deepEqual(groupContracts(cs, sums, TODAY, 'all', 'huber')[0].rows.map((c) => c.id), ['b']);
  assert.deepEqual(chipCounts(cs, sums, TODAY), { active: 2, paused: 1, all: 3 });
  assert.equal(filterOf('nonsense'), 'active');
  assert.equal(filterOf('paused'), 'paused');
  assert.equal(matches(cs[1], 'a-ver'), true);
});

ok('figures: active, month visits, year value, to bill', () => {
  const cs = [C({ id: 'a' }), C({ id: 'b', cadence: 'monthly', price_per_visit: 180, ends_on: '2027-01-31' }),
    C({ id: 'c', active: false, cadence: 'on_demand', price_per_visit: 150 })];
  const sums = {
    a: summarize(cs[0], visits, invoices, TODAY),
    b: summarize(cs[1], [V('m', '2027-01-12')], [], TODAY),
    c: summarize(cs[2], [], [], TODAY),
  };
  const f = figures(cs, sums, TODAY);
  assert.equal(f.active, 2);
  assert.equal(f.paused, 1);
  assert.equal(f.ending, 1);
  assert.equal(f.endingFirst.getTime(), parseDay('2027-01-31').getTime());
  assert.deepEqual(f.month, { n: 2, billed: 1, open: 1, today: 0 });
  assert.equal(f.worth, 240 * 52 + 180 * 12);
  assert.equal(f.worthVisits, 64);
  assert.equal(f.toBillNet, 240);
  assert.equal(f.toBill.length, 1);
});

/* ── billing by month or quarter (package B4-ABO) ── */

ok('a visit billed with its period is no visit to bill', () => {
  const c = { id: 'p', active: true, cadence: 'monthly', billing: 'monthly', price_per_month: 60, price_per_visit: 90, starts_on: '2026-01-01' };
  const at = new Date(2026, 11, 28);
  const visits = [
    { id: 'a', visit_date: '2026-11-01', status: 'completed', by_period: false },
    { id: 'b', visit_date: '2026-12-01', status: 'completed', by_period: true },
    { id: 'd', visit_date: '2027-01-01', status: 'accepted', by_period: true },
  ];
  const s = summarize(c, visits, [], at);
  assert.deepEqual(s.toBill.map((v) => v.id), ['a']);
  assert.equal(s.toBillNet, 90);
  assert.equal(s.openNet, 0);
  assert.equal(s.plannedNet, 90);
  assert.equal(figures([c], { p: s }, at).month.open, 0);
  // Extra work the pro began to bill by hand is still shown.
  const own = summarize(c, visits, [{ id: 'i', job_id: 'b', status: 'draft' }], at);
  assert.deepEqual(own.toBill.map((v) => v.id), ['a', 'b']);
  assert.equal(own.toBillNet, 90);
});

ok('the year is twelve monthly prices, also without a calendar', () => {
  assert.equal(yearValue({ billing: 'quarterly', price_per_month: 49.5, cadence: 'on_demand' }), 594);
  assert.equal(yearValue({ billing: 'monthly', price_per_month: null, price_per_visit: 90, cadence: 'monthly' }), null);
  assert.equal(isPeriod('per_visit'), false);
});

ok('a price is only sent when it changed', () => {
  const c = { billing: 'monthly', price_per_month: 60 };
  assert.equal(billingChanged({ billing: 'monthly', price_per_month: 60 }, c), false);
  assert.equal(billingChanged({ billing: 'monthly', price_per_month: 61 }, c), true);
  assert.equal(billingChanged({ billing: 'quarterly', price_per_month: 60 }, c), true);
  assert.equal(billingChanged({ billing: 'per_visit', price_per_month: 60 }, c), true);
  // Saved monthly without a price: may be saved again as it is.
  assert.equal(billingChanged({ billing: 'monthly', price_per_month: '' }, { billing: 'monthly', price_per_month: null }), false);
  assert.equal(billingChanged({ billing: 'monthly', price_per_month: 60 }, null), true);
  assert.equal(billingChanged({ billing: 'per_visit' }, null), false);
});

ok('the proposed first day never bills old months by itself', () => {
  const at = new Date(2026, 11, 31);
  assert.equal(billingFromDefault({ starts_on: '2026-03-15' }, null, at), '2026-12-01');
  assert.equal(billingFromDefault({ starts_on: '2027-02-10' }, null, at), '2027-02-10');
  assert.equal(billingFromDefault({ starts_on: '2026-03-15' }, { billing: 'monthly', price_per_month: 60 }, at), '2027-01-01');
  assert.equal(billingFromDefault({ starts_on: '2026-03-15' }, { billing: 'monthly', price_per_month: null }, at), '2026-12-01');
  assert.equal(billsBackwards('2026-11-30', at), true);
  assert.equal(billsBackwards('2026-12-01', at), false);
});

console.log(`${n} tests passed`);
