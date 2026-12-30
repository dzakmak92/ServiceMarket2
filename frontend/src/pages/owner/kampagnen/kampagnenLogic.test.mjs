/* node --test src/pages/owner/kampagnen/kampagnenLogic.test.mjs  (from frontend/)
   Campaign safety in the campaign file: the invite action, presumed-consent
   calls and the wording of the new rule codes. */
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { REASON, canInvite, presumedCall } from './lib.js';

const r = (x) => ({ state: 'active', do_not_contact: false, user_id: null, termin_at: null, rules: { phone: {} }, ...x });

test('invite for interested businesses and customers without an account', () => {
  assert.equal(canInvite(r({})), false);
  assert.equal(canInvite(r({ state: 'callback' })), true);
  assert.equal(canInvite(r({ state: 'termin' })), true);
  assert.equal(canInvite(r({ state: 'customer' })), true);
  assert.equal(canInvite(r({ state: 'active', termin_at: '2027-01-10T09:00:00Z' })), true);
  assert.equal(canInvite(r({ state: 'no_interest' })), false);
  assert.equal(canInvite(r({ state: 'customer', user_id: 'u1' })), false, 'already has an account');
  assert.equal(canInvite(r({ state: 'customer', do_not_contact: true })), false, 'objected');
  assert.equal(canInvite(null), false);
});

test('a presumed-consent call needs its reason, a requested call-back does not', () => {
  assert.equal(presumedCall(r({ rules: { phone: { allowed: true, presumed: true } } })), true);
  assert.equal(presumedCall(r({ state: 'callback', rules: { phone: { allowed: true, presumed: true } } })), false);
  assert.equal(presumedCall(r({ rules: { phone: { allowed: true } } })), false);
});

test('the new rule codes are worded in German', () => {
  for (const k of ['de_phone_consent', 'email_off', 'no_consent_address']) assert.ok(REASON[k], k);
});
