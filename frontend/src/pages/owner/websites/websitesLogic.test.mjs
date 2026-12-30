/* node --test src/pages/owner/websites/websitesLogic.test.mjs  (from frontend/)
   Websites: the labels and helpers of the sites registry and minutes log. */
import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  MINUTE_STEPS, STATUS, STATUS_ORDER, billBlockers, errText, euro, minutesLabel, monthLabel, siteName, todayIso,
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
  assert.deepEqual(billBlockers({ total_minutes: 30, problems: [] }), []);
  assert.deepEqual(billBlockers({ total_minutes: 0, problems: [] }), ['empty']);
  assert.deepEqual(billBlockers({ total_minutes: 30, problems: ['no_price'] }), ['catalogue']);
  assert.deepEqual(billBlockers({ total_minutes: 30, billed: { invoice_no: '1' } }), []);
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
