import test from 'node:test';
import assert from 'node:assert/strict';
import { isoDe, spanDe, stateTone, canRedraft, periodHref, noteKeys, isEarly, redraftNote, redraftReady } from './periodLogic.js';

test('dates and spans', () => {
  assert.equal(isoDe('2026-12-31'), '31.12.2026');
  assert.equal(isoDe('2026-12-31T00:00:00Z'), '31.12.2026');
  assert.equal(isoDe(null), '');
  assert.equal(spanDe('2026-12-01', '2026-12-31'), '01.12. – 31.12.2026');
  assert.equal(spanDe('2026-12-15', '2027-01-14'), '15.12.2026 – 14.01.2027');
  assert.equal(spanDe('2026-12-31', '2026-12-31'), '31.12.2026');
});

test('only a period without a live invoice can be drafted again', () => {
  assert.deepEqual(['draft', 'issued', 'cancelled', 'deleted'].map((state) => canRedraft({ state })),
    [false, false, true, true]);
  assert.equal(stateTone('deleted'), 'warn');
  assert.equal(stateTone('anything'), 'muted');
});

test('a draft opens in the editor, an issued invoice in the list', () => {
  assert.equal(periodHref({ state: 'draft', invoice_id: 'x' }), '/invoices/x/edit');
  assert.equal(periodHref({ state: 'issued', invoice_number: 'RE 7' }), '/my-invoices?q=RE%207');
});

test('notes: only what applies', () => {
  assert.deepEqual(noteKeys(null), []);
  assert.deepEqual(noteKeys({ due: [{ locked: 'November 2026' }], periods: [{ state: 'draft', own_visits: 2 }], small_business: true }),
    ['b4a_note_locked', 'b4a_note_own_visits', 'b4a_note_small']);
  // An issued invoice needs no advice any more.
  assert.deepEqual(noteKeys({ due: [], periods: [{ state: 'issued', locked: 'x', own_visits: 1 }], foreign_customer: true }),
    ['b4a_note_foreign']);
});

test('an early end', () => {
  assert.equal(isEarly('2027-01-31', '2027-12-31'), true);
  assert.equal(isEarly('2027-12-31', '2027-12-31'), false);
  // Without an agreed notice there is no regular end to compare with.
  assert.equal(isEarly('2027-01-31', null), false);
});

test('a row without a live invoice says what a new draft would bill now', () => {
  const p = (redraft, state = 'deleted') => ({ state, redraft });
  const same = { service_start: '2026-10-01', service_end: '2026-10-10', amount: 100, changed: false, ready_on: null };
  assert.equal(redraftNote(p(same)), null);
  assert.equal(redraftReady(p(same)), true);
  assert.equal(redraftNote(p({ ...same, service_end: '2026-12-31', changed: true })).key, 'b4a_redraft_now');
  const running = { ...same, changed: true, ready_on: '2027-02-01' };
  assert.deepEqual(redraftNote(p(running)), { key: 'b4a_redraft_later', tone: 'warn', d: '01.02.2027' });
  assert.equal(redraftReady(p(running)), false);
  const none = { service_start: null, service_end: null, amount: 0, changed: true, ready_on: null };
  assert.equal(redraftNote(p(none, 'cancelled')).key, 'b4a_redraft_none');
  assert.equal(redraftReady(p(none)), false);
  assert.equal(redraftNote(p(null, 'issued')), null);
  assert.equal(redraftReady(p(null, 'draft')), false);
});
