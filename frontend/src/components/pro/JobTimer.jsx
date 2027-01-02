import React, { useCallback, useEffect, useState } from 'react';
import { Play, Square, Loader2 } from 'lucide-react';
import api, { formatError } from '../../api/client';
import { TIMER_EVENT } from '../../hooks/useRunningTimer';

/**
 * The stopwatch for one job.
 *
 * The running interval lives on the server (job_time_logs.stopped_at is
 * null), not in component state, so the clock survives a reload, a closed
 * tab or a second phone. The screen only reads `started_at` and counts.
 *
 * The two screens that had a timer compared `timer.project_id` against the
 * job, but the API answers with `job_id`, so a running timer was never
 * recognised: the clock stayed at 00:00:00 and Stop never appeared.
 */
export function elapsedLabel(startedAt, now) {
  const secs = Math.max(0, Math.floor((now - new Date(startedAt).getTime()) / 1000));
  return [Math.floor(secs / 3600), Math.floor((secs % 3600) / 60), secs % 60]
    .map((x) => String(x).padStart(2, '0')).join(':');
}

export default function JobTimer({ jobId, t, onChange }) {
  const [running, setRunning] = useState(null);
  const [now, setNow] = useState(Date.now());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    try {
      const { data } = await api.get('/api/timer');
      setRunning(data?.running || null);
    } catch { setRunning(null); }
  }, []);

  useEffect(() => { load(); }, [load, jobId]);

  const here = !!running && String(running.job_id) === String(jobId);
  useEffect(() => {
    if (!here) return undefined;
    const i = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(i);
  }, [here]);

  const toggle = async () => {
    setBusy(true); setError('');
    try {
      // Two literal paths so test_api_seam.py can match them to the routes.
      if (here) await api.post(`/api/jobs/${jobId}/timer/stop`);
      else await api.post(`/api/jobs/${jobId}/timer/start`);
      await load();
      setNow(Date.now());
      window.dispatchEvent(new Event(TIMER_EVENT));
      if (onChange) onChange();
    } catch (e) {
      setError(formatError(e));
    } finally { setBusy(false); }
  };

  return (
    <div className={`rounded-[11px] border px-3 py-2.5 mb-2.5 ${here ? 'border-amber bg-amber/5' : 'border-ink/10 bg-paper'}`}
         data-testid="job-timer">
      <div className="flex items-center gap-3">
        <div className="min-w-0">
          <p className="text-[10px] uppercase font-bold text-ink-muted tracking-wider">{t('pm_timer_title')}</p>
          <p className="text-2xl font-headings font-bold text-ink tabular-nums" data-testid="job-timer-elapsed">
            {here ? elapsedLabel(running.started_at, now) : '00:00:00'}
          </p>
        </div>
        <button type="button" onClick={toggle} disabled={busy}
                className={`ml-auto min-h-[44px] px-4 rounded-xl font-bold text-[14px] flex items-center gap-2
                            ${here ? 'bg-red-warn text-paper' : 'bg-teal text-paper'}`}
                data-testid="job-timer-toggle">
          {busy ? <Loader2 size={16} className="animate-spin" />
            : here ? <Square size={14} /> : <Play size={14} />}
          {here ? t('pm_timer_stop') : t('pm_timer_start')}
        </button>
      </div>
      {running && !here && (
        <p className="text-[12px] text-ink-muted mt-1.5" data-testid="job-timer-elsewhere">
          {t('pa_timer_elsewhere', { job: running.job_title || running.job_number || '—' })}
        </p>
      )}
      {error && <p className="text-[12px] text-red-warn mt-1.5">{error}</p>}
    </div>
  );
}
