import React, { useEffect, useState } from 'react';
import { Check } from 'lucide-react';

/* The small pieces Aufträge and Projekte share on the desktop: the 2×2
   figure block, the white boxes, status tags and the vertical step rail.
   Colours are the brand's (tailwind.config.js) plus the three hairline and
   wash tones the "Baustelle mit Akte" design draws its boxes with. */

export const LINE = '#e6d6b8';
export const SUNK = '#f7ead2';
export const TINT = '#d9e7eb';

/** True from 1024 px up: the width where list and Akte sit side by side.
 *  Below it the phone and tablet layouts stay as they were. */
export function useWide(query = '(min-width: 1024px)') {
  const get = () => (typeof window !== 'undefined' && window.matchMedia
    ? window.matchMedia(query).matches : false);
  const [wide, setWide] = useState(get);
  useEffect(() => {
    if (!window.matchMedia) return undefined;
    const m = window.matchMedia(query);
    const on = () => setWide(m.matches);
    on();
    m.addEventListener?.('change', on);
    return () => m.removeEventListener?.('change', on);
  }, [query]);
  return wide;
}

const TONES = {
  now: 'bg-amber text-on-amber',
  info: 'bg-[#d9e7eb] text-teal-deep',
  ok: 'bg-[#e4efe0] text-[#3b6f32]',
  warn: 'bg-[#fbebcb] text-[#8a5a10]',
  bad: 'bg-[#f8e1e4] text-[#ab3c4a]',
  muted: 'bg-[#f7ead2] text-ink-muted',
};

export function Tag({ tone = 'muted', children, className = '', testid }) {
  return (
    <span data-testid={testid}
          className={`inline-flex items-center h-[22px] px-2 rounded-md text-[12px] font-semibold whitespace-nowrap overflow-hidden ${TONES[tone] || TONES.muted} ${className}`}>
      <span className="truncate">{children}</span>
    </span>
  );
}

/** The figures at the top left: four cells, two by two, one hairline
    grid. `stacked`: the grey words under the amount, where the cell is narrow. */
export function FigGrid({ items, testid, stacked = false }) {
  return (
    <div className="grid grid-cols-2 grid-rows-2 bg-paper rounded-xl overflow-hidden min-h-[112px]"
         style={{ border: `1px solid ${LINE}` }} data-testid={testid}>
      {items.map((f, i) => (
        <div key={f.key} data-testid={`${testid}-${f.key}`}
             className={`flex flex-col gap-px py-2 min-w-0 ${stacked ? 'px-3' : 'justify-center px-[18px]'}`}
             style={{ borderLeft: i % 2 ? `1px solid ${LINE}` : undefined,
                      borderTop: i > 1 ? `1px solid ${LINE}` : undefined }}>
          <span className={`text-[12px] font-semibold text-ink-muted ${stacked ? 'break-words' : 'truncate'}`}>{f.label}</span>
          <span className={stacked ? 'block min-w-0' : 'flex items-baseline gap-2 min-w-0 whitespace-nowrap'}>
            <b className={`font-headings font-semibold text-[19px] leading-6 tabular-nums shrink-0 ${
              f.tone === 'bad' ? 'text-[#ab3c4a]' : f.tone === 'warn' ? 'text-[#8a5a10]' : f.tone === 'ok' ? 'text-[#3b6f32]' : 'text-ink'}`}>{f.value}</b>
            {f.sub && <span className={`text-[12px] min-w-0 ${stacked ? 'block leading-4' : 'truncate'} ${stacked && f.tone === 'bad' ? 'text-[#ab3c4a] font-semibold' : 'text-ink-muted'}`}>{f.sub}</span>}
          </span>
        </div>
      ))}
    </div>
  );
}

export function Box({ title, right, children, className = '', testid }) {
  return (
    <section className={`bg-paper rounded-xl p-4 min-w-0 ${className}`}
             style={{ border: `1px solid ${LINE}` }} data-testid={testid}>
      {(title || right) && (
        <h4 className="flex items-center justify-between gap-2 mb-3 text-[14px] font-semibold text-ink">
          <span className="flex items-center gap-2 min-w-0">{title}</span>
          {right && <span className="text-[12px] font-medium text-ink-muted shrink-0">{right}</span>}
        </h4>
      )}
      {children}
    </section>
  );
}

/** A key/value line; `sum` draws the double rule of a total. */
export function KV({ k, v, sum, muted, testid }) {
  return (
    <div data-testid={testid}
         className={`flex items-baseline justify-between gap-3 py-1.5 text-[13.5px] ${
           sum ? 'mt-1 pt-2 font-semibold text-ink' : muted ? 'text-ink-muted' : 'text-ink'}`}
         style={sum ? { borderTop: '2px solid #1a3a52' } : undefined}>
      <span className="min-w-0 truncate">{k}</span>
      <span className="tabular-nums whitespace-nowrap">{v}</span>
    </div>
  );
}

/**
 * The vertical rail of steps: done (green tick), now (amber), next (ring).
 * `steps`: [{ key, state, title, sub, date, extra }]
 */
export function StepRail({ steps, testid }) {
  return (
    <ol className="grid" data-testid={testid}>
      {steps.map((s, i) => {
        const last = i === steps.length - 1;
        return (
          <li key={s.key || i} data-state={s.state}
              className="relative grid grid-cols-[22px_minmax(0,1fr)_auto] gap-x-3 pb-3 last:pb-0">
            {!last && (
              <i aria-hidden="true" className="absolute left-[10px] top-[24px] bottom-0 w-[2px]"
                 style={{ background: s.state === 'done' ? '#4a8b3f' : LINE }} />
            )}
            <span aria-hidden="true"
                  className={`relative z-[1] w-[22px] h-[22px] rounded-full grid place-items-center ${
                    s.state === 'done' ? 'bg-green-pos text-paper'
                      : s.state === 'now' ? 'bg-amber' : 'bg-paper'}`}
                  style={s.state === 'now' ? { boxShadow: '0 0 0 4px #fbe0b4' }
                    : s.state === 'done' ? undefined : { border: '2px solid #9c8866' }}>
              {s.state === 'done' && <Check size={13} strokeWidth={3} />}
            </span>
            <span className="min-w-0">
              <b className={`block text-[14px] leading-5 font-semibold ${s.state === 'next' ? 'text-ink-muted' : 'text-ink'}`}>{s.title}</b>
              {s.sub && (
                <small className={`block text-[12.5px] leading-[17px] ${s.state === 'now' ? 'text-amber-text font-semibold' : 'text-ink-muted'}`}>
                  {s.sub}
                </small>
              )}
              {s.extra}
            </span>
            <span className={`text-[12.5px] leading-5 tabular-nums whitespace-nowrap ${s.state === 'now' ? 'font-semibold text-ink' : 'text-ink-muted'}`}>
              {s.date}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

/** A thin progress bar: green done part, amber running part. */
export function Bar({ done = 0, now = 0, className = '' }) {
  return (
    <div className={`h-[6px] rounded-full overflow-hidden flex ${className}`} style={{ background: SUNK }}
         role="presentation">
      <i className="block h-full bg-green-pos" style={{ width: `${Math.min(100, done)}%` }} />
      <i className="block h-full bg-amber" style={{ width: `${Math.min(100 - done, now)}%` }} />
    </div>
  );
}

/** The segmented chip row above a list (Aktuell / Verlauf …). */
export function Chips({ options, value, onChange, testid }) {
  return (
    <div className="grid rounded-[10px] p-[3px] gap-[3px]" role="tablist" data-testid={testid}
         style={{ background: SUNK, gridTemplateColumns: `repeat(${options.length}, minmax(0,1fr))` }}>
      {options.map((o) => (
        <button key={o.key} type="button" role="tab" aria-selected={value === o.key}
                onClick={() => onChange(o.key)} data-testid={`${testid}-${o.key}`}
                className={`tap-44 h-8 px-1 rounded-lg text-[13px] font-semibold flex items-center justify-center gap-1.5 min-w-0 whitespace-nowrap transition-colors duration-ui ${
                  value === o.key ? 'bg-paper text-ink shadow-sm' : 'text-ink-muted hover:text-ink'}`}>
          {o.label}
          {o.count != null && <span className="text-[12px] font-medium text-ink-muted tabular-nums">{o.count}</span>}
        </button>
      ))}
    </div>
  );
}

/** Group header inside a list: LÄUFT ······ 2 */
export function GroupHead({ label, right }) {
  return (
    <div className="flex items-center justify-between px-4 h-8 text-[12px] font-semibold uppercase tracking-[0.05em] text-ink-muted"
         style={{ background: '#fdf8ef', borderTop: `1px solid ${LINE}`, borderBottom: `1px solid ${LINE}` }}>
      <span>{label}</span>
      {right != null && <span className="normal-case tracking-normal font-medium">{right}</span>}
    </div>
  );
}

/** The dark "next step" card at the bottom of the right column. */
export function NextStep({ kicker, title, body, children, testid }) {
  return (
    <section className="rounded-xl p-4 bg-teal-deep text-cream grid gap-2" data-testid={testid}>
      {kicker && <span className="text-[12px] font-semibold text-teal-tint">{kicker}</span>}
      <b className="font-headings text-[18px] leading-6">{title}</b>
      {body && <p className="text-[13px] leading-[19px] text-cream/90">{body}</p>}
      {children && <div className="flex flex-wrap gap-2 mt-1">{children}</div>}
    </section>
  );
}

export function Btn({ as: As = 'button', primary, className = '', children, ...rest }) {
  return (
    <As {...rest}
        className={`tap-44 inline-flex items-center gap-2 h-10 px-4 rounded-[10px] text-[14px] font-semibold whitespace-nowrap transition-colors duration-ui ${
          primary ? 'bg-teal text-paper hover:bg-teal-deep' : 'bg-paper text-ink hover:bg-[#fcf6ea]'} ${className}`}
        style={primary ? undefined : { border: '1px solid #9c8866' }}>
      {children}
    </As>
  );
}
