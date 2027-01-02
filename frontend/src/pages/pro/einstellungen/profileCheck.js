import { isBicOk, isValidIban, normalizeIban } from '../../../utils/ibanBicLookup.js';
import { vatIdProblem } from '../../../utils/vatId.js';
import { reviewUrlOk } from '../../../components/pro/followupLogic.js';

/* The settings fields the server may refuse: where each one is, and what is
   wrong with a value. Free of React, so profileCheck.test.mjs runs it. */

/** field -> [section, label key] */
export const FIELD_AT = {
  business_name: ['about_me', 'settings_business_name'],
  website: ['about_me', 'w2h_website'],
  hourly_rate: ['about_me', 'settings_hourly_rate'],
  years_experience: ['about_me', 'settings_years_exp'],
  review_url: ['about_me', 'b5jo_url_label'],
  business_address: ['invoice_details', 'settings_address_street'],
  vat_id: ['invoice_details', 'inv_set_vat_id'],
  bank_iban: ['invoice_details', 'settings_iban'],
  bank_bic: ['invoice_details', 'settings_bic'],
};

const website = (v) => !v.trim() || (!/\s/.test(v.trim()) && v.includes('.'));
const RULES = {
  business_name: (v) => (v.trim() ? null : 'sf_err_name'),
  business_address: (v) => (v.trim() ? null : 'sf_err_address'),
  website: (v) => (website(v) ? null : 'w2h_website_bad'),
  review_url: (v) => (reviewUrlOk(v) ? null : 'b5jo_url_bad'),
  years_experience: (v) => (Number.isInteger(v) && v >= 0 && v <= 80 ? null : 'sf_err_years'),
  vat_id: vatIdProblem,
  bank_iban: (v) => (!normalizeIban(v) || isValidIban(v) ? null : 'w1s_iban_invalid'),
  bank_bic: (v) => (isBicOk(v) ? null : 'set_bic_format'),
};

/** Wrong fields among the changed ones: { field: translation key }. What was
 *  saved long ago is not checked, or an old mistake would block every save. */
export function profileProblems(changed) {
  const out = {};
  for (const [k, rule] of Object.entries(RULES)) {
    const key = k in changed ? rule(changed[k] ?? '') : null;
    if (key) out[k] = key;
  }
  return out;
}

/** The countries whose VAT the server can calculate, with their standard rate. */
export const TAX_RATE = { AT: 20, DE: 19 };

/**
 * What to say under the business country about the VAT of new invoices.
 * @returns {{ kind: 'now'|'next'|'other'|'fix', country }}
 *   next   saving changes the tax country to `country`
 *   fix    saved with a tax country that does not fit the address
 *   other  no rates for this country: it stays at `country`
 */
export function taxCountryNote(chosen, savedCountry, taxCountry) {
  const tax = taxCountry || 'AT';
  if (!TAX_RATE[chosen]) return { kind: 'other', country: tax };
  if (chosen === tax) return { kind: 'now', country: tax };
  return { kind: chosen === savedCountry ? 'fix' : 'next', country: chosen };
}
