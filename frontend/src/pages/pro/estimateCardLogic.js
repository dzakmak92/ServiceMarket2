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

/** A question another answer makes meaningless (`ignored_if`): the estimator
    does not price it, so the card does not ask it. A question that is itself
    void voids nothing (`services/answer_match.ignored_questions`). */
export function isIgnored(q, form, answers) {
  return Object.entries(q.ignored_if || {}).some(([other, values]) => {
    const ctrl = (form || []).find((x) => x.key === other);
    if (ctrl && isIgnored(ctrl, form, answers)) return false;
    const given = (answers || {})[other] ?? ctrl?.default;
    const key = given === true ? 'True' : given === false ? 'False' : String(given);
    return !!ctrl && values.includes(key);
  });
}

/**
 * The questions drawn under the quantity, Zustand and Zugang first.
 *
 * They were filtered out (`q.key !== 'condition' && q.key !== 'access'`), so
 * every card quoted an empty flat on the ground floor: the answers were sent
 * at their defaults with no control to change them, and an occupied Altbau up
 * a narrow stair came out ×1.37–1.48 too cheap. They lead because they move
 * the price more than any other answer on the form.
 */
export function cardFields(form, answers) {
  const qq = qtyQuestion(form);
  const rest = (form || []).filter((q) => q !== qq && !(answers && isIgnored(q, form, answers)));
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
 * The market range on the collapsed card, or nothing. A job can be offered
 * without one (`offer_without_band`: no page prices it in this country), and
 * the card then printed a bare "– €/Stk".
 */
export function bandText(job, unitLabel) {
  const band = job?.market_band;
  return Array.isArray(band) && band.length === 2 ? `${band[0]}–${band[1]} €/${unitLabel}` : '';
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

/* ── How far the band can be trusted (catalogue Wave D, eng-16) ──────────

   `confidence` on a /api/estimate/jobs row is the job's, capped by what the
   pro's own country's sources earn: "low" means no page with a figure for
   this work backs the band there. The card says so — "Richtwert – bitte
   prüfen" — instead of drawing a green "im Band" that looks as sure as a
   corroborated one. */

/** Whether the card marks this job's band as a guide value to check. */
export const needsCheck = (job) => job?.confidence === 'low';

/** A source's date as people write it: 08.06.2026, 06/2026, 2026. */
export function fmtAsOf(asOf) {
  const m = /^(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?$/.exec(asOf || '');
  if (!m) return '';
  if (m[3]) return `${m[3]}.${m[2]}.${m[1]}`;
  if (m[2]) return `${m[2]}/${m[1]}`;
  return m[1];
}

/**
 * The "Quellen" rows: each page's site name, the figure it gives for this
 * work as written there, its unit and its date. The server orders them (the
 * pro's country first, pages without a figure last); this keeps that order.
 */
export function sourceRows(job) {
  return (job?.sources || []).filter((s) => s && s.url).map((s) => {
    let host = s.url;
    try {
      host = new URL(s.url).hostname.replace(/^www\./, '');
    } catch (e) {
      /* not a URL the browser can parse: show it as it is */
    }
    return { url: s.url, host, figure: s.figure || '', unit: s.unit || '',
             asOf: fmtAsOf(s.as_of), country: s.country || '' };
  });
}

/* ── Wave B: one visit, charged once ─────────────────────────────────────

   The estimator marks what a line is (`line_role`): the setup line, the
   Mindesteinsatz top-up, the container, the Notdienst-Anfahrt. The card and
   the quote apply the same three rules to them, so the total above the button
   is the figure on the document. The server side is
   backend/services/estimate_merge.py; the test runs both on real estimates
   and compares them. */

export const ROLE = {
  setup: 'setup',
  minCallout: 'min_callout',
  container: 'container',
  notdienstFee: 'notdienst_anfahrt',
  fee: 'fee',
};

const ONCE_PER_QUOTE = [ROLE.container, ROLE.notdienstFee];
const SETUP_SHARE_SUFFIX = ' (weitere Position, 25 %)';

/** One line's net, with its own waste factor. */
export const lineNet = (ln) => ln.qty * (1 + (ln.waste_factor || 0)) * ln.unit_price;
const r2 = (n) => Math.round(n * 100) / 100;
const sum = (lines) => lines.reduce((n, ln) => n + lineNet(ln), 0);

/** A line's total in whole cents as the document prints it (half up), in
 *  integer arithmetic — the same as `estimator.printed_cents`, so the card's
 *  Mindesteinsatz top-up is the server's to the cent. */
export function printedCents(ln) {
  const q = Math.round(Number(ln.qty) * 1000);
  const w = Math.round((1 + (Number(ln.waste_factor) || 0)) * 10000);
  const c = Math.round(Number(ln.unit_price) * 100);
  const p = q * w * c;
  const sign = p < 0 ? -1 : 1;
  return sign * Math.floor((Math.abs(p) + 5e6) / 1e7);
}
const printed = (lines) => lines.reduce((n, ln) => n + printedCents(ln), 0) / 100;

/* ── Nachlass, in the cents the document stores ──────────────────────────
   `quote_lines.net_amount` is rounded per line after the line's own
   `discount_pct` (two decimals), and the VAT per line after that. Working
   the discount out on the total put the card a cent beside the quote. These
   mirror estimate_merge.discounted_cents / nachlass_steps. */

/** Per cent as typed (number) in hundredths, 0 to 10000. */
const hundredths = (pct) => Math.min(Math.max(Math.round((Number(pct) || 0) * 100), 0), 10000);

/** A line's net in cents after `d` hundredths of a percent, half up. */
export function discountedCents(ln, d) {
  const q = BigInt(Math.round(Number(ln.qty) * 1000));
  const w = BigInt(Math.round((1 + (Number(ln.waste_factor) || 0)) * 10000));
  const c = BigInt(Math.round(Number(ln.unit_price) * 100));
  const p = q * w * c * BigInt(10000 - d);
  const abs = p < 0 ? -p : p;
  const n = Number((abs + BigInt(5e10)) / BigInt(1e11));
  return p < 0 ? -n : n;
}

/** Hundredths of a percent per line: `pct` off every line, then `eur` off
 *  what is left. One rate for all lines, a few moved by hundredths until an
 *  amount in EUR comes out to the cent. */
export function nachlassSteps(lines, pct = 0, eur = 0) {
  const d = hundredths(pct);
  const off = Math.round((Number(eur) || 0) * 100);
  if (off <= 0 || !lines.length) return lines.map(() => d);
  const gross = lines.map((ln) => discountedCents(ln, 0));
  const whole = gross.reduce((n, c) => n + c, 0);
  const target = lines.reduce((n, ln) => n + discountedCents(ln, d), 0) - off;
  if (whole <= 0 || target <= 0) return lines.map(() => 10000);
  const first = Math.min(Math.max(
    Math.floor((2 * (whole - target) * 10000 + whole) / (2 * whole)), 0), 10000);
  const steps = lines.map(() => first);
  const net = lines.map((ln) => discountedCents(ln, first));
  const order = lines.map((_, i) => i).sort((a, b) => gross[b] - gross[a] || a - b);
  order.some((i) => {
    const diff = target - net.reduce((n, c) => n + c, 0);
    if (diff === 0) return true;
    const move = gross[i] > 0 ? Math.floor((Math.abs(diff) * 10000) / gross[i]) : 0;
    if (!move) return false;
    steps[i] = Math.min(Math.max(steps[i] + (diff > 0 ? -move : move), 0), 10000);
    net[i] = discountedCents(lines[i], steps[i]);
    return false;
  });
  const diff = target - net.reduce((n, c) => n + c, 0);
  if (!diff) return steps;
  // Large lines move by several cents a step: two of them together.
  const moves = lines.map((ln, i) => {
    const out = [];
    for (let k = -12; k <= 12; k += 1) {
      if (steps[i] + k >= 0 && steps[i] + k <= 10000) out.push([k, discountedCents(ln, steps[i] + k) - net[i]]);
    }
    return out;
  });
  let best = null;
  for (let i = 0; i < lines.length; i += 1) {
    for (let j = i + 1; j < lines.length; j += 1) {
      moves[i].forEach(([a, da]) => moves[j].forEach(([b, db]) => {
        const cost = Math.abs(a) + Math.abs(b);
        if (da + db === diff && (!best || cost < best.cost)) best = { cost, i, a, j, b };
      }));
    }
  }
  if (best) { steps[best.i] += best.a; steps[best.j] += best.b; }
  return steps;
}

/** VAT of one stored line, in cents: rounded per line, as the quote does. */
export const vatCents = (cents, rate) => Math.floor(
  (cents * Math.round((Number(rate) || 0) * 100) + 5000) / 10000);

/**
 * One position as the document will carry it: before and after its Nachlass,
 * net and gross, all sums of whole cents per line. `plain` lines (the
 * Mindesteinsatz top-up) take no Nachlass.
 */
export function priceLines(lines, { pct = 0, eur = 0, rate = 0, plain = [] } = {}) {
  const steps = nachlassSteps(lines, pct, eur);
  let before = 0; let net = 0; let vatBefore = 0; let vat = 0;
  lines.forEach((ln, i) => {
    const b = discountedCents(ln, 0);
    const n = discountedCents(ln, steps[i]);
    before += b; net += n;
    vatBefore += vatCents(b, rate); vat += vatCents(n, rate);
  });
  plain.forEach((ln) => {
    const b = discountedCents(ln, 0);
    before += b; net += b;
    vatBefore += vatCents(b, rate); vat += vatCents(b, rate);
  });
  return { steps, before: before / 100, net: net / 100, vat: vat / 100,
           gross: (net + vat) / 100, grossBefore: (before + vatBefore) / 100,
           given: (before - net) / 100 };
}

/* ── What was typed and cannot be used ───────────────────────────────── */

/** The most a position can count (quote_routes: a line's quantity). */
export const MAX_QTY = 1_000_000;
/** And the most a calculation can come to. */
export const MAX_TOTAL = 99_999_999;

/** Why a typed figure does not count: 'num' (not a number), 'neg', 'max', or
 *  null. Empty is fine. `n` is the parsed figure (this file has no parser). */
export function fieldProblem(text, n, max = null) {
  if (text === undefined || text === null || String(text).trim() === '') return null;
  if (n === null || n === undefined || !Number.isFinite(n)) return 'num';
  if (n < 0) return 'neg';
  return max !== null && n > max ? 'max' : null;
}

/** The pooled market band for a line (cov-11, migration 086), on the line's
 *  own footing: the index pools base prices (the estimator's condition,
 *  access and Notdienst uplift divided out), so it is multiplied back by this
 *  line's uplift before it stands next to this line's price. Null without a
 *  cell, with fewer than five quotes behind it, or for a unit that differs. */
export function marketBand(ln, cell) {
  if (!ln || !cell || !(Number(cell.n) >= 5)) return null;
  const norm = (u) => String(u || '').trim().toLowerCase()
    .replace('²', '2').replace('³', '3').replace(/^(pcs|stück|st\.?)$/, 'stk');
  if (cell.unit && norm(cell.unit) !== norm(ln.unit)) return null;
  const up = Number(ln.uplift) > 0 ? Number(ln.uplift) : 1;
  return { lo: r2(cell.p25 * up), mid: r2(cell.median * up), hi: r2(cell.p75 * up),
           n: Number(cell.n), region: cell.region || null };
}

/** The trade a position's setup and Mindesteinsatz are counted per. */
export const tradeOf = (est) => est?.job?.rate_trade || est?.job?.trade || '';

/** The Mindesteinsatz rate key of a position, as the estimator writes it. */
export const minKey = (est) => `${tradeOf(est)}.mindesteinsatz`;

/** A further setup line's hours: 25 %, to thousandths, half up. Integer
 *  arithmetic, the same as `estimate_merge.share_qty`, so the two agree on
 *  every input. */
export function shareQty(qty) {
  const n = Math.round(Number(qty) * 1000);
  return Math.floor((n + 2) / 4) / 1000;
}

/**
 * One position as the card shows it: the lines in the price and what they
 * come to, with the Mindesteinsatz recomputed from what is left.
 *
 * The server tops the positions up to the trade's minimum (`min_callout_net`)
 * with a line of its own. It does not know which positions the pro has
 * unticked on the card since, so the top-up is worked out again here — from
 * the lines still in the price — rather than read off the line. Unticking the
 * Mindesteinsatz itself takes it out.
 *
 * `display` is every line for the breakdown (unticked ones included, so they
 * can be put back); `lines` and `net` are what is in the price; `workNet` is
 * the same without the top-up, which is what the band is compared with.
 */
export function positionLines(est, excluded, minLabel = 'Mindesteinsatz') {
  const out = new Set(excluded || []);
  const all = est?.lines || [];
  const plain = all.filter((ln) => ln.line_role !== ROLE.minCallout);
  const work = plain.filter((ln) => !out.has(ln.rate_key));
  const floor = Number(est?.min_callout_net) || 0;
  const key = minKey(est);
  const had = all.find((ln) => ln.line_role === ROLE.minCallout);
  const refused = out.has(key);
  // From the work as printed, to the cent, as the server does: the position
  // then comes to the minimum exactly, not a cent either way.
  const shown = printed(work);
  const top = floor > 0 && !refused && shown < floor - 0.005 ? r2(floor - shown) : 0;
  const base = had || { kind: 'other', description: minLabel, unit: 'psch', waste_factor: 0,
                        rate_key: key, line_role: ROLE.minCallout, uplift: 1 };
  const minLine = top > 0 ? { ...base, qty: 1, unit_price: top } : null;
  const shownMin = minLine || (refused && floor > 0
    ? { ...base, qty: 1, unit_price: had ? had.unit_price : 0 } : null);
  return {
    display: shownMin ? [...plain, shownMin] : plain,
    lines: minLine ? [...work, minLine] : work,
    net: top > 0 ? r2(shown + top) : shown,
    workNet: shown,
    topUp: top,
  };
}

/**
 * Several positions on one quote: what is charged once.
 *
 *   1. the container and the Notdienst-Anfahrt once per quote (dearest kept);
 *   2. per trade, the dearest setup line whole and every further one at 25 %
 *      of its hours, same rate;
 *   3. per trade, one Mindesteinsatz top-up for the trade's positions
 *      together, unless the pro unticked it on any of them.
 *
 * `parts` is `[{ est, excluded }]` in quote order. Returns each position's
 * net after the merge (before its Nachlass), the trade top-ups, and what the
 * merge took off, so the bar can show it.
 *
 * `oneVisit` ("Ein Termin, ein Betrieb", Wave E P03, opt-in): rules 2 and 3
 * count the whole quote as one trade — one setup whole, the others at 25 %,
 * and one top-up to the highest minimum of the trades present, under that
 * trade's key. `estimate_merge.merge(one_visit=True)` on the server.
 */
export const ONE_VISIT = '*';

/* ── Wave E P03: Ausführungszeit (calc_tool-10, maler-20) ────────────────
   Rule 4 of `estimate_merge.merge`: `workTime = { slot, pct }` adds, per
   trade (one for the quote with oneVisit), pct % of that trade's labour lines
   as printed, before Nachlass; not on fees, the container, the
   Notdienst-Anfahrt or the Mindesteinsatz, and not on a Notdienst position. */
export const WORK_TIME_SLOTS = ['samstag', 'abend', 'sonntag', 'eil'];
const NOT_LABOUR = [ROLE.minCallout, ROLE.container, ROLE.notdienstFee, ROLE.fee];

/** pct % of `baseCents`, whole cents, half up — `estimate_merge.work_time_cents`. */
export function workTimeCents(baseCents, pct) {
  const p = Math.round(Number(pct) * 100);
  return Math.floor((Math.round(baseCents) * p + 5000) / 10000);
}

/** The card's suggested % for a slot: the catalogue's out-of-hours factor for
 *  evening and Sunday (the position's `notdienst_factors`, mid, as a %), and
 *  nothing for Saturday and rush work, which the pro sets. */
export function workTimeSuggestion(est, slot) {
  const f = est?.work_time_factors?.[slot];
  if (!Array.isArray(f) || f.length < 2) return null;
  const mid = (Number(f[0]) + Number(f[1])) / 2;
  return mid > 1 ? Math.round((mid - 1) * 100) : null;
}

/** A material line's sell price from the business's Einkaufspreis and
 *  Aufschlag %, to the cent — `estimator._apply_ek`. */
export function sellFromEk(ek, pct) {
  const e = Number(ek);
  const p = Math.min(Math.max(Number(pct) || 0, 0), 500);
  if (!Number.isFinite(e) || e < 0) return null;
  return r2(e * (1 + p / 100));
}

/** One container line for all positions: the loads (by volume or weight)
 *  added up, in whole skips — `estimate_merge._share_skips`. Returns what the
 *  line gained. A quantity the pro typed is never lowered. */
function shareSkips(keep, found) {
  const load = found.reduce((n, ln) => n + (Number(ln.container_load) || 0), 0);
  const typed = found.filter((ln) => ln.qty_source === 'pro').map((ln) => Number(ln.qty));
  const n = Math.max(1, Math.ceil(load - 1e-6), ...typed);
  if (n <= Number(keep.qty)) return 0;
  const before = lineNet(keep);
  keep.qty = n;
  keep.unit = 'Stk';
  return lineNet(keep) - before;
}

/* A Nachtrag on a site the crew is already on (`estimate_merge.
   same_site_lines`): no setup, no Mindesteinsatz, no Notdienst-Anfahrt, and
   the Ausführungszeit only on the labour that is left. */
const SAME_SITE_DROP = [ROLE.setup, ROLE.minCallout, ROLE.notdienstFee];

export function mergeQuote(parts, { oneVisit = false, workTime = null, sameSite = false } = {}) {
  if (sameSite) {
    const full = mergeQuote(parts, { oneVisit, workTime });
    const less = mergeQuote((parts || []).map((p) => ({ ...p, est: { ...p.est,
      min_callout_net: null,
      lines: (p.est?.lines || []).filter((ln) => !SAME_SITE_DROP.includes(ln.line_role)) } })),
    { oneVisit, workTime });
    return { ...less, sameSiteCut: r2(full.total - less.total) };
  }
  const groupOf = (est) => (oneVisit ? ONE_VISIT : tradeOf(est));
  const pos = (parts || []).map((p) => {
    const out = new Set(p.excluded || []);
    return { est: p.est, excluded: p.excluded || [],
             lines: (p.est?.lines || []).filter((ln) => !out.has(ln.rate_key))
               .map((ln) => ({ ...ln })) };
  });

  let dropped = 0;
  ONCE_PER_QUOTE.forEach((role) => {
    const found = [];
    pos.forEach((p, i) => p.lines.forEach((ln) => {
      if (ln.line_role === role) found.push([i, ln]);
    }));
    if (found.length < 2) return;
    let keep = found[0];
    found.forEach((f) => { if (lineNet(f[1]) > lineNet(keep[1])) keep = f; });
    found.forEach(([i, ln]) => {
      if (ln === keep[1]) return;
      dropped += lineNet(ln);
      pos[i].lines = pos[i].lines.filter((x) => x !== ln);
    });
    if (role === ROLE.container) dropped -= shareSkips(keep[1], found.map((f) => f[1]));
  });

  let setupCut = 0;
  const byTrade = new Map();
  pos.forEach((p) => p.lines.forEach((ln) => {
    if (ln.line_role !== ROLE.setup) return;
    const t = groupOf(p.est);
    if (!byTrade.has(t)) byTrade.set(t, []);
    byTrade.get(t).push(ln);
  }));
  byTrade.forEach((group) => {
    if (group.length < 2) return;
    let keep = group[0];
    group.forEach((ln) => { if (lineNet(ln) > lineNet(keep)) keep = ln; });
    group.forEach((ln) => {
      if (ln === keep) return;
      const before = lineNet(ln);
      ln.qty = shareQty(ln.qty);
      ln.setup_merged = true;
      ln.description = `${ln.description}${SETUP_SHARE_SUFFIX}`;
      setupCut += before - lineNet(ln);
    });
  });

  const trades = new Map();
  pos.forEach((p, i) => {
    const t = groupOf(p.est);
    if (!trades.has(t)) {
      trades.set(t, { floor: null, refused: false, last: i, net: 0, trade: tradeOf(p.est) });
    }
    const s = trades.get(t);
    s.last = i;
    if (p.excluded.includes(minKey(p.est))) s.refused = true;
    p.lines = p.lines.filter((ln) => ln.line_role !== ROLE.minCallout);
    s.net += printed(p.lines);
    const floor = p.est?.min_callout_net;
    if (floor !== null && floor !== undefined) {
      // One visit: the trade with the highest minimum names the top-up.
      if (s.floor === null || Number(floor) > s.floor) s.trade = tradeOf(p.est);
      s.floor = Math.max(s.floor || 0, Number(floor));
    }
  });
  const extras = [];
  trades.forEach((s, trade) => {
    if (s.refused || s.floor === null || s.net >= s.floor - 0.005) return;
    extras.push({ trade: oneVisit ? s.trade : trade, after: s.last,
                  amount: r2(s.floor - s.net), floor: s.floor });
  });

  // 4. Ausführungszeit (Wave E P03).
  const slot = workTime?.slot;
  const pct = Number(workTime?.pct) || 0;
  if (WORK_TIME_SLOTS.includes(slot) && pct > 0) {
    const groups = new Map();
    pos.forEach((p, i) => {
      const g0 = groupOf(p.est);
      if (!groups.has(g0)) groups.set(g0, { base: 0, last: i, trade: tradeOf(p.est) });
      const g = groups.get(g0);
      g.last = i;
      g.trade = p.est?.job?.trade || tradeOf(p.est);
      if (Number(p.est?.notdienst_factor || 1) > 1) return;
      p.lines.forEach((ln) => {
        if (ln.kind === 'labor' && !NOT_LABOUR.includes(ln.line_role)) g.base += printedCents(ln);
      });
    });
    groups.forEach((g) => {
      const cents = workTimeCents(g.base, pct);
      if (cents > 0) {
        extras.push({ trade: g.trade, after: g.last, amount: cents / 100, workTime: slot,
                      pct, base: g.base / 100 });
      }
    });
  }

  const positions = pos.map((p) => ({ lines: p.lines, net: printed(p.lines) }));
  return {
    positions,
    extras,
    setupCut: r2(setupCut),
    dropped: r2(dropped),
    total: positions.reduce((n, p) => n + p.net, 0) + extras.reduce((n, e) => n + e.amount, 0),
  };
}

/* ── A price belongs to the inputs it was computed for (ph-01, acc-01) ────

   The card used to show whatever `/api/estimate` answered last. A request
   that failed (no signal) left the previous figure standing, and an older,
   slower answer could land after a newer one — the field said 40 m², the bar
   said the price of 4 m², and "Angebot erstellen" then wrote the server's
   figure for 40. Now every estimate is stored with the key of the inputs it
   was asked for, and a figure is only "fresh" while those inputs are still
   the ones on screen. */

/** JSON with sorted keys, so two objects with the same content give one key. */
export function stableKey(v) {
  if (Array.isArray(v)) return `[${v.map(stableKey).join(',')}]`;
  if (v && typeof v === 'object') {
    return `{${Object.keys(v).sort().filter((k) => v[k] !== undefined)
      .map((k) => `${JSON.stringify(k)}:${stableKey(v[k])}`).join(',')}}`;
  }
  return JSON.stringify(v === undefined ? null : v);
}

/** Everything the server prices a position from, as one comparable key.
 *  The Nachlass and the unticked lines are not in it: the card applies those
 *  itself, so changing them needs no new estimate. */
export function priceKey(p, hourly, lang) {
  return stableKey([p?.answers || {}, p?.qtyOverrides || {}, p?.rateEdits || {},
                    hourly ?? null, lang || 'de',
                    // Wave E P03: the rate classes and Einkaufspreise.
                    p?.crew || {}, p?.ekEdits || {}]);
}

/**
 * Where a position's price stands.
 *
 *   fresh    the estimate on screen was computed for exactly these inputs
 *   pending  a newer estimate is on its way (or the form is still loading)
 *   error    the last request for these inputs failed — offline, a 5xx
 *   noqty    nothing to price yet
 *
 * `hasQty` is passed in because reading a quantity needs the number parser,
 * which this file does not import (the node test loads it on its own).
 */
export function priceStatus(p, key, hasQty) {
  if (!p) return 'noqty';
  if (!p.form) return p.formError ? 'error' : 'pending';
  if (!hasQty) return 'noqty';
  if (p.est && p.estKey === key) return 'fresh';
  if (p.errKey === key) return 'error';
  return 'pending';
}

/** Should an answer for `sentKey` be shown, given the inputs now on screen? */
export const answersCurrent = (currentKey, sentKey) => currentKey === sentKey;

/**
 * The unit prices that make the in-price positions come to `target` per unit.
 *
 * Only the work lines scale. The setup line is the hourly rate — scaling it
 * printed a Stundensatz the pro never set (eng-14: 40,70 €/h from an 8,50 €/m²
 * target) — and the Mindesteinsatz, the container and fixed fees are not
 * prices per unit of anything. Those stay; the rest absorb the difference.
 * Null when the target cannot be reached that way.
 */
export function perUnitEdits(lines, qty, target) {
  const fixedRole = new Set([ROLE.setup, ROLE.minCallout, ROLE.container,
                             ROLE.notdienstFee, ROLE.fee]);
  const isFixed = (ln) => fixedRole.has(ln.line_role)
    || (ln.unit === 'h' && /\.stundensatz$/.test(ln.rate_key || ''));
  const scale = (lines || []).filter((ln) => !isFixed(ln));
  const fixed = sum((lines || []).filter(isFixed));
  const base = sum(scale);
  if (!(qty > 0) || !(base > 0) || !(target > 0)) return null;
  const factor = (target * qty - fixed) / base;
  if (!(factor > 0)) return null;
  const out = {};
  scale.forEach((ln) => { out[ln.rate_key] = r2(ln.unit_price * factor); });
  return out;
}

/**
 * The €/unit a pro typed, held after the quantity changes (ph-02).
 *
 * The typed figure is turned into per-line prices once (`perUnitEdits`). The
 * setup line and fixed fees do not scale, so at a new quantity the same
 * per-line prices come to a different €/unit — 45,50 at 6 Steckdosen read
 * 43,90 at 8, and the field the pro had set quietly stopped saying what they
 * set. Given the fresh estimate at the new quantity, this returns the
 * rate edits that bring it back to the target, or null when it already is
 * there (to the cent) or cannot be reached. Null also when the new edits are
 * the ones already applied, which is what ends the loop when rounding to the
 * cent leaves a cent over.
 */
export function retargetPerUnit(est, excluded, target, current) {
  const qty = Number(est?.qty) || 0;
  if (!(target > 0) || !(qty > 0)) return null;
  const pos = positionLines(est, excluded);
  if (Math.abs(r2(pos.workNet / qty) - r2(target)) < 0.005) return null;
  const lines = pos.lines.filter((ln) => ln.line_role !== ROLE.minCallout);
  const edits = perUnitEdits(lines, qty, target);
  if (!edits) return null;
  const same = Object.entries(edits).every(([k, v]) => {
    const was = Number(String(current?.[k] ?? '').replace(',', '.'));
    return Number.isFinite(was) && Math.abs(was - v) < 0.005;
  });
  return same ? null : edits;
}

/** A figure for an input field in the interface's notation: "102,73", not
 *  "102.73" beside a quantity written "122,2". */
export function fmtField(n) {
  if (n === '' || n === null || n === undefined || !Number.isFinite(Number(n))) return '';
  return (Math.round(Number(n) * 100) / 100).toFixed(2).replace('.', ',');
}

/* "Ihr Satz vs. Markt" (rates-15). The catalogue's hourly market band for the
   rate classes the trade page's templates are priced at (Garten has two: the
   Pflege and the GaLaBau rate), from `/api/estimate/catalogue` →
   `market_rates`. One row per class, in the order the templates name them;
   a class the catalogue has no rate for is left out rather than shown empty.
   Each row carries the band already scaled to the business's region, and the
   constant's date and source, or `sourced: false` for a model value. */
export function marketRows(market, jobs) {
  const rates = market?.rates;
  if (!rates) return [];
  const seen = [];
  (jobs || []).forEach((j) => {
    const cls = j?.rate_trade || j?.trade;
    if (cls && rates[cls] && !seen.includes(cls)) seen.push(cls);
  });
  return seen.map((cls) => {
    const r = rates[cls];
    return { cls, lo: Math.round(r.band[0]), hi: Math.round(r.band[1]),
             factor: Number(r.factor) || 1, asOf: r.as_of || null,
             source: r.sourced ? (r.source || null) : null,
             sourceUrl: r.sourced ? (r.source_url || null) : null,
             sourced: !!r.sourced };
  });
}

/* "2026-11" → "11/2026", "2026-11-09" → "11/2026", "2026" → "2026". */
export function asOfLabel(asOf) {
  const m = /^(\d{4})(?:-(\d{2}))?/.exec(String(asOf || ''));
  if (!m) return null;
  return m[2] ? `${m[2]}/${m[1]}` : m[1];
}

/* The region factor on the catalogue rate, for the price notes: only when it
   is not 1 (rates-06), so an estimate without a region reads as before. */
export function regionNote(est) {
  const f = Number(est?.region_factor);
  if (!est?.region || !(f > 0) || Math.abs(f - 1) < 1e-6) return null;
  return { region: est.region, factor: f };
}

/* ── Searching the job picker (Wave D words, cov-12) ───────────────────
 * The customer's words find the job: "Wasserhahn tropft", "E-Check",
 * "Sicherungskasten". The twin of `fold`/`search_match` in
 * backend/services/catalogue_ui.py, which /api/estimate/jobs?q= uses — the
 * two fold the same way, so a query finds the same jobs on either side.
 */

/** Lower case, no accents or umlauts, ß as ss, and a typed-out umlaut
 *  ("ae", "oe", "ue") read as the letter: "Küche", "Kueche", "kuche" are one
 *  word. Applied to both sides, so an odd false fold matches itself. */
export function foldText(text) {
  return String(text || '').toLowerCase()
    .replace(/ß/g, 'ss')
    .normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .replace(/ae/g, 'a').replace(/oe/g, 'o').replace(/ue/g, 'u');
}

/** The jobs whose words hold every word of `query`, best first: a label
 *  that starts with the query, then a label that contains it, then a job
 *  found only by an alias. `jobs` are /api/estimate/jobs rows (`label`,
 *  `label_de`, `aliases`, `key`). An empty query finds nothing. */
export function searchJobs(jobs, query) {
  const words = foldText(query).replace(/[,;/]+/g, ' ').split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  const whole = words.join(' ');
  const scored = [];
  (jobs || []).forEach((j, i) => {
    const labels = [j.label, j.label_de].filter(Boolean).map(foldText);
    const hay = [...labels, ...(j.aliases || []).map(foldText), foldText(j.key)].join(' | ');
    if (!words.every((w) => hay.includes(w))) return;
    const lab = labels.join(' | ');
    /* Wave E P04 (innenausbau-11): a query of two or more words that stands
       as one phrase in a label or alias ranks next ("Wand entfernen" finds
       the Wand-abbrechen job before the mould job holding both words).
       backend catalogue_ui.search_rank ranks the same way. */
    const phrase = words.length > 1
      && [...labels, ...(j.aliases || []).map(foldText)].some((w) => w.includes(whole));
    const rank = labels.some((l) => l.startsWith(whole)) ? 0
      : phrase ? 1 : words.every((w) => lab.includes(w)) ? 2 : 3;
    scored.push({ j, rank, i });
  });
  return scored.sort((a, b) => a.rank - b.rank || a.i - b.i).map((s) => s.j);
}

/* ── Wave D: optional positions and § 35a ────────────────────────────────

   `optional_lines` (E24) are positions the catalogue offers on top — a
   Wurzelstock, a hydraulischer Abgleich — priced but outside every total
   above: `positionLines` and `mergeQuote` read `lines` only. Ticked, they go
   on the quote as "Auf Wunsch" positions the customer can pick. */

/** The optional positions of an estimate and whether each is ticked. */
export function optionalOffers(est, on) {
  const picked = new Set(on || []);
  return (est?.optional_lines || []).map((ln) => ({
    ...ln, on: picked.has(ln.rate_key), net: r2(lineNet(ln)),
  }));
}

/* § 35a EStG (E26): 20 % of the labour and travel cost incl. USt, at most
   1.200 € a year (Abs. 3, Handwerkerleistungen; gesetze-im-internet.de, read
   24.12.2026) — the same lines and cap as backend tax_rules.quote_credit_35a.
   Wave E P04 (buyer_vu-04): a job whose catalogue class is "haushaltsnah"
   (Gartenpflege, Reinigung, Winterdienst; BMF-Schreiben 9.11.2016 Anlage 1)
   counts under Abs. 2, at most 4.000 €; "none" does not count. The two caps
   are separate amounts, so a mixed quote gets both. */
export const CAP_35A = 1200;
export const CAP_35A_HAUSHALTSNAH = 4000;
const CAPS_35A = { handwerker: CAP_35A, haushaltsnah: CAP_35A_HAUSHALTSNAH };
const KINDS_35A = new Set(['labor', 'travel']);

/**
 * The household's § 35a figure for the positions on the bar.
 * `parts` is `[{ lines, pct, rate, cls }]`: each position's lines as merged,
 * its Nachlass in per cent, its VAT rate in per cent and its job's § 35a
 * class (missing = "handwerker"). `cap` is the sum of the caps reached for.
 */
export function credit35a(parts) {
  const byClass = {};
  (parts || []).forEach((p) => {
    const cls = p.cls || 'handwerker';
    if (!(cls in CAPS_35A)) return;
    (p.lines || []).forEach((ln, i) => {
      // Workshop labour is not work in the household (BFH VI R 4/18).
      if (KINDS_35A.has(ln.kind) && !ln.offsite) {
        const net = discountedCents(ln, p.steps ? p.steps[i] : hundredths(p.pct));
        byClass[cls] = (byClass[cls] || 0) + (net + vatCents(net, p.rate)) / 100;
      }
    });
  });
  let labour = 0;
  let credit = 0;
  let cap = 0;
  Object.entries(byClass).forEach(([cls, l]) => {
    const lab = r2(l);
    labour += lab;
    credit += Math.min(r2(lab * 0.2), CAPS_35A[cls]);
    cap += CAPS_35A[cls];
  });
  return { labour: r2(labour), credit: r2(credit), cap: cap || CAP_35A };
}

/* ── Wave E P01: one calculation, several positions of one template ───────
   (calc_tool-01). The cards were keyed by template, so two rooms of one job
   could not have different answers: a 40 m² room over 3,20 m with a colour
   change and a 35 m² standard room were one 75 m² card, 13–20 % off either
   way. A position is now an *instance* of a template, `${job_key}#${n}`. */

export const INST_SEP = '#';

/** The template an instance id belongs to (a bare template key is its own). */
export const jobOfInst = (id) => String(id || '').split(INST_SEP)[0];

/** The instance number, 1 for a bare key. */
export function instNo(id) {
  const n = Number(String(id || '').split(INST_SEP)[1]);
  return Number.isInteger(n) && n > 0 ? n : 1;
}

export const instId = (jobKey, n = 1) => `${jobKey}${INST_SEP}${n}`;

/** The instances of one template in `picked`, first one first. */
export function instancesOf(picked, jobKey) {
  return Object.keys(picked || {}).filter((k) => jobOfInst(k) === jobKey)
    .sort((a, b) => instNo(a) - instNo(b));
}

/** The next free instance id of a template. */
export function nextInst(picked, jobKey) {
  const used = instancesOf(picked, jobKey).map(instNo);
  return instId(jobKey, (used.length ? Math.max(...used) : 0) + 1);
}

/** A draft written before instances (keys were template keys) as instances. */
export function normalizePicked(picked) {
  const out = {};
  Object.entries(picked || {}).forEach(([k, v]) => {
    out[k.includes(INST_SEP) ? k : instId(k, 1)] = v;
  });
  return out;
}

/** The trades the positions on the bar belong to, in first-seen order. */
export function tradesOf(ids, jobByKey) {
  const out = [];
  (ids || []).forEach((id) => {
    const t = jobByKey.get(jobOfInst(id))?.trade;
    if (t && !out.includes(t)) out.push(t);
  });
  return out;
}

/** A label is one line of at most 60 characters (PositionIn.label). */
export const LABEL_MAX = 60;
export const cleanLabel = (s) => String(s || '').replace(/\s+/g, ' ').trim().slice(0, LABEL_MAX);

/* ── Wave E P01: Aufmaß (calc_tool-03) ─────────────────────────────────────
   The same arithmetic as backend/services/aufmass.py, which the test runs
   side by side. Abzug von Öffnungen nach VOB/C (Einzelgröße "über" wird
   abgezogen, "bis" übermessen), https://www.bauprofessor.de/aufmassregeln-
   nach-vob-c/ (Stand 27.09.2023, gelesen 24.12.2026): DIN 18363 Maler und
   DIN 18366 Tapezierer 2,50 m², DIN 18352 Fliesen 0,1 m². Other trades: the
   page names no figure, so every opening comes off unless the pro sets one. */
export const AUFMASS_THRESHOLD = { maler: 2.5, fliesen: 0.1 };
export const AUFMASS_BASES = ['boden', 'wand', 'decke', 'umfang'];
const BASIS_UNIT = { boden: 'm2', decke: 'm2', wand: 'm2', umfang: 'lfm' };

const aNum = (v) => {
  if (v === null || v === undefined || typeof v === 'boolean') return 0;
  const x = typeof v === 'string' ? Number(v.replace(',', '.')) : Number(v);
  return Number.isFinite(x) && x > 0 ? x : 0;
};

/** Half up, the same in JavaScript and Python (aufmass.round_to). */
export const roundTo = (x, places) => {
  const f = 10 ** places;
  return Math.floor(x * f + 0.5 + 1e-9) / f;
};

export const thresholdFor = (trade) => AUFMASS_THRESHOLD[trade] ?? 0;

/** One room: floor, edge, wall gross/net, what came off. */
export function aufmassRow(row, threshold) {
  const l = aNum(row?.l); const b = aNum(row?.b); const h = aNum(row?.h);
  const area = aNum(row?.area);
  let floor = 0; let perim = 0; let square = false;
  if (l && b) { floor = l * b; perim = 2 * (l + b); }
  else if (area) { floor = area; perim = 4 * Math.sqrt(area); square = true; }
  const wall = perim * h;
  let deducted = 0; let doors = 0;
  (row?.openings || []).forEach((op) => {
    const ob = aNum(op?.b); const oh = aNum(op?.h);
    const n = Math.trunc(aNum(op?.n)) || 1;
    if (ob * oh > threshold) deducted += n * ob * oh;
    if (op?.kind === 'tuer') doors += n * ob;
  });
  return { floor, perimeter: perim, edge: Math.max(perim - doors, 0), wall_gross: wall,
           deducted: Math.min(deducted, wall), wall_net: Math.max(wall - deducted, 0), square };
}

/** The Aufmaß's sums and the quantity it gives the position. */
export function aufmassTotals(aufmass, trade) {
  const basis = AUFMASS_BASES.includes(aufmass?.basis) ? aufmass.basis : 'boden';
  const given = aufmass?.threshold;
  const thr = given === null || given === undefined || given === '' ? thresholdFor(trade) : aNum(given);
  const rows = (aufmass?.rows || []).map((r) => aufmassRow(r, thr));
  const sum = (k) => rows.reduce((n, r) => n + r[k], 0);
  const out = {
    basis, threshold: thr, rows,
    floor: roundTo(sum('floor'), 2), ceiling: roundTo(sum('floor'), 2),
    perimeter: roundTo(sum('perimeter'), 1), edge: roundTo(sum('edge'), 1),
    wall_gross: roundTo(sum('wall_gross'), 2), deducted: roundTo(sum('deducted'), 2),
    wall_net: roundTo(sum('wall_net'), 2),
  };
  out.qty = { boden: out.floor, decke: out.ceiling, wand: out.wall_net, umfang: out.edge }[basis];
  out.unit = BASIS_UNIT[basis];
  return out;
}

/** Which measure becomes the position's quantity, as a first guess the pro
 *  can change: a length job is the edge; walls for the painter's and tiler's
 *  wall jobs; the ceiling where the template says so; the floor otherwise. */
export function defaultBasis(job, qtyLabel = '') {
  const key = String(job?.key || '');
  const label = String(qtyLabel || '').toLowerCase();
  if (job?.unit === 'lfm') return 'umfang';
  if (/decke/.test(key) || /decke/.test(label)) return 'decke';
  if (/wand/.test(label) || /wand|vorsatzschale/.test(key)) return 'wand';
  if (job?.trade === 'maler' && !/boden|fassade|wdvs|holz/.test(key)) return 'wand';
  return 'boden';
}

/** The positions an Aufmaß sets besides the quantity: every operation priced
 *  at the edge of one square room (`qty_from = "sqrt:4"`, Sockelleisten,
 *  Silikonfugen), labour and material, at the measured edge. */
export function edgeOverrides(operations, edge) {
  const out = {};
  if (!(edge > 0)) return out;
  (operations || []).forEach((op) => {
    if (op?.qty_from !== 'sqrt:4' || !op.rate_key) return;
    out[op.rate_key] = edge;
    out[`${op.rate_key}.material`] = edge;
  });
  return out;
}

/** Does an m² or lfm card get an Aufmaß? */
export const hasAufmass = (job) => job?.unit === 'm2' || job?.unit === 'lfm';

/** The Aufmaß as `PositionIn.aufmass` takes it: numbers, within the API's
 *  bounds, rooms without a measure left out; null when nothing is measured. */
export function aufmassForApi(a) {
  const n = (v, max) => { const x = aNum(v); return x ? Math.min(x, max) : null; };
  const rows = (a?.rows || []).slice(0, 60).map((r) => ({
    name: cleanLabel(r?.name),
    l: n(r?.l, 1000), b: n(r?.b, 1000), h: n(r?.h, 100), area: n(r?.area, 100000),
    openings: (r?.openings || []).slice(0, 30).map((o) => ({
      kind: ['tuer', 'fenster', 'sonstige'].includes(o?.kind) ? o.kind : 'fenster',
      b: n(o?.b, 100), h: n(o?.h, 100),
      n: Math.min(99, Math.max(1, Math.trunc(aNum(o?.n)) || 1)),
    })),
  })).filter((r) => (r.l && r.b) || r.area);
  if (!rows.length) return null;
  const given = a?.threshold;
  return {
    basis: AUFMASS_BASES.includes(a?.basis) ? a.basis : 'boden',
    threshold: given === null || given === undefined || given === '' ? null : Math.min(aNum(given), 100),
    rows,
  };
}

/** A figure as the German fields write it: 53,7 rather than 53.7. */
export const deNum = (x) => String(x).replace('.', ',');
