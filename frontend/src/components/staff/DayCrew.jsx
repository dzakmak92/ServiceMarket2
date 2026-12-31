import React from 'react';
import { Link } from 'react-router-dom';
import { clockOf, dayCrew } from '../../utils/staff';
import Person from './Person';

/* Who works where on one day, under the week grid and the day rail. It also
   shows what the grid cannot: somebody put on a job for a day on which the
   job itself has no appointment. */
export default function DayCrew({ assignments, day, person, t }) {
  const rows = person === 'none' ? [] : dayCrew(assignments, day, person);
  if (!rows.length) return null;
  return (
    <section className="rounded-[12px] border border-sm-border bg-paper px-3 py-2 mt-3" data-testid="day-crew">
      <h2 className="text-[12.5px] font-bold text-ink-muted">{t('b5st_crew')}</h2>
      <ul className="m-0 p-0 list-none">
        {rows.map((a) => (
          <li key={a.id}>
            <Link to={`/projects/${a.job_id}`} className="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)_auto] items-center gap-2 min-h-[44px] text-[13px]"
                  data-testid={`day-crew-${a.id}`}>
              <Person name={a.staff_name} color={a.color} muted={!a.staff_active} className="font-semibold" />
              <span className="truncate text-ink-soft">{[a.job_title, a.task_title].filter(Boolean).join(' · ')}</span>
              <span className="tabular-nums text-[12.5px] text-ink-muted whitespace-nowrap">
                {a.from ? `${clockOf(new Date(a.from))}${a.to ? `–${clockOf(new Date(a.to))}` : ''}` : t('b5st_all_day')}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** The names on one appointment. */
export function CrewNames({ crew, className = '' }) {
  if (!crew.length) return null;
  return (
    <span className={`flex flex-wrap gap-x-2.5 gap-y-0.5 ${className}`} data-testid="appt-crew">
      {crew.map((p) => <Person key={p.id} name={p.name} color={p.color} className="font-semibold text-[0.6875rem]" />)}
    </span>
  );
}
