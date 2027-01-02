import React from 'react';
import { moneyLocale } from '../../utils/money';

const hhmm = (d) => `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;

/** What an appointment shares its time with, one line each. `dates` names the
 *  day too, where the screen does not already say which day is meant. */
export default function ClashNote({ list, t, dates = false, className = '' }) {
  if (!list?.length) return null;
  return (
    <div data-testid="day-clash" role="status"
         className={`text-[0.75rem] text-red-text font-bold mt-1 leading-relaxed ${className}`}>
      {list.map((a) => (
        <p key={a.id}>
          {dates && `${a.start.toLocaleDateString(moneyLocale(), { weekday: 'short', day: 'numeric', month: 'short' })} · `}
          {t('day_clash_with', { title: a.title || a.job_number || '—', from: hhmm(a.start), to: hhmm(a.end) })}
        </p>
      ))}
    </div>
  );
}
