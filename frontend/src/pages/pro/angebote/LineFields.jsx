import React, { useState } from 'react';
import { GitBranch, Trash2 } from 'lucide-react';
import NumberField from '../../../components/NumberField';
import { fmtUnit } from '../../../utils/money';
import { wasteFactor, wastePct } from './angeboteLogic';

/**
 * The fields of the one line under the pen: description, quantity, unit,
 * unit price, line discount, waste, and the optional / Bedarfsposition /
 * geschätzt switches, "Als Alternative" and remove. Moved out of
 * QuoteEditorPage unchanged so the phone list and the desk document use the
 * same fields; every change goes through the page's handlers.
 */
export default function LineFields({ l, i, t, setLine, addAlternative, removeLine, canRemove, regie, missing }) {
  return (
    /* The fields sit on a tint of the brand teal so it is
       visible at a glance which parts of the row are the
       editable ones — the amount and the sentence above
       are computed, these five are typed. */
    <div className="px-3.5 pb-3.5 pt-1 space-y-2.5"
         data-testid={`quote-editor-fields-${i}`}>
      <label className="block">
        <span className="block text-[12px] font-bold uppercase
                         tracking-[.04em] text-ink-muted mb-1">
          {t('description')}
        </span>
        <input className="input text-sm w-full bg-teal/[.06] border-teal/25"
               value={l.description || ''} aria-invalid={missing || undefined}
               data-testid={`quote-line-description-${i}`}
               onChange={(e) => setLine(i, 'description', e.target.value)} />
        {missing && (
          <span role="alert" className="block text-[13px] text-red-text mt-1" data-testid="quote-line-missing">{t('qf_need_desc')}</span>
        )}
      </label>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
        <label className="block">
          <span className="block text-[12px] font-bold uppercase
                           tracking-[.04em] text-ink-muted mb-1">{t('qty')}</span>
          <NumberField className="input text-sm w-full bg-teal/[.06] border-teal/25"
                       min={0} value={l.qty}
                       onChange={(v) => setLine(i, 'qty', v ?? '')} />
        </label>
        <label className="block">
          <span className="block text-[12px] font-bold uppercase
                           tracking-[.04em] text-ink-muted mb-1">{t('unit')}</span>
          <UnitField value={l.unit} t={t} onChange={(v) => setLine(i, 'unit', v)} />
        </label>
        <label className="block">
          <span className="block text-[12px] font-bold uppercase
                           tracking-[.04em] text-ink-muted mb-1">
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
          <span className="block text-[12px] font-bold uppercase
                           tracking-[.04em] text-ink-muted mb-1">
            {t('line_discount_short')}
          </span>
          <NumberField className="input text-sm w-full bg-teal/[.06] border-teal/25"
                       min={0} max={100} title={t('line_discount')}
                       value={l.discount_pct}
                       data-testid={`quote-line-discount-${i}`}
                       onChange={(v) => setLine(i, 'discount_pct', v ?? '')} />
        </label>
      </div>
      {/* Verschnitt, typed in percent like the discount beside it and
          stored as a factor (0.10 = 10 % extra material ordered).
          Below the four, because it is the one of the five
          that only some trades ever touch. */}
      <label className="block sm:w-1/4">
        <span className="block text-[12px] font-bold uppercase
                         tracking-[.04em] text-ink-muted mb-1">
          {t('qf_waste')}
        </span>
        <NumberField className="input text-sm w-full bg-teal/[.06] border-teal/25"
                     min={0} max={100} title={t('waste_factor')}
                     value={wastePct(l.waste_factor)} data-testid={`quote-line-waste-${i}`}
                     onChange={(v) => setLine(i, 'waste_factor', wasteFactor(v))} />
      </label>
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 pt-0.5">
        <label className="flex items-center gap-2 text-[13px] text-ink-muted min-h-[44px] lg:min-h-0 pr-1">
          <input type="checkbox" className="h-5 w-5 lg:h-4 lg:w-4 accent-teal" checked={!!l.is_optional}
                 disabled={!!l.alt_group}
                 data-testid={`quote-editor-optional-toggle-${i}`}
                 onChange={(e) => setLine(i, 'is_optional', e.target.checked)} />
          {t('quote_line_optional')}
        </label>
        <label className="flex items-center gap-2 text-[13px] text-ink-muted min-h-[44px] lg:min-h-0 pr-1">
          <input type="checkbox" className="h-5 w-5 lg:h-4 lg:w-4 accent-teal" checked={!!l.contingent}
                 disabled={!!l.alt_group}
                 data-testid={`quote-editor-contingent-toggle-${i}`}
                 onChange={(e) => setLine(i, 'contingent', e.target.checked)} />
          {t('quote_line_contingent')}
        </label>
        {regie && (
          <label className="flex items-center gap-2 text-[13px] text-ink-muted min-h-[44px] lg:min-h-0 pr-1">
            <input type="checkbox" className="h-5 w-5 lg:h-4 lg:w-4 accent-teal" checked={!!l.estimated}
                   data-testid={`quote-editor-estimated-toggle-${i}`}
                   onChange={(e) => setLine(i, 'estimated', e.target.checked)} />
            {t('quote_line_estimated')}
          </label>
        )}
        {!l.is_optional && !l.contingent && (
          <button type="button"
                  className="min-h-[44px] lg:min-h-0 text-[13px] font-semibold text-teal flex items-center gap-1"
                  data-testid={`quote-editor-alt-add-${i}`}
                  onClick={() => addAlternative(i)}>
            <GitBranch size={13} />{t('quote_line_alt_add')}
          </button>
        )}
        {canRemove && (
          <button type="button"
                  className="min-h-[44px] lg:min-h-0 text-[13px] font-semibold text-ink-muted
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

/** The unit in words ("pauschal", not the stored "flat"); what is typed is
    kept as typed until the field is left. */
export function UnitField({ value, t, onChange, className = 'input text-sm w-full bg-teal/[.06] border-teal/25', ...rest }) {
  const [typed, setTyped] = useState(null);
  return (
    <input {...rest} className={className}
           value={typed ?? fmtUnit(value, t)}
           onChange={(e) => { setTyped(e.target.value); onChange(e.target.value); }}
           onBlur={() => setTyped(null)} />
  );
}
