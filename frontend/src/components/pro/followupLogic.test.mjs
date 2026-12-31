/* node --test src/components/pro/followupLogic.test.mjs */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  showsReview, reviewStep, askBody, canMailReview, reasonText, failureOf, requestLine, reviewUrlOk, remindBody, visitOpen,
} from './followupLogic.js';
import { docPath, deliveryLine, errorText } from './sendDocumentLogic.js';

test('the review card appears once the work is finished', () => {
  assert.equal(showsReview({ status: 'in_progress' }), false);
  assert.equal(showsReview({ status: 'completed' }), true);
  assert.equal(showsReview({ status: 'closed' }), true);
});

test('the step follows the server: acceptance, link, ask, asked', () => {
  assert.equal(reviewStep({ refusal: { code: 'not_accepted' } }), 'accept');
  assert.equal(reviewStep({ refusal: { code: 'no_link' } }), 'link');
  assert.equal(reviewStep({ refusal: { code: 'not_finished' } }), 'wait');
  assert.equal(reviewStep({ can_ask: true }), 'ask');
  assert.equal(reviewStep({ can_ask: true, asked: true }), 'asked');
});

test('an e-mail needs the ticked consent; copy and WhatsApp send no text to the server', () => {
  const d = { can_mail: true };
  const s = { consent: false, subject: 'a', text: 'b' };
  assert.equal(canMailReview(d, s, false), false);
  assert.equal(canMailReview(d, { ...s, consent: true }, false), true);
  assert.equal(canMailReview(d, { ...s, consent: true }, true), false);
  assert.equal(canMailReview({ can_mail: false }, { ...s, consent: true }, false), false);
  assert.equal(canMailReview(d, { ...s, consent: true, text: ' ' }, false), false);
  assert.deepEqual(askBody('copy', { key: 'k', again: false, consent: true, subject: 'a', text: 'b' }),
    { channel: 'copy', idempotency_key: 'k', again: false });
  assert.deepEqual(askBody('email', { key: 'k', again: true, consent: true, subject: 'a', text: 'b' }),
    { channel: 'email', idempotency_key: 'k', again: true, consent: true, subject: 'a', text: 'b' });
});

test('a reason is translated, else the server is quoted', () => {
  const t = (k) => ({ b5jo_ref_no_link: 'X', w2d_ref_mailer_off: 'Y', b5jo_failed: 'Z' }[k] || k);
  assert.equal(reasonText({ code: 'no_link' }, t), 'X');
  assert.equal(reasonText({ code: 'mailer_off' }, t), 'Y');
  assert.equal(reasonText({ code: 'new_one', message: 'M' }, t), 'M');
  assert.equal(reasonText(failureOf({}), t), 'Z');
  assert.equal(failureOf({ response: { data: { detail: { code: 'already_asked' } } } }).code, 'already_asked');
});

test('the log says when a mail did not arrive', () => {
  assert.equal(requestLine({ channel: 'email', mail_status: 'bounced' }).failed, true);
  assert.equal(requestLine({ channel: 'email', mail_status: 'unclear' }).unclear, true);
  assert.equal(requestLine({ channel: 'copy' }).failed, false);
});

test('only an https link with a real host is accepted', () => {
  for (const ok of ['', 'https://g.page/r/abc/review']) assert.equal(reviewUrlOk(ok), true, ok);
  for (const no of ['http://g.page/x', 'g.page/x', 'https://localhost/x', 'https://a:b@g.page/', 'javascript:alert(1)', 'https://g.page/a b']) {
    assert.equal(reviewUrlOk(no), false, no);
  }
});

test('reminder fields: defaults, limits, and nothing before the migration', () => {
  assert.deepEqual(remindBody({ remind_days: '' }, false), {});
  assert.deepEqual(remindBody({ remind_days: '', remind_customer_days: '99' }, true),
    { remind_days: 14, remind_customer: false, remind_customer_days: 30 });
  assert.equal(remindBody({ remind_days: 0 }, true).remind_days, 0, 'zero is a value, not empty');
});

test('a finished or past visit is not written about', () => {
  assert.equal(visitOpen({ status: 'scheduled', state: 'next' }), true);
  assert.equal(visitOpen({ status: 'completed', state: 'done' }), false);
});

test('a visit is mailed through the document mail with its own words', () => {
  assert.equal(docPath('visit', 'x'), '/api/documents/visit/x');
  const t = (k) => ({ b5jo_ref_wrong_state: 'visit', w2d_ref_wrong_state: 'document' }[k] || k);
  assert.equal(errorText({ key: 'w2d_ref_wrong_state' }, t, 'visit'), 'visit');
  assert.equal(errorText({ key: 'w2d_ref_wrong_state' }, t, 'quote'), 'document');
  const l = deliveryLine({ id: 1, doc_type: 'visit', status: 'sent', created_at: 'd', recipient: 'r' }, { t: (k) => k, fmtDateTime: (x) => x });
  assert.equal(l.what, 'b5jo_doc_visit');
});

test('every b5jo_ text exists in all four languages, in one block at the end', () => {
  const src = readFileSync(new URL('../../translations/index.js', import.meta.url), 'utf8');
  const parts = src.split(/^ {2}(?=(?:en|de|tr|es): \{)/m).slice(1);
  assert.equal(parts.length, 4);
  const keys = parts.map((p) => {
    const lines = p.slice(0, p.indexOf('\n  },')).split('\n').filter((l) => l.trim());
    const own = lines.map((l) => /^\s+b5jo_/.test(l));
    const first = own.indexOf(true);
    assert.ok(first > 0 && own.slice(first).every(Boolean), 'one block, last in the language');
    return [...p.matchAll(/\bb5jo_\w+(?=: ")/g)].map((m) => m[0]).sort();
  });
  for (const k of keys) assert.deepEqual(k, keys[0]);
  assert.equal(new Set(keys[0]).size, keys[0].length);
});
