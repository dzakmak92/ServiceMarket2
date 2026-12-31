import React, { useEffect, useRef } from 'react';
import { Check, Sparkles, Trash2, X } from 'lucide-react';
import { Tag } from '../../../pages/pro/arbeit/ui';
import { AiNotes } from './AiQuoteButton';

/**
 * Above the positions: every position the AI proposed and nobody confirmed
 * yet, with its quantity (editable) and where it came from, then what is
 * missing. The quote button stays locked until the list is empty.
 *
 * `rows`: [{ id, label, unit, qty, needsQty, ready, reason }]
 */
export default function AiQuotePanel({ t, rows, info, onQty, onConfirm, onRemove, onClose }) {
  /* On a phone the panel starts below the trade wheel: bring open proposals
     into view when the calculation opens. On the desktop it is in view. */
  const box = useRef(null);
  const open = rows.length > 0;
  useEffect(() => {
    if (!open || !box.current) return;
    if (box.current.getBoundingClientRect().top > window.innerHeight / 2) box.current.scrollIntoView({ block: 'start' });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const questions = info?.questions || [];
  const notes = info?.notes || [];
  if (!rows.length && !questions.length && !notes.length) return null;
  return (
    <section ref={box} className="mb-4 scroll-mt-28 rounded-[14px] border border-amber/60 bg-amber/[.08] p-3" data-testid="ai-panel" aria-label={t('b5ai_panel_title')}>
      <div className="flex items-start gap-2">
        <Sparkles size={16} className="mt-0.5 shrink-0 text-amber-text" aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <p className="text-[14px] font-bold text-ink">{t('b5ai_panel_title')}</p>
          <p className="text-[12.5px] text-ink-muted" role="status" data-testid="ai-panel-state">
            {rows.length ? t(rows.length === 1 ? 'b5ai_open_one' : 'b5ai_open_n', { n: rows.length }) : t('b5ai_all_ok')}
          </p>
        </div>
        {!rows.length && (
          <button type="button" onClick={onClose} aria-label={t('ui_close')} data-testid="ai-panel-close"
                  className="w-11 h-11 -mr-2 -mt-2 shrink-0 grid place-items-center text-ink-muted"><X size={16} /></button>
        )}
      </div>
      {rows.length > 0 && (
        <ul className="mt-2 grid gap-2">
          {rows.map((r) => (
            <li key={r.id} className="rounded-xl border border-sm-border bg-paper p-2.5" data-testid={`ai-line-${r.id}`}>
              <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                <span className="text-[13.5px] font-semibold text-ink min-w-0 break-words">{r.label}</span>
                <Tag tone="warn">{t('b5ai_mark')}</Tag>
              </div>
              {r.reason && <p className="mt-0.5 text-[12.5px] text-ink-muted break-words">{t('b5ai_reason', { r: r.reason })}</p>}
              <div className="mt-2 flex flex-wrap items-center gap-2">
                {r.needsQty && (
                  <label className="inline-flex items-center gap-1.5 text-[12.5px] font-semibold text-ink-muted">
                    {t('rsk_col_qty')}
                    <input type="text" inputMode="decimal" value={r.qty} onChange={(e) => onQty(r.id, e.target.value)}
                           data-testid={`ai-qty-${r.id}`}
                           className={`w-[84px] h-10 rounded-lg border bg-paper px-2 text-right text-[16px] text-ink tabular-nums ${
                             r.ready ? 'border-sm-border' : 'border-amber-text'}`} />
                    <span className="text-ink">{r.unit}</span>
                  </label>
                )}
                {!r.ready && <span className="text-[12px] font-semibold text-amber-text">{t('b5ai_qty_missing')}</span>}
                <span className="ml-auto flex gap-1.5">
                  <button type="button" onClick={() => onRemove(r.id)} aria-label={t('b5ai_remove_line', { l: r.label })}
                          data-testid={`ai-remove-${r.id}`}
                          className="h-10 w-10 grid place-items-center rounded-lg border border-sm-border bg-paper text-ink-muted">
                    <Trash2 size={15} aria-hidden="true" />
                  </button>
                  <button type="button" onClick={() => onConfirm(r.id)} disabled={!r.ready} data-testid={`ai-ok-${r.id}`}
                          className="h-10 px-3 inline-flex items-center gap-1.5 rounded-lg bg-teal text-paper text-[13px] font-bold disabled:opacity-40">
                    <Check size={15} aria-hidden="true" />{t('b5ai_ok')}
                  </button>
                </span>
              </div>
            </li>
          ))}
        </ul>
      )}
      <AiNotes t={t} questions={questions} notes={notes} />
    </section>
  );
}
