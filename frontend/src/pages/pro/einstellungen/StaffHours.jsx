import React, { useCallback, useEffect, useState } from 'react';
import { ChevronDown, ChevronLeft, ChevronRight, Download, Loader2 } from 'lucide-react';
import api from '../../../api/client';
import { downloadFile } from '../../../utils/downloadFile';
import { moneyLocale } from '../../../utils/money';
import { addDays, dayOf, hoursLabel, mondayOf, parseDay } from '../../../utils/staff';
import LoadError from '../../../components/LoadError';
import useBusy from '../../../hooks/useBusy';
import { showError } from '../../../utils/showError';
import HoursEntries from '../../../components/staff/HoursEntries';
import Person from '../../../components/staff/Person';
import { Tag } from '../arbeit/ui';
import { LINE, SetBox } from './ui';

/* Hours per person for one week, with the total and a CSV of the same week.
   Only finished entries count; a clock that runs is marked as such. A
   person opens to the single entries, to correct or delete them. */
export default function StaffHours({ t }) {
  const thisWeek = mondayOf(dayOf(new Date()));
  const [start, setStart] = useState(thisWeek);
  const [data, setData] = useState(null);
  const [err, setErr] = useState('');
  const [failed, setFailed] = useState(null);
  const [saving, once] = useBusy();
  const [shown, setShown] = useState(null);
  const end = addDays(start, 6);

  const load = useCallback((alive = () => true) => {
    setFailed(null);
    api.get('/api/staff/hours', { params: { start, end } })
      .then((r) => { if (alive()) setData(r.data); })
      .catch((e) => { if (alive()) { setData(null); setFailed(e); } });
  }, [start, end]);
  useEffect(() => {
    let live = true;
    setData(null);
    load(() => live);
    return () => { live = false; };
  }, [load]);

  const csv = () => once(async () => {
    setErr('');
    const e = await downloadFile(`/api/staff/hours.csv?start=${start}&end=${end}`, `Stunden-${start}-${end}.csv`);
    if (e) setErr(showError(e));
  });

  const loc = moneyLocale();
  const days = Array.from({ length: 7 }, (_, i) => addDays(start, i));
  const label = `${parseDay(start).toLocaleDateString(loc, { day: 'numeric', month: 'short' })} – ${
    parseDay(end).toLocaleDateString(loc, { day: 'numeric', month: 'short', year: 'numeric' })}`;
  const nav = 'btn-ghost !min-h-[40px] !px-2.5';

  return (
    <SetBox title={t('b5st_hours')} testid="staff-hours"
            right={data ? <b className="tabular-nums text-ink" data-testid="staff-hours-total">{t('b5st_total')} {hoursLabel(data.total_seconds)} h</b> : null}>
      <div className="flex items-center gap-2 flex-wrap mb-2">
        <button type="button" className={nav} onClick={() => setStart(addDays(start, -7))} aria-label={t('nav_prev_week')} data-testid="staff-hours-prev">
          <ChevronLeft size={16} aria-hidden="true" />
        </button>
        <span className="text-[13.5px] font-semibold text-ink" data-testid="staff-hours-week">{label}</span>
        <button type="button" className={nav} onClick={() => setStart(addDays(start, 7))} disabled={start >= thisWeek}
                aria-label={t('nav_next_week')} data-testid="staff-hours-next">
          <ChevronRight size={16} aria-hidden="true" />
        </button>
        <button type="button" className="btn-ghost !min-h-[40px] text-[13px] ml-auto" onClick={csv} disabled={saving || !data} data-testid="staff-hours-csv">
          {saving ? <Loader2 size={14} className="animate-spin" aria-hidden="true" /> : <Download size={14} aria-hidden="true" />}CSV
        </button>
      </div>
      {failed && <LoadError compact error={failed} onRetry={() => load()} />}
      {err && (
        <p className="text-[13px] text-red-warn mb-2" role="alert" data-testid="staff-hours-error">
          {err}
        </p>
      )}
      {!data && !failed && <Loader2 size={18} className="text-teal animate-spin" aria-label={t('loading')} />}
      {data && data.people.every((p) => !p.entries.length) && (
        <p className="text-[13.5px] text-ink-muted py-1" data-testid="staff-hours-empty">{t('b5st_hours_none')}</p>
      )}
      {data && data.people.filter((p) => p.entries.length > 0).map((p) => (
        <div key={p.id} className="py-2.5 border-b last:border-b-0" style={{ borderColor: LINE }} data-testid={`staff-hours-${p.id}`}>
          <p className="flex items-center gap-2 text-[14px]">
            <Person name={p.name} color={p.color} muted={!p.active} className="font-semibold" />
            {p.running && <Tag tone="now">{t('b5st_running')}</Tag>}
            <b className="ml-auto tabular-nums whitespace-nowrap">{hoursLabel(p.total_seconds)} h</b>
            <button type="button" onClick={() => setShown(shown === p.id ? null : p.id)} aria-expanded={shown === p.id}
                    aria-label={t('b5wo_entries_of', { name: p.name })} data-testid={`staff-hours-open-${p.id}`}
                    className="w-10 h-10 -my-1.5 flex-none grid place-items-center text-ink-soft">
              <ChevronDown size={18} className={shown === p.id ? 'rotate-180' : ''} aria-hidden="true" />
            </button>
          </p>
          <div className="grid grid-cols-7 gap-1 mt-1.5">
            {days.map((d) => (
              <span key={d} className="rounded-md bg-[#fcf6ea] text-center py-1 min-w-0">
                <small className="block text-[12px] leading-[14px] text-ink-muted">
                  {parseDay(d).toLocaleDateString(loc, { weekday: 'short' }).replace('.', '')}
                </small>
                <span className={`block text-[12px] leading-4 tabular-nums ${p.days[d] ? 'text-ink font-semibold' : 'text-ink-faint'}`}>
                  {p.days[d] ? hoursLabel(p.days[d]) : '–'}
                </span>
              </span>
            ))}
          </div>
          {shown === p.id && <HoursEntries t={t} entries={p.entries} onChanged={() => load()} />}
        </div>
      ))}
    </SetBox>
  );
}
