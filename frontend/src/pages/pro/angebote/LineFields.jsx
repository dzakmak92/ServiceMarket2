import React from 'react';
import { GitBranch, Trash2 } from 'lucide-react';
import NumberField from '../../../components/NumberField';

/**
 * The fields of the one line under the pen: description, quantity, unit,
 * unit price, line discount, waste, and the optional / Bedarfsposition /
 * geschätzt switches, "Als Alternative" and remove. Moved out of
 * QuoteEditorPage unchanged so the phone list and the desk document use the
 * same fields; every change goes through the page's handlers.
 */
export default function LineFields({ l, i, t, setLine, addAlternative, removeLine, canRemove, regie }) {
  return (
    /* The fields sit on a tint of the brand teal so it is
       visible at a glance which parts of the row are the
       editable ones — the amount and the sentence above
       are computed, these five are typed. */
    <div className="px-3.5 pb-3.5 pt-1 space-y-2.5"
         data-testid={`quote-editor-fields-${i}`}>
      <label className="block">
        <span className="block text-[10px] font-extrabold uppercase
                         tracking-[.1em] text-ink-muted mb-1">
          {t('description')}
        </span>
        <input className="input text-sm w-full bg-teal/[.06] border-teal/25"
               value={l.description || ''}
               onChange={(e) => setLine(i, 'description', e.target.value)} />
      </label>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
        <label className="block">
          <span className="block text-[10px] font-extrabold uppercase
                           tracking-[.1em] text-ink-muted mb-1">{t('qty')}</span>
          <NumberField className="input text-sm w-full bg-teal/[.06] border-teal/25"
                       min={0} value={l.qty}
                       onChange={(v) => setLine(i, 'qty', v ?? '')} />
        </label>
        <label className="block">
          <span className="block text-[10px] font-extrabold uppercase
                           tracking-[.1em] text-ink-muted mb-1">{t('unit')}</span>
          <input className="input text-sm w-full bg-teal/[.06] border-teal/25"
                 value={l.unit || ''}
                 onChange={(e) => setLine(i, 'unit', e.target.value)} />
        </label>
        <label className="block">
          <span className="block text-[10px] font-extrabold uppercase
                           tracking-[.1em] text-ink-muted mb-1">
            {t('unit_price')}
          </span>
          <NumberField className="input text-sm w-full bg-teal/[.06] border-teal/25"
                       min={0} value={l.unit_price}
                       onChange={(v) => setLine(i, 'unit_price', v ?? '')} />
        </label>
        {/* The line discount had no control anywhere in the
            app before it had one here: it was in the blank
            line, in the preview arithmetic and in the save
            payload, so a quote could carry one and the pro
            could neither see why the figures did not
            multiply out nor remove it. */}
        <label className="block">
          <span className="block text-[10px] font-extrabold uppercase
                           tracking-[.1em] text-ink-muted mb-1">
            {t('line_discount_short')}
          </span>
          <NumberField className="input text-sm w-full bg-teal/[.06] border-teal/25"
                       min={0} max={100} title={t('line_discount')}
                       value={l.discount_pct}
                       data-testid={`quote-line-discount-${i}`}
                       onChange={(v) => setLine(i, 'discount_pct', v ?? '')} />
        </label>
      </div>
      {/* Verschnitt: 0.10 = 10 % extra material ordered.
          Below the four, because it is the one of the five
          that only some trades ever touch. */}
      <label className="block sm:w-1/4">
        <span className="block text-[10px] font-extrabold uppercase
                         tracking-[.1em] text-ink-muted mb-1">
          {t('waste_short')}
        </span>
        <NumberField className="input text-sm w-full bg-teal/[.06] border-teal/25"
                     min={0} max={1} title={t('waste_factor')}
                     value={l.waste_factor}
                     onChange={(v) => setLine(i, 'waste_factor', v ?? '')} />
      </label>
      <div className="flex flex-wrap items-center justify-between gap-3 pt-0.5">
        <label className="flex items-center gap-2 text-xs text-ink-muted">
          <input type="checkbox" checked={!!l.is_optional}
                 disabled={!!l.alt_group}
                 data-testid={`quote-editor-optional-toggle-${i}`}
                 onChange={(e) => setLine(i, 'is_optional', e.target.checked)} />
          {t('quote_line_optional')}
        </label>
        <label className="flex items-center gap-2 text-xs text-ink-muted">
          <input type="checkbox" checked={!!l.contingent}
                 disabled={!!l.alt_group}
                 data-testid={`quote-editor-contingent-toggle-${i}`}
                 onChange={(e) => setLine(i, 'contingent', e.target.checked)} />
          {t('quote_line_contingent')}
        </label>
        {regie && (
          <label className="flex items-center gap-2 text-xs text-ink-muted">
            <input type="checkbox" checked={!!l.estimated}
                   data-testid={`quote-editor-estimated-toggle-${i}`}
                   onChange={(e) => setLine(i, 'estimated', e.target.checked)} />
            {t('quote_line_estimated')}
          </label>
        )}
        {!l.is_optional && !l.contingent && (
          <button type="button"
                  className="text-xs font-semibold text-teal flex items-center gap-1"
                  data-testid={`quote-editor-alt-add-${i}`}
                  onClick={() => addAlternative(i)}>
            <GitBranch size={13} />{t('quote_line_alt_add')}
          </button>
        )}
        {canRemove && (
          <button type="button"
                  className="text-xs font-semibold text-ink-muted
                             hover:text-red-text flex items-center gap-1"
                  data-testid={`quote-editor-remove-${i}`}
                  onClick={() => removeLine(i)}>
            <Trash2 size={13} />{t('remove')}
          </button>
        )}
      </div>
    </div>
  );
}
