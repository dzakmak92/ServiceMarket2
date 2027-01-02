import React, { useCallback, useEffect, useRef, useState } from 'react';
import { CloudOff, TriangleAlert } from 'lucide-react';
import { listFor, QUEUE_EVENT } from '../offline/queue';
import QueueList from './QueueList';
import useEscapeKey from '../hooks/useEscapeKey';

/**
 * "N nicht gesendet" in the header while this pro has offline entries waiting.
 *
 * The queue used to be invisible: an entry saved without signal showed one
 * notice on the diary screen and was then on its own, and when it was
 * dropped nobody knew. The badge stays until every entry has gone out, and
 * the panel (QueueList) lets the pro send now, see what the API refused and
 * why, or throw a single entry away.
 */
export function useOfflineQueue(userId) {
  const [entries, setEntries] = useState([]);
  const latest = useRef(0);
  const refresh = useCallback(async () => {
    latest.current += 1;
    const mine = latest.current;
    const list = await listFor(userId);
    if (mine === latest.current) setEntries(list);     // an older read may finish later
  }, [userId]);
  useEffect(() => {
    setEntries([]);          // never the last person's, not even for a moment
    refresh();
    window.addEventListener(QUEUE_EVENT, refresh);
    return () => window.removeEventListener(QUEUE_EVENT, refresh);
  }, [refresh]);
  return { entries, refresh };
}

export default function OfflineQueueBadge({ userId, t }) {
  const { entries, refresh } = useOfflineQueue(userId);
  const [open, setOpen] = useState(false);
  const ref = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    const close = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false); };
    document.addEventListener('mousedown', close);
    return () => document.removeEventListener('mousedown', close);
  }, [open]);

  useEscapeKey(open && entries.length > 0, () => setOpen(false), { lock: false });
  if (!entries.length) return null;

  const refused = entries.some((e) => e.rejected);
  const Icon = refused ? TriangleAlert : CloudOff;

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
        <Icon size={14} />
        {/* The count alone on a phone: the header row has no room to spare. */}
        <span className="sm:hidden" aria-hidden="true">{entries.length}</span>
        <span className="hidden sm:inline">{t('offline_unsent_n', { n: entries.length })}</span>
        <span className="sr-only sm:hidden">{t('offline_unsent_n', { n: entries.length })}</span>
      </button>
      {open && (
        <div
          role="dialog"
          className="fixed top-[4.5rem] left-2 right-2 sm:absolute sm:top-full sm:mt-2 sm:left-auto sm:right-0 sm:w-80 bg-paper border border-sm-border rounded-[18px] shadow-xl p-4 z-50 max-h-[75vh] overflow-y-auto"
          data-testid="offline-queue-panel"
        >
          <QueueList entries={entries} userId={userId} t={t} onDone={refresh} />
        </div>
      )}
    </div>
  );
}
