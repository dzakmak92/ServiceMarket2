import React, { useCallback, useEffect, useState } from 'react';
import { Mail } from 'lucide-react';
import api from '../../api/client';
import SendDocumentDialog, { DeliveryList } from './SendDocumentDialog';
import { docPath } from './sendDocumentLogic';

/**
 * The e-mail box on a quote or invoice screen (W2-DOCS): what the platform
 * mailed for this document ("Gesendet am … an …", bounces included) and the
 * "Per E-Mail senden" button. `enabled` is whether the document is in a
 * state that may be mailed (sent quote, issued invoice); the dialog says
 * why when something else stands in the way. An invoice's log also lists
 * its mailed reminders. A change of `refresh` reloads the log.
 */
export default function DocumentMailPanel({ kind, id, t, enabled = true, className = '', onSent, refresh }) {
  const [rows, setRows] = useState([]);
  // A log that did not load is said so, never shown as "not sent yet".
  const [state, setState] = useState('loading');
  const [open, setOpen] = useState(false);

  const load = useCallback(async () => {
    try {
      const { data } = await api.get(`${docPath(kind, id)}/deliveries`);
      setRows(data?.deliveries || []);
      setState('ok');
    } catch {
      setState('error');
    }
  }, [kind, id]);
  useEffect(() => { load(); }, [load, refresh]);

  if (!enabled && rows.length === 0 && state !== 'error') return null;
  return (
    <section className={`bg-paper rounded-2xl px-[18px] py-4 border border-sm-border ${className}`} data-testid={`doc-mail-${kind}`}>
      <h4 className="flex items-center justify-between gap-2 text-[13px] font-semibold text-ink-muted mb-2">
        {t('w2d_panel_title')}
        {enabled && (
          <button type="button" onClick={() => setOpen(true)}
                  className="tap-44 inline-flex items-center gap-1.5 font-semibold text-teal hover:underline"
                  data-testid={`doc-mail-open-${kind}`}>
            <Mail size={14} aria-hidden="true" />{t('w2d_send')}
          </button>
        )}
      </h4>
      {state === 'error' && (
        <p role="alert" className="text-[12.5px] text-red-text mb-1.5" data-testid={`doc-mail-log-error-${kind}`}>
          {t('w2d_log_error')}{' '}
          <button type="button" onClick={load} className="tap-44 font-semibold text-teal hover:underline">{t('w2d_retry')}</button>
        </p>
      )}
      {rows.length > 0 && <DeliveryList rows={rows.slice(0, 8)} t={t} testid={`doc-mail-log-${kind}`} />}
      {rows.length === 0 && state === 'ok' && <p className="text-[12.5px] text-ink-muted">{t('w2d_none_yet')}</p>}
      {open && (
        <SendDocumentDialog kind={kind} id={id} t={t} onClose={() => setOpen(false)}
                            onSent={(answer) => {
                              if (answer?.deliveries) { setRows(answer.deliveries); setState('ok'); }
                              onSent?.(answer);
                            }} />
      )}
    </section>
  );
}
