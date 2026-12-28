import React, { useCallback, useEffect, useRef, useState } from 'react';
import { CloudOff, Loader2, Trash2 } from 'lucide-react';
import api from '../api/client';
import { listFor, flush, discard, QUEUE_EVENT } from '../offline/queue';

/**
 * "N nicht gesendet" in the header while this pro has offline entries waiting.
 *
 * The queue used to be invisible: an entry saved without signal showed one
 * notice on the diary screen and was then on its own, and when it was
 * dropped nobody knew. The badge stays until every entry has gone out, and
 * the panel lets the pro send now or throw a single entry away (a write the
 * API keeps refusing would otherwise wait forever).
 */
export function useOfflineQueue(userId) {
  const [entries, setEntries] = useState([]);
  const refresh = useCallback(async () => {
    setEntries(await listFor(userId));
  }, [userId]);
  useEffect(() => {
    refresh();
    window.addEventListener(QUEUE_EVENT, refresh);
    return () => window.removeEventListener(QUEUE_EVENT, refresh);
  }, [refresh]);
  return { entries, refresh };
}

export default function OfflineQueueBadge({ userId, t }) {
  const { entries, refresh } = useOfflineQueue(userId);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState('');
  const ref = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    const close = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false); };
    document.addEventListener('mousedown', close);
    return () => document.removeEventListener('mousedown', close);
  }, [open]);

  if (!entries.length) return null;

  const sendNow = async () => {
    setBusy(true);
    setNote('');
    try {
      const r = await flush(api, userId);
      if (r.waiting) setNote(t('offline_wait_signin'));
      else if (r.remaining) setNote(t('offline_still_offline'));
    } finally {
      setBusy(false);
      refresh();
    }
  };

  const drop = async (seq) => {
    if (!window.confirm(t('offline_discard_confirm'))) return;
    await discard(seq);
  };

  return (
    <div className="relative flex-none" ref={ref}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="flex items-center gap-1.5 h-9 px-2.5 rounded-full bg-amber-tint/60 text-amber-text border border-amber/30 text-xs font-semibold"
        data-testid="offline-queue-badge"
        aria-haspopup="dialog"
        aria-expanded={open}
      >
        <CloudOff size={14} />
        {/* The count alone on a phone: the header row has no room to spare. */}
        <span className="sm:hidden" aria-hidden="true">{entries.length}</span>
        <span className="hidden sm:inline">{t('offline_unsent_n', { n: entries.length })}</span>
        <span className="sr-only sm:hidden">{t('offline_unsent_n', { n: entries.length })}</span>
      </button>
      {open && (
        <div
          role="dialog"
          className="fixed top-[4.5rem] left-2 right-2 sm:absolute sm:top-full sm:mt-2 sm:left-auto sm:right-0 sm:w-80 bg-paper border border-sm-border rounded-[18px] shadow-xl p-4 z-50"
          data-testid="offline-queue-panel"
        >
          <p className="font-headings font-bold text-ink text-sm">{t('offline_unsent_title')}</p>
          <p className="text-xs text-ink-muted mt-1">{t('offline_unsent_help')}</p>
          <ul className="mt-3 space-y-2 max-h-60 overflow-y-auto">
            {entries.map((e) => (
              <li key={e.seq} className="flex items-center gap-2 text-sm" data-testid="offline-queue-entry">
                <span className="flex-1 min-w-0 truncate text-ink">{e.label}</span>
                <span className="text-[11px] text-ink-muted whitespace-nowrap">
                  {new Date(e.queued_at).toLocaleString(undefined, { dateStyle: 'short', timeStyle: 'short' })}
                </span>
                <button
                  type="button"
                  onClick={() => drop(e.seq)}
                  className="p-1 text-ink-muted hover:text-red-warn"
                  aria-label={t('offline_discard')}
                  data-testid="offline-queue-discard"
                >
                  <Trash2 size={14} />
                </button>
              </li>
            ))}
          </ul>
          {note && <p className="text-xs text-amber-text mt-2" role="status">{note}</p>}
          <button
            type="button"
            onClick={sendNow}
            disabled={busy}
            className="btn-primary w-full mt-3"
            data-testid="offline-queue-send"
          >
            {busy ? <Loader2 size={14} className="animate-spin inline" /> : t('offline_send_now')}
          </button>
        </div>
      )}
    </div>
  );
}
