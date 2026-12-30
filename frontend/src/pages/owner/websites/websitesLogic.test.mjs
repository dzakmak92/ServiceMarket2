/* node --test src/pages/owner/websites/websitesLogic.test.mjs  (from frontend/)
   Websites: the labels and helpers of the sites registry and minutes log. */
import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  BLOCKER_TEXT, MINUTE_STEPS, STATUS, STATUS_ORDER, billBlockers, errText, euro, minutesLabel, monthLabel, siteName, todayIso,
} from './lib.js';

test('every status has a label, in the server order', () => {
  assert.deepEqual(STATUS_ORDER, ['geplant', 'in_arbeit', 'live', 'pausiert', 'beendet']);
  for (const k of STATUS_ORDER) assert.ok(STATUS[k], k);
});

test('minutes and money read the Austrian way', () => {
  assert.equal(minutesLabel(0), '0 Min.');
  assert.equal(minutesLabel(45), '45 Min.');
  assert.equal(minutesLabel(90), '1 Std. 30 Min.');
  assert.equal(minutesLabel(120), '2 Std.');
  assert.equal(euro(null), '–');
  assert.match(euro(20.5), /^20,50\s€$/);
  assert.equal(monthLabel('2027-01'), 'Jänner 2027');
  assert.equal(monthLabel('2026-12'), 'Dezember 2026');
});

test('entries come in 15-minute steps', () => {
  assert.equal(MINUTE_STEPS[0], 15);
  assert.ok(MINUTE_STEPS.every((m) => m % 15 === 0));
  assert.equal(MINUTE_STEPS.at(-1), 480);
});

test('a site is named by its domain, else its business', () => {
  assert.equal(siteName({ domain: 'maler.at', business_name: 'Maler' }), 'maler.at');
  assert.equal(siteName({ business_name: 'Maler' }), 'Maler');
  assert.equal(siteName({ prospect_name: 'Malerei' }), 'Malerei');
  assert.equal(siteName(null), 'Website');
});

test('what keeps a month from being billed', () => {
  const day = '2026-12-30';
  assert.deepEqual(billBlockers({ month: '2026-11', total_minutes: 30, problems: [] }, day), []);
  assert.deepEqual(billBlockers({ month: '2026-11', total_minutes: 0, problems: [] }, day), ['empty']);
  assert.deepEqual(billBlockers({ month: '2026-11', total_minutes: 30, problems: ['no_price'] }, day), ['catalogue']);
  assert.deepEqual(billBlockers({ month: '2026-11', total_minutes: 30, billed: { invoice_no: '1' } }, day), []);
  assert.deepEqual(billBlockers({ month: '2026-12', total_minutes: 30, problems: [] }, day), ['running']);
  assert.deepEqual(billBlockers({ month: '2026-12', total_minutes: 30, problems: [] }, '2027-01-01'), []);
  for (const k of ['running', 'catalogue', 'empty']) assert.ok(BLOCKER_TEXT[k], k);
});

test('today is the Vienna date', () => {
  assert.equal(todayIso(new Date('2026-12-31T23:30:00Z')), '2027-01-01');
  assert.equal(todayIso(new Date('2026-06-15T10:00:00Z')), '2026-06-15');
});

test('server errors read as text', () => {
  assert.equal(errText({ response: { data: { detail: 'x' } } }), 'x');
  assert.equal(errText({ response: { data: { detail: { code: 'month_billed', detail: 'abgerechnet' } } } }), 'abgerechnet');
  assert.equal(errText({ response: { data: { detail: [{ msg: 'Value error, Minuten in 15-Minuten-Schritten angeben' }] } } }),
    'Minuten in 15-Minuten-Schritten angeben');
});
