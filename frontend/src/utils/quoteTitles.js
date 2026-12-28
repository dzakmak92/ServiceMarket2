/**
 * Titel grouping for multi-trade quotes (E23) — the same rule as
 * backend/services/quote_titles.py, which prints the PDF.
 *
 * A quote whose lines come from two or more trades (`line.trade`, written by
 * the estimator since migration 085) is shown by Titel: one heading per
 * Gewerk, in the order of its first line, with OZ numbers 1.1, 1.2, 2.1 and a
 * subtotal. A line without a trade — typed into the quote, or older than 085 —
 * belongs to the Titel of the line above it (at the top: the one below).
 * Single-trade and hand-written quotes return null and render as before.
 *
 * `items` are `{ line, ...anything }` pairs so callers can keep an index or an
 * id alongside; `tradeOf(item)` reads the trade.
 */
export function groupTitles(items, tradeOf = (it) => it?.trade) {
  if (!items?.length) return null;
  const trades = items.map((it) => tradeOf(it) || null);
  if (new Set(trades.filter(Boolean)).size < 2) return null;
  let last = null;
  const filled = trades.map((tr) => { last = tr || last; return last; });
  const first = trades.find(Boolean);
  const out = [];
  const byTrade = {};
  items.forEach((it, i) => {
    const tr = filled[i] || first;
    if (!byTrade[tr]) {
      byTrade[tr] = { n: out.length + 1, trade: tr, items: [] };
      out.push(byTrade[tr]);
    }
    byTrade[tr].items.push(it);
  });
  return out;
}

/** Ordnungszahl: Titel 2, third position -> "2.3". */
export const oz = (n, i) => `${n}.${i}`;
