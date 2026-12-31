import React, { useState } from 'react';
import { CloudOff, Loader2, RotateCcw, Trash2, TriangleAlert } from 'lucide-react';
import api from '../api/client';
import { discard, flush, retryRejected } from '../offline/queue';

/**
 * The entries on this phone that the server does not have: waiting for a
 * connection, or refused by the server with its reason. Used by the header's
 * badge and by "Meine Arbeit". A refused entry stays until the person sends
 * it again or throws it away.
 */
export default function QueueList({ entries, userId, t, onDone }) {
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState('');
  const [asking, setAsking] = useState(null);
  const refused = entries.filter((e) => e.rejected);
  const waiting = entries.filter((e) => !e.rejected);

  const run = async (send) => {
    setBusy(true); setNote('');
    try {
      const r = await send(api, userId);
      if (r.waiting) setNote(t('offline_wait_signin'));
      else if (r.remaining > r.rejected) setNote(t('offline_still_offline'));
    } finally { setBusy(false); onDone?.(); }
  };
  const row = (e) => (
    <li key={e.seq} className="py-1.5 border-t border-sm-border first:border-0" data-testid={e.rejected ? 'offline-queue-rejected' : 'offline-queue-entry'}>
      <div className="flex items-center gap-2">
        <span className="flex-1 min-w-0 text-[14px] text-ink break-words">{e.label}
          <span className="block text-[12px] text-ink-muted">
            {new Date(e.queued_at).toLocaleString(undefined, { dateStyle: 'short', timeStyle: 'short' })}
          </span>
        </span>
        <button type="button" onClick={() => setAsking(e.seq)} aria-label={`${t('offline_discard')}: ${e.label}`} data-testid="offline-queue-discard"
                className="w-11 h-11 flex-none grid place-items-center text-ink-muted hover:text-red-warn"><Trash2 size={17} /></button>
      </div>
      {e.rejected && <p className="text-[13px] text-red-text break-words" role="alert">{e.rejected.message}</p>}
      {asking === e.seq && (
        <div className="grid gap-2 py-1.5">
          <p className="text-[13px] text-ink">{t('offline_discard_confirm')}</p>
          <div className="flex gap-2">
            <button type="button" className="btn-primary !bg-red-warn !min-h-[44px]" onClick={() => discard(e.seq)} data-testid="offline-queue-discard-yes">{t('offline_discard')}</button>
            <button type="button" className="btn-ghost !min-h-[44px]" onClick={() => setAsking(null)}>{t('cancel')}</button>
          </div>
        </div>
      )}
    </li>
  );
  const head = 'flex items-center gap-1.5 font-headings font-bold text-ink text-[14px]';
  const act = 'btn-primary w-full mt-2 !min-h-[48px]';
  return (
    <div className="grid gap-4">
      {refused.length > 0 && (
        <section>
          <p className={head}><TriangleAlert size={15} className="text-red-warn flex-none" aria-hidden="true" />
            {t(refused.length === 1 ? 'b5wo_rejected_1' : 'b5wo_rejected_n', { n: refused.length })}</p>
          <p className="text-[12.5px] text-ink-muted mt-1">{t('b5wo_rejected_help')}</p>
          <ul className="mt-1">{refused.map(row)}</ul>
          <button type="button" className={act} disabled={busy} onClick={() => run(retryRejected)} data-testid="offline-queue-again">
            {busy ? <Loader2 size={15} className="animate-spin" /> : <RotateCcw size={15} aria-hidden="true" />}{t('b5wo_again')}
          </button>
        </section>
      )}
      {waiting.length > 0 && (
        <section>
          <p className={head}><CloudOff size={15} className="flex-none" aria-hidden="true" />{t('offline_unsent_title')}</p>
          <p className="text-[12.5px] text-ink-muted mt-1">{t('offline_unsent_help')}</p>
          <ul className="mt-1">{waiting.map(row)}</ul>
          <button type="button" className={act} disabled={busy} onClick={() => run(flush)} data-testid="offline-queue-send">
            {busy ? <Loader2 size={15} className="animate-spin" /> : t('offline_send_now')}
          </button>
        </section>
      )}
      {note && <p className="text-[13px] text-amber-text" role="status">{note}</p>}
    </div>
  );
}
