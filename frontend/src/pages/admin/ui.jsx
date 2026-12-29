import React from 'react';
import { Search, RotateCcw, Loader2 } from 'lucide-react';

/* The pieces the admin sections are built from, after the design's
   "acard" boxes (Admin-Einstellungen, screens 24–24d). Styling in admin.css,
   scoped to .rsa. */

/** Section head: title, one line under it, actions on the right. */
export function AdmHead({ title, sub, children, testid }) {
  return (
    <div className="adm-h" data-testid={testid}>
      <div className="min-w-0">
        <h2>{title}</h2>
        {sub && <p className="meta">{sub}</p>}
      </div>
      {children && <div className="ph-actions">{children}</div>}
    </div>
  );
}

/** A white card with a head line (title left, a note or control right). */
export function ACard({ title, note, right, children, className = '', testid, id }) {
  return (
    <section className={`acard ${className}`} data-testid={testid} id={id}>
      {(title || note || right) && (
        <div className="acard-h">
          <h3>{title}</h3>
          {note && <span className="meta">{note}</span>}
          {right}
        </div>
      )}
      {children}
    </section>
  );
}

/** One label/value row in a card. */
export function FRow({ label, hint, children, testid }) {
  return (
    <div className="frow" data-testid={testid}>
      <div className="fl"><b>{label}</b>{hint && <small>{hint}</small>}</div>
      <div className="fc">{children}</div>
    </div>
  );
}

const TONE = { ok: 't-ok', info: 't-info', warn: 't-progress', bad: 't-bad', muted: 't-muted', neutral: 't-neutral' };
export function ATag({ tone = 'neutral', children, testid }) {
  return <span className={`tag ${TONE[tone] || TONE.neutral}`} data-testid={testid}>{children}</span>;
}

/** Segmented filter. options: [{ value, label, count? }] */
export function Seg({ options, value, onChange, label, testid }) {
  return (
    <div className="seg" role="tablist" aria-label={label} data-testid={testid}>
      {options.map((o) => (
        <button key={o.value} type="button" role="tab" aria-selected={value === o.value}
                className={value === o.value ? 'on' : undefined} onClick={() => onChange(o.value)}
                data-testid={o.testid}>
          {o.label}
          {o.count !== undefined && o.count !== null && <span className="c">{o.count}</span>}
        </button>
      ))}
    </div>
  );
}

export function Loading({ label }) {
  return <div className="loadbox" role="status"><Loader2 size={16} className="animate-spin" />{label}</div>;
}

/**
 * The toolbar on top of a list card, in place of the old AdminFilterBar:
 * segmented filters, search, year, the total and a reset. Same props as the
 * old bar so the sections only swapped the component.
 */
export function AdmToolbar({
  filters = [], values = {}, onChange, search, showYear, yearValue, onYearChange,
  totalLabel, onReset, t,
}) {
  const now = new Date().getFullYear();
  const years = [0, 1, 2, 3, 4].map((i) => now - i);
  const active = (search?.value ? 1 : 0) + (yearValue ? 1 : 0)
    + Object.values(values).filter((v) => v && v !== 'all').length;
  return (
    <div className="acard-tb" data-testid="admin-filter-bar">
      {filters.map((f) => (
        <Seg key={f.key} label={f.label} value={values[f.key]} onChange={(v) => onChange(f.key, v)}
             options={f.options.map((o) => ({ ...o, testid: `admin-filter-${f.key}-${o.value}` }))} />
      ))}
      {search && (
        <label className="input search">
          <Search size={16} aria-hidden="true" />
          <input value={search.value || ''} onChange={(e) => search.onChange(e.target.value)}
                 placeholder={search.placeholder} aria-label={search.placeholder}
                 data-testid="admin-filter-search" />
        </label>
      )}
      {showYear && (
        <select className="input" value={yearValue || ''} aria-label={t('rsa_year')}
                onChange={(e) => onYearChange(e.target.value ? Number(e.target.value) : null)}
                data-testid="admin-filter-year">
          <option value="">{t('rsa_all_years')}</option>
          {years.map((y) => <option key={y} value={y}>{y}</option>)}
        </select>
      )}
      {active > 0 && onReset && (
        <button type="button" className="btn quiet sm" onClick={onReset} data-testid="admin-filter-reset">
          <RotateCcw size={14} />{t('rsa_reset')}
        </button>
      )}
      {totalLabel && <span className="meta total" data-testid="admin-filter-total">{totalLabel}</span>}
    </div>
  );
}
