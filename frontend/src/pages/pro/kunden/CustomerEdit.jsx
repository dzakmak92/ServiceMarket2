import React from 'react';
import { AlertCircle, Loader2, Save, Trash2 } from 'lucide-react';
import CustomerTaxFields from '../../../components/pro/CustomerTaxFields';
import { normaliseVatId } from '../../../utils/euVat';
import { fmtDate } from '../../../utils/money';
import { plzMode } from './contact';

const Field = ({ label, children }) => (
  <label className="block">
    <span className="block text-xs text-ink-muted mb-1">{label}</span>
    {children}
  </label>
);

/**
 * The customer's record, editable: the same form on the phone (inline, as
 * before) and on the desk (in a dialog from the Kundenakte). State, saving
 * and the VIES check stay in CustomerDetailPage.
 *
 * Labelled rather than placeholdered. A create form starts empty so a
 * placeholder reads as a label; an edit form arrives full, the placeholder
 * never renders, and the card becomes a column of unexplained values.
 */
export function CustomerEditForm({ form, set, customer, vies, checking, onCheck, onSave, saving, error, t, lang, bare }) {
  return (
    <form onSubmit={onSave} className={`${bare ? '' : 'card-lg mb-4 '}space-y-3`} data-testid="customer-edit-form">
      <div className="flex gap-2">
        {['private', 'business'].map((kind) => (
          <button key={kind} type="button" onClick={() => set('type', kind)}
                  className={form.type === kind ? 'chip-active' : 'chip'}>
            {kind === 'private' ? t('private') : t('business')}
          </button>
        ))}
      </div>

      <Field label={`${t('name')} *`}>
        <input className="input w-full" required value={form.name}
               onChange={(e) => set('name', e.target.value)}
               data-testid="customer-edit-name" />
      </Field>

      {form.type === 'business' && (
        <Field label={t('company_name')}>
          <input className="input w-full" value={form.company_name}
                 onChange={(e) => set('company_name', e.target.value)} />
        </Field>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <Field label={t('email')}>
          <input className="input w-full" type="email" value={form.email}
                 onChange={(e) => set('email', e.target.value)} />
        </Field>
        <Field label={t('phone')}>
          <input className="input w-full" type="tel" inputMode="tel" value={form.phone}
                 onChange={(e) => set('phone', e.target.value)} />
        </Field>
      </div>

      <Field label={t('address')}>
        <input className="input w-full" value={form.address}
               onChange={(e) => set('address', e.target.value)} />
      </Field>

      <div className="grid grid-cols-3 gap-3">
        <Field label={t('postal_code')}>
          <input className="input w-full" inputMode={plzMode(form.country)} value={form.postal_code}
                 onChange={(e) => set('postal_code', e.target.value)} />
        </Field>
        <div className="col-span-2">
          <Field label={t('city')}>
            <input className="input w-full" value={form.city}
                   onChange={(e) => set('city', e.target.value)} />
          </Field>
        </div>
      </div>

      {/* Country, UID and Bauleister decide the VAT treatment, so a typo
          here is a wrong invoice, not an untidy record. */}
      <CustomerTaxFields form={form} set={set} t={t} lang={lang} labelled />
      {form.type === 'business' && customer.vat_id && (
        <VatStatus customer={customer} vies={vies} checking={checking}
                   dirty={normaliseVatId(form.vat_id) !== customer.vat_id
                          || form.country !== customer.country}
                   onCheck={onCheck} t={t} />
      )}

      <Field label={t('notes')}>
        <textarea className="input w-full" rows={2} value={form.notes}
                  onChange={(e) => set('notes', e.target.value)} />
      </Field>

      {error && (
        <div role="alert" className="flex items-start gap-2 text-[13px] text-red-warn" data-testid="customer-detail-error">
          <AlertCircle size={16} className="mt-0.5 shrink-0" /><span>{error}</span>
        </div>
      )}

      <button type="submit" className="btn-primary w-full" disabled={saving || !form.name.trim()}
              data-testid="customer-edit-save">
        {saving ? <Loader2 size={16} className="animate-spin mx-auto" />
                : <><Save size={16} className="inline mr-1" />{t('save')}</>}
      </button>
    </form>
  );
}

/** Whether the stored UID has been confirmed, and the button that asks VIES. */
export function VatStatus({ customer, vies, checking, dirty, onCheck, t }) {
  const at = customer.vat_id_validated_at;
  let line = at ? t('cp_vat_ok', { date: fmtDate(at) }) : t('cp_vat_unchecked');
  let tone = at ? 'text-green-pos' : 'text-ink-muted';
  if (vies?.status === 'invalid') { line = t('cp_vat_invalid'); tone = 'text-red-warn'; }
  if (vies?.status === 'unavailable') { line = t('cp_vat_unavailable'); tone = 'text-amber-text'; }
  return (
    <div className="rounded-xl border border-sm-border bg-row px-3 py-2.5 space-y-1.5"
         data-testid="customer-vat-status">
      <p className={`text-[12.5px] font-bold ${tone}`}>{line}</p>
      {vies?.status === 'valid' && (vies.name || vies.address) && (
        <p className="text-[12px] text-ink-muted whitespace-pre-line">
          {t('cp_vat_registered')}: {[vies.name, vies.address].filter(Boolean).join('\n')}
        </p>
      )}
      {dirty ? (
        <p className="text-[12px] text-ink-muted">{t('cp_vat_save_first')}</p>
      ) : (
        <button type="button" onClick={onCheck} disabled={checking}
                className="btn-secondary !text-[12.5px] !py-1.5" data-testid="customer-vat-check">
          {checking ? <Loader2 size={14} className="animate-spin mx-auto" /> : t('cp_vat_check')}
        </button>
      )}
    </div>
  );
}

/** Soft delete, explained, with a confirm step. */
export function DeleteBox({ confirm, setConfirm, onRemove, saving, t, bare }) {
  return (
    <div className={bare ? '' : 'card-lg'}>
      <p className="text-sm text-ink-muted">{t('cust_delete_help')}</p>
      {confirm ? (
        <div className="flex gap-2 mt-3">
          <button type="button" className="btn-primary text-sm bg-red-warn"
                  disabled={saving} onClick={onRemove} data-testid="customer-delete-confirm">
            {saving ? <Loader2 size={14} className="animate-spin" /> : t('cust_delete_confirm')}
          </button>
          <button type="button" className="btn-secondary text-sm"
                  onClick={() => setConfirm(false)}>{t('cancel')}</button>
        </div>
      ) : (
        <button type="button" className="btn-ghost text-sm text-red-warn mt-2"
                onClick={() => setConfirm(true)} data-testid="customer-delete">
          <Trash2 size={14} className="inline mr-1" />{t('delete')}
        </button>
      )}
    </div>
  );
}
