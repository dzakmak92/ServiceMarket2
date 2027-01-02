import React from 'react';
import { X, Inbox, FileText, ClipboardList, Receipt, Repeat, Wallet } from 'lucide-react';
import useSheetModal from '../../../hooks/useSheetModal';
import { LINE, SUNK } from '../arbeit/ui';

/* The pieces Kunden draws that Aufträge does not have: the one-line figure
   strip, the inline segment row of a table toolbar, a form dialog and the
   coloured event icons of the Kundenakte. Measures from the design
   (buero.html .vstrip, .seg, .tl). */

/** Four figures in one row, 60 px high, hairlines between. */
export function VStrip({ items, testid }) {
  return (
    <div className="flex items-stretch min-h-[60px] bg-paper rounded-xl overflow-hidden mb-3.5"
         style={{ border: `1px solid ${LINE}` }} data-testid={testid}>
      {items.map((f, i) => (
        <div key={f.key} data-testid={`${testid}-${f.key}`}
             className="flex-1 min-w-0 flex flex-col justify-center px-[18px] py-2"
             style={{ borderLeft: i ? `1px solid ${LINE}` : undefined }}>
          <span className="text-[12px] leading-4 font-semibold text-ink-muted truncate">{f.label}</span>
          <span className="flex items-baseline gap-2 min-w-0 mt-px">
            <b className={`font-headings font-bold text-[19px] leading-6 tabular-nums whitespace-nowrap ${
              f.tone === 'bad' ? 'text-[#ab3c4a]' : 'text-ink'}`}>{f.value}</b>
            {f.sub && <small className="text-[12px] leading-4 text-ink-muted truncate min-w-0">{f.sub}</small>}
          </span>
        </div>
      ))}
    </div>
  );
}

/** Segmented buttons, as wide as their words (the toolbar kind). */
export function Seg({ options, value, onChange, testid, small }) {
  return (
    <div className="inline-flex rounded-[10px] p-[3px] gap-[2px] max-w-full overflow-x-auto" role="tablist"
         style={{ background: SUNK }} data-testid={testid}>
      {options.map((o) => (
        <button key={o.key} type="button" role="tab" aria-selected={value === o.key}
                onClick={() => onChange(o.key)} data-testid={`${testid}-${o.key}`}
                className={`${small ? 'h-[30px] px-2.5' : 'h-[34px] px-3'} rounded-lg text-[13px] font-semibold inline-flex items-center gap-1.5 whitespace-nowrap transition-colors duration-ui ${
                  value === o.key ? 'bg-paper text-ink shadow-[0_1px_2px_rgba(26,58,82,.12)]' : 'text-ink-muted hover:text-ink'}`}>
          {o.label}
          {o.count != null && <span className="text-[12px] font-medium text-ink-muted tabular-nums">{o.count}</span>}
        </button>
      ))}
    </div>
  );
}

/**
 * A dialog over the page; Escape, back and a click beside it close it. With
 * `typed` or `dirty` it asks before typed data is lost; a button inside that
 * cancels gets the asking `close` by passing children as a function.
 */
export function Dialog({ title, sub, onClose, children, testid, t, wide, typed, dirty }) {
  const { panel, dialogProps, close } = useSheetModal(true, onClose, { typed, dirty });
  return (
    <div className="fixed inset-0 z-[90] grid place-items-center bg-[rgba(26,58,82,.28)] p-4 overflow-y-auto"
         onMouseDown={(e) => { if (e.target === e.currentTarget) close(); }}>
      <div ref={panel} {...dialogProps} aria-labelledby={`${testid}-h`} data-testid={testid}
           className={`w-full ${wide ? 'max-w-[620px]' : 'max-w-[440px]'} rounded-[14px] bg-paper shadow-xl p-5 my-6`}
           style={{ border: `1px solid ${LINE}` }}>
        <div className="flex items-start gap-2 mb-4">
          <div className="min-w-0 flex-1">
            <h2 id={`${testid}-h`} className="font-headings font-bold text-[19px] leading-snug text-ink">{title}</h2>
            {sub && <p className="text-[13px] text-ink-muted mt-0.5">{sub}</p>}
          </div>
          <button type="button" onClick={close} aria-label={t('ui_close')} data-testid={`${testid}-close`}
                  className="tap-44 w-8 h-8 grid place-items-center rounded-lg hover:bg-cream-soft text-ink-muted"><X size={16} /></button>
        </div>
        {typeof children === 'function' ? children(close) : children}
      </div>
    </div>
  );
}

/* The event icon of the Kundenakte, coloured by kind. */
const KIND = {
  anf: { I: Inbox, cls: 'bg-[#efe8f7] text-[#5a3e8a]' },
  ang: { I: FileText, cls: 'bg-[#d9e7eb] text-teal-deep' },
  auf: { I: ClipboardList, cls: 'bg-[#fbebcb] text-[#8a5a10]' },
  rg: { I: Receipt, cls: 'bg-[#e4efe0] text-[#3b6f32]' },
  rgb: { I: Receipt, cls: 'bg-[#f8e1e4] text-[#ab3c4a]' },
  pay: { I: Wallet, cls: 'bg-[#e4efe0] text-[#3b6f32]' },
  war: { I: Repeat, cls: 'bg-[#eceff2] text-[#3b4e5e]' },
};

export function KindIcon({ kind, size = 32 }) {
  const k = KIND[kind] || KIND.auf;
  return (
    <span aria-hidden="true" className={`grid place-items-center rounded-[9px] shrink-0 ${k.cls}`}
          style={{ width: size, height: size }}>
      <k.I size={16} />
    </span>
  );
}

/** A small outlined tag (the "Wartung" / "seit 2023" kind). */
export function OutlineTag({ children, testid, className = '' }) {
  return (
    <span data-testid={testid}
          className={`inline-flex items-center gap-1 h-[22px] px-2 rounded-md text-[12px] font-semibold whitespace-nowrap text-ink-muted ${className}`}
          style={{ boxShadow: 'inset 0 0 0 1px #9c8866' }}>
      {children}
    </span>
  );
}

/** A filled tag with an icon in front (the Kundenakte header). */
export function IconTag({ I, children, tone = 'neutral', testid }) {
  const cls = tone === 'info' ? 'bg-[#d9e7eb] text-teal-deep' : 'bg-[#f7ead2] text-ink';
  return (
    <span data-testid={testid}
          className={`inline-flex items-center gap-1 h-[22px] px-2 rounded-md text-[12px] font-semibold whitespace-nowrap ${cls}`}>
      {I && <I size={13} className="shrink-0" aria-hidden="true" />}{children}
    </span>
  );
}
