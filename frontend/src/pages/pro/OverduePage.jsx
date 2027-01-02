import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../../api/client';
import { useLang } from '../../contexts/LangContext';
import LoadError from '../../components/LoadError';
import useBusy from '../../hooks/useBusy';
import { showError } from '../../utils/showError';
import { fmtEur, fmtDateLong as fmtDate, fmtDateTime } from '../../utils/money';
import { stage, reminderText as buildText } from './rechnungen/dunning';
import {
  AlertTriangle, Loader2, Copy, Check, Eye, CheckCircle2, Mail, Phone, Send, Undo2, ChevronLeft,
} from 'lucide-react';
import { LINE } from './arbeit/ui';
import { MarkPaidModal } from './rechnungen/dialogs';
import SendDocumentDialog from '../../components/pro/SendDocumentDialog';
import { deliveryLine } from '../../components/pro/sendDocumentLogic';
import { STRONG } from './rechnungen/ui';
import OwnerLink from '../../components/OwnerLink';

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


export default function OverduePage() {
  const { t } = useLang();
  const [rows, setRows] = useState([]);
  const [pro, setPro] = useState(null);
  const [loading, setLoading] = useState(true);
  // Nothing loaded is not "nothing overdue".
  const [failed, setFailed] = useState(null);
  const [paying, setPaying] = useState(null);
  // Shown to copy by hand where the browser refuses the clipboard.
  const [shown, setShown] = useState(null);
  const [, once] = useBusy();
  const [copied, setCopied] = useState(null);
  const [marking, setMarking] = useState(null);
  const [rowError, setRowError] = useState({});
  // How the text left, for the record: the mail button sets 'email'.
  const [channel, setChannel] = useState({});
  // The row whose reminder is being mailed by the platform (W2-DOCS).
  const [mailing, setMailing] = useState(null);

  /* `silent` refreshes the rows without the full-page spinner. After the
     platform mailed a reminder the list is reloaded silently: the spinner
     return below would unmount the open dialog and mount it again as a
     fresh, ready-to-send form, hiding the result of the send. */
  const load = useCallback(async ({ silent = false } = {}) => {
    if (!silent) setLoading(true);
    try {
      const [{ data }, { data: p }] = await Promise.all([
        api.get('/api/invoices/overdue'),
        api.get('/api/profile/pro').catch(() => ({ data: null })),
      ]);
      setRows(data.invoices || []);
      setPro(p);
      setFailed(null);
    } catch (e) {
      if (silent) showError(e); else setFailed(e);
    } finally { setLoading(false); }
  }, []);

  useEffect(() => { load(); }, [load]);

  const total = rows.reduce((s, r) => s + Number(r.outstanding || 0), 0);

  /* The text, moved unchanged to rechnungen/dunning.js so the
     Rechnung-Akte offers the very same words. */
  const reminderText = (r) => buildText(r, {
    t, pro, fmtEur, fmtDate, origin: window.location.origin,
  });

  /* Recorded only when the pro says the reminder went out. The server
     keeps one row per level and day and answers the next step, so the list
     is reloaded rather than guessed. */
  const markSent = (r) => once(async () => {
    setMarking(r.id);
    setRowError((e) => ({ ...e, [r.id]: '' }));
    try {
      await api.post(`/api/invoices/${r.id}/reminders`, {
        level: stage(r).key, channel: channel[r.id] || 'other',
      });
      await load({ silent: true });
    } catch (e) {
      const text = showError(e);
      setRowError((x) => ({ ...x, [r.id]: text }));
    } finally { setMarking(null); }
  });

  const undoSent = (r) => once(async () => {
    setMarking(r.id);
    try {
      await api.delete(`/api/invoices/${r.id}/reminders/${r.last_reminder_id}`);
      await load({ silent: true });
    } catch (e) { const text = showError(e); setRowError((x) => ({ ...x, [r.id]: text })); }
    finally { setMarking(null); }
  });

  /* A preview: the same level gives the same text however often it is
     copied, and nothing is recorded. */
  const copy = async (r) => {
    try {
      await navigator.clipboard.writeText(reminderText(r));
      setCopied(r.id);
      setTimeout(() => setCopied((c) => (c === r.id ? null : c)), 2500);
    } catch { setShown(r.id); showError(t('b5jo_copy_failed')); }
  };

  if (loading) return (
    <div className="min-h-screen bg-cream flex items-center justify-center">
      <Loader2 size={28} className="text-teal animate-spin" />
    </div>
  );

  if (failed) return (
    <div className="min-h-screen bg-cream px-4 md:px-6 xl:px-8 py-5 lg:py-6 max-w-[1100px] mx-auto">
      <h1 className="font-headings font-bold text-[26px] lg:text-[28px] leading-[34px] text-ink mb-4">{t('overdue_title')}</h1>
      <LoadError error={failed} onRetry={load} />
    </div>
  );

  const ghost = 'inline-flex items-center gap-1.5 h-11 lg:h-9 px-3 rounded-[10px] text-[13px] font-semibold text-ink bg-paper hover:bg-[#fcf6ea] disabled:opacity-50';
  const ghostStyle = { border: `1px solid ${STRONG}` };

  return (
    <div className="min-h-screen bg-cream pb-24 md:pb-12">
      <div className="px-4 md:px-6 xl:px-8 py-5 lg:py-6 max-w-[1100px] mx-auto">
        <Link to="/my-invoices" className="tap-44 inline-flex items-center gap-1.5 text-[13px] font-semibold text-teal mb-1.5"
              data-testid="overdue-back">
          <ChevronLeft size={16} aria-hidden="true" />{t('side_invoices')}
        </Link>
        <div className="mb-4">
          <h1 className="font-headings font-bold text-[26px] lg:text-[28px] leading-[34px] text-ink">{t('overdue_title')}</h1>
          <p className="text-[14px] text-ink-muted mt-0.5">{t('overdue_subtitle')}</p>
        </div>

        {/* Without an account the reminders ask for money and do not say
            where to send it. */}
        {rows.length > 0 && pro && !pro.bank_iban && !pro.has_bank_account && (
          <div className="rounded-xl mb-4 p-3.5 flex items-start gap-3" style={{ background: '#fbebcb' }}
               data-testid="overdue-no-bank">
            <AlertTriangle size={16} className="text-[#8a5a10] mt-0.5 flex-shrink-0" />
            <p className="text-[13.5px] text-ink">
              {t('overdue_no_bank')}{' '}
              <OwnerLink to="/settings?tab=invoice_details&return=/overdue" className="underline text-teal font-semibold">
                {t('inv_fix_in_settings')}
              </OwnerLink>
            </p>
          </div>
        )}

        {rows.length === 0 ? (
          <div className="bg-paper rounded-2xl text-center py-12 px-5" style={{ border: `1px solid ${LINE}` }} data-testid="overdue-empty">
            <CheckCircle2 size={32} className="mx-auto text-green-text mb-2" />
            <p className="text-ink font-semibold">{t('overdue_none_title')}</p>
            <p className="text-ink-muted text-[13.5px] mt-1">{t('overdue_none_help')}</p>
            <Link to="/my-invoices" className={`${ghost} mt-4`} style={ghostStyle}>
              {t('dash_view_invoices')}
            </Link>
          </div>
        ) : (
          <>
            <div className="flex items-stretch min-h-[60px] bg-paper rounded-xl overflow-hidden mb-4"
                 style={{ border: `1px solid ${LINE}` }} data-testid="overdue-total">
              <div className="flex-1 min-w-0 flex flex-col justify-center px-[18px] py-2">
                <span className="text-[12px] font-semibold text-ink-muted">{t('overdue_total')}</span>
                <span className="flex items-baseline gap-2 flex-wrap">
                  <b className="font-headings font-bold text-[19px] leading-6 tabular-nums text-[#ab3c4a]">{fmtEur(total)}</b>
                  <small className="text-[12px] font-medium text-ink-muted">{t('overdue_count', { n: rows.length })}</small>
                </span>
              </div>
            </div>

            <div className="bg-paper rounded-2xl overflow-hidden" style={{ border: `1px solid ${LINE}` }}>
              {rows.map((r, i) => {
                const s = stage(r);
                return (
                  <div key={r.id} className="px-4 py-3.5" style={i ? { borderTop: `1px solid ${LINE}` } : undefined}
                       data-testid={`overdue-row-${r.id}`}>
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="text-[14px] font-semibold tabular-nums text-ink">{r.invoice_number}</p>
                        <p className="text-[13.5px] text-ink truncate">{r.customer_name || '—'}</p>
                        <p className="text-[12px] text-ink-muted mt-0.5">
                          {t('overdue_due_on')} {fmtDate(r.due_date)}
                        </p>
                      </div>
                      <div className="text-right whitespace-nowrap">
                        <p className="font-headings font-bold text-[19px] leading-6 tabular-nums text-ink">
                          {fmtEur(r.outstanding)}
                        </p>
                        <span className={`inline-block text-xs font-semibold px-2 py-0.5 rounded-md mt-1 ${s.tone}`}>
                          {t('overdue_days', { n: r.days_overdue })}
                        </span>
                      </div>
                    </div>

                    <p className="text-[12.5px] text-ink-muted mt-2" data-testid={`overdue-next-${r.id}`}>
                      {t('overdue_next')}: <strong className="text-ink">{t(`overdue_stage_${s.next}`)}</strong>
                      {s.waiting && (
                        <> · {t('overdue_next_from', { date: fmtDate(s.opensOn) })}</>
                      )}
                    </p>
                    {r.last_reminder_level && (
                      <p className="text-[12.5px] text-ink-muted mt-0.5" data-testid={`overdue-last-${r.id}`}>
                        {t('overdue_last_sent', {
                          level: t(`overdue_stage_${r.last_reminder_level}`),
                          date: fmtDate(r.last_reminder_on),
                        })}
                        {r.last_reminder_undoable && r.last_reminder_id && (
                          <button onClick={() => undoSent(r)} disabled={marking === r.id}
                                  className="tap-44 ml-2 underline text-ink-soft inline-flex items-center gap-0.5"
                                  data-testid={`overdue-undo-${r.id}`}>
                            <Undo2 size={11} /> {t('overdue_undo')}
                          </button>
                        )}
                      </p>
                    )}
                    {r.last_mail_at && (
                      <p className="text-[12.5px] text-ink-muted mt-0.5" data-testid={`overdue-mailed-${r.id}`}>
                        {(() => {
                          const l = deliveryLine({ id: r.id, doc_type: 'reminder', reminder_level: r.last_mail_level,
                            status: r.last_mail_status, created_at: r.last_mail_at, recipient: r.last_mail_to,
                            event_at: r.last_mail_event_at, sent_by_name: r.last_mail_by },
                          { t, fmtDateTime });
                          return `${l.what}: ${l.text}${l.tone !== 'ok' ? ` (${l.status})` : ''}${l.byText ? ` · ${l.byText}` : ''}`;
                        })()}
                      </p>
                    )}
                    {s.waiting && (
                      <p className="text-[12px] text-ink-muted mt-0.5">
                        {t('overdue_resend_hint', { level: t(`overdue_stage_${s.key}`) })}
                      </p>
                    )}
                    {rowError[r.id] && (
                      <p className="text-[12px] text-red-text mt-1" role="alert">{rowError[r.id]}</p>
                    )}

                    {shown === r.id && (
                      <pre className="mt-2 whitespace-pre-wrap break-words rounded-[10px] bg-cream text-ink p-3 text-[12.5px] leading-[18px] font-sans max-h-72 overflow-y-auto"
                           data-testid={`overdue-text-${r.id}`}>{reminderText(r)}</pre>
                    )}
                    <div className="flex flex-wrap items-center gap-2 mt-3">
                      {!s.waiting && (
                        <button onClick={() => markSent(r)} disabled={marking === r.id}
                                className="inline-flex items-center gap-1.5 h-11 lg:h-9 px-3 rounded-[10px] text-[13px] font-semibold bg-teal text-paper hover:bg-teal-deep disabled:opacity-50"
                                title={t('overdue_mark_sent_hint')}
                                data-testid={`overdue-sent-${r.id}`}>
                          {marking === r.id
                            ? <Loader2 size={13} className="animate-spin" />
                            : <Send size={13} />}
                          {t('overdue_mark_sent')}
                        </button>
                      )}
                      <button onClick={() => copy(r)} className={ghost} style={ghostStyle}
                              data-testid={`overdue-copy-${r.id}`}>
                        {copied === r.id ? <Check size={13} /> : <Copy size={13} />}
                        {copied === r.id ? t('overdue_copied') : t('overdue_copy')}
                      </button>
                      <button onClick={() => setMailing({ id: r.id, level: s.key })} className={ghost} style={ghostStyle}
                              data-testid={`overdue-platform-mail-${r.id}`}>
                        <Send size={13} /> {t('w2d_send')}
                      </button>
                      {r.customer_email && (
                        <a href={`mailto:${r.customer_email}`
                            + `?subject=${encodeURIComponent(`${t(`overdue_subject_${s.key}`)}: ${r.invoice_number}`)}`
                            + `&body=${encodeURIComponent(reminderText(r))}`}
                           onClick={() => setChannel((c) => ({ ...c, [r.id]: 'email' }))}
                           className={ghost} style={ghostStyle}>
                          <Mail size={13} /> {t('overdue_email')}
                        </a>
                      )}
                      {r.customer_phone && (
                        <a href={`tel:${r.customer_phone}`} className={ghost} style={ghostStyle}>
                          <Phone size={13} /> {t('overdue_call')}
                        </a>
                      )}
                      <Link to={`/my-invoices?rg=${encodeURIComponent(r.id)}`} className={ghost} style={ghostStyle}
                            data-testid={`overdue-view-${r.id}`}>
                        <Eye size={13} /> {t('overdue_view')}
                      </Link>
                      <button onClick={() => setPaying(r)}
                              className="inline-flex items-center gap-1.5 h-11 lg:h-9 px-3 rounded-[10px] text-[13px] font-semibold ml-auto text-green-text hover:bg-green-pos/10 disabled:opacity-50"
                              data-testid={`overdue-paid-${r.id}`}>
                        <CheckCircle2 size={13} />
                        {t('overdue_mark_paid')}
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>

            <p className="text-[12px] text-ink-muted mt-4">{t('overdue_legal_note')}</p>
          </>
        )}
        {paying && (
          <MarkPaidModal invoice={paying} onClose={() => setPaying(null)} reload={() => load({ silent: true })} t={t} />
        )}
        {mailing && (
          <SendDocumentDialog kind="reminder" id={mailing.id} level={mailing.level} t={t}
                              onClose={() => setMailing(null)} onSent={() => { load({ silent: true }); }} />
        )}
      </div>
    </div>
  );
}
