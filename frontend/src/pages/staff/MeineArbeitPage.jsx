import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronRight, Loader2, Pencil, Trash2 } from 'lucide-react';
import api, { formatError } from '../../api/client';
import { useLang } from '../../contexts/LangContext';
import LoadFailed from '../../components/pro/LoadFailed';
import RunningClock from '../../components/staff/RunningClock';
import TimeForm from '../../components/staff/TimeForm';
import { jobAddress } from '../../utils/maps';
import { moneyLocale } from '../../utils/money';
import { clockOf, dayOf, hoursLabel, parseDay, placeOf } from '../../utils/staff';

const longDay = (day) => parseDay(day).toLocaleDateString(moneyLocale(), { weekday: 'long', day: 'numeric', month: 'long' });

/**
 * /meine-arbeit: where an employee starts. The running clock, the own
 * appointments by day, jobs without a date and the own hours of the last
 * days. Everything comes from /api/my-work, which knows no prices.
 */
export default function MeineArbeitPage() {
  const { t } = useLang();
  const [data, setData] = useState(null);
  const [time, setTime] = useState(null);
  const [failed, setFailed] = useState(false);
  const [timeErr, setTimeErr] = useState('');

  const loadPlan = useCallback(() => api.get('/api/my-work')
    .then((r) => { setData(r.data); setFailed(false); }).catch(() => setFailed(true)), []);
  const loadTime = useCallback(() => api.get('/api/my-work/time')
    .then((r) => { setTime(r.data); setTimeErr(''); }).catch((e) => setTimeErr(formatError(e))), []);
  const load = useCallback(() => { loadPlan(); loadTime(); }, [loadPlan, loadTime]);
  /* Also when the phone comes back out of the pocket: the plan may have changed. */
  useEffect(() => {
    load();
    const back = () => { if (document.visibilityState === 'visible') load(); };
    document.addEventListener('visibilitychange', back);
    return () => document.removeEventListener('visibilitychange', back);
  }, [load]);

  const days = [];
  (data?.appointments || []).forEach((a) => {
    const last = days[days.length - 1];
    if (last?.day === a.day) last.items.push(a); else days.push({ day: a.day, items: [a] });
  });
  if (data && days[0]?.day !== data.today) days.unshift({ day: data.today, items: [] });

  return (
    <div className="page-container max-w-2xl py-6 pb-28 md:pb-10" data-testid="my-work">
      <h1 className="font-headings font-bold text-ink text-2xl mb-4">{t('b5st_my_work')}</h1>
      {failed && <LoadFailed onRetry={load} t={t} />}
      {!data && !failed && (
        <p className="flex items-center gap-2 text-sm text-ink-muted py-6" data-testid="my-work-loading">
          <Loader2 size={16} className="animate-spin" aria-hidden="true" /> {t('loading')}
        </p>
      )}
      {data && (
        <>
          {data.running && <RunningClock running={data.running} t={t} onStopped={load} />}
          {days.map(({ day, items }) => (
            <section key={day} className="mt-5" data-testid={`my-day-${day}`}>
              <h2 className="text-[14px] font-bold text-ink-soft mb-2">
                {day === data.today && `${t('b5st_today')}, `}{longDay(day)}
              </h2>
              {items.length === 0 && (
                <p className="rounded-[12px] border border-sm-border bg-paper px-3.5 py-3 text-[13.5px] text-ink-muted" data-testid="my-today-empty">
                  {t('b5st_today_none')}
                </p>
              )}
              <ul className="m-0 p-0 list-none grid gap-2">
                {items.map((a) => <JobCard key={a.assignment_id} a={a} t={t} />)}
              </ul>
            </section>
          ))}
          {data.jobs.length > 0 && (
            <section className="mt-5" data-testid="my-open-jobs">
              <h2 className="text-[14px] font-bold text-ink-soft mb-2">{t('b5st_no_date')}</h2>
              <ul className="m-0 p-0 list-none grid gap-2">{data.jobs.map((a) => <JobCard key={a.id} a={a} t={t} undated />)}</ul>
            </section>
          )}
        </>
      )}
      <MyHours time={time} err={timeErr} t={t} onChanged={load} />
    </div>
  );
}

function when(a, t) {
  if (!a.starts_at) return t('b5st_all_day');
  const s = new Date(a.starts_at);
  const e = a.ends_at ? new Date(a.ends_at) : null;
  if (e && dayOf(s) !== dayOf(e)) {
    const d = (x) => x.toLocaleDateString(moneyLocale(), { day: 'numeric', month: 'short' });
    return `${d(s)} – ${d(e)}`;
  }
  return `${clockOf(s)}${e ? ` – ${clockOf(e)}` : ''}`;
}

function JobCard({ a, t, undated }) {
  return (
    <li>
      <Link to={`/meine-arbeit/${a.id}`} className="flex items-center gap-3 rounded-[12px] border border-sm-border bg-paper px-3.5 py-3 min-h-[60px]"
            data-testid={`my-job-${a.id}`}>
        <span className="min-w-0 flex-1">
          {!undated && <span className="block text-[13px] font-semibold text-teal tabular-nums">{when(a, t)}</span>}
          <span className="block text-[15px] font-semibold text-ink break-words">{a.title}</span>
          {a.task_title && <span className="block text-[13px] text-ink-soft break-words">{a.task_title}</span>}
          <span className="block text-[13px] text-ink-muted break-words">{[a.customer_name, jobAddress(placeOf(a))].filter(Boolean).join(' · ')}</span>
        </span>
        <ChevronRight size={18} className="text-ink-faint flex-none" aria-hidden="true" />
      </Link>
    </li>
  );
}

function MyHours({ time, err, t, onChanged }) {
  const [editing, setEditing] = useState(null);
  const [asking, setAsking] = useState(null);
  const [delErr, setDelErr] = useState('');
  if (!time && !err) return null;
  const remove = async (l) => {
    setDelErr('');
    try {
      await api.delete(`/api/my-work/time/${l.id}`);
      setAsking(null);
      onChanged();
    } catch (e) { setDelErr(formatError(e)); }
  };
  const icon = 'w-11 h-11 grid place-items-center text-ink-muted flex-none';
  return (
    <section className="mt-7" data-testid="my-hours">
      <h2 className="flex items-baseline justify-between gap-3 text-[14px] font-bold text-ink-soft mb-2">
        {t('b5st_my_hours', { n: time?.edit_days || 7 })}
        {time && <b className="tabular-nums text-ink" data-testid="my-hours-total">{hoursLabel(time.total_seconds)} h</b>}
      </h2>
      {err && (
        <p className="text-[13px] text-red-warn" role="alert">{err}{' '}
          <button type="button" className="underline font-semibold min-h-[40px]" onClick={onChanged}>{t('ui_retry')}</button></p>
      )}
      {delErr && <p className="text-[13px] text-red-warn" role="alert">{delErr}</p>}
      {time && time.entries.length === 0 && (
        <p className="text-[13.5px] text-ink-muted" data-testid="my-hours-empty">{t('b5st_my_hours_none')}</p>
      )}
      <ul className="m-0 p-0 list-none">
        {(time?.entries || []).map((l) => {
          const s = new Date(l.started_at);
          return (
            <li key={l.id} className="border-b border-sm-border py-1.5" data-testid={`my-entry-${l.id}`}>
              <div className="flex items-center gap-1">
                <span className="min-w-0 flex-1 text-[13px] leading-[18px]">
                  <span className="block text-ink font-semibold truncate">{l.title}</span>
                  <span className="block text-ink-muted tabular-nums">
                    {s.toLocaleDateString(moneyLocale(), { weekday: 'short', day: 'numeric', month: 'numeric' })}{' '}
                    {clockOf(s)} – {l.stopped_at ? clockOf(new Date(l.stopped_at)) : t('b5st_running')}
                  </span>
                  {l.note && <span className="block text-ink-soft break-words">{l.note}</span>}
                </span>
                {l.stopped_at && <b className="text-[13.5px] tabular-nums whitespace-nowrap">{hoursLabel(l.seconds)} h</b>}
                {l.editable && editing !== l.id && (
                  <>
                    <button type="button" className={icon} onClick={() => { setAsking(null); setEditing(l.id); }} aria-label={`${t('b5st_edit')}: ${l.title}`}
                            data-testid={`my-entry-edit-${l.id}`}><Pencil size={15} /></button>
                    <button type="button" className={icon} onClick={() => { setEditing(null); setAsking(l.id); }} aria-label={`${t('btn_delete')}: ${l.title}`}
                            data-testid={`my-entry-delete-${l.id}`}><Trash2 size={15} /></button>
                  </>
                )}
              </div>
              {asking === l.id && (
                <div className="flex flex-wrap items-center gap-2 pb-1">
                  <span className="text-[13px] text-ink">{t('b5st_entry_delete')}</span>
                  <button type="button" className="btn-primary !bg-red-warn" onClick={() => remove(l)} data-testid={`my-entry-delete-yes-${l.id}`}>{t('btn_delete')}</button>
                  <button type="button" className="btn-ghost" onClick={() => setAsking(null)}>{t('cancel')}</button>
                </div>
              )}
              {editing === l.id && (
                <div className="rounded-xl border border-sm-border bg-paper p-3 my-1">
                  <TimeForm entry={l} t={t} idPrefix={`edit-${l.id}`} onClose={() => setEditing(null)}
                            onSave={async (body) => { await api.patch(`/api/my-work/time/${l.id}`, body); setEditing(null); onChanged(); }} />
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
