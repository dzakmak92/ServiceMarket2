/* node --test src/pages/campaign/optinState.test.mjs  (from frontend/)
   The confirmation page of an e-mail consent: a failed request is not a
   dead link, and the page names who allowed what. */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { OPTIN_TEXT, stateOf } from './optinState.js';

test('a reply with a state is that state; anything else is a retryable error', () => {
  assert.equal(stateOf({ response: { status: 404, data: { state: 'invalid' } } }), 'invalid');
  assert.equal(stateOf({ response: { status: 410, data: { state: 'expired' } } }), 'expired');
  assert.equal(stateOf({ response: { status: 409, data: { state: 'wrong_address' } } }), 'wrong_address');
  assert.equal(stateOf({ response: { status: 500, data: { detail: 'x' } } }), 'error');
  assert.equal(stateOf({ message: 'Network Error' }), 'error');
  assert.equal(stateOf(undefined), 'error');
  assert.ok(!('error' in OPTIN_TEXT), 'an error is never shown as one of the link states');
});

test('invalid and expired say how to get a new link', () => {
  for (const k of ['invalid', 'expired']) assert.match(OPTIN_TEXT[k][1], /antworten Sie/);
});

test('the page says for whom it was allowed, not that the business allowed itself', () => {
  const src = readFileSync(new URL('./OptinConfirmPage.jsx', import.meta.url), 'utf8');
  assert.ok(src.includes('Für ${info.business} wurde erlaubt'), 'Für {business} wurde erlaubt …');
  assert.ok(!/Sie haben \{info\.business/.test(src));
  assert.ok(src.includes('data-testid="optin-error"') && src.includes('Noch einmal versuchen'), 'a retry on errors');
});
