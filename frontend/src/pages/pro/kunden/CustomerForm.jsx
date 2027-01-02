import React from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, Loader2 } from 'lucide-react';
import CustomerTaxFields from '../../../components/pro/CustomerTaxFields';
import { plzMode } from './contact';

/**
 * The new-customer form, with the duplicate question the server asks
 * (409 with candidates). The same form on the phone (inline, as before)
 * and on the desk (in a dialog); state and saving stay in CustomersPage.
 */
export default function CustomerForm({ form, set, onSubmit, onForce, saving, error, dupes, proCountry, t, lang, bare }) {
  return (
    <form onSubmit={onSubmit} className={`${bare ? '' : 'card-lg mb-4 '}space-y-3`} data-testid="customer-form">
      <div className="flex gap-2">
        {['private', 'business'].map((kind) => (
          <button
            key={kind}
            type="button"
            onClick={() => set('type', kind)}
            className={form.type === kind ? 'chip-active' : 'chip'}
            data-testid={`customer-type-${kind}`}
          >
            {kind === 'private' ? (t('private') || 'Privat') : (t('business') || 'Firma')}
          </button>
        ))}
      </div>

      <input className="input w-full" required placeholder={`${t('name') || 'Name'} *`}
             value={form.name} onChange={(e) => set('name', e.target.value)} data-testid="customer-name" />

      {form.type === 'business' && (
        <input className="input w-full" placeholder={t('company_name') || 'Firmenname'}
               value={form.company_name} onChange={(e) => set('company_name', e.target.value)} />
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <input className="input" type="email" placeholder={t('email') || 'E-Mail'}
               value={form.email} onChange={(e) => set('email', e.target.value)} />
        <input className="input" type="tel" inputMode="tel" placeholder={t('phone') || 'Telefon'}
               value={form.phone} onChange={(e) => set('phone', e.target.value)} />
      </div>

      <input className="input w-full" placeholder={t('address') || 'Adresse'}
             value={form.address} onChange={(e) => set('address', e.target.value)} />

      <div className="grid grid-cols-3 gap-3">
        <input className="input" inputMode={plzMode(form.country || proCountry)} placeholder={t('postal_code') || 'PLZ'}
               value={form.postal_code} onChange={(e) => set('postal_code', e.target.value)} />
        <input className="input col-span-2" placeholder={t('city') || 'Ort'}
               value={form.city} onChange={(e) => set('city', e.target.value)} />
      </div>

      {/* Country, UID and Bauleister: what the VAT treatment turns on. */}
      <CustomerTaxFields form={{ ...form, country: form.country || proCountry || 'AT' }}
                         set={set} t={t} lang={lang} />

      <textarea className="input w-full" rows={2} placeholder={t('notes') || 'Notizen'}
                value={form.notes} onChange={(e) => set('notes', e.target.value)} />

      {dupes && (
        <div className="rounded-2xl border border-amber-text/40 bg-paper p-3 space-y-2"
             data-testid="customer-dupes">
          <p className="text-[13px] text-ink font-bold">{t('cp_dupe_title')}</p>
          <p className="text-[12px] text-ink-muted">{t('cp_dupe_help')}</p>
          {dupes.map((c) => (
            <Link key={c.id} to={`/customers/${c.id}`} data-testid="customer-dupe-open"
                  className="block rounded-xl border border-sm-border px-3 py-2 text-[13px] text-ink">
              <b>{t('cp_dupe_open', { name: c.company_name || c.name })}</b>
              <span className="block text-[12px] text-ink-muted">
                {[c.address, [c.postal_code, c.city].filter(Boolean).join(' '), c.email, c.phone]
                  .filter(Boolean).join(' · ')}
              </span>
            </Link>
          ))}
          <button type="button" className="btn-secondary w-full" disabled={saving}
                  onClick={onForce} data-testid="customer-dupe-force">
            {t('cp_dupe_force')}
          </button>
        </div>
      )}

      {error && (
        <div role="alert" className="flex items-start gap-2 text-[13px] text-red-warn" data-testid="customer-error">
          <AlertCircle size={16} className="mt-0.5 shrink-0" /><span>{error}</span>
        </div>
      )}

      <button type="submit" disabled={saving || !form.name.trim()}
              className="btn-primary w-full" data-testid="customer-save">
        {saving ? <Loader2 size={16} className="animate-spin mx-auto" /> : (t('save') || 'Speichern')}
      </button>
    </form>
  );
}
