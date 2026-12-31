/* node --test src/pages/owner/kampagnen/outreach.test.mjs  (from frontend/)
   Outreach hardening (migration 105): the double opt-in in the campaign
   file, the invite waiting for it, and the cost line of the bulk preview
   queue, which only repeats the server's figures. */
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { REASON, buildCostText, inviteSendBlock, optinState } from './lib.js';

const consented = { consent_email_at: '2027-01-02T10:00:00Z', email_consent_address: 'chef@example.com' };

test('opt-in states', () => {
  const now = new Date('2027-01-03T12:00:00Z');
  assert.equal(optinState({}, null, now).code, 'none');
  assert.equal(optinState(consented, null, now).code, 'unsent');
  assert.equal(optinState({ ...consented, email_optin_confirmed_at: '2027-01-02T11:00:00Z' }, null, now).code, 'confirmed');
  const sent = { mail_sent_at: '2027-01-03T10:00:00Z', expires_at: '2027-01-05T10:00:00Z' };
  assert.equal(optinState(consented, sent, now).code, 'pending');
  assert.equal(optinState(consented, { ...sent, expires_at: '2027-01-03T11:00:00Z' }, now).code, 'expired');
  assert.equal(optinState(consented, { ...sent, superseded_at: '2027-01-03T11:00:00Z' }, now).code, 'unsent');
});

test('the invite waits for the confirmation', () => {
  const r = { state: 'callback', do_not_contact: false, user_id: null, ...consented };
  assert.equal(inviteSendBlock(r, true, true), 'optin_pending_invite');
  assert.equal(inviteSendBlock({ ...r, email_optin_confirmed_at: '2027-01-02T11:00:00Z' }, true, true), null);
  for (const k of ['optin_pending', 'optin_pending_invite', 'no_campaign_sender', 'optin_recent']) assert.ok(REASON[k], k);
});

test('bulk preview cost: only the server figures, counts only without them', () => {
  assert.match(buildCostText({ n: 3, paid: false }), /3 Vorschauen/);
  assert.doesNotMatch(buildCostText({ n: 3, paid: false }), /USD/);
  const t = buildCostText({ n: 3, paid: true, per_build_usd: 8, max_usd: 24, expected_usd: null, finished: 0,
    monthly_usd: 20, left_usd: 20, fit: 2 });
  assert.match(t, /höchstens 24,00 USD/);
  assert.doesNotMatch(t, /erwartet/, 'no expected cost without finished builds');
  assert.match(t, /reicht für 2 sofort/);
  assert.match(buildCostText({ n: 2, paid: true, per_build_usd: 8, max_usd: 16, expected_usd: 7, finished: 4 }),
    /erwartet etwa 7,00 USD \(Schnitt aus 4/);
  assert.equal(buildCostText({ n: 0 }), 'Keine Vorschau zu bauen.');
});

test('the public pages: wording version sent with the consent, a confirmation page that redeems nothing on open', async () => {
  const { readFileSync } = await import('node:fs');
  const open = readFileSync(new URL('../../campaign/CampaignOpenPage.jsx', import.meta.url), 'utf8');
  assert.match(open, /consent_wording_version: f\.consent_email \? \(info\.consent_wording_version/);
  assert.match(open, /info\.consent_email_text \|\| CONSENT_EMAIL_V1/);
  const page = readFileSync(new URL('../../campaign/OptinConfirmPage.jsx', import.meta.url), 'utf8');
  const effects = page.split('useEffect(').slice(1).join('');
  assert.ok(!/api\.post/.test(effects.split('const confirm')[0]), 'opening the page only looks the link up');
  const app = readFileSync(new URL('../../../App.js', import.meta.url), 'utf8');
  assert.match(app, /path="\/einwilligung\/:token"/);
});

test('an opt-in the tick could not send to a blocked address says so', () => {
  const o = { requested_at: '2027-01-02T10:00:00Z', mail_status: 'not_sendable' };
  assert.equal(optinState(consented, o).code, 'blocked');
  assert.match(optinState(consented, null).text, /E-Mails jetzt senden/);
});
