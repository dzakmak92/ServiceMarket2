import React, { useRef, useState } from 'react';
import { X } from 'lucide-react';
import useSheetModal from '../../../hooks/useSheetModal';
import useBusy from '../../../hooks/useBusy';
import { LOST_REASONS, lostBody } from './angeboteLogic';

/**
 * "Als verloren markieren": why the offer was lost, from a short list
 * (optional), and a free text (optional). `onSave(body)` posts
 * `{reason, lost_reason?}` to /api/quotes/{id}/reject and resolves true
 * when it went through; the dialog then closes. Otherwise it resolves the
 * error ({key} or {text}, angeboteLogic.lostError), shown here, in the
 * dialog, not on the page under the overlay. The job leaves "Angebot
 * gesendet" when no other offer on it is still open (migration 099).
 */
export default function LostDialog({ q, t, onClose, onSave }) {
  const [reason, setReason] = useState('');
  const [text, setText] = useState('');
  const [busy, once] = useBusy();
  const [err, setErr] = useState(null);
  const first = useRef(null);
  const { panel, dialogProps, close } = useSheetModal(true, onClose, { typed: true, initialFocus: first });

  const save = () => once(async () => {
    setErr(null);
    const res = await onSave(lostBody(reason, text));
    if (res === true) onClose();
    else setErr(res && (res.key || res.text) ? res : { key: 'generic_error' });
  });

  return (
    <div className="fixed inset-0 z-[90] grid place-items-center bg-[rgba(26,58,82,.28)] p-4"
         onMouseDown={(e) => { if (e.target === e.currentTarget) close(); }}>
      <div ref={panel} {...dialogProps} aria-labelledby="quote-lost-h" data-testid="quote-lost-dialog"
           className="w-full max-w-[420px] max-h-[calc(100dvh-32px)] overflow-y-auto overscroll-contain rounded-[14px] bg-paper border border-sm-border shadow-xl p-4">
        <div className="flex items-start gap-2 mb-3">
          <div className="min-w-0 flex-1">
            <h2 id="quote-lost-h" className="font-headings font-bold text-[17px] leading-snug text-ink">{t('w2c_lost_title')}</h2>
            {(q?.quote_number || q?.title) && (
              <p className="text-[12.5px] text-ink-muted mt-0.5">{[q.quote_number, q.title].filter(Boolean).join(' · ')}</p>
            )}
          </div>
          <button type="button" onClick={close} aria-label={t('ui_close')}
                  className="w-11 h-11 -mt-2 -mr-2 lg:w-8 lg:h-8 lg:m-0 shrink-0 grid place-items-center rounded-lg hover:bg-cream-soft text-ink-muted"><X size={16} /></button>
        </div>
        <fieldset className="grid gap-0 lg:gap-1.5">
          <legend className="text-[13px] font-semibold text-ink mb-1.5">{t('w2c_lost_reason')}</legend>
          {LOST_REASONS.map((r, i) => (
            <label key={r} className="flex items-center gap-2.5 min-h-[44px] lg:min-h-0 text-[14px] text-ink cursor-pointer">
              <input type="radio" className="h-5 w-5 lg:h-4 lg:w-4 accent-teal" name="quote-lost-reason" value={r} checked={reason === r}
                     ref={i === 0 ? first : undefined}
                     onChange={() => setReason(r)} data-testid={`quote-lost-${r}`} />
              {t(`w2c_lost_r_${r}`)}
            </label>
          ))}
        </fieldset>
        <label className="grid gap-1 mt-3 text-[13px] font-semibold text-ink">
          {t('w2c_lost_text')}
          <textarea value={text} onChange={(e) => setText(e.target.value)} rows={3} maxLength={500}
                    className="input text-[14px]" data-testid="quote-lost-text" />
        </label>
        <p className="text-[12px] text-ink-muted mt-2">{t('w2c_lost_note')}</p>
        {err && (
          <p role="alert" className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-[13px] text-red-800"
             data-testid="quote-lost-error">{err.key ? t(err.key) : err.text}</p>
        )}
        <div className="flex justify-end gap-2 mt-4">
          <button type="button" className="btn-secondary h-11 lg:h-10 px-4 text-[14px]" onClick={close}>{t('cancel')}</button>
          <button type="button" className="btn-primary h-11 lg:h-10 px-4 text-[14px]" disabled={busy}
                  onClick={save} data-testid="quote-lost-save">{t('w2c_lost_save')}</button>
        </div>
      </div>
    </div>
  );
}
