import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Loader2, Square } from 'lucide-react';
import api, { formatError } from '../../api/client';
import { elapsedLabel } from '../pro/JobTimer';
import { clockOf } from '../../utils/staff';

/** The employee's own running clock, with the one button that ends it. */
export default function RunningClock({ running, t, onStopped, link = true }) {
  const [now, setNow] = useState(Date.now());
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);
  const stop = async () => {
    setBusy(true); setErr('');
    try {
      await api.post('/api/my-work/timer/stop');
      onStopped();
    } catch (e) { setErr(formatError(e)); } finally { setBusy(false); }
  };
  return (
    <section className="rounded-[14px] bg-teal text-paper p-4" data-testid="my-running">
      <p className="text-[12.5px] opacity-80">{t('b5st_running_since', { time: clockOf(new Date(running.started_at)) })}</p>
      {link
        ? <Link to={`/meine-arbeit/${running.job_id}`} className="block font-semibold text-[15px] underline-offset-2 hover:underline break-words">{running.title}</Link>
        : <p className="font-semibold text-[15px] break-words">{running.title}</p>}
      <div className="flex items-center justify-between gap-3 mt-2">
        <span className="text-[26px] font-bold tabular-nums" data-testid="my-running-time">{elapsedLabel(running.started_at, now)}</span>
        <button type="button" onClick={stop} disabled={busy} data-testid="my-timer-stop"
                className="inline-flex items-center gap-2 min-h-[48px] px-5 rounded-[12px] bg-paper text-ink font-semibold">
          {busy ? <Loader2 size={16} className="animate-spin" aria-hidden="true" /> : <Square size={14} aria-hidden="true" />}{t('b5st_stop')}
        </button>
      </div>
      {err && <p className="text-[13px] mt-2 rounded-lg bg-paper text-red-warn px-2 py-1" role="alert">{err}</p>}
    </section>
  );
}
