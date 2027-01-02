import React, { useMemo, useState, useEffect } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { isoWeek, keyOf } from '../../../utils/board';

/**
 * The small month on the left of the three-week board: KW numbers, today,
 * and the weeks the board is showing tinted. A tap on a day moves the board
 * to the week holding it.
 *
 * Paging the little month is its own state — looking ahead to February is
 * not a request to move the board there.
 */
export default function MiniMonth({ anchor, rangeStart, rangeDays = 21, onPick, t, lang }) {
  const [month, setMonth] = useState(() => new Date(anchor.getFullYear(), anchor.getMonth(), 1));
  useEffect(() => { setMonth(new Date(anchor.getFullYear(), anchor.getMonth(), 1)); },
    [anchor]);

  const weeks = useMemo(() => {
    const first = new Date(month);
    first.setDate(1 - ((first.getDay() + 6) % 7));
    const rows = [];
    for (let w = 0; w < 6; w += 1) {
      const row = Array.from({ length: 7 }, (_, i) => {
        const d = new Date(first); d.setDate(first.getDate() + w * 7 + i); return d;
      });
      if (w === 5 && row[0].getMonth() !== month.getMonth()) break;
      rows.push(row);
    }
    return rows;
  }, [month]);

  const from = keyOf(rangeStart);
  const end = new Date(rangeStart); end.setDate(end.getDate() + rangeDays - 1);
  const to = keyOf(end);
  const today = keyOf(new Date());
  const wd = useMemo(() => Array.from({ length: 7 }, (_, i) => new Date(2024, 0, 1 + i)
    .toLocaleDateString(lang, { weekday: 'narrow' })), [lang]);
  const step = (n) => setMonth((m) => new Date(m.getFullYear(), m.getMonth() + n, 1));

  return (
    <div className="k3-card k3-mini px-3 pt-2.5 pb-2" data-testid="k3-mini">
      <div className="flex items-center gap-1 mb-1">
        <b className="font-headings text-[14px] flex-1 truncate" data-testid="k3-mini-month">
          {month.toLocaleDateString(lang, { month: 'long', year: 'numeric' })}
        </b>
        <button type="button" className="k3-btn k3-ib tap-44 !h-7 !w-7" onClick={() => step(-1)}
                aria-label={t('job_cal_prev')}><ChevronLeft size={15} /></button>
        <button type="button" className="k3-btn k3-ib tap-44 !h-7 !w-7" onClick={() => step(1)}
                aria-label={t('job_cal_next')}><ChevronRight size={15} /></button>
      </div>
      <table>
        <thead>
          <tr>
            <th aria-label="KW">KW</th>
            {wd.map((x, i) => <th key={i}>{x}</th>)}
          </tr>
        </thead>
        <tbody>
          {weeks.map((row) => {
            const inRange = keyOf(row[6]) >= from && keyOf(row[0]) <= to;
            return (
              <tr key={keyOf(row[0])} className={inRange ? 'inr' : ''}>
                <td className="kw">{isoWeek(row[0])}</td>
                {row.map((d) => {
                  const k = keyOf(d);
                  const cls = [d.getMonth() !== month.getMonth() ? 'out' : '',
                    (d.getDay() === 0 || d.getDay() === 6) ? 'we' : '', k === today ? 'today' : ''].join(' ');
                  return (
                    <td key={k}>
                      <button type="button" className={cls} onClick={() => onPick(d)}
                              aria-label={d.toLocaleDateString(lang, { weekday: 'long', day: 'numeric', month: 'long' })}
                              aria-current={k === today ? 'date' : undefined}>
                        {d.getDate()}
                      </button>
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
