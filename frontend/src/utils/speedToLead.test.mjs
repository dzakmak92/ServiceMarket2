/* Run: node --test src/utils/speedToLead.test.mjs */
import test from 'node:test';
import assert from 'node:assert/strict';
import {
  needsEmailVerification, resendOutcome, verifyToken, clearanceItems, licenceKey,
  clearanceBlocksSwitchOn, dateDe, flagLabels, verifyOutcome,
} from './speedToLead.js';

test('who is asked to confirm the address', () => {
  assert.equal(needsEmailVerification({ role: 'tradesperson', is_email_verified: false }), true);
  assert.equal(needsEmailVerification({ role: 'tradesperson', is_email_verified: true }), false);
  assert.equal(needsEmailVerification({ role: 'tradesperson', is_email_verified: false, is_admin: true }), false);
  assert.equal(needsEmailVerification({ role: 'admin', is_email_verified: false }), false);
  assert.equal(needsEmailVerification(null), false);
});

test('resend outcomes', () => {
  assert.equal(resendOutcome(200, { sent: true }), 'sent');
  assert.equal(resendOutcome(200, { sent: false, mailer: 'off' }), 'not_sent');
  assert.equal(resendOutcome(200, { already_verified: true }), 'already');
  assert.equal(resendOutcome(429, { detail: 'x' }), 'too_many');
  assert.equal(resendOutcome(500, null), 'error');
});

test('the token from a /verify link', () => {
  const tok = 'a'.repeat(43);
  assert.equal(verifyToken(`?token=${tok}`), tok);
  assert.equal(verifyToken('?token=short'), '');
  assert.equal(verifyToken('?token=<script>alert(1)</script>xxxxxxxxxxxx'), '');
  assert.equal(verifyToken(''), '');
});

test('clearance checklist follows the mode', () => {
  const data = { mode: 'calculator', clearance: { licence_status: 'pending', rates_confirmed_at: null },
                 clearance_missing: ['licence', 'rates'] };
  assert.deepEqual(clearanceItems(data).map((i) => [i.key, i.done]),
    [['email_verified', true], ['licence', false], ['rates', false]]);
  assert.equal(clearanceItems(data)[1].status, 'pending');
  assert.deepEqual(clearanceItems({ ...data, mode: 'contact', clearance_missing: [] }).map((i) => i.key),
    ['email_verified']);
  assert.deepEqual(clearanceItems({ ...data, mode: 'both' }).map((i) => i.key),
    ['email_verified', 'licence', 'rates']);
  assert.deepEqual(clearanceItems(null), []);
});

test('licence line by status', () => {
  assert.equal(licenceKey('verified'), 'w2l_clear_licence');
  assert.equal(licenceKey('pending'), 'w2l_clear_licence_pending');
  assert.equal(licenceKey('rejected'), 'w2l_clear_licence_rejected');
  assert.equal(licenceKey(undefined), 'w2l_clear_licence_missing');
});

test('a running widget is never blocked by clearance', () => {
  assert.equal(clearanceBlocksSwitchOn({ enabled: false, clearance_missing: ['rates'] }), true);
  assert.equal(clearanceBlocksSwitchOn({ enabled: true, clearance_missing: ['rates'] }), false);
  assert.equal(clearanceBlocksSwitchOn({ enabled: false, clearance_missing: [] }), false);
});

test('dates and admin labels', () => {
  assert.equal(dateDe('2026-12-30T10:00:00'), '30.12.2026');
  assert.equal(dateDe(null), '');
  assert.equal(dateDe('kein datum'), '');
  assert.deepEqual(flagLabels(['rates', 'email_verified']), ['w2l_adm_miss_email_verified', 'w2l_adm_miss_rates']);
});

test('what the /verify page shows', () => {
  assert.equal(verifyOutcome(200, { verified: true }), 'done');
  assert.equal(verifyOutcome(200, { verified: true, already: true }), 'done');
  assert.equal(verifyOutcome(400, { detail: 'abgelaufen' }, null), 'invalid');
  // Opened again while signed in to the confirmed account: success, not "invalid".
  assert.equal(verifyOutcome(400, { detail: 'abgelaufen' }, { is_email_verified: true }), 'done');
  assert.equal(verifyOutcome(400, { detail: 'abgelaufen' }, { is_email_verified: false }), 'invalid');
  assert.equal(verifyOutcome(403, { detail: { code: 'needs_session', message: 'x' } }), 'needs_session');
});
