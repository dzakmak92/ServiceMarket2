import React from 'react';

/* Small pieces of the Einstellungen boxes (design screen 21): the white box
   with its small grey heading, a labelled field and the switch. */

export const LINE = '#e6d6b8';

/** A white box. `title` is the small grey heading, `right` sits opposite it. */
export function SetBox({ title, right, children, className = '', testid, ...rest }) {
  return (
    <section className={`bg-paper rounded-2xl px-[18px] py-4 min-w-0 ${className}`}
             style={{ border: `1px solid ${LINE}` }} data-testid={testid} {...rest}>
      {(title || right) && (
        <h2 className="flex items-center justify-between gap-3 mb-3 text-[13px] leading-[18px] font-semibold text-ink-muted">
          <span className="flex items-center gap-2 min-w-0">{title}</span>
          {right && <span className="font-medium text-right shrink min-w-0">{right}</span>}
        </h2>
      )}
      {children}
    </section>
  );
}

/** A label over its control. `span` widens it across the grid ("full" = every column).
 *  `error` marks the control and says under it what is wrong, in place of `hint`. */
export function Field({ label, htmlFor, children, span, hint, error, className = '' }) {
  const spanCls = span === 'full' ? 'sm:col-span-2 lg:col-span-3' : span === 2 ? 'sm:col-span-2' : '';
  return (
    <div className={`flex flex-col gap-1 min-w-0 ${spanCls} ${className}`} data-error={error ? 'true' : undefined}>
      {label && (
        <label htmlFor={htmlFor} className="text-[12.5px] leading-4 font-semibold text-ink-muted flex items-center gap-1.5">
          {label}
        </label>
      )}
      {error && React.isValidElement(children)
        ? React.cloneElement(children, { 'aria-invalid': true, 'aria-describedby': `${htmlFor}-error` }) : children}
      {error ? <p id={`${htmlFor}-error`} role="alert" className="text-[12.5px] leading-[17px] text-red-warn">{error}</p> : hint}
    </div>
  );
}

/** The form grid: one column on phones, two on tablets, three on desktop. */
export function FormGrid({ children, cols = 3, className = '' }) {
  return (
    <div className={`grid grid-cols-1 sm:grid-cols-2 ${cols === 3 ? 'lg:grid-cols-3' : ''} gap-x-3.5 gap-y-3 ${className}`}>
      {children}
    </div>
  );
}

/** An on/off switch. */
export function Switch({ on, onClick, disabled, testid, label }) {
  return (
    <button type="button" role="switch" aria-checked={!!on} aria-label={label}
            data-testid={testid} onClick={onClick} disabled={disabled}
            className={`tap-44 relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition-colors
              ${on ? 'bg-teal' : 'bg-[#c9b896]'} ${disabled ? 'opacity-40 cursor-not-allowed' : ''}`}>
      <span className={`inline-block h-4 w-4 transform rounded-full bg-paper transition-transform ${on ? 'translate-x-6' : 'translate-x-1'}`} />
    </button>
  );
}

/** A row of a settings list: text left, control right, hairline between rows. */
export function SetRow({ title, desc, children }) {
  return (
    <div className="flex items-center justify-between gap-4 py-3 border-b last:border-b-0" style={{ borderColor: LINE }}>
      <div className="min-w-0">
        <p className="text-[14px] font-medium text-ink">{title}</p>
        {desc && <p className="text-[12.5px] leading-[17px] text-ink-muted mt-0.5">{desc}</p>}
      </div>
      {children}
    </div>
  );
}

/** Chip toggle used for languages and "Sonstiges". */
export function ChipToggle({ on, onClick, children, testid }) {
  return (
    <button type="button" onClick={onClick} aria-pressed={!!on} data-testid={testid}
            className={`tap-44 inline-flex items-center h-9 lg:h-8 px-3 rounded-[8px] text-[13px] font-semibold transition-colors
              ${on ? 'bg-[#d9e7eb] text-teal-deep' : 'bg-paper text-ink-soft hover:bg-[#f7ead2]'}`}
            style={{ border: `1px solid ${on ? '#9fc0cb' : LINE}` }}>
      {children}
    </button>
  );
}
