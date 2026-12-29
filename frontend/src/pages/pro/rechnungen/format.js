/* Figures and dates as the Rechnungen screens print them. */
import { moneyLocale } from '../../../utils/money';
import { dayOf } from './rechnungenLogic';

/** "1.188,00": two decimals, no currency sign — for table columns that say
 *  "€" once in the heading. Built from the currency formatter so grouping
 *  matches every other amount on the page. */
export const bare2 = (v) => new Intl.NumberFormat(moneyLocale(), {
  style: 'currency', currency: 'EUR', minimumFractionDigits: 2, maximumFractionDigits: 2,
}).formatToParts(Number(v || 0))
  .filter((p) => p.type !== 'currency')
  .map((p) => p.value)
  .join('')
  .trim();

/** "27.11." — day and month, for table cells. */
export const ddmm = (v) => {
  const d = dayOf(v);
  return d ? d.toLocaleDateString(moneyLocale(), { day: '2-digit', month: '2-digit' }) : '–';
};

/** "27.11.2026". */
export const ddmmyyyy = (v) => {
  const d = dayOf(v);
  return d ? d.toLocaleDateString(moneyLocale(), { day: '2-digit', month: '2-digit', year: 'numeric' }) : '–';
};

/** "Dezember 2026" / "Dez." */
export const monthName = (date = new Date(), style = 'long') => date.toLocaleDateString(moneyLocale(), { month: style });
