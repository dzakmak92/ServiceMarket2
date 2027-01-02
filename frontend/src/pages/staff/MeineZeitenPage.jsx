import React, { useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import { ChevronLeft, ChevronRight, CloudOff, Pencil, Plus, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import { formatError } from '../../api/client';
import { useLang } from '../../contexts/LangContext';
import useBusy from '../../hooks/useBusy';
import Stale from '../../components/staff/Stale';
import TimeForm from '../../components/staff/TimeForm';
import { byDay, jobsToPick } from '../../offline/myWorkLogic';
import { thisMonday, useMyWeek } from '../../offline/useMyWork';
import { moneyLocale } from '../../utils/money';
import { addDays, clockOf, hoursLabel, parseDay } from '../../utils/staff';

const short = (day, opts) => parseDay(day).toLocaleDateString(moneyLocale(), { day: 'numeric', month: 'short', ...opts });

/**
 * /meine-arbeit/zeiten: the own hours by week, with a sum per day and for the
 * week. An entry can be added and corrected for the last seven days; the
 * server says which (`editable`). Office and owner see the same hours.
 */
export default function MeineZeitenPage() {
  const { t } = useLang();
  const { plan, actions } = useOutletContext();
  const now = thisMonday();
  const [monday, setMonday] = useState(now);
  const week = useMyWeek(monday);
  const [adding, setAdding] = useState(false);
  const { data } = week;
  const days = byDay(data?.entries);
  const nav = 'w-14 h-14 flex-none rounded-[14px] border-2 border-sm-border bg-paper grid place-items-center text-ink disabled:opacity-35';
  const saved = (r) => { if (r.queued) toast.info(t('b5wo_kept')); else toast.success(t('b5st_saved')); };

  return (
    <div className="page-container max-w-2xl py-5" data-testid="my-times">
      <h1 className="font-headings font-bold text-ink text-[26px] leading-8 mb-3">{t('b5wo_times')}</h1>
      <div className="flex items-center gap-2">
        <button type="button" className={nav} onClick={() => setMonday(addDays(monday, -7))} aria-label={t('b5wo_prev_week')} data-testid="my-week-prev"><ChevronLeft size={24} /></button>
        <p className="flex-1 min-w-0 text-center" aria-live="polite">
          <span className="block text-[14px] text-ink-soft" data-testid="my-week-range">
            {monday === now ? `${t('b5wo_this_week')}, ` : ''}{short(monday)} – {short(addDays(monday, 6), monday === now ? {} : { year: 'numeric' })}
          </span>
          <b className="block text-[26px] leading-8 text-ink tabular-nums" data-testid="my-week-total">{data ? `${hoursLabel(data.total_seconds)} h` : '–'}</b>
        </p>
        <button type="button" className={nav} disabled={monday >= now} onClick={() => setMonday(addDays(monday, 7))} aria-label={t('b5wo_next_week')} data-testid="my-week-next"><ChevronRight size={24} /></button>
      </div>

      {adding ? (
        <Add plan={plan.data} week={data} actions={actions} t={t} onClose={() => setAdding(false)}
             onSaved={(r) => { setAdding(false); saved(r); }} />
      ) : (
        <button type="button" onClick={() => setAdding(true)} data-testid="my-times-add"
                className="btn-secondary w-full mt-3 !min-h-[56px] !text-[16px] !font-bold"><Plus size={19} aria-hidden="true" />{t('b5st_add_time')}</button>
      )}

      <Stale res={week} t={t} never={t('b5wo_week_never')} testid="my-times" />
      {data && days.length === 0 && (
        <p className="rounded-[14px] border border-sm-border bg-paper px-4 py-4 mt-4 text-[15px] text-ink-soft" data-testid="my-times-empty">{t('b5wo_week_none')}</p>
      )}
      {days.map((d) => (
        <section key={d.day} className="mt-5" data-testid={`my-times-${d.day}`}>
          <h2 className="flex items-baseline justify-between gap-3 text-[16px] font-bold text-ink mb-1.5">
            <span>{short(d.day, { weekday: 'long' })}</span><span className="tabular-nums">{hoursLabel(d.seconds)} h</span>
          </h2>
          <ul className="m-0 p-0 list-none rounded-[14px] border border-sm-border bg-paper divide-y divide-sm-border">
            {d.entries.map((l) => <Entry key={l.id} l={l} actions={actions} t={t} onSaved={saved} />)}
          </ul>
        </section>
      ))}
      {data && <p className="text-[14px] text-ink-soft mt-4">{t('b5wo_edit_rule', { n: data.edit_days || 7 })}</p>}
    </div>
  );
}

function Entry({ l, actions, t, onSaved }) {
  const [mode, setMode] = useState(null);          // 'edit' | 'ask'
  const [err, setErr] = useState('');
  const icon = 'w-[52px] h-[52px] flex-none grid place-items-center text-ink-soft';
  const [busy, once] = useBusy();
  const remove = () => once(async () => {
    setErr('');
    try { onSaved(await actions.deleteTime(l)); } catch (e) { setErr(formatError(e)); }
  });
  return (
    <li className="px-3.5 py-2" data-testid={`my-entry-${l.id}`}>
      <div className="flex items-center gap-1">
        <span className="min-w-0 flex-1">
          <span className="block text-[16px] font-bold text-ink break-words">{l.title}</span>
          <span className="block text-[15px] text-ink-soft tabular-nums">
            {clockOf(new Date(l.started_at))} – {l.stopped_at ? clockOf(new Date(l.stopped_at)) : t('b5st_running')}
            {l.stopped_at && <b className="text-ink"> · {hoursLabel(l.seconds)} h</b>}
          </span>
          {l.note && <span className="block text-[15px] text-ink break-words">{l.note}</span>}
          {l.waiting && (
            <span className="flex items-center gap-1 text-[13px] font-semibold text-amber-text" data-testid="my-waits">
              <CloudOff size={13} aria-hidden="true" />{t('b5wo_waits')}</span>
          )}
        </span>
        {l.editable && mode !== 'edit' && (
          <>
            <button type="button" className={icon} onClick={() => setMode('edit')} aria-label={`${t('b5st_edit')}: ${l.title}`} data-testid={`my-entry-edit-${l.id}`}><Pencil size={20} /></button>
            <button type="button" className={icon} onClick={() => setMode('ask')} aria-label={`${t('btn_delete')}: ${l.title}`} data-testid={`my-entry-delete-${l.id}`}><Trash2 size={20} /></button>
          </>
        )}
      </div>
      {mode === 'ask' && (
        <div className="pb-1.5">
          <p className="text-[15px] text-ink mb-2">{t('b5st_entry_delete')}</p>
          <div className="flex gap-2">
            <button type="button" className="btn-primary flex-1 !min-h-[52px] !bg-red-warn" disabled={busy} onClick={remove} data-testid={`my-entry-delete-yes-${l.id}`}>{t('btn_delete')}</button>
            <button type="button" className="btn-ghost flex-1 !min-h-[52px]" onClick={() => setMode(null)}>{t('cancel')}</button>
          </div>
        </div>
      )}
      {mode === 'edit' && (
        <div className="py-2">
          <TimeForm entry={l} t={t} idPrefix={`edit-${l.id}`} onClose={() => setMode(null)}
                    onSave={async (body) => { const r = await actions.editTime(l, body); setMode(null); onSaved(r); }} />
        </div>
      )}
      {err && <p className="text-[14px] text-red-text" role="alert">{err}</p>}
    </li>
  );
}

function Add({ plan, week, actions, t, onClose, onSaved }) {
  const jobs = jobsToPick(plan, week);
  const [id, setId] = useState(jobs.length === 1 ? jobs[0].id : '');
  const job = jobs.find((j) => j.id === id);
  return (
    <section className="rounded-[16px] border border-sm-border bg-paper p-4 mt-3" data-testid="my-times-form">
      <h2 className="text-[17px] font-bold text-ink mb-2">{t('b5st_add_time')}</h2>
      {jobs.length === 0 ? (
        <p className="text-[15px] text-ink-soft">{t('b5wo_no_jobs')}</p>
      ) : (
        <label className="block mb-3">
          <span className="block text-[13.5px] font-semibold text-ink-soft mb-1">{t('b5wo_job')}</span>
          <select value={id} onChange={(e) => setId(e.target.value)} className="sm-input w-full !h-14 !text-[16px]" data-testid="my-times-job">
            <option value="">{t('b5st_choose')}</option>
            {jobs.map((j) => <option key={j.id} value={j.id}>{j.title}</option>)}
          </select>
        </label>
      )}
      {job && (
        <TimeForm t={t} onClose={onClose} onSave={async (body) => onSaved(await actions.addTime(job, body))} />
      )}
      {!job && <button type="button" className="btn-ghost !min-h-[52px]" onClick={onClose}>{t('cancel')}</button>}
    </section>
  );
}
