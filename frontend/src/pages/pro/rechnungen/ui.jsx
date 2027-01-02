import React from 'react';
import { Check } from 'lucide-react';
import { LINE, SUNK } from '../arbeit/ui';

/* The pieces the Rechnungen list and the Rechnung-Akte draw with, as the
   "Baustelle mit Akte" design has them (buero.html #rechnungen, #rechnung):
   the value strip, the segmented filter, the dunning dots, the vertical
   steps with a red "late" state, the flow bar and the Kontoblatt rows.
   Tags, boxes, buttons and colours come from ../arbeit/ui. */

export const STRONG = '#9c8866';
export const BAD = '#ab3c4a';
export const BAD_FILL = '#c14655';
export const OK_FILL = '#4a8b3f';
export const ACTION = '#2d6a7f';

/** The thin strip of four or five figures under the page title. */
export function ValueStrip({ items, testid }) {
  return (
    <div className="flex items-stretch min-h-[60px] bg-paper rounded-xl overflow-hidden mb-3.5"
         style={{ border: `1px solid ${LINE}` }} data-testid={testid}>
      {items.map((f, i) => (
        <div key={f.key} data-testid={`${testid}-${f.key}`}
             className="flex-1 min-w-0 flex flex-col justify-center px-[18px] py-2"
             style={{ borderLeft: i ? `1px solid ${LINE}` : undefined }}>
          <span className="text-[12px] leading-4 font-semibold text-ink-muted truncate">{f.label}</span>
          <span className="flex flex-wrap items-baseline gap-x-2 min-w-0 mt-px">
            <b className={`font-headings font-bold text-[19px] leading-6 tracking-[-0.01em] tabular-nums whitespace-nowrap ${
              f.tone === 'bad' ? 'text-[#ab3c4a]' : f.tone === 'ok' ? 'text-[#3b6f32]' : 'text-ink'}`}>{f.value}</b>
            {f.sub && <small className="text-[12px] leading-4 font-medium text-ink-muted whitespace-nowrap">{f.sub}</small>}
          </span>
        </div>
      ))}
    </div>
  );
}

/** The segmented control: buttons as wide as their words, with counts. */
export function Seg({ options, value, onChange, testid, small }) {
  return (
    <div className="inline-flex rounded-[10px] p-[3px] gap-[2px] max-w-full overflow-x-auto" role="tablist"
         style={{ background: SUNK, scrollbarWidth: 'none' }} data-testid={testid}>
      {options.map((o) => {
        const on = value === o.key;
        return (
          <button key={o.key} type="button" role="tab" aria-selected={on}
                  onClick={() => onChange(o.key)} data-testid={`${testid}-${o.key}`}
                  className={`${small ? 'h-[30px] px-2.5' : 'h-[34px] px-3'} rounded-lg text-[13px] font-semibold inline-flex items-center gap-1.5 whitespace-nowrap transition-colors duration-ui ${
                    on ? 'bg-paper text-ink' : 'text-ink-muted hover:text-ink'}`}
                  style={on ? { boxShadow: '0 1px 2px rgba(26,58,82,.12)' } : undefined}>
            {o.label}
            {o.count != null && <span className={`text-[12px] tabular-nums ${on ? 'font-semibold' : 'font-medium'}`}>{o.count}</span>}
          </button>
        );
      })}
    </div>
  );
}

/** ●○○ Stufe 1 — reminders sent, the next one owed shown dashed. */
export function LevelDots({ sent, due, label, testid }) {
  return (
    <span className={`inline-flex items-center gap-1.5 text-[12px] leading-4 font-semibold ${due ? 'text-[#ab3c4a]' : 'text-ink-muted'}`}
          data-testid={testid}>
      <span className="inline-flex gap-[3px]" aria-hidden="true">
        {[0, 1, 2].map((i) => (
          <i key={i} className="block w-2 h-2 rounded-full"
             style={i < sent ? { background: BAD_FILL, border: `1.5px solid ${BAD_FILL}` }
               : i === sent && due ? { border: `1.5px dashed ${BAD_FILL}` }
                 : { border: `1.5px solid ${STRONG}` }} />
        ))}
      </span>
      {label}
    </span>
  );
}

/**
 * Vertical steps: done (green tick), now (teal ring), late (red ring),
 * next (plain ring, muted). `steps`: [{ key, state, title, sub, date, extra }].
 */
export function Steps({ steps, testid }) {
  return (
    <ol className="m-0 p-0 list-none" data-testid={testid}>
      {steps.map((s, i) => {
        const last = i === steps.length - 1;
        return (
          <li key={s.key || i} data-state={s.state}
              className={`relative grid grid-cols-[20px_minmax(0,1fr)_auto] gap-x-2.5 ${last ? '' : 'pb-[11px]'}`}>
            {!last && (
              <i aria-hidden="true" className="absolute left-[9px] top-5 -bottom-px w-[2px]"
                 style={{ background: s.state === 'done' ? OK_FILL : LINE }} />
            )}
            <span aria-hidden="true"
                  className="relative z-[1] w-5 h-5 rounded-full grid place-items-center text-paper"
                  style={s.state === 'done' ? { background: OK_FILL, border: `2px solid ${OK_FILL}` }
                    : s.state === 'now' ? { background: '#fff', border: `2px solid ${ACTION}`, boxShadow: '0 0 0 3px #d9e7eb' }
                      : s.state === 'late' ? { background: '#fff', border: `2px solid ${BAD_FILL}`, boxShadow: '0 0 0 3px #f8e1e4' }
                        : { background: '#fff', border: `2px solid ${STRONG}` }}>
              {s.state === 'done' && <Check size={12} strokeWidth={3} />}
              {(s.state === 'now' || s.state === 'late') && (
                <i className="block w-2 h-2 rounded-full" style={{ background: s.state === 'late' ? BAD_FILL : ACTION }} />
              )}
            </span>
            <span className={`min-w-0 ${s.state === 'next' ? 'text-ink-muted' : 'text-ink'}`}>
              <b className={`block text-[13.5px] leading-[18px] ${s.state === 'next' ? 'font-medium' : 'font-semibold'}`}>{s.title}</b>
              {s.sub && <small className="block text-[12px] leading-4 font-medium text-ink-muted">{s.sub}</small>}
              {s.extra}
            </span>
            <span className={`text-[12px] leading-[18px] tabular-nums whitespace-nowrap text-right ${
              s.state === 'now' || s.state === 'late' ? 'font-semibold text-ink' : 'font-medium text-ink-muted'}`}>
              {s.date}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

/** The horizontal chain across the top of the Akte. `st`: done | cur | late | ''. */
export function FlowBar({ steps, testid }) {
  return (
    <div className="bg-paper rounded-2xl px-5 pt-3.5 pb-3 mb-[18px]" style={{ border: `1px solid ${LINE}` }}
         data-testid={testid}>
      <ol className="flex m-0 p-0 list-none">
        {steps.map((s, i) => (
          <li key={s.key} data-state={s.st || 'todo'}
              className={`flex-1 min-w-0 flex flex-col items-center gap-1.5 relative text-center text-[12px] leading-4 ${
                s.st === 'cur' || s.st === 'late' ? 'text-ink font-bold' : 'text-ink-muted font-medium'}`}>
            {i > 0 && (
              <i aria-hidden="true" className="absolute top-[10px] right-1/2 w-full h-[2px]"
                 style={{ background: s.st ? OK_FILL : STRONG }} />
            )}
            <span aria-hidden="true" className="relative z-[1] w-[22px] h-[22px] rounded-full grid place-items-center text-paper"
                  style={s.st === 'done' ? { background: OK_FILL, border: `2px solid ${OK_FILL}` }
                    : s.st === 'late' ? { background: BAD_FILL, border: `2px solid ${BAD_FILL}` }
                      : s.st === 'cur' ? { background: '#fff', border: `2px solid ${ACTION}`, boxShadow: '0 0 0 4px #d9e7eb' }
                        : { background: '#fff', border: `2px solid ${STRONG}` }}>
              {s.st === 'done' && <Check size={13} strokeWidth={3} />}
              {s.st === 'cur' && <i className="block w-2 h-2 rounded-full" style={{ background: ACTION }} />}
            </span>
            <span className="truncate max-w-full">{s.label}</span>
            <small className="block text-xs font-medium text-ink-muted truncate max-w-full">{s.sub || '\u00a0'}</small>
          </li>
        ))}
      </ol>
    </div>
  );
}

/** One line of the Kontoblatt. kind: '' | 'sub' | 'tot'. */
export function KontoRow({ k, v, kind = '', testid }) {
  return (
    <div data-testid={testid}
         className={`flex justify-between gap-3 py-2 ${kind === 'sub' ? 'pl-3 text-[13px] text-ink-muted' : 'text-[14px] text-ink'} ${
           kind === 'tot' ? 'font-bold text-[16px] leading-[22px]' : ''}`}
         style={{ borderBottom: kind === 'tot' ? '3px double #1a3a52' : `1px solid ${LINE}` }}>
      <span className="min-w-0">{k}</span>
      <span className={`tabular-nums whitespace-nowrap ${kind === 'tot' ? 'font-headings text-[18px]' : ''}`}>{v}</span>
    </div>
  );
}

/** A section of the side panel: a hairline above, a small label row. */
export function Sect({ label, right, children, testid }) {
  return (
    <section className="pt-3" style={{ borderTop: `1px solid ${LINE}` }} data-testid={testid}>
      <div className="flex items-center justify-between gap-2 mb-2 text-[13px] font-semibold text-ink-muted">
        <span>{label}</span>
        {right}
      </div>
      {children}
    </section>
  );
}

/** Small outlined button, the design's "secondary". */
export function SBtn({ as: As = 'button', className = '', children, ...rest }) {
  return (
    <As {...rest}
        className={`inline-flex items-center justify-center gap-2 h-11 lg:h-10 px-4 rounded-[10px] text-[14px] font-semibold whitespace-nowrap bg-paper text-ink hover:bg-[#fcf6ea] disabled:opacity-50 transition-colors duration-ui ${className}`}
        style={{ border: `1px solid ${STRONG}` }}>
      {children}
    </As>
  );
}

/** Icon-only square button with a title. */
export function IconBtn({ label, children, className = '', ...rest }) {
  return (
    <button type="button" title={label} aria-label={label} {...rest}
            className={`inline-flex items-center justify-center w-11 h-11 lg:w-9 lg:h-9 rounded-[10px] bg-paper text-ink hover:bg-[#fcf6ea] disabled:opacity-50 ${className}`}
            style={{ border: `1px solid ${LINE}` }}>
      {children}
    </button>
  );
}
