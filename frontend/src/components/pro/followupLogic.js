/* Review requests and visit follow-ups: the logic without React or app
   imports, so it runs under node in followupLogic.test.mjs. The server
   (services/review_request.py) checks all of it again. */

const FINISHED = ['completed', 'invoiced', 'closed'];

/** Whether the job file shows the review card: once the work is finished. */
export const showsReview = (job) => FINISHED.includes(job?.status);

/** What the card offers:
    'accept'  finished, but the acceptance is not recorded yet
    'link'    no review link in the settings
    'ask'     can be asked
    'asked'   was asked; a second time only on purpose
    'wait'    any other reason, the server's text says which */
export function reviewStep(draft) {
  const code = draft?.refusal?.code;
  if (draft?.asked) return 'asked';
  if (draft?.can_ask) return 'ask';
  if (code === 'not_accepted') return 'accept';
  if (code === 'no_link') return 'link';
  return 'wait';
}

/** The POST body of one request. Subject, text and consent only with an
    e-mail; the other two channels send nothing through the platform. */
export function askBody(channel, { key, again, consent, subject, text }) {
  return {
    channel, idempotency_key: key, again: !!again,
    ...(channel === 'email' ? { consent: !!consent, subject, text } : {}),
  };
}

/** "Per E-Mail senden": only with the customer's agreement ticked, an
    address and a working mailer, and a subject and text. */
export function canMailReview(draft, { consent, subject, text }, busy) {
  return !busy && !!draft?.can_mail && consent === true
    && !!String(subject || '').trim() && !!String(text || '').trim();
}

/** Text of a {code, message} from the server: the translation of
    b5jo_ref_<code>, then w2d_ref_<code>, then the server's own words. */
export function reasonText(r, t) {
  if (!r) return '';
  for (const p of ['b5jo_ref_', 'w2d_ref_']) {
    const s = t(p + r.code);
    if (r.code && s && s !== p + r.code) return s;
  }
  return r.message || t('b5jo_failed');
}

/** {code, message} out of a failed request, or a plain message. */
export function failureOf(err) {
  const d = err?.response?.data?.detail;
  if (d && typeof d === 'object' && d.code) return { code: d.code, message: d.message || '' };
  return { code: '', message: typeof d === 'string' ? d : '' };
}

/** One line of the request log: which way, how it went. */
export function requestLine(r) {
  const bad = r.failed || ['failed', 'bounced', 'complained'].includes(r.mail_status);
  return {
    key: r.id, channel: `b5jo_ch_${r.channel}`, tone: bad ? 'bad' : 'ok', failed: bad,
    unclear: !bad && r.mail_status === 'unclear',
  };
}

/** Whether a link may be saved: empty, or https with a real host name. The
    server's rule, checked here only to say it while typing. */
export function reviewUrlOk(value) {
  const v = String(value || '').trim();
  if (!v) return true;
  if (/\s/.test(v)) return false;
  try {
    const u = new URL(v);
    return u.protocol === 'https:' && u.hostname.includes('.') && !u.username && !u.password && !u.port;
  } catch { return false; }
}

/** The contract's reminder fields for the API; nothing before the migration
    ran (`known` false), whole days inside the API's limits. */
export function remindBody(form, known) {
  if (!known) return {};
  const days = (v, min, max, dflt) => {
    const n = Math.round(Number(v));
    return v === '' || v == null || !Number.isFinite(n) ? dflt : Math.min(max, Math.max(min, n));
  };
  return {
    remind_days: days(form.remind_days, 0, 60, 14),
    remind_customer: !!form.remind_customer,
    remind_customer_days: days(form.remind_customer_days, 1, 30, 3),
  };
}

/** Whether a visit can still be confirmed or written about: planned, not
    started and not before today. */
export const visitOpen = (v) => v?.status === 'scheduled' && (v.state === 'next' || v.state === 'now');
