/* Words and figures the inbox list and the Akte share. */
import { fmtEur0, fmtEurBare, moneyLocale } from '../../../utils/money';
import { ageOf } from './anfragenLogic';

/** "vor 25 Min.", "gestern", "vor 4 Tagen", "2. Nov." */
export function ageText(iso, t) {
  const a = ageOf(iso);
  if (!a) return '';
  if (a.k === 'date') return a.date.toLocaleDateString(moneyLocale(), { day: 'numeric', month: 'short' });
  return t(`anf_age_${a.k}`, { n: a.n });
}

/** "€ 840 – 1.550": the currency sign once. */
export const rangeText = (low, high) => `${fmtEur0(low)} – ${fmtEurBare(high)}`;
