/**
 * Countries a customer can be in, and what a UID looks like in each.
 *
 * The same patterns as `backend/services/eu_vat.py`, which is the one that
 * decides: this copy only lets the form say "that is not an Austrian UID"
 * while the pro is still typing, instead of after the save.
 */

// AT and DE first: they are where the pros and almost all customers are.
export const COUNTRIES = [
  'AT', 'DE', 'IT', 'CH', 'LI', 'SI', 'HU', 'SK', 'CZ', 'PL', 'HR', 'NL', 'BE',
  'LU', 'FR', 'ES', 'PT', 'DK', 'SE', 'FI', 'IE', 'EE', 'LV', 'LT', 'RO', 'BG',
  'GR', 'CY', 'MT',
];

/* Greece prints its UIDs with "EL", not "GR". */
const VAT_PREFIX = { GR: 'EL' };

const VAT_RE = {
  AT: /^ATU\d{8}$/,
  BE: /^BE[01]\d{9}$/,
  BG: /^BG\d{9,10}$/,
  CY: /^CY\d{8}[A-Z]$/,
  CZ: /^CZ\d{8,10}$/,
  DE: /^DE\d{9}$/,
  DK: /^DK\d{8}$/,
  EE: /^EE\d{9}$/,
  GR: /^EL\d{9}$/,
  ES: /^ES[A-Z0-9]\d{7}[A-Z0-9]$/,
  FI: /^FI\d{8}$/,
  FR: /^FR[A-HJ-NP-Z0-9]{2}\d{9}$/,
  HR: /^HR\d{11}$/,
  HU: /^HU\d{8}$/,
  IE: /^IE\d[A-Z0-9+*]\d{5}[A-Z]{1,2}$/,
  IT: /^IT\d{11}$/,
  LT: /^LT(\d{9}|\d{12})$/,
  LU: /^LU\d{8}$/,
  LV: /^LV\d{11}$/,
  MT: /^MT\d{8}$/,
  NL: /^NL\d{9}B\d{2}$/,
  PL: /^PL\d{10}$/,
  PT: /^PT\d{9}$/,
  RO: /^RO\d{2,10}$/,
  SE: /^SE\d{12}$/,
  SI: /^SI\d{8}$/,
  SK: /^SK\d{10}$/,
};

/** Spaces, dots and dashes out, upper case: "atu 1234 5678" is a fine way to
 *  type ATU12345678. */
export const normaliseVatId = (v) => String(v || '').replace(/[\s.\-/]/g, '').toUpperCase();

/** The example shown under the field for a country. */
export const VAT_EXAMPLE = { AT: 'ATU12345678', DE: 'DE123456789' };

/**
 * null when there is nothing to say, otherwise 'format' (wrong shape for the
 * country) or 'country' (a UID from another country than the one chosen).
 * Countries outside the EU have no UID in this sense and are not checked.
 */
export function vatIdProblem(vatId, country) {
  const v = normaliseVatId(vatId);
  if (!v) return null;
  const c = (country || 'AT').toUpperCase();
  const re = VAT_RE[c];
  if (!re) return null;
  const prefix = VAT_PREFIX[c] || c;
  if (!v.startsWith(prefix) && /^[A-Z]{2}/.test(v) && Object.values(VAT_PREFIX).concat(Object.keys(VAT_RE)).includes(v.slice(0, 2))) {
    return 'country';
  }
  return re.test(v) ? null : 'format';
}
