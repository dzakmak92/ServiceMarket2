import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Loader2, X } from 'lucide-react';
import api from '../../../api/client';
import LoadError from '../../../components/LoadError';
import { useLang } from '../../../contexts/LangContext';
import NumberField from '../../../components/NumberField';
import PeriodList, { TermList } from '../../../components/billing/PeriodList';
import { fmtEur } from '../../../utils/money';
import { isEarly, isoDe } from '../../../utils/periodLogic';
import { ACard, ATag, FRow, Loading } from '../ui';

/* The Abo of one business (package B4-ABO): what was agreed, its history,
   its end, and the invoices for it as drafts. The record decides the plan;
   nothing here ends a plan because an invoice is unpaid. Prices are always
   typed: the catalogue's figure is not offered as if it were agreed. */

const errText = (e, fallback) => (typeof e?.response?.data?.detail === 'string' ? e.response.data.detail : fallback);
const TONE = { running: 'ok', planned: 'info', cancelled: 'warn', ended: 'muted' };
const BTN = 'admin-btn admin-btn-ghost admin-btn-sm';
const whole = (v) => (v === '' || v == null ? null : Number(v));

function Field({ label, children }) {
  return <label className="grid gap-1 text-[12.5px] font-semibold text-[color:var(--d-ink-2)]">{label}{children}</label>;
}

/** Plan, price and rhythm; used for a new Abo and for a change. */
function TermFields({ f, set, plans, t }) {
  return (
    <>
      <Field label={t('b4a_abo_plan')}>
        <select className="admin-input w-full min-w-0" value={f.plan} onChange={(e) => set('plan', e.target.value)} data-testid="abo-f-plan">
          {plans.map((p) => <option key={p.key} value={p.key}>{p.name}</option>)}
        </select>
      </Field>
      <Field label={`${t('b4a_price_month_net')} *`}>
        <NumberField className="admin-input w-full min-w-0" min={0} required value={f.price} onChange={(n) => set('price', n)}
                     placeholder="€ 0,00" data-testid="abo-f-price" />
      </Field>
      <Field label={t('rsw_f_billing')}>
        <select className="admin-input w-full min-w-0" value={f.billing} onChange={(e) => set('billing', e.target.value)} data-testid="abo-f-billing">
          <option value="monthly">{t('billing_monthly')}</option>
          <option value="quarterly">{t('billing_quarterly')}</option>
        </select>
      </Field>
    </>
  );
}

function DateField({ label, value, onChange, testid, ...rest }) {
  return (
    <Field label={label}>
      <input type="date" className="admin-input w-full min-w-0" value={value || ''} onChange={(e) => onChange(e.target.value)} data-testid={testid} {...rest} />
    </Field>
  );
}

function MonthsFields({ f, set, t }) {
  return (
    <>
      <Field label={t('b4a_f_min')}>
        <input type="number" min={1} max={120} className="admin-input w-full min-w-0" value={f.min} placeholder={t('b4a_abo_min_none')}
               onChange={(e) => set('min', e.target.value)} data-testid="abo-f-min" />
      </Field>
      <Field label={t('b4a_f_notice')}>
        <input type="number" min={0} max={24} className="admin-input w-full min-w-0" value={f.notice} placeholder={t('b4a_open_value')}
               onChange={(e) => set('notice', e.target.value)} data-testid="abo-f-notice" />
      </Field>
    </>
  );
}

function FormBox({ title, hint, onSubmit, onCancel, busy, action, disabled, children, t, testid }) {
  return (
    <form className="px-[18px] py-4 border-t border-[color:var(--d-line)] grid gap-3" data-testid={testid}
          onSubmit={(e) => { e.preventDefault(); onSubmit(); }}>
      <b className="text-[14px] font-semibold">{title}</b>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 items-end">{children}</div>
      {hint && <p className="text-[12.5px] text-[color:var(--d-ink-2)] m-0">{hint}</p>}
      <div className="flex gap-2">
        <button type="submit" className="admin-btn admin-btn-primary admin-btn-sm" disabled={!!busy || disabled} data-testid={`${testid}-save`}>
          {busy === testid && <Loader2 size={12} className="animate-spin" />}{action}
        </button>
        {onCancel && <button type="button" className={BTN} onClick={onCancel}>{t('cancel')}</button>}
      </div>
    </form>
  );
}

export default function AboPanel({ business, plans, onClose, onChanged }) {
  const { t, lang } = useLang();
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [failed, setFailed] = useState(null);
  const [busy, setBusy] = useState('');
  const [open, setOpen] = useState('');     // '' | new | term | terms | cancel
  const [f, setF] = useState({});
  const url = `/api/admin/plans/${business.pro_id}/abo`;
  const set = (k, v) => setF((x) => ({ ...x, [k]: v }));

  const load = useCallback(async () => {
    try {
      const r = await api.get(url);
      setData(r.data);
      setError(''); setFailed(null);
    } catch (e) { setFailed(e); }
  }, [url]);
  // The plan desk's own buttons change the Abo too ("Beenden").
  useEffect(() => { load(); }, [load, business.status, business.plan]);

  const act = async (what, fn) => {
    setBusy(what); setError('');
    try {
      const { data: d } = await fn();
      setData({ abo: d.abo, issuer: d.issuer });
      setOpen('');
      onChanged?.();
    } catch (e) { setError(errText(e, t('w1t_adm_failed'))); }
    setBusy('');
  };

  const abo = data?.abo;
  const issuer = data?.issuer;
  const vat = t(issuer?.small_business ? 'b4a_no_vat' : 'b4a_plus_vat');
  const live = abo && abo.state !== 'ended';
  const start = (what) => {
    const cur = abo?.current;
    const today = abo?.today || new Date().toISOString().slice(0, 10);
    setError('');
    setF({
      plan: (live && cur?.plan) || business.open_request || (business.status === 'active' ? business.plan : plans[0]?.key) || 'solo',
      price: null, billing: (live && cur?.billing) || 'monthly',
      starts: '', own: true, from: abo?.billing_from || '', validFrom: '',
      min: live ? abo.min_term_months ?? '' : '', notice: live ? abo.notice_months ?? '' : '0',
      cancelledOn: today, endsOn: abo?.earliest_end || '', early: false,
    });
    setOpen(what);
  };
  const early = isEarly(f.endsOn, abo?.earliest_end);

  return (
    <ACard title={t('b4a_adm_title', { name: business.business_name || business.email })} testid="abo-panel"
           right={<button type="button" className={BTN} onClick={onClose} aria-label={t('close')} data-testid="abo-close"><X size={14} /></button>}>
      {error && <p className="errbox" role="alert" data-testid="abo-error">{error}</p>}
      {failed && <LoadError error={failed} title={t('w1t_load_error')} compact className="px-4" onRetry={load} />}
      {!data ? (!failed && <Loading />) : (
        <>
          {!abo && open !== 'new' && <p className="acard-empty" data-testid="abo-none">{t('b4a_adm_none')}</p>}
          {abo && (
            <>
              <FRow label={t('b4a_adm_state')}>
                <ATag tone={TONE[abo.state]} testid="abo-panel-state">
                  {t(`b4a_abo_${abo.state}`, { a: isoDe(abo.starts_on), b: isoDe(abo.ends_on) })}
                </ATag>
              </FRow>
              {abo.current && (
                <FRow label={`${abo.current.plan_name} · ${t(`billing_${abo.current.billing}`)}`} testid="abo-panel-price">
                  {fmtEur(abo.current.price_month)} {t('b4a_a_month')} {vat}
                </FRow>
              )}
              <FRow label={t('b4a_abo_min')}>
                {abo.min_term_end ? t('b4a_abo_min_v', { n: abo.min_term_months, d: isoDe(abo.min_term_end) }) : t('b4a_abo_min_none')}
              </FRow>
              <FRow label={t('b4a_abo_notice')}>
                {abo.notice_months == null ? t('b4a_open_value')
                  : t(abo.notice_months === 0 ? 'b4a_abo_monthly' : 'b4a_abo_notice_v', { n: abo.notice_months })}
              </FRow>
              {abo.cancelled_on && <FRow label={t('b4a_abo_cancelled_on')}>{isoDe(abo.cancelled_on)}</FRow>}
              {abo.ends_on ? <FRow label={t('b4a_abo_ends_on')}>{isoDe(abo.ends_on)}</FRow> : (
                <FRow label={t('b4a_abo_earliest')} hint={t('b4a_adm_earliest_hint')} testid="abo-panel-earliest">
                  {abo.earliest_end ? isoDe(abo.earliest_end) : t('b4a_open_value')}
                </FRow>
              )}
              {abo.earlier.length > 0 && (
                <FRow label={t('b4a_adm_earlier')}>
                  {abo.earlier.map((x) => `${isoDe(x.starts_on)} – ${isoDe(x.ends_on)}`).join(', ')}
                </FRow>
              )}
              <div className="px-[18px] py-3 border-t border-[color:var(--d-line)]">
                <b className="block text-[13px] font-semibold mb-1">{t('b4a_history')}</b>
                <TermList terms={abo.terms} t={t} busy={busy} btnClass={BTN} testid="abo-panel-terms"
                          onRemove={live ? (x) => act(x.id, () => api.delete(`${url}/terms/${x.id}`)) : undefined} />
              </div>
            </>
          )}
          {!open && (
            <div className="px-[18px] py-3 border-t border-[color:var(--d-line)] flex flex-wrap gap-2">
              {!live && <button type="button" className="admin-btn admin-btn-primary admin-btn-sm" onClick={() => start('new')} data-testid="abo-new">{t('b4a_adm_new')}</button>}
              {live && <button type="button" className={BTN} onClick={() => start('term')} data-testid="abo-term">{t('b4a_adm_change')}</button>}
              {live && <button type="button" className={BTN} onClick={() => start('terms')} data-testid="abo-terms-edit">{t('b4a_adm_terms')}</button>}
              {live && !abo.ends_on && <button type="button" className={BTN} onClick={() => start('cancel')} data-testid="abo-cancel">{t('b4a_adm_cancel')}</button>}
              {live && abo.ends_on && (
                <button type="button" className={BTN} disabled={!!busy} data-testid="abo-uncancel"
                        onClick={() => act('uncancel', () => api.delete(`${url}/cancel`))}>{t('b4a_adm_uncancel')}</button>
              )}
            </div>
          )}

          {open === 'new' && (
            <FormBox t={t} testid="abo-form-new" title={t('b4a_adm_new')} action={t('b4a_adm_save')} busy={busy}
                     hint={t('b4a_adm_new_hint')} onCancel={() => setOpen('')} disabled={f.price == null || !f.starts}
                     onSubmit={() => act('abo-form-new', () => api.post(url, {
                       plan: f.plan, price_month: f.price, billing: f.billing, starts_on: f.starts,
                       billing_from: f.own ? (f.from || f.starts) : null,
                       min_term_months: whole(f.min), notice_months: whole(f.notice) }))}>
              <TermFields f={f} set={set} plans={plans} t={t} />
              <DateField label={`${t('b4a_abo_start')} *`} value={f.starts} onChange={(v) => set('starts', v)} testid="abo-f-start" required />
              <MonthsFields f={f} set={set} t={t} />
              <BillingFrom f={f} set={set} t={t} fallback={f.starts} />
            </FormBox>
          )}
          {open === 'term' && (
            <FormBox t={t} testid="abo-form-term" title={t('b4a_adm_change')} action={t('b4a_adm_save')} busy={busy}
                     hint={t('b4a_adm_change_hint')} onCancel={() => setOpen('')} disabled={f.price == null || !f.validFrom}
                     onSubmit={() => act('abo-form-term', () => api.post(`${url}/terms`, {
                       plan: f.plan, price_month: f.price, billing: f.billing, valid_from: f.validFrom }))}>
              <TermFields f={f} set={set} plans={plans} t={t} />
              <DateField label={`${t('b4a_f_valid_from')} *`} value={f.validFrom} onChange={(v) => set('validFrom', v)} testid="abo-f-valid" required />
            </FormBox>
          )}
          {open === 'terms' && (
            <FormBox t={t} testid="abo-form-terms" title={t('b4a_adm_terms')} action={t('b4a_adm_save')} busy={busy}
                     hint={t('b4a_adm_terms_hint')} onCancel={() => setOpen('')}
                     onSubmit={() => act('abo-form-terms', () => api.patch(url, {
                       min_term_months: whole(f.min), notice_months: whole(f.notice), billing_from: f.from || null }))}>
              <MonthsFields f={f} set={set} t={t} />
              <DateField label={t('b4a_f_billing_from')} value={f.from} onChange={(v) => set('from', v)} testid="abo-f-from" />
            </FormBox>
          )}
          {open === 'cancel' && (
            <FormBox t={t} testid="abo-form-cancel" title={t('b4a_adm_cancel')} action={t('b4a_adm_cancel_save')} busy={busy}
                     hint={abo.earliest_end ? t('b4a_adm_cancel_hint', { d: isoDe(abo.earliest_end) }) : t('b4a_adm_cancel_open')}
                     onCancel={() => setOpen('')} disabled={!f.cancelledOn || !f.endsOn || (early && !f.early)}
                     onSubmit={() => act('abo-form-cancel', () => api.post(`${url}/cancel`, {
                       cancelled_on: f.cancelledOn, ends_on: f.endsOn, early: !!f.early }))}>
              <DateField label={`${t('b4a_abo_cancelled_on')} *`} value={f.cancelledOn} onChange={(v) => set('cancelledOn', v)} testid="abo-f-cancelled" required />
              <DateField label={`${t('b4a_abo_ends_on')} *`} value={f.endsOn} onChange={(v) => set('endsOn', v)} testid="abo-f-ends" required />
              {early && (
                <label className="flex items-center gap-2 text-[13px] sm:col-span-2">
                  <input type="checkbox" checked={!!f.early} onChange={(e) => set('early', e.target.checked)} data-testid="abo-f-early" />
                  {t('b4a_adm_early')}
                </label>
              )}
            </FormBox>
          )}

          {abo && (
            <div className="px-[18px] py-4 border-t border-[color:var(--d-line)]" data-testid="abo-billing">
              <b className="block text-[14px] font-semibold mb-1">{t('b4a_adm_invoices')}</b>
              {abo.invoices.blocked === 'not_billed'
                ? <p className="text-[13px] m-0" data-testid="abo-not-billed">{t('b4a_adm_not_billed')}</p> : (
                  <>
                    <p className="text-[12.5px] text-[color:var(--d-ink-2)] mt-0 mb-2">
                      {t('b4a_adm_invoices_from', { d: isoDe(abo.billing_from) })} {t('b4a_rules')}
                    </p>
                    {!issuer.ready && (
                      <div className="rounded-lg p-3 mb-2 bg-[#fbeee0] text-[13px] text-[#7a4a10]" role="status" data-testid="abo-issuer-missing">
                        <b className="block">{t('b4a_adm_missing')}</b>
                        <ul className="list-disc pl-5 my-1">
                          {issuer.missing.map((m) => <li key={m.code} data-code={m.code}>{lang === 'de' ? m.de : m.en}</li>)}
                        </ul>
                        {t('b4a_adm_missing_where')}
                      </div>
                    )}
                    <PeriodList billing={abo.invoices} t={t} busy={busy} links={false} btnClass={BTN} testid="abo-periods"
                                onDrafts={() => act('drafts', () => api.post(`${url}/drafts`))}
                                onRedraft={(p) => act(p.id, () => api.post(`${url}/periods/${p.id}/redraft`))} />
                    <p className="text-[12.5px] text-[color:var(--d-ink-2)] mt-2 mb-0">
                      {t('b4a_adm_where')} <Link to="/my-invoices" className="underline">{t('b4a_adm_where_link')}</Link>
                    </p>
                  </>
                )}
              <p className="text-[12.5px] text-[color:var(--d-ink-2)] mt-2 mb-0">{t('b4a_adm_unpaid')}</p>
            </div>
          )}
        </>
      )}
    </ACard>
  );
}

function BillingFrom({ f, set, t, fallback }) {
  return (
    <>
      <label className="flex items-center gap-2 text-[13px]">
        <input type="checkbox" checked={!!f.own} onChange={(e) => set('own', e.target.checked)} data-testid="abo-f-own" />
        {t('b4a_f_own')}
      </label>
      {f.own && <DateField label={t('b4a_f_billing_from')} value={f.from || fallback} onChange={(v) => set('from', v)} testid="abo-f-from" />}
    </>
  );
}
