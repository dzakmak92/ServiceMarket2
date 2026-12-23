import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../../api/client';
import { useLang } from '../../contexts/LangContext';
import { fmtEur, fmtDateLong as fmtDate } from '../../utils/money';
import {
  AlertTriangle, Loader2, Copy, Check, Eye, CheckCircle2, Mail, Phone, Send, Undo2,
} from 'lucide-react';

/**
 * Who owes money, and how late.
 *
 * `GET /api/invoices/overdue` was mounted, correct and called by nothing, so
 * the one screen a small business actually needs — a list of people to chase
 * — did not exist. There is no email rail yet and no PSP, and neither is
 * required: what a tradesperson needs is to know who to ring, and to have
 * the words ready. So the useful artefact here is a reminder they can paste
 * into WhatsApp or an email client, with the invoice number, the amount, the
 * due date and their own IBAN already in it.
 *
 * The stage ladder is descriptive, not legal advice. It reflects normal DACH
 * practice — a friendly reminder first, then a formal one — and deliberately
 * stops short of computing Verzugszinsen or Mahnspesen, which depend on
 * whether the customer is a business (§ 456 UGB / § 288 BGB) and on terms
 * this app does not know.
 *
 * Which level comes next is decided by what was recorded as sent, never by
 * the days alone: the first message for an invoice is always the friendly
 * Zahlungserinnerung (a "2. Mahnung … wurde bereits angemahnt" as the first
 * contact is untrue), then one level at a time, the next only after the
 * previous text's 7-day deadline. The server works this out
 * (next_reminder_level, reminder_level_now, next_reminder_from) and refuses
 * a skipped or early level as well.
 *
 * Copying the text or opening the mail is a preview and records nothing.
 * Copy used to record a reminder each time, so three clicks sent the ladder
 * from reminder to 2. Mahnung within seconds. A level is recorded only by
 * "Als gesendet markieren", and can be taken back the same day.
 */


const LADDER = ['reminder', 'first', 'second'];
const TONES = {
  reminder: 'bg-amber/15 text-amber-deep',
  first: 'bg-amber/25 text-amber-deep',
  second: 'bg-red-warn/15 text-red-text',
};

/** The level whose text the row offers now, and the next one on the ladder.
    From the recorded reminders (the server's fields); an older API without
    them falls back to "one after the last recorded", never to the days.
    The days only colour the badge: how urgent, not what has been said. */
function stage(r) {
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
  };
}

export default function OverduePage() {
  const { t } = useLang();
  const [rows, setRows] = useState([]);
  const [pro, setPro] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(null);
  const [copied, setCopied] = useState(null);
  const [marking, setMarking] = useState(null);
  const [rowError, setRowError] = useState({});
  // How the text left, for the record: the mail button sets 'email'.
  const [channel, setChannel] = useState({});

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [{ data }, { data: p }] = await Promise.all([
        api.get('/api/invoices/overdue'),
        api.get('/api/profile/pro').catch(() => ({ data: null })),
      ]);
      setRows(data.invoices || []);
      setPro(p);
    } finally { setLoading(false); }
  }, []);

  useEffect(() => { load(); }, [load]);

  const total = rows.reduce((s, r) => s + Number(r.outstanding || 0), 0);

  const reminderText = (r) => {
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
    /* Today's account, not the one frozen on the invoice: an invoice issued
       before the IBAN was entered has none, and the reminder is the place
       to tell the customer where to pay. */
    if (pro?.bank_iban) {
      lines.push('', `${t('overdue_bank')}: ${pro.bank_iban}`
        + (pro.bank_account_holder ? ` (${pro.bank_account_holder})` : ''),
        ...(pro.bank_bic ? [`BIC: ${pro.bank_bic}`] : []),
        `${t('overdue_reference')}: ${r.invoice_number}`);
    }
    /* The customer's page shows the open amount with a GiroCode to scan. */
    if (r.share_token) {
      lines.push('', `${t('overdue_pay_link')}: ${window.location.origin}/p/${r.share_token}`);
    }
    lines.push('', t('overdue_signoff'), pro?.business_name || '');
    return lines.filter((l) => l !== undefined).join('\n');
  };

  /* Recorded only when the pro says the reminder went out. The server
     keeps one row per level and day and answers the next step, so the list
     is reloaded rather than guessed. */
  const markSent = async (r) => {
    setMarking(r.id);
    setRowError((e) => ({ ...e, [r.id]: '' }));
    try {
      await api.post(`/api/invoices/${r.id}/reminders`, {
        level: stage(r).key, channel: channel[r.id] || 'other',
      });
      await load();
    } catch (e) {
      setRowError((x) => ({ ...x, [r.id]: e?.response?.data?.detail || t('error_generic') }));
    } finally { setMarking(null); }
  };

  const undoSent = async (r) => {
    setMarking(r.id);
    try {
      await api.delete(`/api/invoices/${r.id}/reminders/${r.last_reminder_id}`);
      await load();
    } catch { setRowError((x) => ({ ...x, [r.id]: t('error_generic') })); }
    finally { setMarking(null); }
  };

  /* A preview: the same level gives the same text however often it is
     copied, and nothing is recorded. */
  const copy = async (r) => {
    try {
      await navigator.clipboard.writeText(reminderText(r));
      setCopied(r.id);
      setTimeout(() => setCopied((c) => (c === r.id ? null : c)), 2500);
    } catch { /* clipboard blocked — the text is still on screen below */ }
  };

  const markPaid = async (r) => {
    setBusy(r.id);
    try { await api.post(`/api/invoices/${r.id}/mark-paid`); await load(); }
    finally { setBusy(null); }
  };

  if (loading) return (
    <div className="min-h-screen bg-cream flex items-center justify-center">
      <Loader2 size={28} className="text-teal animate-spin" />
    </div>
  );

  return (
    <div className="min-h-screen bg-cream pb-24 md:pb-12">
      <div className="page-container py-8 max-w-3xl">
        <div className="flex items-start gap-3 mb-6">
          <AlertTriangle size={26} className="text-amber-deep mt-1" />
          <div>
            <h1 className="text-3xl font-headings font-bold text-ink">{t('overdue_title')}</h1>
            <p className="text-ink-muted text-sm">{t('overdue_subtitle')}</p>
          </div>
        </div>

        {/* Without an account the reminders ask for money and do not say
            where to send it. */}
        {rows.length > 0 && pro && !pro.bank_iban && (
          <div className="card-lg mb-4 border-amber/40 bg-amber/5 flex items-start gap-3"
               data-testid="overdue-no-bank">
            <AlertTriangle size={16} className="text-amber-deep mt-0.5 flex-shrink-0" />
            <p className="text-sm text-ink">
              {t('overdue_no_bank')}{' '}
              <Link to="/settings?tab=invoice_details&return=/overdue" className="underline text-teal font-semibold">
                {t('inv_fix_in_settings')}
              </Link>
            </p>
          </div>
        )}

        {rows.length === 0 ? (
          <div className="card-lg text-center py-12" data-testid="overdue-empty">
            <CheckCircle2 size={36} className="mx-auto text-green-text mb-2" />
            <p className="text-ink font-medium">{t('overdue_none_title')}</p>
            <p className="text-ink-muted text-sm mt-1">{t('overdue_none_help')}</p>
            <Link to="/my-invoices" className="btn-ghost text-sm mt-4 inline-flex">
              {t('dash_view_invoices')}
            </Link>
          </div>
        ) : (
          <>
            <div className="card-lg mb-4 bg-amber/5 border-amber/25 flex flex-wrap items-center gap-3"
                 data-testid="overdue-total">
              <div className="flex-1 min-w-[8rem]">
                <p className="text-[10px] uppercase font-bold tracking-wider text-ink-muted">
                  {t('overdue_total')}
                </p>
                <p className="text-2xl font-headings font-bold text-amber-deep">{fmtEur(total)}</p>
              </div>
              <p className="text-sm text-ink-muted">
                {t('overdue_count', { n: rows.length })}
              </p>
            </div>

            <div className="space-y-3">
              {rows.map((r) => {
                const s = stage(r);
                return (
                  <div key={r.id} className="card-lg" data-testid={`overdue-row-${r.id}`}>
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="font-mono text-sm text-ink">{r.invoice_number}</p>
                        <p className="text-sm text-ink-soft truncate">{r.customer_name || '—'}</p>
                        <p className="text-[11px] text-ink-muted mt-0.5">
                          {t('overdue_due_on')} {fmtDate(r.due_date)}
                        </p>
                      </div>
                      <div className="text-right whitespace-nowrap">
                        <p className="text-xl font-headings font-bold text-ink">
                          {fmtEur(r.outstanding)}
                        </p>
                        <span className={`inline-block text-[9px] uppercase font-bold
                                          px-2 py-0.5 rounded-full mt-1 ${s.tone}`}>
                          {t('overdue_days', { n: r.days_overdue })}
                        </span>
                      </div>
                    </div>

                    <p className="text-xs text-ink-muted mt-2" data-testid={`overdue-next-${r.id}`}>
                      {t('overdue_next')}: <strong>{t(`overdue_stage_${s.next}`)}</strong>
                      {s.waiting && (
                        <> · {t('overdue_next_from', { date: fmtDate(s.opensOn) })}</>
                      )}
                    </p>
                    {r.last_reminder_level && (
                      <p className="text-xs text-ink-muted mt-0.5" data-testid={`overdue-last-${r.id}`}>
                        {t('overdue_last_sent', {
                          level: t(`overdue_stage_${r.last_reminder_level}`),
                          date: fmtDate(r.last_reminder_on),
                        })}
                        {r.last_reminder_undoable && r.last_reminder_id && (
                          <button onClick={() => undoSent(r)} disabled={marking === r.id}
                                  className="ml-2 underline text-ink-soft inline-flex items-center gap-0.5"
                                  data-testid={`overdue-undo-${r.id}`}>
                            <Undo2 size={11} /> {t('overdue_undo')}
                          </button>
                        )}
                      </p>
                    )}
                    {s.waiting && (
                      <p className="text-[11px] text-ink-muted mt-0.5">
                        {t('overdue_resend_hint', { level: t(`overdue_stage_${s.key}`) })}
                      </p>
                    )}
                    {!pro?.bank_iban && (
                      <p className="text-[11px] text-amber-deep mt-1" data-testid={`overdue-no-iban-${r.id}`}>
                        {t('overdue_no_iban')}{' '}
                        <Link to="/settings" className="underline">{t('nav_settings')}</Link>
                      </p>
                    )}
                    {rowError[r.id] && (
                      <p className="text-[11px] text-red-text mt-1" role="alert">{rowError[r.id]}</p>
                    )}

                    <div className="flex flex-wrap items-center gap-2 mt-3 pt-3
                                    border-t border-sm-border">
                      <button onClick={() => copy(r)} className="btn-ghost text-xs"
                              data-testid={`overdue-copy-${r.id}`}>
                        {copied === r.id ? <Check size={12} /> : <Copy size={12} />}
                        {copied === r.id ? t('overdue_copied') : t('overdue_copy')}
                      </button>
                      {r.customer_email && (
                        <a href={`mailto:${r.customer_email}`
                            + `?subject=${encodeURIComponent(`${t(`overdue_subject_${s.key}`)}: ${r.invoice_number}`)}`
                            + `&body=${encodeURIComponent(reminderText(r))}`}
                           onClick={() => setChannel((c) => ({ ...c, [r.id]: 'email' }))}
                           className="btn-ghost text-xs">
                          <Mail size={12} /> {t('overdue_email')}
                        </a>
                      )}
                      {!s.waiting && (
                        <button onClick={() => markSent(r)} disabled={marking === r.id}
                                className="btn-primary text-xs"
                                title={t('overdue_mark_sent_hint')}
                                data-testid={`overdue-sent-${r.id}`}>
                          {marking === r.id
                            ? <Loader2 size={12} className="animate-spin" />
                            : <Send size={12} />}
                          {t('overdue_mark_sent')}
                        </button>
                      )}
                      {r.customer_phone && (
                        <a href={`tel:${r.customer_phone}`} className="btn-ghost text-xs">
                          <Phone size={12} /> {t('overdue_call')}
                        </a>
                      )}
                      <Link to={`/my-invoices?q=${encodeURIComponent(r.invoice_number)}`} className="btn-ghost text-xs">
                        <Eye size={12} /> {t('overdue_view')}
                      </Link>
                      <button onClick={() => markPaid(r)} disabled={busy === r.id}
                              className="btn-ghost text-xs ml-auto text-green-text"
                              data-testid={`overdue-paid-${r.id}`}>
                        {busy === r.id
                          ? <Loader2 size={12} className="animate-spin" />
                          : <CheckCircle2 size={12} />}
                        {t('overdue_mark_paid')}
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>

            <p className="text-[11px] text-ink-muted mt-4">{t('overdue_legal_note')}</p>
          </>
        )}
      </div>
    </div>
  );
}
