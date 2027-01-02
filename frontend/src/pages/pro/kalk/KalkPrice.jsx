import React from 'react';
import { Loader2, ShoppingCart } from 'lucide-react';
import { fmtEur } from '../../../utils/money';
import { LINE } from '../arbeit/ui';

/**
 * The price column of the desktop calculator (design screen 06, right):
 * the same figures and levers as the phone's total bar, stacked. Every
 * number arrives computed by EstimateCards (mergeQuote, discounts, VAT);
 * this only lays them out. The button is the bar's button: `onQuote` is
 * the very same call.
 */
export default function KalkPrice({ b, t }) {
  const chip = (on) => `rounded-full border px-2.5 py-1 text-[12px] font-semibold focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-teal/30 disabled:opacity-50 ${
    on ? 'border-teal bg-teal/[.10] text-ink' : 'border-[#e6d6b8] bg-paper text-ink-muted hover:text-ink'}`;
  const row = (k, v, extra = '', testid) => (
    <div className={`flex items-baseline justify-between gap-3 py-[5px] text-[13.5px] ${extra}`} data-testid={testid}
         style={{ borderBottom: `1px solid ${LINE}` }}>
      <span className="min-w-0 truncate">{k}</span>
      <span className="tabular-nums whitespace-nowrap">{v}</span>
    </div>
  );
  if (!b.show) {
    return (
      <section className="bg-paper rounded-xl p-4" style={{ border: `1px solid ${LINE}` }} data-testid="rsk-price-empty">
        <p className="text-[12.5px] font-semibold text-ink-muted">{t('rsk_price_live')}</p>
        <p className="mt-1 font-headings font-bold text-[30px] leading-9 text-ink-faint tabular-nums">–</p>
        <p className="mt-2 text-[13px] text-ink-muted">{t('rsk_price_empty')}</p>
      </section>
    );
  }
  const vatAmount = Math.round((b.taxedNet - b.total) * 100) / 100;
  return (
    <section className="bg-paper rounded-xl p-4 grid gap-3" style={{ border: `1px solid ${LINE}` }}
             data-testid="estimate-total-bar">
      <div>
        <p className="text-[12.5px] font-semibold text-ink-muted">{t('rsk_price_live')}</p>
        {b.chosen > 0 ? (
          <p className="flex items-baseline gap-2 flex-wrap">
            {b.given > 0 && (
              <span className="font-headings text-[20px] font-bold tabular-nums text-ink-faint line-through decoration-1">
                {fmtEur(b.grossShown)}
              </span>
            )}
            <span className={`font-headings text-[30px] leading-9 font-bold tabular-nums ${b.stale ? 'text-ink-faint' : 'text-ink'}`}
                  data-testid="estimate-total" data-status={b.stale ? (b.failed ? 'error' : 'pending') : 'fresh'}>
              {fmtEur(b.totalShown)}
            </span>
          </p>
        ) : (
          <p className="font-headings font-bold text-[30px] leading-9 text-ink-faint">–</p>
        )}
        <p className="text-[12.5px] text-ink-muted mt-0.5">
          {b.chosen > 0 && (
            <>
              {b.withVat && b.vatRate > 0 ? t('est_incl_vat', { pct: b.pct(b.vatRate) }) : t('est_net_estimated')}
              {' · '}
              {b.nTrades > 1 && <span data-testid="estimate-bar-trades">{t('est_n_trades', { n: b.nTrades })} · </span>}
              {b.chosen === 1 ? t('est_one_position') : t('est_n_positions', { n: b.chosen })}
            </>
          )}
          {b.pending > 0 && (
            <span className="font-semibold text-amber-text">
              {b.chosen > 0 ? ' · ' : ''}{t('est_missing_qty', { n: b.pending })}
            </span>
          )}
          {b.aiOpen > 0 && (
            <span className="font-semibold text-amber-text" data-testid="estimate-bar-ai">
              {b.chosen > 0 || b.pending > 0 ? ' · ' : ''}{t('b5ai_bar', { n: b.aiOpen })}
            </span>
          )}
        </p>
        {b.stale && (
          <p className={`mt-1 flex items-center gap-1.5 text-[12px] font-semibold ${b.failed ? 'text-red-warn' : 'text-ink-muted'}`}
             data-testid="estimate-bar-state" role="status">
            {!b.failed && <Loader2 size={12} className="animate-spin" aria-hidden="true" />}
            {b.failed ? (b.online ? t('est_price_stale') : t('est_price_offline')) : t('est_price_pending')}
            {b.failed && (
              <button type="button" onClick={b.retryAll} data-testid="estimate-bar-retry"
                      className="rounded-full border border-teal/40 bg-paper px-2 py-[2px] text-[11.5px] font-semibold text-teal">
                {t('est_price_retry')}
              </button>
            )}
          </p>
        )}
      </div>

      {b.chosen > 0 && b.vatRate > 0 && (
        <div data-testid="rsk-price-lines">
          {row(t('rsk_net'), fmtEur(b.total), 'font-semibold text-ink')}
          {row(t('est_vat', { pct: b.pct(b.vatRate) }), fmtEur(vatAmount), 'text-ink-muted')}
          <div className="flex items-baseline justify-between gap-3 pt-2 mt-1 text-[15px] font-semibold text-ink"
               style={{ borderTop: '2px solid #1a3a52' }}>
            <span>{t('est_gross')}</span>
            <span className="tabular-nums">{fmtEur(b.taxedNet)}</span>
          </div>
        </div>
      )}

      {(b.priceNotice || b.given > 0 || b.tax35a || b.mergeNotes.length > 0) && (
        <div className="grid gap-1">
          {b.priceNotice && (
            <p className="text-[12px] font-semibold text-amber-text" data-testid="estimate-price-changed" role="alert">
              {b.priceNotice}
            </p>
          )}
          {b.given > 0 && (
            <p className="text-[12px] font-semibold text-amber-text">{t('est_discount_given', { v: fmtEur(b.given) })}</p>
          )}
          {b.tax35a && (
            <p className="text-[12px] text-ink-muted" data-testid="estimate-35a">
              {t('est_35a_line', { v: fmtEur(b.tax35a) })}
            </p>
          )}
          {b.mergeNotes.length > 0 && (
            <p className="text-[12px] font-semibold text-teal" data-testid="estimate-merge-notes">
              {b.mergeNotes.join(' · ')}
            </p>
          )}
        </div>
      )}

      <div className="grid gap-2.5 pt-3" style={{ borderTop: `1px solid ${LINE}` }}>
        <div role="radiogroup" aria-label={t('est_kva_label')} data-testid="estimate-kva" className="grid gap-1.5">
          <span className="text-[12px] font-semibold text-ink-muted">{t('est_kva_label')}</span>
          <span className="flex flex-wrap gap-1.5">
            {[[false, 'est_kva_nonbinding'], [true, 'est_kva_binding']].map(([v, k]) => (
              <button key={k} type="button" role="radio" aria-checked={b.bindingNow === v}
                      disabled={v && b.visitNeeded} onClick={() => b.setBinding(v)}
                      data-testid={`estimate-kva-${v ? 'binding' : 'nonbinding'}`}
                      className={chip(b.bindingNow === v)}>
                {t(k)}
              </button>
            ))}
          </span>
          {b.visitNeeded && (
            <span className="text-[12px] text-ink-muted" data-testid="estimate-kva-visit">{t('est_kva_visit')}</span>
          )}
        </div>
        {b.levers && b.multiTrade && (
          <button type="button" aria-pressed={b.oneVisitOn} onClick={b.toggleOneVisit}
                  title={t('est_one_visit_hint')} data-testid="estimate-one-visit"
                  className={`${chip(b.oneVisitOn)} justify-self-start`}>
            {t('est_one_visit')}
          </button>
        )}
        {b.levers && (
          <div role="radiogroup" aria-label={t('est_work_time')} data-testid="estimate-work-time" className="grid gap-1.5">
            <span className="text-[12px] font-semibold text-ink-muted">{t('est_work_time')}</span>
            <span className="flex flex-wrap items-center gap-1.5">
              {b.slots.map((slot) => {
                const on = (b.workTime?.slot || null) === slot;
                return (
                  <button key={slot || 'normal'} type="button" role="radio" aria-checked={on}
                          onClick={() => b.pickSlot(slot)}
                          data-testid={`estimate-work-time-${slot || 'normal'}`}
                          className={chip(on)}>
                    {t(`est_wt_${slot || 'normal'}`)}
                  </button>
                );
              })}
              {b.workTime && (
                <span className={`inline-flex items-center rounded-[8px] border bg-paper pl-1.5 pr-1 ${b.wtBad ? 'border-red-warn' : 'border-teal/30'}`}
                      title={t('est_wt_hint')}>
                  <input type="text" inputMode="decimal" value={b.workTime.pct}
                         onChange={(e) => b.setPct(e.target.value)} aria-label={t('est_wt_pct')}
                         data-testid="estimate-work-time-pct"
                         className="w-[38px] bg-transparent py-1 text-right text-[13px] font-semibold text-ink outline-none" />
                  <span className="pl-1 text-[11px] font-semibold text-ink-muted">%</span>
                </span>
              )}
            </span>
          </div>
        )}
        {b.chosen > 0 && b.vatRate > 0 && (
          <label className="flex items-center gap-2 text-[13px] text-ink cursor-pointer" data-testid="estimate-with-vat-wrap">
            <input type="checkbox" checked={b.withVat} onChange={b.toggleVat} data-testid="estimate-with-vat"
                   className="h-4 w-4 accent-teal" />
            {t('rsk_show_gross', { pct: b.pct(b.vatRate) })}
          </label>
        )}
      </div>

      {b.openMaterials && (
        <button type="button" onClick={b.openMaterials} data-testid="estimate-materials"
                className="w-full inline-flex items-center justify-center gap-2 h-11 rounded-[10px] border border-teal/40 bg-paper text-teal text-[14px] font-semibold hover:bg-teal/[.06]">
          <ShoppingCart size={15} aria-hidden="true" />{t('mat_open')}
        </button>
      )}
      {b.blocked && (
        <p className="text-[12.5px] font-semibold text-red-warn" role="alert" data-testid="estimate-blocked">{b.blocked}</p>
      )}
      <button type="button" disabled={b.quoting || !b.ready}
              title={b.aiOpen ? t('b5ai_confirm_first') : b.stale ? t('est_quote_wait') : undefined}
              onClick={b.onQuote} data-testid="estimate-multi-quote"
              className="w-full inline-flex items-center justify-center gap-2 h-11 rounded-[10px] bg-teal text-paper text-[14.5px] font-semibold hover:bg-teal-deep disabled:bg-[#f7ead2] disabled:text-ink-muted disabled:cursor-not-allowed">
        {b.quoting ? <Loader2 size={15} className="animate-spin" /> : (b.quoteLabel || t('rsk_take_quote'))}
      </button>
    </section>
  );
}
