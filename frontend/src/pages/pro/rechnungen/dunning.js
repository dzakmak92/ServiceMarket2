/* The dunning ladder, shared by the Überfällig page and the Rechnung-Akte.
   Moved here unchanged from OverduePage.jsx so both say the same words and
   offer the same level. Pure: no React, no app imports (the formatters are
   passed in), so it runs under node in rechnungenLogic.test.mjs.

   Which level comes next is decided by what was recorded as sent, never by
   the days alone: the first message for an invoice is always the friendly
   Zahlungserinnerung, then one level at a time, the next only after the
   previous text's 7-day deadline. The server works this out
   (next_reminder_level, reminder_level_now, next_reminder_from) and refuses
   a skipped or early level as well. */

export const LADDER = ['reminder', 'first', 'second'];
export const TONES = {
  reminder: 'bg-amber/15 text-amber-deep',
  first: 'bg-amber/25 text-amber-deep',
  second: 'bg-red-warn/15 text-red-text',
};

/** The level whose text the row offers now, and the next one on the ladder.
    From the recorded reminders (the server's fields); an older API without
    them falls back to "one after the last recorded", never to the days.
    The days only colour the badge: how urgent, not what has been said. */
export function stage(r) {
  const fallback = LADDER[Math.min(LADDER.indexOf(r.last_reminder_level) + 1, LADDER.length - 1)];
  const next = r.next_reminder_level || fallback;
  const now = r.reminder_level_now || next;
  const urgency = r.days_overdue <= 14 ? 'reminder' : r.days_overdue <= 30 ? 'first' : 'second';
  return {
    key: now, next, opensOn: r.next_reminder_from || null,
    // While the deadline of the last text runs, the row offers that same
    // text again (a resend) and nothing to mark.
    waiting: !!r.next_reminder_from,
    tone: TONES[urgency],
    urgency,
  };
}

/**
 * The reminder text the pro pastes into WhatsApp or a mail.
 * `pro` is today's profile (GET /api/profile/pro), not the one frozen on the
 * invoice: an invoice issued before the IBAN was entered has none, and the
 * reminder is the place to tell the customer where to pay.
 */
export function reminderText(r, { t, pro, fmtEur, fmtDate, origin = '' }) {
  const s = stage(r);
  const lines = [
    `${t(`overdue_subject_${s.key}`)}: ${r.invoice_number}`,
    '',
    `${t('overdue_greeting')} ${r.customer_name || ''},`.trim(),
    '',
    t(`overdue_body_${s.key}`)
      .replace('{number}', r.invoice_number)
      .replace('{amount}', fmtEur(r.outstanding))
      .replace('{due}', fmtDate(r.due_date))
      .replace('{days}', String(r.days_overdue)),
  ];
  if (pro?.bank_iban) {
    lines.push('', `${t('overdue_bank')}: ${pro.bank_iban}`
      + (pro.bank_account_holder ? ` (${pro.bank_account_holder})` : ''),
    ...(pro.bank_bic ? [`BIC: ${pro.bank_bic}`] : []),
    `${t('overdue_reference')}: ${r.invoice_number}`);
  }
  /* The customer's page shows the open amount with a GiroCode to scan. */
  if (r.share_token) {
    lines.push('', `${t('overdue_pay_link')}: ${origin}/p/${r.share_token}`);
  }
  lines.push('', t('overdue_signoff'), pro?.business_name || '');
  return lines.filter((l) => l !== undefined).join('\n');
}

/** The mailto: link that opens the text in the mail program. */
export function reminderMailto(r, opts) {
  const s = stage(r);
  return `mailto:${r.customer_email}`
    + `?subject=${encodeURIComponent(`${opts.t(`overdue_subject_${s.key}`)}: ${r.invoice_number}`)}`
    + `&body=${encodeURIComponent(reminderText(r, opts))}`;
}
