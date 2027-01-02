import React, { useCallback, useEffect, useState } from 'react';
import { ChevronDown, Square } from 'lucide-react';
import api, { formatError } from '../../api/client';
import useIsBoss from '../../hooks/useIsBoss';
import { hoursByPerson, hoursLabel } from '../../utils/staff';
import HoursEntries from './HoursEntries';
import LoadError from '../LoadError';
import Person from './Person';

/* Timed hours of a job per person. Nothing while only the owner has booked
   time: the total beside it says that already. The owner can stop a clock an
   employee forgot, which ends it now and opens the entry to enter the real
   end, and can correct or delete any entry. */
export default function JobHours({ jobId, t, onChanged }) {
  const boss = useIsBoss();
  const [logs, setLogs] = useState([]);
  const [err, setErr] = useState('');
  const [shown, setShown] = useState(null);      // the person whose entries are open
  const [fix, setFix] = useState(null);          // the entry whose form opens
  const [failed, setFailed] = useState(null);
  const load = useCallback(() => api.get(`/api/jobs/${jobId}/time-logs`)
    .then((r) => { setLogs(r.data?.logs || []); setFailed(null); }).catch(setFailed), [jobId]);
  useEffect(() => { load(); }, [load]);

  if (failed && !logs.length) return <LoadError error={failed} compact onRetry={load} />;
  const rows = hoursByPerson(logs, t('b5st_owner'));
  if (!rows.some((r) => r.id !== 'owner')) return null;
  const stop = async (log) => {
    setErr('');
    try {
      await api.post(`/api/jobs/${jobId}/time-logs/${log.id}/stop`);
      // The page is told when the form closes: it loads anew then, and the
      // form would be gone before the real end is entered.
      await load();                 // first: the form starts from the end just set
      setShown(log.staff_id || 'owner'); setFix(log.id);
    } catch (e) { setErr(formatError(e)); }
  };
  return (
    <ul className="m-0 mt-1.5 pt-1.5 p-0 list-none border-t border-sm-border" data-testid="job-hours">
      {rows.map((r) => (
        <li key={r.id} className="text-[13px]">
          <div className="flex items-center gap-2 min-h-[32px]">
          <Person name={r.name} color={r.color} />
          {r.running && (boss && r.id !== 'owner' ? (
            <button type="button" onClick={() => stop(r.running)} data-testid={`job-hours-stop-${r.id}`}
                    className="inline-flex items-center gap-1 min-h-[36px] px-2 font-semibold text-red-warn">
              <Square size={11} aria-hidden="true" />{t('b5st_stop_clock')}
            </button>
          ) : <span className="text-[12px] font-semibold text-amber-text">{t('b5st_running')}</span>)}
          <b className="ml-auto tabular-nums">{hoursLabel(r.seconds)} h</b>
          {boss && (
            <button type="button" onClick={() => { setFix(null); setShown(shown === r.id ? null : r.id); }} aria-expanded={shown === r.id}
                    aria-label={t('b5wo_entries_of', { name: r.name })} data-testid={`job-hours-open-${r.id}`}
                    className="tap-44 w-9 h-9 flex-none grid place-items-center text-ink-soft">
              <ChevronDown size={16} className={shown === r.id ? 'rotate-180' : ''} aria-hidden="true" />
            </button>
          )}
          </div>
          {boss && shown === r.id && (
            <HoursEntries t={t} openId={fix} entries={logs.filter((l) => (l.staff_id || 'owner') === r.id)}
                          onChanged={() => { setFix(null); load(); onChanged?.(); }} />
          )}
        </li>
      ))}
      {err && <li className="text-[13px] text-red-warn" role="alert">{err}</li>}
    </ul>
  );
}
