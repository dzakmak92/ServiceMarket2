/* The BMD / RZL settings form: which entries it shows and what it sends.
   Kept apart from the card so it can be tested without a browser. */

export const EMPTY = {
  system: 'bmd', layout: 'ntcs', customer_start: '20000', collective: '', bank: '', cash: '',
  revenue: {}, expense: {}, bmd_codes: {}, rzl_keys: {}, rzl_special: {}, symbols: {},
};

/* The four files, in the order the adviser imports them. */
export const KINDS = ['customers', 'invoices', 'payments', 'expenses'];

export function toForm(settings) {
  const s = settings || {};
  return Object.fromEntries(Object.entries(EMPTY).map(([k, d]) =>
    [k, typeof d === 'object' ? { ...(s[k] || {}) } : (s[k] ?? d)]));
}

export const onlyDigits = (v, max = 9) => String(v || '').replace(/[^0-9]/g, '').slice(0, max);

/* Entries the year needs that are still empty, as translation keys or, for a
   line of the lists, its name. `form` is the unsaved state on screen. */
export function missing(form, data) {
  const out = [];
  const needs = data?.needs || {};
  if (needs.bank && !form.bank) out.push({ key: 'b5bm_bank' });
  if (needs.cash && !form.cash) out.push({ key: 'b5bm_cash' });
  if (needs.collective && !form.collective) out.push({ key: 'b5bm_collective' });
  for (const x of data?.treatments || []) {
    if (!form.revenue[x.key]) out.push({ key: 'b5bm_revenue', name: x.label });
    if (form.system === 'bmd' && !x.bmd_default && !form.bmd_codes[x.key]) {
      out.push({ key: 'b5bm_bmd_code', name: x.label });
    }
    if (form.system === 'rzl' && !x.rzl_default && !form.rzl_keys[x.key]) {
      out.push({ key: 'b5bm_rzl_key', name: x.label });
    }
  }
  for (const c of data?.categories || []) if (!form.expense[c]) out.push({ key: 'b5bm_expense', name: c });
  return out;
}

export function downloadPath(kind, year, quarter) {
  return `/api/tax/exports/fibu/${kind}.csv?year=${year}${quarter ? `&quarter=${quarter.slice(1)}` : ''}`;
}
