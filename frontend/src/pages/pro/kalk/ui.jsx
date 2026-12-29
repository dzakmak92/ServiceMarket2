import React from 'react';
import { Check, Lock } from 'lucide-react';
import { LINE, TINT } from '../arbeit/ui';

/* The Kalkulation screens' own small pieces ("Baustelle mit Akte" design,
   screens 05 and 06). Shared ones (Tag, Box, KV, Btn, Chips …) come from
   ../arbeit/ui; these are only drawn here. */

const OK = '#4a8b3f';
const STRONG = '#9c8866';
const ACTION = '#2d6a7f';

/** Four figures in one row, hairlines between (design: .strip). */
export function FigRow({ items, testid }) {
  return (
    <div className="grid bg-paper rounded-xl overflow-hidden"
         style={{ border: `1px solid ${LINE}`, gridTemplateColumns: `repeat(${items.length}, minmax(0,1fr))` }}
         data-testid={testid}>
      {items.map((f, i) => (
        <div key={f.key} data-testid={`${testid}-${f.key}`}
             className="flex flex-col justify-center gap-px px-[18px] py-2.5 min-w-0"
             style={{ borderLeft: i ? `1px solid ${LINE}` : undefined }}>
          <span className="flex items-center gap-1.5 text-[12px] font-semibold text-ink-muted truncate">
            {f.lock && <Lock size={12} aria-hidden="true" className="shrink-0" />}{f.label}
          </span>
          <span className="flex items-baseline gap-2 min-w-0 whitespace-nowrap">
            <b className="font-headings font-semibold text-[19px] leading-6 tabular-nums shrink-0 text-ink">{f.value}</b>
            {f.sub && <span className="text-[12px] text-ink-muted truncate min-w-0">{f.sub}</span>}
          </span>
        </div>
      ))}
    </div>
  );
}

/** Five little bars in a list row: done green, now teal, else a hairline. */
export function SegBar({ states }) {
  return (
    <span className="inline-flex gap-[3px] align-middle shrink-0" aria-hidden="true">
      {states.map((s, i) => (
        <i key={i} className="block w-4 h-[5px] rounded-[3px]"
           style={{ background: s === 'done' ? OK : s === 'cur' ? ACTION : s === 'late' ? '#c0505e' : LINE }} />
      ))}
    </span>
  );
}

/**
 * The horizontal chain (design: .chain): a dot per step on one line,
 * label and a small line under it. `steps`: [{ key, state, label, sub }]
 * with state done | cur | todo | none | late.
 */
export function Chain({ steps, testid }) {
  return (
    <ol className="flex list-none m-0 p-0" data-testid={testid}>
      {steps.map((s, i) => {
        const lit = s.state === 'done' || s.state === 'cur';
        return (
          <li key={s.key} data-state={s.state}
              className={`relative flex-1 min-w-0 flex flex-col items-center gap-1.5 text-center text-[12px] leading-4 ${
                s.state === 'cur' ? 'font-bold text-ink' : 'text-ink-muted'}`}>
            {i > 0 && (
              <i aria-hidden="true" className="absolute top-[10px] right-1/2 w-full h-[2px]"
                 style={{ background: lit ? OK : STRONG, opacity: s.state === 'none' ? 0.4 : 1 }} />
            )}
            <span aria-hidden="true"
                  className="relative z-[1] w-[22px] h-[22px] rounded-full grid place-items-center"
                  style={s.state === 'done' ? { background: OK, border: `2px solid ${OK}`, color: '#fff' }
                    : s.state === 'cur' ? { background: '#fff', border: `2px solid ${ACTION}`, boxShadow: `0 0 0 4px ${TINT}` }
                      : s.state === 'late' ? { background: '#c0505e', border: '2px solid #c0505e' }
                        : { background: '#fff', border: `2px ${s.state === 'none' ? 'dashed' : 'solid'} ${STRONG}` }}>
              {s.state === 'done' && <Check size={13} strokeWidth={3} />}
              {s.state === 'cur' && <i className="block w-2 h-2 rounded-full" style={{ background: ACTION }} />}
            </span>
            <span className="min-w-0 max-w-full px-1">
              <span className="block truncate">{s.label}</span>
              {s.sub && <small className="block truncate font-medium text-[11.5px] text-ink-muted">{s.sub}</small>}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

/**
 * The strip of steps above the editor (design: .kstrip): one cell per step,
 * a coloured rule on top, "erledigt / jetzt / als Nächstes" over the name.
 * `steps`: [{ key, state: done|now|next|opt, kicker, label, sub }]
 */
export function StepStrip({ steps, testid }) {
  return (
    <div className="grid bg-paper rounded-xl overflow-hidden"
         style={{ border: `1px solid ${LINE}`, gridTemplateColumns: `repeat(${steps.length}, minmax(0,1fr))` }}
         data-testid={testid}>
      {steps.map((s, i) => (
        <div key={s.key} data-state={s.state}
             className="relative min-w-0 px-3 pt-[9px] pb-2"
             style={{ borderLeft: i ? `1px solid ${LINE}` : undefined,
                      background: s.state === 'now' ? TINT : undefined }}>
          <i aria-hidden="true" className="absolute left-0 right-0 top-0 h-[3px]"
             style={{ background: s.state === 'done' ? OK : s.state === 'now' ? ACTION
               : s.state === 'opt' ? `repeating-linear-gradient(90deg, ${LINE} 0 6px, transparent 6px 10px)` : LINE }} />
          <small className="block text-[11px] leading-[15px] font-semibold text-ink-muted whitespace-nowrap truncate">
            {s.kicker}
          </small>
          <b className="block text-[13.5px] leading-[18px] font-semibold text-ink truncate">{s.label}</b>
          <span className="block text-[11.5px] leading-[15px] text-ink-muted truncate">{s.sub || '–'}</span>
        </div>
      ))}
    </div>
  );
}

/** White panel with the design's hairline (catalog, positions, price). */
export function Panel({ children, className = '', testid, style }) {
  return (
    <section className={`bg-paper rounded-xl min-w-0 ${className}`}
             style={{ border: `1px solid ${LINE}`, ...style }} data-testid={testid}>
      {children}
    </section>
  );
}
