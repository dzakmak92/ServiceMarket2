/* node --test src/pages/campaign/campaignOpen.test.mjs  (from frontend/)
   The preview frame runs the demo's scripts without the app's origin. */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

const src = readFileSync(new URL('./CampaignOpenPage.jsx', import.meta.url), 'utf8');
const sandbox = (src.match(/DEMO_SANDBOX = '([^']*)'/) || [])[1];

test('the demo frame lets scripts, forms and popups run', () => {
  assert.ok(sandbox, 'DEMO_SANDBOX is defined');
  const flags = sandbox.split(/\s+/);
  for (const f of ['allow-scripts', 'allow-forms', 'allow-popups']) assert.ok(flags.includes(f), f);
});

test('the demo frame never gets the app origin', () => {
  assert.ok(!sandbox.includes('allow-same-origin'));
  assert.ok(!sandbox.includes('allow-top-navigation'));
  assert.ok(!/sandbox="[^"]*allow-same-origin/.test(src), 'no inline sandbox with allow-same-origin');
  assert.ok(/sandbox=\{DEMO_SANDBOX\}/.test(src), 'the iframe uses DEMO_SANDBOX');
});

test('the e-mail tick is offered only while its confirmation mail can go out', () => {
  assert.ok(/info\.email_consent !== false && \(/.test(src), 'the tick depends on the server’s email_consent');
  assert.ok(src.includes('sobald unser E-Mail-Versand läuft'), 'the done text does not promise a mail that is not going out');
});
