import React, { useCallback, useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { X, Loader2, Paperclip, Send, Eye, Pencil, RotateCcw } from 'lucide-react';
import api from '../../api/client';
import useSheetModal from '../../hooks/useSheetModal';
import useBusy from '../../hooks/useBusy';
import { fmtDateTime } from '../../utils/money';
import {
  docPath, initialState, validate, edit, backToEdit, showsResult, previewBody, sendBody, canSend,
  afterSend, errorOf, refusalOf, errorText, deliveryLine,
} from './sendDocumentLogic';
import MessageShare from './MessageShare';

const TONE = {
  ok: 'text-[#1f7a4d]', warn: 'text-amber-deep', bad: 'text-red-text', muted: 'text-ink-muted',
};

/**
 * "Per E-Mail senden" (W2-DOCS): a quote, an invoice or a payment reminder
 * mailed by the platform with its PDF attached. The business edits subject
 * and text; "Vorschau" shows exactly what goes out (from the server); only
 * from there "Jetzt senden". Refusals (no confirmed address, no customer
 * e-mail, no mailer, a draft) are shown instead of the form. See
 * sendDocumentLogic.js for the steps and the double-click key.
 *
 * kind 'visit' (id: the visit's job) is a message without a PDF; it can also
 * be copied or opened in WhatsApp, which needs no address and no mailer.
 *
 * Props: kind (quote | invoice | reminder | visit), id (the quote or invoice),
 * level (a reminder's Mahnstufe, optional), onClose, onSent(answer).
 */
export default function SendDocumentDialog({ kind, id, level, t, onClose, onSent }) {
  const title = t(kind === 'visit' ? 'b5jo_visit_write' : 'w2d_title');
  const [draft, setDraft] = useState(null);
  const [state, setState] = useState(null);
  // An edited text that has not gone out yet; after the send closing asks nothing.
  const dirty = !!draft && !!state && state.step !== 'done'
    && (state.subject !== (draft.subject || '') || state.text !== (draft.text || ''));
  const { panel, dialogProps, close } = useSheetModal(true, onClose, { label: title, dirty });
  const [busy, once] = useBusy();
  const [loadErr, setLoadErr] = useState(null);

  const load = useCallback(async () => {
    setLoadErr(null);
    try {
      const { data } = await api.get(`${docPath(kind, id)}/email`, { params: level ? { level } : {} });
      setDraft(data);
      setState(initialState(data));
    } catch (e) {
      setLoadErr(errorOf(e));
    }
  }, [kind, id, level]);
  useEffect(() => { load(); }, [load]);

  const errs = state ? validate(state) : {};
  const refusal = refusalOf(draft);

  const showPreview = () => once(async () => {
    if (Object.keys(errs).length) return;
    try {
      const { data } = await api.post(`${docPath(kind, id)}/email/preview`, previewBody(state, draft?.level));
      setState((s) => ({ ...s, step: 'preview', preview: data, error: null }));
    } catch (e) {
      setState((s) => ({ ...s, error: errorOf(e) }));
    }
  });

  const send = () => once(async () => {
    if (!canSend(state, draft, busy)) return;
    try {
      const { data } = await api.post(`${docPath(kind, id)}/email`, sendBody(state, draft?.level));
      setState((s) => afterSend(s, data));
      setDraft((d) => ({ ...d, deliveries: data.deliveries || d.deliveries }));
      onSent?.(data);
    } catch (e) {
      setState((s) => ({ ...s, error: errorOf(e) }));
    }
  });

  const label = draft ? [draft.label, draft.number].filter(Boolean).join(' ') : t('w2d_title');
  const row = 'grid grid-cols-[88px_minmax(0,1fr)] gap-x-2 text-[13px] leading-[19px]';

  // Rendered into <body>: inside the invoice file a parent stacking context let the
  // progress ticks show through the dialog.
  return createPortal(
    <div className="fixed inset-0 z-[90] grid place-items-center bg-[rgba(26,58,82,.28)] p-3"
         {...dialogProps} onMouseDown={(e) => { if (e.target === e.currentTarget) close(); }}
         data-testid="send-doc-dialog">
      <div ref={panel} className="w-full max-w-[560px] max-h-[92vh] overflow-y-auto rounded-[14px] bg-paper border border-sm-border shadow-xl p-4">
        <div className="flex items-start gap-2 mb-3">
          <div className="min-w-0 flex-1">
            <h2 className="font-headings font-bold text-[17px] leading-snug text-ink">{title}</h2>
            <p className="text-[12.5px] text-ink-muted mt-0.5 truncate">{label}</p>
          </div>
          <button type="button" onClick={close} aria-label={t('ui_close')}
                  className="tap-44 w-8 h-8 grid place-items-center rounded-lg hover:bg-cream-soft text-ink-muted"><X size={16} /></button>
        </div>

        {loadErr && (
          <div className="flex items-center gap-3 flex-wrap">
            <p role="alert" className="flex-1 min-w-[12rem] text-[13px] text-red-text" data-testid="send-doc-load-error">{errorText(loadErr, t, kind)}</p>
            <button type="button" onClick={load} className="btn-ghost min-h-[44px]" data-testid="send-doc-retry">{t('sh_retry')}</button>
          </div>
        )}
        {!draft && !loadErr && <div className="flex justify-center py-8"><Loader2 size={22} className="text-teal animate-spin" /></div>}

        {draft && state && (
          <>
            {refusal && (
              <p role="alert" className="mb-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-[13px] text-red-800"
                 data-testid="send-doc-refusal">{errorText(refusal, t, kind)}</p>
            )}

            <dl className="grid gap-1 mb-3">
              <div className={row}><dt className="text-ink-muted">{t('w2d_to')}</dt><dd className="truncate" data-testid="send-doc-to">{draft.to || '—'}</dd></div>
              <div className={row}><dt className="text-ink-muted">{t('w2d_from')}</dt><dd className="truncate">{draft.from}</dd></div>
              <div className={row}><dt className="text-ink-muted">{t('w2d_reply_to')}</dt><dd className="truncate">{draft.reply_to || '—'}</dd></div>
              {draft.attachment && (
                <div className={row}><dt className="text-ink-muted">{t('w2d_attachment')}</dt>
                  <dd className="truncate inline-flex items-center gap-1"><Paperclip size={13} aria-hidden="true" />{draft.attachment.filename}</dd></div>
              )}
            </dl>

            {state.step === 'edit' && (
              <div className="grid gap-3">
                <label className="grid gap-1 text-[13px] font-semibold text-ink">
                  {t('w2d_subject')}
                  <input className="input text-[14px]" value={state.subject} maxLength={300}
                         onChange={(e) => setState((s) => edit(s, 'subject', e.target.value))} data-testid="send-doc-subject" />
                  {errs.subject && <span className="text-[12px] font-normal text-red-text">{t(errs.subject)}</span>}
                </label>
                <label className="grid gap-1 text-[13px] font-semibold text-ink">
                  {t('w2d_text')}
                  <textarea className="input text-[14px] leading-[20px]" rows={10} value={state.text}
                            onChange={(e) => setState((s) => edit(s, 'text', e.target.value))} data-testid="send-doc-text" />
                  {errs.text && <span className="text-[12px] font-normal text-red-text">{t(errs.text)}</span>}
                </label>
                <p className="text-[12px] text-ink-muted">{t('w2d_footer_note')}</p>
                {kind === 'visit' && <MessageShare text={state.text} phone={draft.phone} country={draft.country} t={t} />}
              </div>
            )}

            {state.step === 'preview' && state.preview && (
              <div className="grid gap-2" data-testid="send-doc-preview">
                <p className="text-[12.5px] text-ink-muted">{t('w2d_preview_note')}</p>
                <div className="rounded-[10px] border border-sm-border bg-cream p-3">
                  <p className="text-[13px]"><b>{t('w2d_subject')}:</b> {state.preview.subject}</p>
                  <pre className="mt-2 whitespace-pre-wrap break-words font-sans text-[13px] leading-[19px] text-ink"
                       data-testid="send-doc-preview-text">{state.preview.text}</pre>
                  {state.preview.attachment && (
                    <p className="mt-2 text-[12.5px] text-ink-muted inline-flex items-center gap-1">
                      <Paperclip size={13} aria-hidden="true" />{state.preview.attachment.filename}</p>
                  )}
                </div>
              </div>
            )}

            {showsResult(state) && (
              <p className={`rounded-lg border border-sm-border bg-cream px-3 py-2 text-[13px] ${TONE[deliveryLine(state.result, { t, fmtDateTime }).tone]}`}
                 role="status" data-testid="send-doc-result">
                {deliveryLine(state.result, { t, fmtDateTime }).text}
                {state.result.error ? ` (${state.result.error})` : ''}
                {state.result.status === 'unclear' && <span className="block text-ink-muted mt-1">{t('w2d_unclear_hint')}</span>}
              </p>
            )}

            {state.error && (
              <p role="alert" className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-[13px] text-red-800"
                 data-testid="send-doc-error">{errorText(state.error, t, kind)}</p>
            )}

            <div className="flex flex-wrap justify-end gap-2 mt-4">
              {state.step === 'edit' && (
                <>
                  <button type="button" className="btn-secondary h-10 px-4 text-[14px]" onClick={close}>{t('cancel')}</button>
                  <button type="button" className="btn-primary h-10 px-4 text-[14px] inline-flex items-center gap-1.5"
                          disabled={busy || Object.keys(errs).length > 0} onClick={showPreview} data-testid="send-doc-preview-btn">
                    {busy ? <Loader2 size={15} className="animate-spin" /> : <Eye size={15} aria-hidden="true" />}{t('w2d_preview')}
                  </button>
                </>
              )}
              {state.step === 'preview' && (
                <>
                  <button type="button" className="btn-secondary h-10 px-4 text-[14px] inline-flex items-center gap-1.5"
                          onClick={() => setState(backToEdit)} disabled={busy} data-testid="send-doc-edit">
                    <Pencil size={14} aria-hidden="true" />{t('w2d_edit')}
                  </button>
                  <button type="button" className="btn-primary h-10 px-4 text-[14px] inline-flex items-center gap-1.5"
                          disabled={!canSend(state, draft, busy)} onClick={send} data-testid="send-doc-send">
                    {busy ? <Loader2 size={15} className="animate-spin" /> : <Send size={15} aria-hidden="true" />}{t('w2d_send_now')}
                  </button>
                </>
              )}
              {state.step === 'done' && (
                <>
                  <button type="button" className="btn-secondary h-10 px-4 text-[14px] inline-flex items-center gap-1.5"
                          onClick={() => setState((s) => ({ ...s, step: 'edit', result: null }))} data-testid="send-doc-again">
                    <RotateCcw size={14} aria-hidden="true" />{t('w2d_send_again')}
                  </button>
                  <button type="button" className="btn-primary h-10 px-4 text-[14px]" onClick={onClose}>{t('ui_close')}</button>
                </>
              )}
            </div>

            {(draft.deliveries || []).length > 0 && (
              <div className="mt-4 border-t border-sm-border pt-3">
                <h3 className="text-[13px] font-semibold text-ink-muted mb-1.5">{t('w2d_log_title')}</h3>
                <DeliveryList rows={draft.deliveries} t={t} />
              </div>
            )}
          </>
        )}
      </div>
    </div>
  , document.body);
}

/** The delivery log ("Gesendet am … an …"), newest first. */
export function DeliveryList({ rows, t, testid = 'send-doc-log' }) {
  return (
    <ul className="grid gap-1.5" data-testid={testid}>
      {(rows || []).map((d) => {
        const l = deliveryLine(d, { t, fmtDateTime });
        return (
          <li key={l.key} className="text-[12.5px] leading-[18px]">
            <span className="text-ink-muted">{l.what} · </span>
            <span className={TONE[l.tone]}>{l.text}</span>
            {l.tone !== 'ok' && <span className={`ml-1 font-semibold ${TONE[l.tone]}`}>({l.status}{l.error ? `: ${l.error}` : ''})</span>}
            {l.byText && <span className="text-ink-muted"> · {l.byText}</span>}
          </li>
        );
      })}
    </ul>
  );
}
