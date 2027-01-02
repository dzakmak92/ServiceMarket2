import React, { useEffect, useRef, useState } from 'react';
import { AlertTriangle, ChevronDown, ChevronUp, Loader2, Save } from 'lucide-react';
import api from '../../api/client';
import { fmtEur, fmtPct } from '../../utils/money';
import NumberField from '../NumberField';

/* The presets of services/quote_model.PLAN_PRESETS, with the same shares.
   The server validates whatever is sent (1–8 instalments, exactly 100 %). */
export const PLAN_PRESETS = {
  abnahme: [{ label: 'Schlussrechnung', pct: 100, due: 'acceptance' }],
  '30_70': [{ label: 'Anzahlung', pct: 30, due: 'order' },
            { label: 'Schlussrechnung', pct: 70, due: 'acceptance' }],
  '30_40_30': [{ label: 'Anzahlung', pct: 30, due: 'order' },
               { label: 'Abschlag nach Baufortschritt', pct: 40, due: 'progress' },
               { label: 'Schlussrechnung', pct: 30, due: 'acceptance' }],
  '40_50_10': [{ label: 'Abschlag bei Arbeitsbeginn', pct: 40, due: 'start' },
               { label: 'Abschlag nach Baufortschritt', pct: 50, due: 'progress' },
               { label: 'Schlussrechnung', pct: 10, due: 'acceptance' }],
};

const presetOf = (plan) => {
  if (!plan || !plan.length) return '';
  const sig = JSON.stringify(plan.map((p) => [Number(p.pct), p.due]));
  return Object.keys(PLAN_PRESETS).find(
    (k) => JSON.stringify(PLAN_PRESETS[k].map((p) => [p.pct, p.due])) === sig) || 'custom';
};

const fromQuote = (q) => ({
  title: q.title || '',
  intro: q.intro || '',
  assumptions: q.assumptions || '',
  exclusions: q.exclusions || '',
  execution_period: q.execution_period || '',
  discount_pct: Number(q.discount_pct || 0),
  pricing_mode: q.pricing_mode || 'einheitspreis',
  skonto_pct: q.skonto_pct == null ? null : Number(q.skonto_pct),
  skonto_days: q.skonto_days == null ? null : Number(q.skonto_days),
  payment_plan: q.payment_plan || null,
  consumer_building_contract: !!q.consumer_building_contract,
  subject_to_funding: !!q.subject_to_funding,
  funding_condition: q.funding_condition || 'aufschiebend',
});

const LABEL = 'block text-[12px] font-bold uppercase tracking-[.04em] text-ink-muted mb-1';

/**
 * The quote document beyond its lines (Wave E P02): title and texts,
 * Ausschlüsse, document discount, Einheitspreis / Pauschal / Regie, Skonto,
 * Zahlungsplan, Verbraucherbauvertrag and Förderklausel. Saved together with
 * PATCH /api/quotes/{id}; drafts only, a sent quote shows what the customer
 * holds. The § 650m BGB warnings and the clause text come from the server.
 */
export default function QuoteDocumentPanel({ quote, t, onSaved, onError, onDirty, lineDiscount = 0 }) {
  const draft = quote.status === 'draft';
  const [open, setOpen] = useState(false);
  const [f, setF] = useState(() => fromQuote(quote));
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);
  const typed = useRef(false);
  const mark = (v) => { typed.current = v; setDirty(v); onDirty?.(v); };
  // The lines or the date were saved beside it: a text still being written here stays.
  useEffect(() => { if (!typed.current) setF(fromQuote(quote)); }, [quote]);

  const set = (k, v) => { setF((cur) => ({ ...cur, [k]: v })); mark(true); };
  const warnings = quote.plan_warnings || [];

  const save = async () => {
    setSaving(true);
    try {
      const skonto = f.skonto_pct > 0 && f.skonto_days > 0;
      const body = {
        title: f.title.trim(),
        intro: f.intro.trim() || null,
        assumptions: f.assumptions.trim() || null,
        exclusions: f.exclusions.trim() || null,
        execution_period: f.execution_period.trim() || null,
        discount_pct: Number(f.discount_pct) || 0,
        pricing_mode: f.pricing_mode,
        skonto_pct: skonto ? Number(f.skonto_pct) : null,
        skonto_days: skonto ? Number(f.skonto_days) : null,
        payment_plan: f.payment_plan && f.payment_plan.length ? f.payment_plan : null,
        consumer_building_contract: f.consumer_building_contract,
        subject_to_funding: f.subject_to_funding,
        funding_condition: f.subject_to_funding ? f.funding_condition : null,
      };
      const { data } = await api.patch(`/api/quotes/${quote.id}`, body);
      mark(false);
      onSaved(data);
    } catch (e) { onError(e); } finally { setSaving(false); }
  };

  const preset = presetOf(f.payment_plan);
  const input = 'input text-sm w-full';

  return (
    <div className="mt-3 border-t border-sm-border pt-3" data-testid="quote-document">
      <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open}
              className="w-full min-h-[44px] lg:min-h-0 flex items-center justify-between text-[13px] font-bold text-ink"
              data-testid="quote-document-toggle">
        <span>{t('quote_doc_panel')}</span>
        {open ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
      </button>
      {warnings.length > 0 && (
        <ul className="mt-2 space-y-1" data-testid="quote-plan-warnings">
          {warnings.map((w) => (
            <li key={w.code} className="text-[12px] text-amber-text flex items-start gap-1.5">
              <AlertTriangle size={13} className="mt-0.5 shrink-0" />{w.message}
            </li>
          ))}
        </ul>
      )}
      {open && (
        <fieldset disabled={!draft || saving} className="mt-3 space-y-3">
          {!draft && <p className="text-[12px] text-ink-muted">{t('quote_doc_frozen')}</p>}
          <label className="block">
            <span className={LABEL}>{t('quote_doc_title')}</span>
            <input className={input} value={f.title} maxLength={200}
                   onChange={(e) => set('title', e.target.value)} data-testid="quote-doc-title" />
          </label>
          <label className="block">
            <span className={LABEL}>{t('quote_doc_intro')}</span>
            <textarea className={input} rows={2} maxLength={4000} value={f.intro}
                      onChange={(e) => set('intro', e.target.value)} />
          </label>
          <div className="grid sm:grid-cols-2 gap-3">
            <label className="block">
              <span className={LABEL}>{t('assumptions')}</span>
              <textarea className={input} rows={3} maxLength={4000} value={f.assumptions}
                        onChange={(e) => set('assumptions', e.target.value)} />
            </label>
            <label className="block">
              <span className={LABEL}>{t('quote_exclusions')}</span>
              <textarea className={input} rows={3} maxLength={4000} value={f.exclusions}
                        placeholder={t('quote_exclusions_ph')}
                        onChange={(e) => set('exclusions', e.target.value)}
                        data-testid="quote-doc-exclusions" />
            </label>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <label className="block col-span-2">
              <span className={LABEL}>{t('quote_doc_period')}</span>
              <input className={input} value={f.execution_period} maxLength={200}
                     placeholder={t('quote_doc_period_ph')}
                     onChange={(e) => set('execution_period', e.target.value)} />
            </label>
            <label className="block">
              <span className={LABEL}>{t('quote_doc_discount_label')}</span>
              <NumberField className={input} min={0} max={100} value={f.discount_pct}
                           onChange={(v) => set('discount_pct', v ?? 0)}
                           data-testid="quote-doc-discount" />
            </label>
            {lineDiscount > 0 && (
              <p className="col-span-2 sm:col-span-4 text-[12px] text-amber-text" data-testid="quote-doc-discount-note">
                {t('disc_calc_note', { v: fmtEur(lineDiscount) })}
              </p>
            )}
          </div>

          <div role="radiogroup" aria-label={t('quote_mode')}>
            <span className={LABEL}>{t('quote_mode')}</span>
            <div className="flex flex-wrap gap-x-1.5 gap-y-2 py-1.5 lg:py-0">
              {['einheitspreis', 'pauschal', 'regie'].map((m) => (
                <button key={m} type="button" role="radio" aria-checked={f.pricing_mode === m}
                        onClick={() => set('pricing_mode', m)}
                        data-testid={`quote-mode-${m}`}
                        className={`tap-44 rounded-full border px-2.5 py-1 text-[12px] font-bold
                                    ${f.pricing_mode === m ? 'border-navy bg-navy/[.08] text-ink'
                                                           : 'border-sm-border text-ink-muted'}`}>
                  {t(`quote_mode_${m}`)}
                </button>
              ))}
            </div>
            <p className="text-[12px] text-ink-soft mt-1">{t(`quote_mode_${f.pricing_mode}_hint`)}</p>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <label className="block">
              <span className={LABEL}>{t('quote_skonto_pct')}</span>
              <NumberField className={input} min={0} max={99} value={f.skonto_pct}
                           onChange={(v) => set('skonto_pct', v)} data-testid="quote-skonto-pct" />
            </label>
            <label className="block">
              <span className={LABEL}>{t('quote_skonto_days')}</span>
              <NumberField className={input} min={0} max={180} value={f.skonto_days}
                           onChange={(v) => set('skonto_days', v == null ? null : Math.round(v))}
                           data-testid="quote-skonto-days" />
            </label>
            <label className="block col-span-2">
              <span className={LABEL}>{t('quote_plan')}</span>
              <select className={input} value={preset === 'custom' ? 'custom' : preset}
                      onChange={(e) => set('payment_plan', e.target.value
                        ? PLAN_PRESETS[e.target.value].map((p) => ({ ...p })) : null)}
                      data-testid="quote-plan-preset">
                <option value="">{t('quote_plan_none')}</option>
                {Object.keys(PLAN_PRESETS).map((k) => (
                  <option key={k} value={k}>{t(`quote_plan_${k}`)}</option>
                ))}
                {preset === 'custom' && <option value="custom" disabled>{t('quote_plan_custom')}</option>}
              </select>
            </label>
          </div>
          {f.payment_plan && f.payment_plan.length > 0 && (
            <ul className="text-[12px] text-ink-soft" data-testid="quote-plan-rows">
              {f.payment_plan.map((p, i) => (
                <li key={i}>{p.label} · {fmtPct(p.pct)} · {t(`quote_plan_due_${p.due}`)}</li>
              ))}
            </ul>
          )}

          <label className="flex items-start gap-2 min-h-[44px] lg:min-h-0 text-[13px] cursor-pointer">
            <input type="checkbox" className="h-5 w-5 lg:h-4 lg:w-4 shrink-0 accent-teal mt-0.5"
                   checked={f.consumer_building_contract}
                   onChange={(e) => set('consumer_building_contract', e.target.checked)}
                   data-testid="quote-consumer-contract" />
            <span>
              <span className="text-ink">{t('quote_consumer_contract')}</span>
              <span className="block text-[12px] text-ink-muted">{t('quote_consumer_contract_hint')}</span>
            </span>
          </label>

          <div>
            {quote.funding_suggested && !f.subject_to_funding && (
              <p className="text-[12px] text-amber-text flex items-start gap-1.5 mb-1.5"
                 data-testid="quote-funding-suggested">
                <AlertTriangle size={13} className="mt-0.5 shrink-0" />{t('quote_funding_suggested')}
              </p>
            )}
            <label className="flex items-start gap-2 min-h-[44px] lg:min-h-0 text-[13px] cursor-pointer">
              <input type="checkbox" className="h-5 w-5 lg:h-4 lg:w-4 shrink-0 accent-teal mt-0.5"
                     checked={f.subject_to_funding}
                     onChange={(e) => set('subject_to_funding', e.target.checked)}
                     data-testid="quote-funding" />
              <span>
                <span className="text-ink">{t('quote_funding')}</span>
                <span className="block text-[12px] text-ink-muted">{t('quote_funding_hint')}</span>
              </span>
            </label>
            {f.subject_to_funding && (
              <div role="radiogroup" aria-label={t('quote_funding')} className="flex flex-wrap gap-1.5 mt-1.5 ml-6 py-1.5 lg:py-0">
                {['aufschiebend', 'aufloesend'].map((c) => (
                  <button key={c} type="button" role="radio" aria-checked={f.funding_condition === c}
                          onClick={() => set('funding_condition', c)}
                          data-testid={`quote-funding-${c}`}
                          className={`tap-44 rounded-full border px-2.5 py-1 text-[12px] font-bold
                                      ${f.funding_condition === c ? 'border-navy bg-navy/[.08] text-ink'
                                                                  : 'border-sm-border text-ink-muted'}`}>
                    {t(`quote_funding_${c}`)}
                  </button>
                ))}
              </div>
            )}
            {quote.funding_clause && !dirty && (
              <p className="text-[12px] text-ink-soft mt-1.5 ml-6" data-testid="quote-funding-clause">
                {quote.funding_clause}
              </p>
            )}
          </div>

          {draft && (
            <button type="button" onClick={save} disabled={!dirty || saving}
                    data-testid="quote-document-save"
                    className="tap-44 min-h-[38px] px-3 rounded-[10px] bg-teal text-paper text-[13px]
                               font-semibold inline-flex items-center gap-1.5 disabled:opacity-50">
              {saving ? <Loader2 size={14} className="animate-spin" /> : <Save size={14} />}
              {t('quote_doc_save')}
            </button>
          )}
        </fieldset>
      )}
    </div>
  );
}
