import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Loader2, UserPlus, X } from 'lucide-react';
import api, { formatError } from '../../api/client';
import useAssignments, { assignmentsChanged, usePeople } from '../../hooks/useAssignments';
import useIsBoss from '../../hooks/useIsBoss';
import { moneyLocale } from '../../utils/money';
import { assignmentTimes, clockOf, parseDay } from '../../utils/staff';
import Person from './Person';

const dayLabel = (day) => parseDay(String(day).slice(0, 10))
  ?.toLocaleDateString(moneyLocale(), { weekday: 'short', day: 'numeric', month: 'short' });

/** When somebody is on the job: the own time, the own day, the phase, or
 *  whenever the job is planned. */
export function whenLabel(a, t) {
  const parts = [];
  if (a.task_title) parts.push(a.task_title);
  if (a.starts_at) {
    const s = new Date(a.starts_at);
    parts.push(`${s.toLocaleDateString(moneyLocale(), { weekday: 'short', day: 'numeric', month: 'short' })}, ${
      clockOf(s)}${a.ends_at ? `–${clockOf(new Date(a.ends_at))}` : ''}`);
  } else if (a.on_day) parts.push(dayLabel(a.on_day));
  return parts.join(' · ') || t('b5st_whole_job');
}

/**
 * Who works on this job: the list, and adding or removing a person. Used in
 * the job file, on the job page and in the calendar's job sheet. Without a
 * day the person follows the job's appointment, also when it moves.
 */
export default function JobPeople({ jobId, t }) {
  const boss = useIsBoss();
  const people = usePeople();
  const { assignments, loading, failed, reload } = useAssignments({ job_id: jobId });
  const [adding, setAdding] = useState(false);
  const [busy, setBusy] = useState(null);
  const [err, setErr] = useState('');
  const active = (people || []).filter((p) => p.active);

  const remove = async (a) => {
    setBusy(a.id); setErr('');
    try {
      await api.delete(`/api/assignments/${a.id}`);
      assignmentsChanged();
    } catch (e) { setErr(formatError(e)); } finally { setBusy(null); }
  };

  if (loading || people === null) {
    return <Loader2 size={16} className="text-teal animate-spin" aria-label={t('loading')} data-testid="job-people-loading" />;
  }
  if (failed) {
    return (
      <p className="text-[13px] text-red-warn" role="alert" data-testid="job-people-error">
        {t('b5st_people_failed')} <button type="button" className="underline font-semibold min-h-[36px]" onClick={reload}>{t('ui_retry')}</button>
      </p>
    );
  }
  return (
    <div data-testid="job-people">
      {assignments.length === 0 && (
        <p className="text-[13px] leading-[18px] text-ink-muted" data-testid="job-people-empty">
          {active.length ? t('b5st_people_none') : t('b5st_people_no_staff')}
          {!active.length && boss && (
            <> <Link to="/settings?tab=team" className="underline text-teal font-semibold">{t('b5st_invite')}</Link></>
          )}
        </p>
      )}
      <ul className="m-0 p-0 list-none">
        {assignments.map((a) => (
          <li key={a.id} className="flex items-center gap-2 min-h-[40px] text-[13.5px]" data-testid={`job-person-${a.id}`}>
            <Person name={a.staff_name} color={a.color} muted={!a.staff_active} className="font-semibold" />
            <span className="text-[12.5px] text-ink-muted truncate min-w-0">{whenLabel(a, t)}</span>
            <button type="button" onClick={() => remove(a)} disabled={busy === a.id}
                    className="ml-auto w-10 h-10 grid place-items-center text-ink-muted flex-none"
                    aria-label={t('b5st_remove', { name: a.staff_name })} title={t('b5st_remove', { name: a.staff_name })}>
              {busy === a.id ? <Loader2 size={14} className="animate-spin" /> : <X size={15} />}
            </button>
          </li>
        ))}
      </ul>
      {err && <p className="text-[13px] text-red-warn" role="alert">{err}</p>}
      {adding ? (
        <AddPerson jobId={jobId} people={active} t={t} onDone={() => setAdding(false)} />
      ) : active.length > 0 && (
        <button type="button" onClick={() => setAdding(true)} data-testid="job-people-add"
                className="inline-flex items-center gap-1.5 min-h-[40px] text-[13px] font-semibold text-teal">
          <UserPlus size={15} aria-hidden="true" />{t('b5st_assign')}
        </button>
      )}
    </div>
  );
}

function AddPerson({ jobId, people, t, onDone }) {
  const [f, setF] = useState({ who: people.length === 1 ? people[0].id : '', task: '', day: '', from: '', to: '' });
  const [tasks, setTasks] = useState([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const set = (k) => (e) => { setErr(''); setF((x) => ({ ...x, [k]: e.target.value })); };

  /* The phases to choose from; a job without any has no such field. */
  useEffect(() => {
    let live = true;
    api.get(`/api/jobs/${jobId}/tasks`)
      .then((r) => { if (live) setTasks((r.data?.tasks || []).filter((x) => x.column_key !== 'done')); })
      .catch(() => {});
    return () => { live = false; };
  }, [jobId]);

  const save = async (e) => {
    e.preventDefault();
    const times = assignmentTimes(f.day, f.from, f.to);
    if (times.error) { setErr(t(times.error)); return; }
    setBusy(true);
    try {
      await api.post('/api/assignments', { job_id: jobId, staff_id: f.who, ...(f.task ? { task_id: f.task } : {}), ...times.body });
      assignmentsChanged();
      onDone();
    } catch (x) { setErr(formatError(x)); setBusy(false); }
  };

  const label = 'block text-[12px] font-semibold text-ink-muted mb-1';
  return (
    <form onSubmit={save} className="mt-2 grid gap-2 rounded-xl border border-sm-border bg-cream-soft p-3" data-testid="job-people-form">
      <label className="min-w-0"><span className={label}>{t('b5st_person')}</span>
        <select value={f.who} onChange={set('who')} required className="sm-select w-full" data-testid="job-people-who">
          <option value="">{t('b5st_choose')}</option>
          {people.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
      </label>
      {tasks.length > 0 && (
        <label className="min-w-0"><span className={label}>{t('b5st_phase')}</span>
          <select value={f.task} onChange={set('task')} className="sm-select w-full" data-testid="job-people-task">
            <option value="">{t('b5st_whole_job')}</option>
            {tasks.map((x) => <option key={x.id} value={x.id}>{x.title}</option>)}
          </select>
        </label>
      )}
      <div className="grid grid-cols-2 sm:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_minmax(0,1fr)] gap-2">
        <label className="min-w-0 col-span-2 sm:col-span-1"><span className={label}>{t('b5st_day')}</span>
          <input type="date" value={f.day} onChange={set('day')} className="sm-input w-full" data-testid="job-people-day" /></label>
        <label className="min-w-0"><span className={label}>{t('b5st_from')}</span>
          <input type="time" step={900} value={f.from} onChange={set('from')} className="sm-input w-full" data-testid="job-people-from" /></label>
        <label className="min-w-0"><span className={label}>{t('b5st_to')}</span>
          <input type="time" step={900} value={f.to} onChange={set('to')} className="sm-input w-full" data-testid="job-people-to" /></label>
      </div>
      <p className="text-[12px] leading-4 text-ink-muted">{t('b5st_day_help')}</p>
      {err && <p className="text-[13px] text-red-warn" role="alert" data-testid="job-people-form-error">{err}</p>}
      <div className="flex flex-wrap gap-2">
        <button type="submit" className="btn-primary" disabled={busy || !f.who} data-testid="job-people-save">
          {busy && <Loader2 size={14} className="animate-spin" aria-hidden="true" />}{t('b5st_assign')}
        </button>
        <button type="button" className="btn-ghost" onClick={onDone}>{t('cancel')}</button>
      </div>
    </form>
  );
}
