/* "Per E-Mail senden" (W2-DOCS): the dialog's logic, without React or app
   imports, so it runs under node in sendDocumentLogic.test.mjs.

   The server (/api/documents/{kind}/{id}/email) owns what goes out: the
   draft (GET), the exact message for an edited subject and text (POST
   …/preview) and the send (POST). The dialog is three steps:

     edit     subject and text, prefilled with the server's draft
     preview  exactly what goes out (From, Reply-To, To, subject, text with
              the fixed footer, the attachment), from the server
     done     the log row the send produced (sent, failed, unclear)

   One press of "Jetzt senden" carries one idempotency key: a double click
   or a retried request sends once (the server answers the first row).
   "Bearbeiten" from the preview (backToEdit), or "Erneut senden" after a
   result, takes a new key, so sending again is always an explicit second
   press and an edited text is never answered with the row of an earlier
   send (the server also refuses a known key with another text). */

/* 'visit' (batch 5) is the message about a maintenance visit: no PDF, the
   id is the visit's job. */
export const KINDS = ['quote', 'invoice', 'reminder', 'visit'];

/** The API path of a document's mail routes. */
export function docPath(kind, id) {
  if (!KINDS.includes(kind) || !id) throw new Error(`unknown document ${kind}`);
  return `/api/documents/${kind}/${encodeURIComponent(id)}`;
}

/** A fresh idempotency key: 32 hex characters (the server wants 8–100 of
    [A-Za-z0-9_-]). `rand` is for tests. */
export function newKey(rand) {
  const c = typeof globalThis !== 'undefined' ? globalThis.crypto : undefined;
  if (!rand && c && typeof c.randomUUID === 'function') return c.randomUUID().replace(/-/g, '');
  const r = rand || Math.random;
  let out = '';
  for (let i = 0; i < 32; i += 1) out += Math.floor(r() * 16).toString(16);
  return out;
}

export const MAX_SUBJECT = 200;
export const MAX_TEXT = 8000;

/** The dialog's state after the draft arrived. */
export function initialState(draft, key = newKey()) {
  return {
    step: 'edit',
    subject: draft?.subject || '',
    text: draft?.text || '',
    key,
    preview: null,
    result: null,
    error: null,
  };
}

/** Which field is wrong, as translation keys; empty when it may be sent. */
export function validate({ subject, text }) {
  const errs = {};
  const s = String(subject || '').trim();
  const t = String(text || '').trim();
  if (!s) errs.subject = 'w2d_err_subject';
  else if (s.length > MAX_SUBJECT) errs.subject = 'w2d_err_subject_long';
  if (!t) errs.text = 'w2d_err_text';
  else if (t.length > MAX_TEXT) errs.text = 'w2d_err_text_long';
  return errs;
}

/** A change of subject or text on the edit step. */
export function edit(state, field, value) {
  return { ...state, [field]: value, step: 'edit', preview: null, error: null, key: state.step === 'edit' ? state.key : newKey() };
}

/** "Bearbeiten" from the preview: back to the edit step with a new key.
    A send whose answer was lost may have reached the server under the old
    key; what is sent after editing is a new press. */
export function backToEdit(state) {
  return { ...state, step: 'edit', preview: null, error: null, key: newKey() };
}

/** The dialog after a send: whether it stays open on its result. */
export function showsResult(state) {
  return !!state && state.step === 'done' && !!state.result;
}

export function previewBody(state, level) {
  return { subject: state.subject, text: state.text, ...(level ? { level } : {}) };
}

/** The POST body of the send: the subject and text the preview showed,
    under this press's key. */
export function sendBody(state, level) {
  return { ...previewBody(state, level), idempotency_key: state.key };
}

/** Whether "Jetzt senden" may be pressed: only from the preview, with a
    draft that may be sent, and not while a request runs. */
export function canSend(state, draft, busy) {
  return !busy && state.step === 'preview' && !!state.preview && !!draft?.can_send
    && Object.keys(validate(state)).length === 0;
}

/** The state after the server answered a send. A failed or unclear send
    stays on the result with a new key, so "Erneut senden" is a new press. */
export function afterSend(state, answer) {
  const row = answer?.delivery || null;
  return { ...state, step: 'done', result: row, error: null, key: newKey() };
}

/** A refusal or error from the API as {key} (translated) or {text}. */
export function errorOf(err) {
  const d = err?.response?.data?.detail;
  if (d && typeof d === 'object' && d.code) {
    return { key: `w2d_ref_${d.code}`, text: d.message || '' };
  }
  if (typeof d === 'string' && d) return { text: d };
  if (err?.response?.status === 404) return { key: 'w2d_ref_not_found' };
  return { key: 'w2d_err_generic' };
}

/** A refusal in the draft ({code, message}) as an error. */
export function refusalOf(draft) {
  const r = draft?.refusal;
  return r ? { key: `w2d_ref_${r.code}`, text: r.message || '' } : null;
}

/** Shown text for an error: the translation when there is one, else the
    server's German sentence. `t` returns the key itself when unknown. A
    visit is no document with a PDF: its own words (b5jo_ref_…) come first. */
export function errorText(e, t, kind) {
  if (!e) return '';
  if (kind === 'visit' && e.key) {
    const k = e.key.replace(/^w2d_ref_/, 'b5jo_ref_');
    const s = t(k);
    if (s && s !== k) return s;
  }
  if (e.key) {
    const s = t(e.key);
    if (s && s !== e.key) return s;
  }
  return e.text || t('w2d_err_generic');
}

export const STATUS_TONE = {
  sending: 'muted', sent: 'ok', delivered: 'ok', failed: 'bad', unclear: 'warn', bounced: 'bad', complained: 'bad',
};

/* The lines whose date is the provider's event ("Zugestellt am …",
   "Fehlgeschlagen am …" from a webhook); the others name the send time
   ("Gesendet am …, unzustellbar"). */
const EVENT_DATED = ['delivered', 'failed'];

/** One log row as the screens print it: "Gesendet am 30.12.2026, 14:05 an
    kunde@example.at" (or "Zugestellt am …" with the provider's time), what
    it was, and who sent it. */
export function deliveryLine(d, { t, fmtDateTime }) {
  const status = STATUS_TONE[d.status] ? d.status : 'sent';
  const what = d.doc_type === 'reminder' ? t(`w2d_level_${d.reminder_level || 'reminder'}`)
    : d.doc_type === 'visit' ? t('b5jo_doc_visit') : t(`w2d_doc_${d.doc_type}`);
  const when = EVENT_DATED.includes(status) && d.event_at ? d.event_at : d.created_at;
  const by = d.sent_by_name || '';
  return {
    key: d.id,
    tone: STATUS_TONE[status],
    what,
    text: t(`w2d_log_${status}`, { d: fmtDateTime(when), to: d.recipient }),
    byText: by ? t('w2d_log_by', { by }) : '',
    status: t(`w2d_status_${status}`),
    error: d.error || '',
    by: d.sent_by_name || '',
  };
}

/** The latest row, for the one-line summary under a document. */
export function latest(deliveries) {
  return (deliveries || []).slice().sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)))[0] || null;
}
