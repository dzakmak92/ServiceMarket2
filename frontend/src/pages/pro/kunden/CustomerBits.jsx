import React from 'react';
import { fmtEurBare } from '../../../utils/money';
import { initials } from './kundenLogic';

/* Parts of the Kundenakte that the desk and the phone page share. */

/** Paid turnover per year as small bars (kundenLogic.yearBars). */
export function YearBars({ bars }) {
  const max = Math.max(1, ...bars.map((b) => b.paid));
  return (
    <div className="flex items-end gap-2.5 h-[78px]">
      {bars.map((b, i) => (
        <div key={b.year} className="flex-1 max-w-[96px] flex flex-col items-center gap-1 text-[12px] leading-[14px] text-ink-muted">
          <b className="font-semibold text-ink tabular-nums">{b.paid ? fmtEurBare(b.paid) : '–'}</b>
          <i className="block w-full rounded-t" style={{
            height: Math.max(2, Math.round((b.paid / max) * 44)),
            background: i === bars.length - 1 ? '#2d6a7f' : '#c9d9df' }} />
          {b.year}
        </div>
      ))}
    </div>
  );
}

/** Who to ask for. */
export function MainContact({ c, t, className = '' }) {
  return (
    <div className={`flex gap-2.5 items-center ${className}`} data-testid="kakte-main-contact">
      <span className="w-9 h-9 rounded-full grid place-items-center bg-[#d9e7eb] text-teal-deep text-[13px] font-bold shrink-0">
        {initials(c.contact_person ? { name: c.contact_person } : c)}
      </span>
      <div className="min-w-0">
        <b className="block text-[14px] font-semibold text-ink truncate">{c.contact_person || c.name}</b>
        <span className="block text-[12.5px] text-ink-muted">{t('rsc_main_contact')}</span>
      </div>
    </div>
  );
}
