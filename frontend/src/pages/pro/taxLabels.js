import { fmtPct } from '../../utils/money';

const KEYS = {
  standard: 'tax_treat_standard',
  reduced: 'tax_treat_reduced',
  reduced_alt: 'tax_treat_reduced',
  zero: 'tax_treat_zero',
  kleinunternehmer: 'tax_treat_klein',
  reverse_charge_13b: 'tax_treat_rc',
  intra_eu: 'tax_treat_eu',
  export: 'tax_treat_export',
};

/** "20 % Normalsatz", "Reverse Charge": a VAT row in words. A kind this list
 *  does not know shows its rate alone, never the database's own name. */
export function treatmentLabel(t, treatment, rate) {
  const r = fmtPct(rate);
  return KEYS[treatment] ? t(KEYS[treatment], { r }) : r;
}
