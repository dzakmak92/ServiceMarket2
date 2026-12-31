/**
 * From an article of a catalogue to a quote line, a job material or an
 * Einkaufspreis. The figures are copied: nothing on the quote refers back to
 * the catalogue, so a later price list changes no quote.
 */
import { sellFromEk } from '../pages/pro/estimateCardLogic.js';
import { cutText } from './datanorm.js';

const r2 = (n) => Math.round((n + Number.EPSILON) * 100) / 100;

/**
 * What one unit costs, in cents a document can carry. A screw at 3,40 per 100
 * is 0,034 each, and 0,03 would be 12 % off; so where rounding to cents would
 * change the price by more than half a percent, the unit becomes the
 * catalogue's own and the price the one printed there, or the next of 10, 100
 * and 1000 that fits (a CSV may list 0,004 a piece). The sign keeps a
 * quantity readable: "3 × 100 Stk", not "3 100 Stk".
 */
export function costOf(a) {
  if (a.ek == null) return { ek: null, unit: a.unit, packed: false };
  const off = (n) => Math.abs(r2(a.ek * n) - a.ek * n) > a.ek * n * 0.005;
  if (!off(1)) return { ek: r2(a.ek), unit: a.unit, packed: false };
  const sizes = [...(a.price_unit > 1 ? [a.price_unit] : []), 10, 100, 1000];
  const n = sizes.find((x) => !off(x)) || 1000;
  return { ek: r2(a.ek * n), unit: `× ${n} ${a.unit}`, packed: true };
}

/** A line for QuoteEditorPage: sales price from the business's own Aufschlag,
 *  the Einkaufspreis beside it (`ek_net`, which no customer document shows). */
export function quoteLine(a, { qty, pct, long }) {
  const { ek, unit } = costOf(a);
  return {
    kind: 'material', description: cutText(a.name, 300), qty, unit,
    unit_price: ek == null ? 0 : sellFromEk(ek, pct),
    waste_factor: 0, discount_pct: 0, is_optional: false, is_selected: true,
    ...(ek == null ? {} : { ek_net: ek }),
    ...(long && a.long_text ? { detail: a.long_text } : {}),
  };
}

/** The body for POST /api/jobs/{id}/materials. The list is for the buyer, so
 *  the article number goes with the name. */
export function jobMaterial(a, qty) {
  const { ek, unit } = costOf(a);
  const tail = ` (${a.article_no})`;
  return {
    name: cutText(a.name, 200 - tail.length) + tail, qty, unit,
    planned_cost: ek ?? 0, supplier: a.supplier, barcode: a.ean || null,
  };
}

/** The Einkaufspreis for a position counted in another unit: a bucket at 80,00
 *  that is enough for 40 m² costs 2,00 per m². Four decimals, as the
 *  calculation rounds only the sales price. */
export function ekPer(a, reach) {
  if (a.ek == null || !(reach > 0)) return null;
  return Math.round((a.ek / reach) * 10000) / 10000;
}

const plain = (u) => String(u || '').trim().toLowerCase()
  .replace('²', '2').replace('³', '3').replace(/^(pcs|st|stück|stueck)$/, 'stk');
export const sameUnit = (a, b) => plain(a) === plain(b);
