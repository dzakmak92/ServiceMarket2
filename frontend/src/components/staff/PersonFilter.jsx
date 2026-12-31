import React from 'react';

/* Calendar filter by person: everybody, one person, or what has nobody yet.
   Not drawn for a business without employees. */
export default function PersonFilter({ people, value, onChange, t }) {
  const list = (people || []).filter((p) => p.active);
  if (!list.length) return null;
  const chip = (id, label, color) => (
    <button key={id || 'all'} type="button" onClick={() => onChange(id)} aria-pressed={value === id}
            data-testid={`person-filter-${id || 'all'}`}
            className={`inline-flex items-center gap-1.5 min-h-[40px] px-3 rounded-full border text-[12.5px] font-semibold whitespace-nowrap flex-none
              ${value === id ? 'bg-teal text-paper border-teal' : 'bg-paper text-ink-soft border-sm-border'}`}>
      {color && <i className="w-2.5 h-2.5 rounded-full" style={{ background: color, boxShadow: '0 0 0 1.5px #fff' }} aria-hidden="true" />}
      {label}
    </button>
  );
  return (
    <div className="flex gap-1.5 overflow-x-auto pb-1 mb-2.5" role="group" aria-label={t('b5st_filter')} data-testid="person-filter">
      {chip('', t('b5st_everybody'))}
      {list.map((p) => chip(p.id, p.name, p.color))}
      {chip('none', t('b5st_nobody'))}
    </div>
  );
}
