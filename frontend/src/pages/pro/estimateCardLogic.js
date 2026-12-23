/* The calculator card's decisions that are not drawing: which questions it
   shows, which answers it sends, what each Zustand/Zugang option costs and how
   the price is held against the catalogue band. Kept free of React and JSX so
   `estimateCardLogic.test.mjs` can run it under plain node against the real
   survey of every offered job. */

/** The quantity question, which is the one field that is always editable. */
export function qtyQuestion(form) {
  return (form || []).find((q) => q.is_quantity)
      || (form || []).find((q) => q.affects === 'qty' && q.type === 'number');
}

/** The shared price levers: building condition and access. */
export const isLever = (q) => q.affects === 'condition' || q.affects === 'access';

/**
 * The questions drawn under the quantity, Zustand and Zugang first.
 *
 * They were filtered out (`q.key !== 'condition' && q.key !== 'access'`), so
 * every card quoted an empty flat on the ground floor: the answers were sent
 * at their defaults with no control to change them, and an occupied Altbau up
 * a narrow stair came out ×1.37–1.48 too cheap. They lead because they move
 * the price more than any other answer on the form.
 */
export function cardFields(form) {
  const qq = qtyQuestion(form);
  const rest = (form || []).filter((q) => q !== qq);
  return [...rest.filter(isLever), ...rest.filter((q) => !isLever(q))];
}

/** Every default except the quantity, which somebody has to type. */
export function seedAnswers(form) {
  const qq = qtyQuestion(form);
  const seed = {};
  (form || []).forEach((q) => {
    if (q === qq) return;
    if (q.default !== null && q.default !== undefined) seed[q.key] = q.default;
  });
  return seed;
}

/**
 * What each option of a Zustand/Zugang question adds over its cheapest one,
 * in the money the card shows (`lines_net`, what the positions come to).
 *
 * Anchored on the cheapest option, as on the single-job screen, so no option
 * reads as a negative. Null when the estimate carried no alternatives for the
 * question; a Map of value → euros otherwise.
 */
export function optionSurcharges(est, key) {
  const alts = est?.breakdown?.alternatives?.[key];
  if (!alts || !alts.length || alts.some((a) => typeof a.lines_net !== 'number')) return null;
  const floor = Math.min(...alts.map((a) => a.lines_net));
  return new Map(alts.map((a) => [String(a.value), Math.round((a.lines_net - floor) * 100) / 100]));
}

/**
 * The card's price held against the catalogue band, like with like.
 *
 * The catalogue validates every band per unit of the quantity axis — a
 * `total` band at quantity 1 ("one window, one WC"), a `per_unit` band per
 * m² — so the card compares `net / qty` in both cases. It compared the whole
 * net with `total` bands, so six smoke detectors were held against the price
 * of one and eight templates opened "über dem Band" before anything was
 * touched.
 *
 * `perPiece` says the figure is a price per piece rather than for the whole
 * position, which the card prints as "/ Stk".
 */
export function bandReading(est, net) {
  const band = est?.market_band;
  if (!band || band.length !== 2) return null;
  const qty = Number(est.qty) || 0;
  if (!(qty > 0) || !(net > 0)) return null;
  const value = net / qty;
  const perPiece = est.band_basis === 'per_unit' || Math.abs(qty - 1) > 1e-9;
  const verdict = value > band[1] ? 'over' : value < band[0] ? 'under' : 'in';
  return { value, band, perPiece, verdict };
}
