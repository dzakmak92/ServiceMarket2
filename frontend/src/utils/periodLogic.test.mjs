import test from 'node:test';
import assert from 'node:assert/strict';
import { isoDe, spanDe, stateTone, canRedraft, periodHref, noteKeys, isEarly } from './periodLogic.js';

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
