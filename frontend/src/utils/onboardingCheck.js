import { isValidIban, normalizeIban } from './ibanBicLookup.js';
import { vatIdProblem } from './vatId.js';

/* What is missing or wrong on a step of the sign-up, and the entries kept
   while it lasts. Free of React, so onboardingCheck.test.mjs runs it. */

export const WHERE_PREFILL = ['country', 'city'];
export const BUSINESS_PREFILL = ['company_name', 'address', 'postal_code', 'phone', 'website'];
export const PLZ_DIGITS = { AT: 4, DE: 5 };

/**
 * @param s.handled  (field) => false while an invite's entry waits for its OK
 * @returns {Object} field -> [translation key, its values]; empty = step is fine
 */
export function stepProblems(step, { form, country, trades, klein, tax, handled = () => true }) {
  const out = {};
  const put = (k, key, vars) => { if (!out[k]) out[k] = [key, vars]; };
  if (step === 1) {
    if (!form.city.trim()) put('city', 'onboarding_pick_city');
    WHERE_PREFILL.forEach((k) => { if (!handled(k)) put(k, 'w2h_prefill_open'); });
  }
  if (step === 2 && !trades.length) put('trades', 'onboarding_pick_trade');
  if (step === 3) {
    // The order of the screen: the first one gets the cursor.
    for (const k of ['company_name', 'address', 'postal_code', 'city', 'contact_person']) {
      const v = form[k].trim();
      if (!v) put(k, 'sf_err_fill');
      else if (k === 'postal_code') {
        const n = PLZ_DIGITS[country];
        if (n && !new RegExp(`^\\d{${n}}$`).test(v)) put(k, 'sf_err_plz', { n });
      } else if (v.length < 2) put(k, 'sf_err_short');
    }
    const web = form.website.trim();
    if (web && (/\s/.test(web) || !web.includes('.'))) put('website', 'w2h_website_bad');
    BUSINESS_PREFILL.forEach((k) => { if (!handled(k)) put(k, 'w2h_prefill_open'); });
    if (klein === null) put('is_kleinunternehmer', 'sf_err_klein');
    const vat = vatIdProblem(tax.vat_id);
    if (vat) put('vat_id', vat);
    if (normalizeIban(tax.bank_iban) && !isValidIban(tax.bank_iban)) put('bank_iban', 'w1s_iban_invalid');
  }
  return out;
}

const KEY = (id) => `sm_onboarding_${id}`;

/** What this account typed in this tab before a reload, or null. */
export function readDraft(id, store = window.sessionStorage) {
  try { return JSON.parse(store.getItem(KEY(id))) || null; } catch { return null; }
}

/** Keep it, or forget it with `null`. Only in the tab: it holds an IBAN. */
export function writeDraft(id, draft, store = window.sessionStorage) {
  try {
    if (draft) store.setItem(KEY(id), JSON.stringify(draft));
    else store.removeItem(KEY(id));
  } catch { /* storage full or blocked: the form still works */ }
}
