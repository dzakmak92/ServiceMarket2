import React from 'react';
import { Check } from 'lucide-react';
import { LINE } from '../arbeit/ui';
import { fmtEur } from '../../../utils/money';
import { isPeriod } from './wartungLogic';

/* Small pieces only Wartung draws: the four figures in one row, the state
   dot of a visit, the legend, the cells across the Akte and the contract
   account. The boxes, tags and buttons come from arbeit/ui. */

const d2 = (n) => String(n).padStart(2, '0');
/** "28.12." */
export const dm = (d) => (d ? `${d2(d.getDate())}.${d2(d.getMonth() + 1)}.` : '');
/** "28.12.2026" */
export const dmy = (d) => (d ? `${dm(d)}${d.getFullYear()}` : '');
export const hm = (s) => (s ? String(s).slice(0, 5) : '');

/** Four figures side by side, one hairline box (design 14). */
export function FigRow({ items, testid }) {
  return (
    <div className="grid bg-paper rounded-xl overflow-hidden"
         style={{ border: `1px solid ${LINE}`, gridTemplateColumns: `repeat(${items.length}, minmax(0,1fr))` }}
         data-testid={testid}>
      {items.map((f, i) => (
        <div key={f.key} data-testid={`${testid}-${f.key}`}
             className="flex flex-col justify-center gap-px px-[18px] py-3 min-w-0"
             style={{ borderLeft: i ? `1px solid ${LINE}` : undefined }}>
          <span className="text-[12.5px] font-semibold text-ink-muted truncate">{f.label}</span>
          <span className="flex flex-wrap items-baseline gap-x-2 min-w-0">
            <b className={`font-headings font-semibold text-[20px] leading-7 tabular-nums whitespace-nowrap ${
              f.tone === 'warn' ? 'text-[#8a5a10]' : 'text-ink'}`}>{f.value}</b>
            {f.sub && <span className="text-[12.5px] text-ink-muted min-w-0">{f.sub}</span>}
          </span>
        </div>
      ))}
    </div>
  );
}

/** The round state mark of a visit: tick, amber dot or ring. */
export function Dot({ state, size = 22 }) {
  if (state === 'done') {
    return (
      <span aria-hidden="true" className="rounded-full grid place-items-center bg-green-pos text-paper shrink-0"
            style={{ width: size, height: size }}>
        <Check size={Math.round(size * 0.6)} strokeWidth={3} />
      </span>
    );
  }
  return (
    <span aria-hidden="true" className={`rounded-full shrink-0 ${state === 'now' ? 'bg-amber' : 'bg-paper'}`}
          style={{ width: size, height: size,
            border: state === 'now' ? undefined : `2px solid ${state === 'off' ? LINE : '#9c8866'}` }} />
  );
}

export function Legend({ t }) {
  return (
    <span className="flex items-center gap-3 text-[12.5px] font-medium text-ink-muted">
      <span className="flex items-center gap-1"><i className="w-2 h-2 rounded-full bg-green-pos" />{t('ar_leg_done')}</span>
      <span className="flex items-center gap-1"><i className="w-2 h-2 rounded-full bg-amber" />{t('ar_leg_now')}</span>
      <span className="flex items-center gap-1"><i className="w-2 h-2 rounded-full" style={{ border: '1.5px solid #9c8866' }} />{t('ar_leg_next')}</span>
    </span>
  );
}

/**
 * The cells across the top of the Akte: a coloured top edge per state, the
 * selected one tinted. `cells`: [{ key, state, kicker, title, sub }].
 */
export function Cells({ cells, value, onChange, testid }) {
  return (
    <div className="grid bg-paper rounded-xl overflow-hidden" role="tablist" data-testid={testid}
         style={{ border: `1px solid ${LINE}`, gridTemplateColumns: `repeat(${cells.length}, minmax(0,1fr))` }}>
      {cells.map((c, i) => {
        const sel = value === c.key;
        const edge = c.state === 'done' ? '#4a8b3f' : c.state === 'now' ? '#f0a030' : LINE;
        return (
          <button key={c.key} type="button" role="tab" aria-selected={sel} onClick={() => onChange(c.key)}
                  data-testid={`${testid}-${c.key}`}
                  className={`relative text-left px-3 sm:px-3.5 pt-3 pb-2.5 min-w-0 transition-colors duration-ui ${sel ? 'bg-[#d9e7eb]' : 'hover:bg-[#fcf6ea]'}`}
                  style={{ borderLeft: i ? `1px solid ${LINE}` : undefined, boxShadow: `inset 0 3px 0 ${edge}` }}>
            <span className={`flex items-center gap-1 text-[12px] font-medium truncate ${c.state === 'now' ? 'text-[#8a5a10]' : 'text-ink-muted'}`}>
              {c.state === 'done' && <Check size={12} strokeWidth={3} className="text-green-pos shrink-0" aria-hidden="true" />}
              <span className="truncate">{c.kicker}</span>
            </span>
            <b className="block text-[14px] sm:text-[15px] font-semibold text-ink truncate">{c.title}</b>
            <small className="block text-[12px] text-ink-muted truncate">{c.sub}</small>
          </button>
        );
      })}
    </div>
  );
}

/** One line of the contract account; `sub` indents, `tot` is the total. */
export function KontoRow({ k, v, sub, tot, testid }) {
  return (
    <div data-testid={testid}
         className={`flex items-baseline justify-between gap-3 py-2 ${sub ? 'pl-3 text-[13px] text-ink-muted' : tot ? 'text-ink' : 'text-[14px] text-ink'}`}
         style={{ borderBottom: tot ? '3px double #1a3a52' : `1px solid ${LINE}` }}>
      <span className={`min-w-0 truncate ${tot ? 'font-headings font-bold text-[16px]' : ''}`}>{k}</span>
      <span className={`tabular-nums whitespace-nowrap ${tot ? 'font-headings font-bold text-[18px]' : ''}`}>{v}</span>
    </div>
  );
}

export const eur = (v) => (v == null ? '—' : fmtEur(v));

/* ── texts the list, the pane and the Akte share ─────────────────── */

/** "wöchentlich · Mo 13:30" / "alle 6 Monate" / "auf Abruf". */
export function rhythmText(c, t, weekdays, { time = true } = {}) {
  const base = c.cadence === 'every_n_months' && c.interval_months
    ? t('cadence_every_n', { n: c.interval_months }) : (t(`cadence_${c.cadence}`) || c.cadence);
  const auto = !['seasonal', 'on_demand'].includes(c.cadence);
  return [base,
    ['weekly', 'fortnightly'].includes(c.cadence) && c.weekday != null ? weekdays[c.weekday] : null,
    time && auto ? hm(c.visit_time || '08:00') : null,
  ].filter(Boolean).join(' · ');
}

/** "heute 13:30" / "Mo 04.01." for a visit. */
export function whenText(v, c, t, today, locale) {
  if (!v?.day) return '';
  const same = v.day.getFullYear() === today.getFullYear() && v.day.getMonth() === today.getMonth()
    && v.day.getDate() === today.getDate();
  const at = v.scheduled_start ? new Date(v.scheduled_start) : null;
  if (same) return t('ar_today_at', { t: hm(at ? `${String(at.getHours()).padStart(2, '0')}:${String(at.getMinutes()).padStart(2, '0')}` : c.visit_time || '08:00') });
  const wd = v.day.toLocaleDateString(locale, { weekday: 'short' });
  return `${wd} ${dm(v.day)}`;
}

/** The price a contract is billed at: per month or per visit, net. */
export function priceText(c, t) {
  if (isPeriod(c.billing)) {
    return c.price_per_month == null ? t('b4a_price_missing') : t('b4a_per_month_net', { v: eur(c.price_per_month) });
  }
  return c.price_per_visit != null ? `${eur(c.price_per_visit)} ${t('rsw_net_word')}` : '—';
}
export const priceLabel = (c, t) => t(isPeriod(c.billing) ? 'b4a_price_month' : 'rsw_price');

/** Where "abrechnen" leads for a visit: the open draft, or a new invoice. */
export const billHref = (v) => (v.bill?.draft ? `/invoices/${v.bill.draft.id}/edit` : `/jobs/${v.id}/invoice`);
export const invoiceHref = (inv) => (inv.status === 'draft'
  ? `/invoices/${inv.id}/edit` : `/my-invoices?q=${encodeURIComponent(inv.invoice_number || '')}`);

/** The state tag over a contract's title. */
export function headTag(c, s, t, today, locale) {
  if (!c.active) return { tone: 'muted', text: t('rsw_state_paused') };
  if (s.ended) return { tone: 'muted', text: t('rsw_state_ended', { d: dmy(new Date(`${c.ends_on}T00:00`)) }) };
  const v = s.current || s.next;
  if (!v) return { tone: 'ok', text: t('rsw_state_active') };
  return { tone: 'ok', text: t('rsw_state_visit', { n: v.n, m: s.total, when: whenText(v, c, t, today, locale) }) };
}

/** What the bill line of a visit says. */
export function billText(v, t) {
  if (v.bill.issued) {
    const i = v.bill.issued;
    return { tone: 'muted', text: `${i.invoice_number || t('ar_draft')} · ${v.bill.paid ? t('ar_paid') : t('rsw_bill_open')}` };
  }
  if (v.by_period && !v.bill.draft) return v.state === 'done' ? { tone: 'muted', text: t('b4a_with_period') } : null;
  if (v.state === 'done') return { tone: 'warn', text: v.bill.draft ? t('rsw_bill_draft') : t('rsw_bill_none') };
  return null;
}
