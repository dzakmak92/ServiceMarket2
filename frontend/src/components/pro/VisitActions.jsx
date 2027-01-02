import React, { useState } from 'react';
import { CalendarCheck, Loader2, MessageSquare } from 'lucide-react';
import { toast } from 'sonner';
import api from '../../api/client';
import useBusy from '../../hooks/useBusy';
import SendDocumentDialog from './SendDocumentDialog';
import { failureOf, reasonText } from './followupLogic';

/** The two moves on a planned maintenance visit: "Termin steht" (agreed with
    the customer) and "Kunden schreiben" (the prepared message). */
export default function VisitActions({ contractId, jobId, confirmed, t, onChanged }) {
  const [busy, once] = useBusy();
  const [error, setError] = useState(null);
  const [writing, setWriting] = useState(false);
  const confirm = () => once(async () => {
    setError(null);
    try {
      await api.post(`/api/recurring/${contractId}/visits/${jobId}/confirm`);
      toast.success(t('visit_confirmed_toast'));
      await onChanged?.();
    } catch (e) { setError(failureOf(e)); }
  });
  const cls = 'btn-secondary h-10 px-3 text-[13px] inline-flex items-center gap-1.5';
  return (
    <div className="grid gap-1">
      <div className="flex flex-wrap gap-2">
        {!confirmed && (
          <button type="button" className={cls} onClick={confirm} disabled={busy} data-testid="visit-confirm">
            {busy ? <Loader2 size={14} className="animate-spin" /> : <CalendarCheck size={14} aria-hidden="true" />}{t('b5jo_visit_ok')}
          </button>
        )}
        <button type="button" className={cls} onClick={() => setWriting(true)} data-testid="visit-write">
          <MessageSquare size={14} aria-hidden="true" />{t('b5jo_visit_write')}
        </button>
      </div>
      {error && <p role="alert" className="text-[12.5px] text-red-text">{reasonText(error, t)}</p>}
      {writing && (
        <SendDocumentDialog kind="visit" id={jobId} t={t} onSent={() => onChanged?.()} onClose={() => setWriting(false)} />
      )}
    </div>
  );
}
