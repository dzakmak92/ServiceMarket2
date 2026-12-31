import React, { useCallback, useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { Link } from 'react-router-dom';
import { Loader2, Send, X } from 'lucide-react';
import api from '../../api/client';
import useIsBoss from '../../hooks/useIsBoss';
import useSheetModal from '../../hooks/useSheetModal';
import { fmtDateTime } from '../../utils/money';
import MessageShare from './MessageShare';
import { newKey } from './sendDocumentLogic';
import {
  askBody, canMailReview, failureOf, reasonText, requestLine, reviewStep,
} from './followupLogic';

/**
 * "Um Bewertung bitten" for one job. The prepared message can be edited,
 * copied, opened in WhatsApp or mailed. Nothing goes out by itself; an
 * e-mail needs the tick that the customer agreed to it. One request per job
 * is logged, another one only after "Nochmals bitten".
 */
export default function ReviewRequestDialog({ jobId, t, onClose, onAsked }) {
  const { panel, dialogProps } = useSheetModal(true, onClose, { label: t('b5jo_rev_title') });
  const boss = useIsBoss();
  const [draft, setDraft] = useState(null);
  const [failed, setFailed] = useState(null);
  const [error, setError] = useState(null);
  const [subject, setSubject] = useState('');
  const [text, setText] = useState('');
  const [consent, setConsent] = useState(false);
  const [again, setAgain] = useState(false);
  const [key, setKey] = useState(newKey);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState('');

  const load = useCallback(async () => {
    setFailed(null);
    try {
      const { data } = await api.get(`/api/jobs/${jobId}/review-request`);
      setDraft(data); setSubject(data.subject || ''); setText(data.text || '');
    } catch (e) { setFailed(failureOf(e)); }
  }, [jobId]);
  useEffect(() => { load(); }, [load]);

  const ask = async (channel) => {
    if (busy) return;
    setBusy(true); setError(null);
    try {
      const { data } = await api.post(`/api/jobs/${jobId}/review-request`,
        askBody(channel, { key, again, consent, subject, text }));
      const requests = data.requests || [];
      const bad = channel === 'email' && requests[0] && requestLine(requests[0]).failed;
      setDraft((d) => ({ ...d, requests, asked: requests.some((r) => !r.failed) }));
      setAgain(false); setConsent(false); setKey(newKey());
      setDone(bad ? '' : 'b5jo_rev_logged');
      if (bad) setError({ code: 'mail_failed' });
      onAsked?.();
    } catch (e) {
      setError(failureOf(e));
    } finally { setBusy(false); }
  };

  const step = reviewStep(draft);
  const writing = step === 'ask' || (step === 'asked' && again);

  return createPortal(
    <div className="fixed inset-0 z-[90] grid place-items-center bg-[rgba(26,58,82,.28)] p-3" {...dialogProps}
         onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }} data-testid="review-dialog">
      <div ref={panel} className="w-full max-w-[560px] max-h-[92vh] overflow-y-auto rounded-[14px] bg-paper border border-sm-border shadow-xl p-4 grid gap-3">
        <div className="flex items-start gap-2">
          <h2 className="font-headings font-bold text-[17px] leading-snug text-ink min-w-0 flex-1">{t('b5jo_rev_title')}</h2>
          <button type="button" onClick={onClose} aria-label={t('ui_close')}
                  className="w-9 h-9 grid place-items-center rounded-lg hover:bg-cream-soft text-ink-muted"><X size={16} /></button>
        </div>

        {failed && (
          <p role="alert" className="text-[13px] text-red-text" data-testid="review-load-error">
            {reasonText(failed, t)}{' '}
            <button type="button" onClick={load} className="font-semibold underline underline-offset-2">{t('ui_retry')}</button>
          </p>
        )}
        {!draft && !failed && <div className="flex justify-center py-8"><Loader2 size={22} className="text-teal animate-spin" /></div>}

        {draft && !writing && step !== 'asked' && (
          <p className="text-[13.5px] text-ink" data-testid="review-refusal">
            {step === 'link' && !boss ? t('b5wo_review_link_owner') : reasonText(draft.refusal, t)}{' '}
            {step === 'link' && boss && <Link to="/settings?tab=about_me" className="font-semibold text-teal">{t('b5jo_to_settings')}</Link>}
          </p>
        )}

        {writing && (
          <>
            <p className="text-[12.5px] text-ink-muted">{t('b5jo_rev_fair')}</p>
            <label className="grid gap-1 text-[13px] font-semibold text-ink">
              {t('b5jo_message')}
              <textarea className="input font-normal text-[14px] leading-[20px]" rows={9} maxLength={8000} value={text}
                        onChange={(e) => setText(e.target.value)} data-testid="review-text" />
            </label>
            <MessageShare text={text} phone={draft.phone} country={draft.country} t={t} disabled={busy}
                          onCopy={() => ask('copy')} onWhatsapp={() => ask('whatsapp')} />
            <div className="border-t border-sm-border pt-3 grid gap-2.5">
              <h3 className="text-[13px] font-semibold text-ink">{t('b5jo_by_mail')}{draft.to ? `: ${draft.to}` : ''}</h3>
              {!draft.can_mail
                ? <p className="text-[13px] text-ink-muted" data-testid="review-mail-refusal">{reasonText(draft.mail_refusal, t)}</p>
                : (
                  <>
                    <label className="grid gap-1 text-[13px] font-semibold text-ink">
                      {t('w2d_subject')}
                      <input className="input font-normal text-[14px]" maxLength={200} value={subject} onChange={(e) => setSubject(e.target.value)} data-testid="review-subject" />
                    </label>
                    {draft.footer && <p className="text-[12px] text-ink-muted">{t('w2d_footer_note')}</p>}
                    <label className="flex items-start gap-3 cursor-pointer text-[13px] text-ink">
                      <input type="checkbox" className="h-5 w-5 mt-0.5 shrink-0" checked={consent}
                             onChange={(e) => setConsent(e.target.checked)} data-testid="review-consent" />
                      <span>{t('b5jo_consent')}<span className="block text-[12.5px] text-ink-muted">{t('b5jo_consent_why')}</span></span>
                    </label>
                    <button type="button" onClick={() => ask('email')} disabled={!canMailReview(draft, { consent, subject, text }, busy)}
                            className="btn-primary h-11 px-4 text-[14px] inline-flex items-center gap-1.5 justify-self-start" data-testid="review-send">
                      {busy ? <Loader2 size={15} className="animate-spin" /> : <Send size={15} aria-hidden="true" />}{t('b5jo_send_mail')}
                    </button>
                  </>
                )}
            </div>
          </>
        )}

        {done && <p role="status" className="text-[13px] text-[#1f7a4d]" data-testid="review-done">{t(done)}</p>}
        {error && <p role="alert" className="text-[13px] text-red-text" data-testid="review-error">{reasonText(error, t)}</p>}
        {draft?.requests?.length > 0 && <ReviewLog rows={draft.requests} t={t} />}
        {step === 'asked' && !again && (
          <button type="button" onClick={() => { setAgain(true); setDone(''); }} data-testid="review-again"
                  className="btn-secondary h-11 px-4 text-[14px] justify-self-start">{t('b5jo_rev_again')}</button>
        )}
      </div>
    </div>,
    document.body);
}

/** What was asked before: when, which way, by whom. */
export function ReviewLog({ rows, t }) {
  return (
    <ul className="grid gap-1 text-[12.5px]" data-testid="review-log">
      {rows.map((r) => {
        const l = requestLine(r);
        return (
          <li key={l.key} className={l.failed ? 'text-red-text' : 'text-ink-muted'}>
            {[fmtDateTime(r.created_at), t(l.channel), r.recipient, r.requested_by_name,
              l.failed ? t('b5jo_mail_failed') : l.unclear ? t('b5jo_mail_unclear') : null,
              r.consent_at ? t('b5jo_consent_log') : null].filter(Boolean).join(' · ')}
          </li>
        );
      })}
    </ul>
  );
}
