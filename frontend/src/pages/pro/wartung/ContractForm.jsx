import React, { useRef } from 'react';
import { AlertCircle, Loader2, X } from 'lucide-react';
import NumberField from '../../../components/NumberField';
import { focusFirstError } from '../../../utils/showError';
import { fmtEur } from '../../../utils/money';
import { LINE } from '../arbeit/ui';
import {
  CADENCES, EVERY_N, NEEDS_WEEKDAY, NO_SCHEDULE, billingChanged, billingFromDefault, billsBackwards, isPeriod,
} from './wartungLogic';

// Visit lengths offered in the form; the calendar snaps to quarter hours.
export const DURATIONS = [30, 45, 60, 90, 120, 180, 240];

const label = 'grid gap-1 min-w-0 text-[12.5px] font-semibold text-ink-muted';
const input = 'sm-input w-full min-w-0 text-[14px] h-10';

/**
 * New or changed Wartungsvertrag. The fields, their rules and the testids
 * are the ones the page had; only the frame is new. In `edit` mode the
 * customer is fixed (the API does not move a contract to another customer).
 */
export default function ContractForm({
  t, mode = 'new', form, set, customers, suggestion, saving, onSubmit, onCancel, weekdays, contract = null, error = '',
}) {
  const root = useRef(null);
  const endWrong = !!form.ends_on && !!form.starts_on && form.ends_on < form.starts_on;
  const submit = (e) => {
    if (endWrong) { e.preventDefault(); focusFirstError(root); return; }
    onSubmit(e);
  };
  const edit = mode === 'edit';
  const today = new Date();
  const period = isPeriod(form.billing);
  // Saved by month or quarter before a monthly price existed.
  const unpriced = edit && isPeriod(contract?.billing) && contract?.price_per_month == null;
  const changed = billingChanged(form, edit ? contract : null);
  const from = form.billing_from || billingFromDefault(form, edit ? contract : null, today);
  return (
    <form ref={root} onSubmit={submit} className="bg-paper rounded-xl p-4 sm:p-5 grid gap-3.5 min-w-0"
          style={{ border: `1px solid ${LINE}` }} data-testid="contract-form">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="font-headings font-bold text-[20px] leading-7 text-ink">
            {edit ? t('rsw_edit_title') : t('rsw_new_title')}
          </h2>
          <p className="text-[13px] text-ink-muted">{edit ? t('rsw_edit_intro') : t('rsw_new_intro')}</p>
        </div>
        <button type="button" onClick={onCancel} aria-label={t('cancel')} data-testid="contract-form-close"
                className="w-11 h-11 -mt-1.5 -mr-1.5 grid place-items-center rounded-lg text-ink-muted hover:bg-[#fcf6ea] shrink-0">
          <X size={18} aria-hidden="true" />
        </button>
      </div>

      {suggestion && (
        <div className="rounded-xl bg-teal/[.06] border border-teal/30 p-3 text-[12.5px] text-ink grid gap-1"
             data-testid="contract-suggestion">
          <p className="font-bold">{t('recurring_from_quote')}</p>
          {suggestion.basis_de && <p>{t('recurring_basis', { v: suggestion.basis_de })}</p>}
          {suggestion.price_contract != null && suggestion.price_single != null && (
            <p data-testid="contract-discount">
              {t('recurring_contract_price', {
                contract: fmtEur(suggestion.price_contract),
                single: fmtEur(suggestion.price_single),
              })}
            </p>
          )}
          {suggestion.season?.total != null && (
            <p data-testid="contract-season">
              {t('w1b_recurring_season', {
                visits: suggestion.season.visits,
                price: fmtEur(suggestion.price_per_visit),
                total: fmtEur(suggestion.season.total),
                months: suggestion.season.months,
                monthly: fmtEur(suggestion.season.monthly),
              })}
            </p>
          )}
          {suggestion.season?.example_de && <p className="text-ink-muted">{suggestion.season.example_de}</p>}
          {(suggestion.follow_ups || []).length > 0 && (
            <p>{t('recurring_follow_ups', { v: suggestion.follow_ups.map((f) => f.label_de).join(', ') })}</p>
          )}
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <label className={label}>
          {t('rsw_f_customer')} *
          <select className={input} required value={form.customer_id} disabled={edit}
                  onChange={(e) => set('customer_id', e.target.value)} data-testid="contract-customer">
            <option value="">{t('select_customer') || 'Kunde wählen…'}</option>
            {customers.map((c) => (
              <option key={c.id} value={c.id}>{c.company_name || c.name}</option>
            ))}
          </select>
        </label>
        <label className={label}>
          {t('contract_title') || 'Bezeichnung'} *
          <input className={input} required value={form.title} data-testid="contract-title"
                 onChange={(e) => set('title', e.target.value)} placeholder={t('rsw_f_title_ph')} />
        </label>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <label className={label}>
          {t('rsw_f_cadence')}
          <select className={input} value={form.cadence}
                  onChange={(e) => set('cadence', e.target.value)} data-testid="contract-cadence">
            {CADENCES.map((c) => <option key={c} value={c}>{t(`cadence_${c}`) || c}</option>)}
          </select>
        </label>
        {NEEDS_WEEKDAY.has(form.cadence) ? (
          <label className={label}>
            {t('rsw_f_weekday')}
            <select className={input} value={form.weekday} data-testid="contract-weekday"
                    onChange={(e) => set('weekday', e.target.value)}>
              {weekdays.map((d, i) => <option key={d} value={i}>{d}</option>)}
            </select>
          </label>
        ) : form.cadence === EVERY_N ? (
          <label className={label}>
            {t('recurring_interval_months')}
            <input className={input} type="number" min={1} max={60} step={1}
                   value={form.interval_months}
                   onChange={(e) => set('interval_months', e.target.value)}
                   data-testid="contract-interval" />
          </label>
        ) : <div />}
      </div>

      {NO_SCHEDULE.has(form.cadence) && (
        <p className="text-[12.5px] text-ink-muted">
          {t('cadence_no_schedule')
            || 'Saisonal und auf Abruf erzeugen keine Termine automatisch — z. B. Winterdienst, der von Schnee abhängt und nicht vom Kalender.'}
        </p>
      )}

      <div className="grid grid-cols-2 gap-3">
        <label className={label}>
          {t('rsw_f_billing')}
          <select className={input} value={form.billing} onChange={(e) => set('billing', e.target.value)}
                  data-testid="contract-billing">
            {['per_visit', 'monthly', 'quarterly'].map((b) => <option key={b} value={b}>{t(`billing_${b}`)}</option>)}
          </select>
        </label>
        {/* A text field, not type="number": Chromium refuses the comma
            keystroke, so a pro typing "82,50" produced 8250. */}
        {period ? (
          <label className={label}>
            {t('b4a_price_month_net')} {!unpriced && '*'}
            <NumberField className={input} min={0} required={!unpriced}
                         value={form.price_per_month === '' ? null : Number(form.price_per_month)}
                         onChange={(n) => set('price_per_month', n == null ? '' : n)}
                         placeholder="€ 0,00" data-testid="contract-price-month" />
          </label>
        ) : (
          <label className={label}>
            {t('price_per_visit_net')}
            <NumberField className={input} min={0} value={form.price_per_visit === '' ? null : Number(form.price_per_visit)}
                         onChange={(n) => set('price_per_visit', n == null ? '' : n)}
                         placeholder="€ 0,00" data-testid="contract-price" />
          </label>
        )}
      </div>
      {period && unpriced && form.price_per_month === '' && (
        <p className="text-[12.5px] text-[#7a4a10]" data-testid="contract-billing-unpriced">{t('b4a_unpriced')}</p>
      )}
      {changed && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <label className={label}>
            {t('b4a_billing_from')} *
            <input className={input} type="date" required min={form.starts_on || undefined} value={from}
                   onChange={(e) => set('billing_from', e.target.value)} data-testid="contract-billing-from" />
          </label>
          {period && billsBackwards(from, today) && (
            <p className="text-[12.5px] text-[#7a4a10] self-end" data-testid="contract-billing-backwards">{t('b4a_backwards')}</p>
          )}
        </div>
      )}
      {/* An earlier start takes the first agreed price along. */}
      {edit && period && !unpriced && !changed && form.starts_on < String(contract?.starts_on || '').slice(0, 10)
        && billsBackwards(form.starts_on, today) && (
        <p className="text-[12.5px] text-[#7a4a10]" data-testid="contract-start-backwards">{t('b4a_backwards')}</p>
      )}
      {period && <p className="text-[12.5px] text-ink-muted" data-testid="contract-billing-hint">{t('b4a_form_hint')}</p>}

      {!NO_SCHEDULE.has(form.cadence) && (
        <div className="grid grid-cols-2 gap-3">
          <label className={label}>
            {t('recurring_visit_time')}
            <input className={input} type="time" step={900} value={form.visit_time}
                   onChange={(e) => set('visit_time', e.target.value)}
                   data-testid="contract-visit-time" />
          </label>
          <label className={label}>
            {t('recurring_visit_minutes')}
            <select className={input} value={form.visit_minutes}
                    onChange={(e) => set('visit_minutes', Number(e.target.value))}
                    data-testid="contract-visit-minutes">
              {DURATIONS.map((m) => (
                <option key={m} value={m}>{t('recurring_minutes_n', { n: m })}</option>
              ))}
            </select>
          </label>
        </div>
      )}

      <div className="grid grid-cols-2 gap-3">
        <label className={label}>
          {t('starts_on') || 'Beginn'}
          <input className={input} type="date" required value={form.starts_on} data-testid="contract-starts"
                 onChange={(e) => set('starts_on', e.target.value)} />
        </label>
        <label className={label}>
          {t('ends_on') || 'Ende (optional)'}
          <input className={input} type="date" value={form.ends_on} data-testid="contract-ends"
                 aria-invalid={endWrong || undefined} aria-describedby={endWrong ? 'contract-end-wrong' : undefined}
                 onChange={(e) => set('ends_on', e.target.value)} />
        </label>
      </div>
      {endWrong && (
        <p id="contract-end-wrong" role="alert" className="text-[12.5px] text-red-text" data-testid="contract-end-wrong">{t('rsw_end_before_start')}</p>
      )}
      {/* Reminders (migration 114). A new contract starts with the
          defaults: 14 days, no e-mail to the customer. */}
      {edit && contract && 'remind_days' in contract && !NO_SCHEDULE.has(form.cadence) && (
        <fieldset className="grid gap-3 rounded-xl p-3 min-w-0" style={{ border: `1px solid ${LINE}` }} data-testid="contract-reminders">
          <legend className="px-1 text-[13px] font-semibold text-ink">{t('b5jo_rem_title')}</legend>
          <label className={label}>
            {t('b5jo_rem_days')}
            <input className={`${input} max-w-[120px]`} type="number" min={0} max={60} step={1} value={form.remind_days}
                   onChange={(e) => set('remind_days', e.target.value)} data-testid="contract-remind-days" />
            <span className="font-normal">{t('b5jo_rem_days_hint')}</span>
          </label>
          <label className="flex items-start gap-3 cursor-pointer">
            <input type="checkbox" className="h-5 w-5 mt-0.5 shrink-0" checked={!!form.remind_customer}
                   onChange={(e) => set('remind_customer', e.target.checked)} data-testid="contract-remind-customer" />
            <span>
              <span className="block text-[14px] font-semibold text-ink">{t('b5jo_rem_customer')}</span>
              <span className="block text-[12.5px] text-ink-muted">{t('b5jo_rem_customer_hint')}</span>
            </span>
          </label>
          {form.remind_customer && (
            <label className={label}>
              {t('b5jo_rem_customer_days')}
              <input className={`${input} max-w-[120px]`} type="number" min={1} max={30} step={1} value={form.remind_customer_days}
                     onChange={(e) => set('remind_customer_days', e.target.value)} data-testid="contract-remind-customer-days" />
            </label>
          )}
        </fieldset>
      )}
      {/* Free text as agreed with the customer; printed as typed on the
          Vertragsübersicht, nothing is added to it. */}
      <label className={label}>
        {t('w3d_notice_terms')}
        <textarea className="sm-input w-full text-[14px] min-h-[64px] py-2" maxLength={1000}
                  value={form.notice_terms || ''} onChange={(e) => set('notice_terms', e.target.value)}
                  placeholder={t('w3d_notice_terms_ph')} data-testid="contract-notice-terms" />
      </label>
      {edit && <p className="text-[12.5px] text-ink-muted">{t('rsw_edit_hint')}</p>}

      {!NO_SCHEDULE.has(form.cadence) && (
        <p className="text-[12.5px] text-ink-muted">{t('recurring_auto_hint')}</p>
      )}

      {error && (
        <p role="alert" className="flex items-start gap-2 text-[13.5px] text-red-text" data-testid="contract-form-error">
          <AlertCircle size={16} className="mt-0.5 shrink-0" aria-hidden="true" />{error}
        </p>
      )}
      <div className="flex flex-wrap justify-end gap-2 pt-3" style={{ borderTop: `1px solid ${LINE}` }}>
        <button type="button" onClick={onCancel} className="min-h-[44px] lg:min-h-0 h-10 px-4 rounded-[10px] text-[14px] font-semibold text-ink bg-paper"
                style={{ border: '1px solid #9c8866' }}>
          {t('cancel') || 'Abbrechen'}
        </button>
        <button type="submit" className="min-h-[44px] lg:min-h-0 h-10 px-4 rounded-[10px] text-[14px] font-semibold bg-teal text-paper hover:bg-teal-deep disabled:opacity-60 inline-flex items-center gap-2"
                disabled={saving || !form.customer_id || !form.title.trim()
                  || (period && !unpriced && form.price_per_month === '')}
                data-testid="contract-save">
          {saving && <Loader2 size={16} className="animate-spin" aria-hidden="true" />}
          {edit ? t('rsw_save_changes') : (t('create_contract') || 'Vertrag anlegen')}
        </button>
      </div>
    </form>
  );
}
