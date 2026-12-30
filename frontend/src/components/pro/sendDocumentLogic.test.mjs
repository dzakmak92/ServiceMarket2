/* node src/components/pro/sendDocumentLogic.test.mjs  (from frontend/) */
import assert from 'node:assert/strict';
import {
  docPath, newKey, initialState, validate, edit, backToEdit, showsResult, previewBody, sendBody,
  canSend, afterSend, errorOf, refusalOf, errorText, deliveryLine, latest, MAX_SUBJECT, MAX_TEXT,
} from './sendDocumentLogic.js';

let n = 0;
const ok = (name, fn) => { fn(); n += 1; console.log('ok -', name); };

const DRAFT = {
  kind: 'quote', subject: 'Angebot AN-2026-0007', text: 'Guten Tag,\n\nanbei unser Angebot.',
  can_send: true, refusal: null, level: null, deliveries: [],
};
const TR = {
  w2d_log_sent: 'Gesendet am {d} an {to}',
  w2d_log_failed: 'Fehlgeschlagen am {d} an {to}',
  w2d_log_delivered: 'Zugestellt am {d} an {to}',
  w2d_log_by: 'von {by}',
  w2d_log_bounced: 'Gesendet am {d} an {to}, unzustellbar',
  w2d_status_failed: 'fehlgeschlagen',
  w2d_status_sent: 'gesendet',
  w2d_status_bounced: 'unzustellbar',
  w2d_doc_quote: 'Angebot',
  w2d_doc_invoice: 'Rechnung',
  w2d_level_first: '1. Mahnung',
  w2d_ref_not_confirmed: 'Bitte zuerst Ihre E-Mail-Adresse bestätigen.',
  w2d_err_generic: 'Das hat nicht geklappt.',
};
const t = (k, vars = {}) => Object.entries(vars).reduce((s, [a, b]) => s.replace(`{${a}}`, b), TR[k] || k);
const fmtDateTime = (v) => `<${v}>`;

ok('paths: only the three kinds, id encoded', () => {
  assert.equal(docPath('quote', 'ab-1'), '/api/documents/quote/ab-1');
  assert.equal(docPath('reminder', 'a/b'), '/api/documents/reminder/a%2Fb');
  assert.throws(() => docPath('letter', 'x'));
  assert.throws(() => docPath('invoice', ''));
});

ok('keys: 32 hex characters the server accepts, a new one each time', () => {
  const a = newKey();
  const b = newKey();
  assert.match(a, /^[A-Za-z0-9_-]{8,100}$/);
  assert.equal(a.length, 32);
  assert.notEqual(a, b);
  let i = 0;
  const seq = () => ((i += 1) % 16) / 16;
  assert.match(newKey(seq), /^[0-9a-f]{32}$/);
});

ok('the dialog starts on the edit step with the server draft', () => {
  const s = initialState(DRAFT, 'k1k1k1k1');
  assert.equal(s.step, 'edit');
  assert.equal(s.subject, DRAFT.subject);
  assert.equal(s.text, DRAFT.text);
  assert.equal(s.key, 'k1k1k1k1');
});

ok('validation: subject and text required and bounded', () => {
  assert.deepEqual(validate({ subject: 'x', text: 'y' }), {});
  assert.equal(validate({ subject: '  ', text: 'y' }).subject, 'w2d_err_subject');
  assert.equal(validate({ subject: 'x'.repeat(MAX_SUBJECT + 1), text: 'y' }).subject, 'w2d_err_subject_long');
  assert.equal(validate({ subject: 'x', text: '' }).text, 'w2d_err_text');
  assert.equal(validate({ subject: 'x', text: 'y'.repeat(MAX_TEXT + 1) }).text, 'w2d_err_text_long');
});

ok('steps: edit → preview → send; send only from the preview', () => {
  let s = initialState(DRAFT, 'key-one-1');
  assert.equal(canSend(s, DRAFT, false), false, 'not from the edit step');
  s = { ...s, step: 'preview', preview: { subject: s.subject, text: `${s.text}\n-- \nfooter` } };
  assert.equal(canSend(s, DRAFT, false), true);
  assert.equal(canSend(s, DRAFT, true), false, 'not while a request runs (double click)');
  assert.equal(canSend(s, { ...DRAFT, can_send: false }, false), false, 'not when refused');
  assert.equal(canSend({ ...s, subject: '' }, DRAFT, false), false);
});

ok('one press, one key: the body carries it, a double click repeats it', () => {
  const s = { ...initialState(DRAFT, 'press-key-1'), step: 'preview', preview: {} };
  const a = sendBody(s);
  const b = sendBody(s);
  assert.deepEqual(a, { subject: DRAFT.subject, text: DRAFT.text, idempotency_key: 'press-key-1' });
  assert.equal(a.idempotency_key, b.idempotency_key);
  assert.deepEqual(previewBody(s, 'first'), { subject: DRAFT.subject, text: DRAFT.text, level: 'first' });
  assert.equal(sendBody(s, 'first').level, 'first');
});

ok('editing after the preview goes back to edit with a new key', () => {
  const s = { ...initialState(DRAFT, 'press-key-1'), step: 'preview', preview: {} };
  const e = edit(s, 'subject', 'Neu');
  assert.equal(e.step, 'edit');
  assert.equal(e.preview, null);
  assert.equal(e.subject, 'Neu');
  assert.notEqual(e.key, 'press-key-1');
  const again = edit(e, 'text', 'Text');
  assert.equal(again.key, e.key, 'typing on the edit step keeps the key');
});

ok('"Bearbeiten" from the preview (the button the dialog has) takes a new key', () => {
  // A send whose answer was lost may have reached the server under the old
  // key; the edited text must go out as a new press, not be answered with
  // the earlier row.
  const s = { ...initialState(DRAFT, 'press-key-1'), step: 'preview', preview: { subject: 'x' } };
  const b = backToEdit(s);
  assert.equal(b.step, 'edit');
  assert.equal(b.preview, null);
  assert.equal(b.subject, DRAFT.subject, 'the text stays');
  assert.notEqual(b.key, 'press-key-1');
  const typed = edit(b, 'text', 'geändert');
  assert.equal(typed.key, b.key);
  assert.notEqual(sendBody(typed).idempotency_key, 'press-key-1');
});

ok('after a send the result is shown and the next press is a new send', () => {
  const s = { ...initialState(DRAFT, 'press-key-1'), step: 'preview', preview: {} };
  const row = { id: 'd1', status: 'sent', recipient: 'kunde@example.org' };
  const d = afterSend(s, { delivery: row, duplicate: false });
  assert.equal(d.step, 'done');
  assert.equal(d.result, row);
  assert.notEqual(d.key, 'press-key-1');
  assert.equal(showsResult(d), true);
  assert.equal(showsResult(s), false);
  assert.equal(showsResult(null), false);
});

ok('refusals: the server code becomes a translated message, else its sentence', () => {
  const err = { response: { status: 409, data: { detail: { code: 'not_confirmed', message: 'Bitte bestätigen.' } } } };
  const e = errorOf(err);
  assert.deepEqual(e, { key: 'w2d_ref_not_confirmed', text: 'Bitte bestätigen.' });
  assert.equal(errorText(e, t), TR.w2d_ref_not_confirmed);
  const unknown = errorOf({ response: { status: 429, data: { detail: { code: 'brand_new', message: 'Später.' } } } });
  assert.equal(errorText(unknown, t), 'Später.');
  assert.deepEqual(errorOf({ response: { status: 400, data: { detail: 'kaputt' } } }), { text: 'kaputt' });
  assert.deepEqual(errorOf({ response: { status: 404, data: {} } }), { key: 'w2d_ref_not_found' });
  assert.equal(errorText(errorOf(new Error('net')), t), TR.w2d_err_generic);
  assert.equal(refusalOf(DRAFT), null);
  assert.deepEqual(refusalOf({ refusal: { code: 'mailer_off', message: 'Kein Versand.' } }),
    { key: 'w2d_ref_mailer_off', text: 'Kein Versand.' });
});

ok('log line: "Gesendet am … an …", failures and bounces marked', () => {
  const sent = deliveryLine({ id: 'a', doc_type: 'quote', status: 'sent', created_at: 'T1', recipient: 'x@example.org' }, { t, fmtDateTime });
  assert.equal(sent.text, 'Gesendet am <T1> an x@example.org');
  assert.equal(sent.what, 'Angebot');
  assert.equal(sent.tone, 'ok');
  const failed = deliveryLine({ id: 'b', doc_type: 'invoice', status: 'failed', error: 'SMTPRecipientsRefused', created_at: 'T2', recipient: 'y@example.org' }, { t, fmtDateTime });
  assert.equal(failed.text, 'Fehlgeschlagen am <T2> an y@example.org');
  assert.equal(failed.tone, 'bad');
  assert.equal(failed.error, 'SMTPRecipientsRefused');
  const rem = deliveryLine({ id: 'c', doc_type: 'reminder', reminder_level: 'first', status: 'bounced', created_at: 'T3', recipient: 'z@example.org' }, { t, fmtDateTime });
  assert.equal(rem.what, '1. Mahnung');
  assert.equal(rem.status, 'unzustellbar');
  const odd = deliveryLine({ id: 'd', doc_type: 'quote', status: 'weird', created_at: 'T4', recipient: 'q@example.org' }, { t, fmtDateTime });
  assert.equal(odd.tone, 'ok', 'an unknown status reads as sent, never crashes');
});

ok('log line: "Zugestellt am" is the provider\'s time; who sent it', () => {
  const d = deliveryLine({ id: 'e', doc_type: 'quote', status: 'delivered', created_at: 'T1', event_at: 'T9',
    recipient: 'x@example.org', sent_by_name: 'Inhaberin Muster' }, { t, fmtDateTime });
  assert.equal(d.text, 'Zugestellt am <T9> an x@example.org');
  assert.equal(d.byText, 'von Inhaberin Muster');
  const noEvent = deliveryLine({ id: 'f', doc_type: 'quote', status: 'delivered', created_at: 'T1', recipient: 'x@example.org' }, { t, fmtDateTime });
  assert.equal(noEvent.text, 'Zugestellt am <T1> an x@example.org');
  assert.equal(noEvent.byText, '');
  const bounced = deliveryLine({ id: 'g', doc_type: 'quote', status: 'bounced', created_at: 'T1', event_at: 'T9', recipient: 'x@example.org' }, { t, fmtDateTime });
  assert.equal(bounced.text, 'Gesendet am <T1> an x@example.org, unzustellbar', 'a bounce line names the send time');
});

ok('latest: the newest row', () => {
  assert.equal(latest([]), null);
  assert.equal(latest([{ id: 1, created_at: '2026-12-01T10:00' }, { id: 2, created_at: '2026-12-02T09:00' }]).id, 2);
});

console.log(`\n${n} passed`);
