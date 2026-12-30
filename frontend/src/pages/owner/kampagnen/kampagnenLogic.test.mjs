/* node --test src/pages/owner/kampagnen/kampagnenLogic.test.mjs  (from frontend/)
   Campaign safety in the campaign file: the invite action, presumed-consent
   calls and the wording of the new rule codes. */
import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  HINT, REASON, canInvite, inviteOpen, inviteSendBlock, openInviteUntil, presumedCall, replaceQuestion, returned,
} from './lib.js';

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

test('Einladung senden: only to the address with consent and with a mail service', () => {
  const ok = r({ state: 'callback', consent_email_at: '2027-01-02T10:00:00Z', email_consent_address: 'chef@example.com', email_optin_confirmed_at: '2027-01-02T11:00:00Z' });
  assert.equal(inviteSendBlock(ok, true), null);
  assert.equal(inviteSendBlock(ok, false), 'mail_off');
  assert.equal(inviteSendBlock({ ...ok, email_consent_address: null }, true), 'no_consent_address_invite');
  assert.equal(inviteSendBlock({ ...ok, consent_email_at: null }, true), 'no_consent_address_invite');
  assert.equal(inviteSendBlock({ ...ok, state: 'active' }, true), 'not_allowed');
  for (const k of ['mail_off', 'no_consent_address_invite']) assert.ok(REASON[k], k);
});

test('a returned letter is shown with its reason', () => {
  assert.equal(returned(r({ letter_returned_at: '2027-01-05T09:00:00Z' })), true);
  assert.equal(returned(r({})), false);
  assert.ok(REASON.letter_returned && HINT.letter_returned);
});

test('Einladung senden respects the switch for campaign e-mail', () => {
  const ok = r({ state: 'callback', consent_email_at: '2027-01-02T10:00:00Z', email_consent_address: 'chef@example.com', email_optin_confirmed_at: '2027-01-02T11:00:00Z' });
  assert.equal(inviteSendBlock(ok, true, false), 'email_off_invite');
  assert.equal(inviteSendBlock(ok, true, true), null);
  assert.ok(REASON.email_off_invite && REASON.not_sendable);
});

test('an open invite is replaced only after a question with its end date', () => {
  const now = new Date('2027-01-10T12:00:00Z');
  assert.equal(inviteOpen(r({ invite_expires_at: '2027-03-01T12:00:00Z' }), now), true);
  assert.equal(inviteOpen(r({ invite_expires_at: '2027-01-01T12:00:00Z' }), now), false);
  assert.equal(inviteOpen(r({}), now), false);
  const q = replaceQuestion('2027-03-01T12:00:00Z');
  assert.ok(q.includes('01.03.2027') && q.includes('funktioniert danach nicht mehr'));
  const e = { response: { status: 409, data: { detail: { code: 'invite_open', expires_at: '2027-03-01T12:00:00Z' } } } };
  assert.equal(openInviteUntil(e), '2027-03-01T12:00:00Z');
  assert.equal(openInviteUntil({ response: { status: 409, data: { detail: 'x' } } }), null);
});
