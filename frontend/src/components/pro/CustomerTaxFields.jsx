import React from 'react';
import api from '../../api/client';
import { onAccountChange } from '../../utils/userScope';
import { COUNTRIES, VAT_EXAMPLE, vatIdProblem } from '../../utils/euVat';

/** "Österreich" in German, "Austria" in English, from the browser's own
 *  tables rather than a list of 29 names in four languages. */
export function countryName(code, lang) {
  try {
    return new Intl.DisplayNames([lang || 'de'], { type: 'region' }).of(code) || code;
  } catch {
    return code;
  }
}

/**
 * The three facts the VAT treatment turns on: where the customer is, their
 * UID, and whether they are a Bauleister.
 *
 * None of them could be entered. The country defaulted to Austria for every
 * customer, so a Berlin customer's invoice printed "10115 Berlin / AT", and
 * the Bauleister flag that §13b / § 19 Abs. 1a hang on had no field at all.
 * Shared by every customer form so the three cannot drift apart again.
 *
 * `form` holds `country`, `vat_id`, `is_bauleister` and `type`; `set(k, v)`
 * writes one of them.
 */
export default function CustomerTaxFields({ form, set, t, lang, labelled = false }) {
  const country = form.country || 'AT';
  const business = form.type === 'business';
  /* A private customer may still carry a UID from before; it stays visible
     so it can be corrected or cleared, not edited blind. */
  const showVat = business || !!form.vat_id;
  const problem = showVat ? vatIdProblem(form.vat_id, country) : null;
  const wrap = (label, el) => (labelled ? (
    <label className="block">
      <span className="block text-[11px] font-bold text-ink-muted mb-1">{label}</span>
      {el}
    </label>
  ) : el);

  return (
    <div className="space-y-3" data-testid="customer-tax-fields">
      {wrap(t('cp_country'), (
        <select className="input w-full" value={country} aria-label={t('cp_country')}
                onChange={(e) => set('country', e.target.value)} data-testid="customer-country">
          {COUNTRIES.map((c) => (
            <option key={c} value={c}>{countryName(c, lang)}</option>
          ))}
        </select>
      ))}

      {showVat && wrap(t('vat_id') || 'UID-Nummer', (
        <input className={`input w-full ${problem ? '!border-red-warn' : ''}`}
               value={form.vat_id || ''} aria-label={t('vat_id') || 'UID-Nummer'}
               placeholder={labelled ? (VAT_EXAMPLE[country] || '') : (t('vat_id') || 'UID-Nummer')}
               aria-invalid={!!problem}
               onChange={(e) => set('vat_id', e.target.value)} data-testid="customer-vat-id" />
      ))}
      {problem && (
        <p className="text-[12px] text-red-warn -mt-2" data-testid="customer-vat-problem">
          {problem === 'country'
            ? t('cp_vat_wrong_country')
            : t('cp_vat_format', { ex: VAT_EXAMPLE[country] || `${country}…` })}
        </p>
      )}

      {business && (
        <label className="flex items-start gap-2.5 text-[13px] text-ink cursor-pointer">
          <input type="checkbox" className="mt-0.5 h-4 w-4 accent-teal"
                 checked={!!form.is_bauleister}
                 onChange={(e) => set('is_bauleister', e.target.checked)}
                 data-testid="customer-bauleister" />
          <span>
            <b className="block">{t('cp_bauleister')}</b>
            <span className="text-[12px] text-ink-muted">{t('cp_bauleister_help')}</span>
          </span>
        </label>
      )}
    </div>
  );
}

let proCountry = null;
// Another account on this browser has another country.
onAccountChange(() => { proCountry = null; });
/** The pro's own invoice country, which is where most of their customers
 *  are and therefore the right default for a new one. Fetched once. */
export function useProCountry() {
  const [c, setC] = React.useState(null);
  React.useEffect(() => {
    let live = true;
    if (!proCountry) {
      proCountry = api.get('/api/profile/pro')
        .then(({ data }) => (data?.invoice_country || 'AT').toUpperCase())
        .catch(() => { proCountry = null; return 'AT'; });
    }
    proCountry.then((v) => { if (live) setC(v); });
    return () => { live = false; };
  }, []);
  return c;
}
