import React, { useCallback, useEffect, useState } from 'react';
import { Square } from 'lucide-react';
import api, { formatError } from '../../api/client';
import useIsBoss from '../../hooks/useIsBoss';
import { hoursByPerson, hoursLabel } from '../../utils/staff';
import Person from './Person';

/* Timed hours of a job per person. Nothing while only the owner has booked
   time: the total beside it says that already. The owner can stop a clock an
   employee forgot. */
export default function JobHours({ jobId, t, onChanged }) {
  const boss = useIsBoss();
  const [logs, setLogs] = useState([]);
  const [err, setErr] = useState('');
  const load = useCallback(() => api.get(`/api/jobs/${jobId}/time-logs`)
    .then((r) => setLogs(r.data?.logs || [])).catch(() => setLogs([])), [jobId]);
  useEffect(() => { load(); }, [load]);

  const rows = hoursByPerson(logs, t('b5st_owner'));
  if (!rows.some((r) => r.id !== 'owner')) return null;
  const stop = async (log) => {
    setErr('');
    try {
      await api.post(`/api/jobs/${jobId}/time-logs/${log.id}/stop`);
      await load();
      onChanged?.();
    } catch (e) { setErr(formatError(e)); }
  };
  return (
    <ul className="m-0 mt-1.5 pt-1.5 p-0 list-none border-t border-sm-border" data-testid="job-hours">
      {rows.map((r) => (
        <li key={r.id} className="flex items-center gap-2 min-h-[32px] text-[13px]">
          <Person name={r.name} color={r.color} />
          {r.running && (boss && r.id !== 'owner' ? (
            <button type="button" onClick={() => stop(r.running)} data-testid={`job-hours-stop-${r.id}`}
                    className="inline-flex items-center gap-1 min-h-[36px] px-2 font-semibold text-red-warn">
              <Square size={11} aria-hidden="true" />{t('b5st_stop_clock')}
            </button>
          ) : <span className="text-[12px] font-semibold text-amber-text">{t('b5st_running')}</span>)}
          <b className="ml-auto tabular-nums">{hoursLabel(r.seconds)} h</b>
        </li>
      ))}
      {err && <li className="text-[13px] text-red-warn" role="alert">{err}</li>}
    </ul>
  );
}
