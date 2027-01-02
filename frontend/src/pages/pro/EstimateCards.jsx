import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { BookOpen, ChevronDown, Loader2, MapPin, Info, Repeat2, CopyPlus, Ruler, MessageSquareText,
         ShoppingCart, Trash2, X } from 'lucide-react';
import useSheetModal from '../../hooks/useSheetModal';
import AufmassSheet from './AufmassSheet';
import KalkCatalog from './kalk/KalkCatalog';
import KalkPrice from './kalk/KalkPrice';
import MaterialListSheet from './material/MaterialListSheet';
import ArticlePicker from './kataloge/ArticlePicker';
import AiQuotePanel from '../../components/pro/aiquote/AiQuotePanel';
import { aiOpen, aiFlag, confirmAi } from '../../components/pro/aiquote/aiQuoteLogic';
import { LINE } from './arbeit/ui';
import api from '../../api/client';
import { useLang } from '../../contexts/LangContext';
import { fmtEur, fmtQty } from '../../utils/money';
import { parseDecimal } from '../../utils/number';
import NumberField from '../../components/NumberField';
import { qtyQuestion, cardFields, seedAnswers, optionSurcharges, bandReading, bandText,
         isLever, positionLines, mergeQuote, perUnitEdits, ROLE, tradeOf,
         priceKey, priceStatus, answersCurrent, retargetPerUnit, fmtField,
         needsCheck, sourceRows,
         marketRows, asOfLabel, regionNote,
         optionalOffers, credit35a,
         marketBand, priceLines, printedCents, fieldProblem, MAX_QTY, MAX_TOTAL,
         WORK_TIME_SLOTS, workTimeSuggestion, sellFromEk,
         jobOfInst, instNo, instId, instancesOf, nextInst, normalizePicked, tradesOf,
         cleanLabel, LABEL_MAX, aufmassTotals, aufmassForApi, defaultBasis, edgeOverrides,
         hasAufmass, deNum } from './estimateCardLogic';

/* 20 and 19 print without a decimal; a rate that is not whole keeps one. */
const fmtPct = (n) => (Number.isInteger(n) ? String(n) : String(n).replace('.', ','));

/* Kilos and quantities, not money — `fmtEur` would put a currency on a weight.
   One decimal, because 25,6 kg is a measurement and 25,63 kg is a pretence. */
const fmtNum = (n) => new Intl.NumberFormat('de-AT',
  { maximumFractionDigits: 1 }).format(Number(n) || 0);

/**
 * The template list, as something you can tick rather than something you pick.
 *
 * What it replaces was a flat list of every template in a trade — 19 for Maler,
 * 20 for Garten and Sanitär — where the only thing you could do was choose one
 * and leave. Quoting a bathroom means tiling *and* plumbing *and* painting, so
 * that list made you build three documents for one job.
 *
 * Here a template is a row you can check. Checking it fetches its guided form,
 * seeds the form's own defaults and prices it; the row then carries its
 * quantity, its answers and its amount, and several checked rows become one
 * quote. The screen keeps its overview while you work: an open card is about
 * 470 px, so six other rows and the running total stay visible.
 *
 * Three rules the layout follows, each of which was a worse alternative first:
 *
 *  · **A configured row collapses to one line that still says everything** —
 *    "62 m² × 18,00 · 1.116 €" plus the answers that moved it. Without that
 *    you have to reopen a card to remember what you set, and nine rows stop
 *    being readable at all.
 *  · **A note appears once, at the thing that caused it.** Notes reach a
 *    position two ways: the template always carries them, or an answer
 *    triggered them. A note shown against its answer is not repeated in the
 *    footer — `moebel_bauseits` is both, and printing it twice is exactly the
 *    kind of thing that makes a quote look unread.
 *  · **The most severe note is the one that stays visible.** The rest fold. A
 *    "Besichtigung zuerst" that you find under three low-severity notes is a
 *    note you find after quoting.
 */

/* Severity decides colour, and colour decides whether a note is read. The
   dots are the same family the estimate screen already uses. */
const SEV_DOT = {
  critical: 'bg-red-warn',
  high: 'bg-red-warn',
  medium: 'bg-amber',
  low: 'bg-ink-faint',
};
const SEV_RANK = { critical: 0, high: 1, medium: 2, low: 3 };

/** The German is kept beside the translation everywhere; read the translation. */
const lbl = (o) => (o && (o.label || o.label_de)) || '';
const txt = (o) => (o && (o.text || o.text_de)) || '';

/* The catalogue stores units as plain ASCII — `m2`, `m3` — because they are
   keys as much as labels, and a superscript in a key is a bug waiting to
   happen. On screen they should read as units. */
const UNIT = { m2: 'm²', m3: 'm³' };
const unit = (u) => UNIT[u] || u;

/* The API takes numbers; the inputs hold strings, and a half-typed "1," is
   not one. Anything unparseable is dropped rather than sent as NaN, so a
   quantity in the middle of being typed leaves the estimate on its last good
   figure instead of blanking the card. */
function numeric(overrides) {
  const out = {};
  Object.entries(overrides || {}).forEach(([k, v]) => {
    const n = parseDecimal(String(v));
    if (n != null && n >= 0) out[k] = n;
  });
  return out;
}

const round2 = (n) => Math.round(n * 100) / 100;

/* Wave E P03 (calc_tool-04): the Einkaufspreise as the API takes them,
   `{ rate_key: { ek, markup_pct } }`. An Aufschlag left untouched is not
   sent, so the server's suggestion applies — the same one the field shows;
   one cleared to nothing is 0 %. A half-typed EK is not sent. */
function ekPayload(edits) {
  const out = {};
  Object.entries(edits || {}).forEach(([k, v]) => {
    const ek = parseDecimal(String(v?.ek ?? ''));
    if (ek == null || !(ek >= 0)) return;
    if (v.pct === undefined) { out[k] = { ek }; return; }
    out[k] = { ek, markup_pct: parseDecimal(String(v.pct)) ?? 0 };
  });
  return out;
}

/* The Einkaufspreis of a material line and the Aufschlag on it (Wave E P03,
   calc_tool-04). Closed until the pro opens it; the sell price it makes is
   the line's unit price once the estimate is back. Never printed: the EK
   travels as `ek_net` (migration 090), which the portal and PDF leave out. */
function EkEditor({ ln, value, markup, onEk, t, tid }) {
  const [open, setOpen] = useState(!!value);
  const [picking, setPicking] = useState(false);
  const def = markup?.material;
  const fremd = markup?.fremdleistung;
  const ekStr = value?.ek ?? '';
  const pctStr = value?.pct !== undefined ? value.pct : (def ?? '');
  const ek = parseDecimal(String(ekStr));
  const sell = ek != null ? sellFromEk(ek, parseDecimal(String(pctStr)) ?? 0) : null;
  const set = (patch) => {
    const next = { ...(value || {}), ...patch };
    onEk(ln.rate_key, next.ek === '' && next.pct === undefined ? undefined : next);
  };
  if (!open) {
    return (
      <button type="button" onClick={() => setOpen(true)}
              data-testid={`estimate-ek-open-${tid}-${ln.rate_key}`}
              className="tap-44 rounded-full border border-rule bg-paper px-2.5 py-1 lg:px-1.5 lg:py-[1px]
                         text-[12px] lg:text-[9px] font-extrabold text-navy">
        {t('est_ek')}
      </button>
    );
  }
  const field = 'inline-flex items-center rounded-[8px] border border-teal/30 bg-teal/[.05] pl-1.5 pr-1';
  return (
    <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[12px] lg:text-[9.5px] text-ink-muted"
         data-testid={`estimate-ek-${tid}-${ln.rate_key}`}>
      <span className={field}>
        <input type="text" inputMode="decimal" value={ekStr} placeholder={t('est_ek')}
               onChange={(e) => set({ ek: e.target.value })}
               aria-label={`${ln.description} — ${t('est_ek_label')}`}
               data-testid={`estimate-ek-input-${tid}-${ln.rate_key}`}
               className="w-[64px] min-h-[42px] lg:w-[52px] lg:min-h-0 bg-transparent py-1 text-right text-[12px] font-bold
                          text-ink outline-none" />
        <u className="not-italic no-underline pl-1 text-[12px] lg:text-[9.5px] font-bold">€</u>
      </span>
      <button type="button" onClick={() => setPicking(true)} title={t('b5da_from_catalog')}
              aria-label={`${ln.description} — ${t('b5da_from_catalog')}`}
              data-testid={`estimate-ek-catalog-${tid}-${ln.rate_key}`}
              className="rounded-[8px] border border-rule bg-paper h-11 w-11 lg:h-auto lg:w-auto grid place-items-center lg:px-1.5 lg:py-1 text-navy">
        <BookOpen size={13} aria-hidden="true" />
      </button>
      {picking && (
        <ArticlePicker t={t} mode="ek" unit={unit(ln.unit)} onClose={() => setPicking(false)}
                       onPick={({ ek: price, pct }) => {
                         set({ ek: fmtPct(price), ...(pct != null ? { pct: fmtPct(pct) } : {}) });
                         setPicking(false);
                       }} />
      )}
      <b className="font-bold">+</b>
      <span className={field}>
        <input type="text" inputMode="decimal" value={pctStr}
               onChange={(e) => set({ pct: e.target.value })}
               aria-label={`${ln.description} — ${t('est_ek_markup')}`}
               data-testid={`estimate-ek-pct-${tid}-${ln.rate_key}`}
               className="w-[46px] min-h-[42px] lg:w-[34px] lg:min-h-0 bg-transparent py-1 text-right text-[12px] font-bold
                          text-ink outline-none" />
        <u className="not-italic no-underline pl-1 text-[12px] lg:text-[9.5px] font-bold">%</u>
      </span>
      {fremd != null && (
        <button type="button" onClick={() => set({ pct: String(fremd) })}
                aria-pressed={String(pctStr) === String(fremd)}
                className="tap-44 rounded-full border border-rule bg-paper px-2.5 py-1 lg:px-1.5 lg:py-[1px]
                           text-[12px] lg:text-[9px] font-extrabold text-navy">
          {t('est_ek_fremd')} {fremd} %
        </button>
      )}
      {sell != null && (
        <span className="font-bold text-teal">{t('est_ek_sell', { v: fmtEur(sell) })}</span>
      )}
      <span className="basis-full">{t('est_ek_private')}</span>
    </div>
  );
}

/** One line's net, with its own waste factor. */
const lineNet = (ln) => ln.qty * (1 + (ln.waste_factor || 0)) * ln.unit_price;

/**
 * The positions that are in the price, and what they come to.
 *
 * `lines_net` is the estimator's sum of everything it wrote. Once a pro can
 * untick a position that is no longer the number on the card, so the card
 * adds up what is left — and the quote drops the same lines, so the two agree
 * by construction rather than by coincidence.
 */
function included(est, excluded) {
  /* With the Mindesteinsatz worked out again from what is left in the price
     (Wave B, E6): the server's top-up was for every line, and the pro may
     have unticked some since. `workNet` is the same without the top-up, which
     is what the band compares — a per-visit floor is not a price per m². */
  return positionLines(est, excluded);
}

/**
 * The Nachlass of a position as figures: a percentage against the position,
 * then an amount off what the percentage left. What cannot be one (150 %,
 * -10) counts as none and is reported, so the field can say so and the quote
 * waits (see `problemsOf`).
 */
export function discountOf(state) {
  const pctNum = parseDecimal(String(state?.discount ?? ''));
  const eurNum = parseDecimal(String(state?.discountEur ?? ''));
  const pctBad = fieldProblem(state?.discount, pctNum, 100);
  const eurBad = fieldProblem(state?.discountEur, eurNum, MAX_TOTAL);
  return { pct: pctBad ? 0 : Math.round((pctNum || 0) * 100) / 100,
           eur: eurBad ? 0 : Math.round((eurNum || 0) * 100) / 100, pctBad, eurBad };
}

/** One position on its own, as the quote would carry it: net, VAT and gross
 *  before and after its Nachlass (`priceLines`). The top-up takes none. */
export function positionPrice(state, rate = 0) {
  const { lines } = positionLines(state.est, state.excluded);
  const isMin = (ln) => ln.line_role === ROLE.minCallout;
  const { pct, eur } = discountOf(state);
  return priceLines(lines.filter((ln) => !isMin(ln)), { pct, eur, rate, plain: lines.filter(isMin) });
}

/** The top-ups and surcharges of the merge, each a line of its own. */
function priceOfExtras(extras, rateOf) {
  const sum = { before: 0, net: 0, gross: 0, grossBefore: 0 };
  extras.forEach((e) => {
    const x = priceLines([], { rate: rateOf(e), plain: [{ qty: 1, unit_price: e.amount }] });
    Object.keys(sum).forEach((k) => { sum[k] += x[k]; });
  });
  return sum;
}

/** Typed figures of a position that do not count, by field: `discount`,
 *  `discountEur`, `qty`, and `q:` / `r:` plus the rate key for its lines. */
function problemsOf(state) {
  const out = {};
  if (!state) return out;
  const d = discountOf(state);
  if (d.pctBad) out.discount = d.pctBad;
  if (d.eurBad) out.discountEur = d.eurBad;
  const check = (key, v, max) => {
    const bad = fieldProblem(v, parseDecimal(String(v ?? '')), max);
    if (bad) out[key] = bad;
  };
  const qq = qtyQuestion(state.form);
  if (qq) check('qty', state.answers?.[qq.key], MAX_QTY);
  Object.entries(state.qtyOverrides || {}).forEach(([k, v]) => check(`q:${k}`, v, MAX_QTY));
  Object.entries(state.rateEdits || {}).forEach(([k, v]) => check(`r:${k}`, v, MAX_QTY));
  return out;
}

/** A figure the app put into a field, with the comma the pro types. */
const inField = (v) => (typeof v === 'number' ? String(Math.round(v * 1000) / 1000).replace('.', ',') : v);

/** Has this position a quantity somebody actually typed? */
function hasQty(state) {
  const qq = qtyQuestion(state?.form);
  if (!qq) return true;               // a Pauschale job prices without one
  const v = state.answers[qq.key];
  return v !== undefined && v !== null && v !== '' && (parseDecimal(String(v)) || 0) > 0;
}

/**
 * Which notes belong to which answer, and which belong to the position itself.
 *
 * `note_if` on a question maps an answer to a note key, so a note the pro
 * caused can be shown where they caused it. Everything else the estimate
 * returned is a property of the template and goes in the footer. The set
 * difference is what stops a note appearing twice.
 */
function splitNotes(est, form, answers) {
  const byField = new Map();
  const claimed = new Set();
  (form || []).forEach((q) => {
    const map = q.note_if || {};
    const given = answers[q.key];
    if (given === undefined || given === null) return;
    const key = map[String(given)];
    if (!key) return;
    const note = (est.notes || []).find((n) => n.key === key);
    if (!note) return;
    byField.set(q.key, note);
    claimed.add(key);
  });
  const always = (est.notes || []).filter((n) => !claimed.has(n.key));
  return { byField, always };
}

/** The note a pro must not miss: worst severity wins, ties go to the first. */
function topNote(notes) {
  return [...(notes || [])].sort(
    (a, b) => (SEV_RANK[a.severity] ?? 9) - (SEV_RANK[b.severity] ?? 9))[0];
}

function Note({ note, tone = 'normal' }) {
  /* Severity is carried by the dot, the border and the fill — not by the text
     colour. `red-warn` on a tint of itself measures 4.53:1 at 6 % and fails
     outright at 7 %, so the one element that has to be readable would have been
     the one riding closest to the limit. Ink on the same fill is 10.7:1 and the
     note still reads as the severe one. */
  if (!note) return null;
  const severe = note.severity === 'critical' || note.severity === 'high';
  return (
    <div className={`flex gap-2 rounded-[9px] border px-2.5 py-2 text-[12px] lg:text-[11px] leading-relaxed
                     ${severe ? 'border-red-warn/40 bg-red-warn/[.06] text-ink'
                              : 'border-amber/25 bg-amber/[.07] text-ink-soft'}
                     ${tone === 'flat' ? 'border-0 bg-transparent px-0 py-1' : ''}`}>
      <span className={`mt-[5px] h-[6px] w-[6px] shrink-0 rounded-full
                        ${SEV_DOT[note.severity] || 'bg-ink-faint'}`} />
      <span>{txt(note)}</span>
    </div>
  );
}

const BAD = 'border-red-warn bg-red-warn/[.05]';

/** Under a field: why the figure in it does not count. */
function FieldError({ bad, max, t, testid }) {
  if (!bad) return null;
  return (
    <p className="mt-1 text-[12px] font-semibold leading-snug text-red-warn" role="alert" data-testid={testid}>
      {t(`est_bad_${bad}`, { max: fmtQty(max) })}
    </p>
  );
}

/**
 * How the price is made up — the positions the estimator actually wrote.
 *
 * This is the part of the card the whole design round was about. Without it
 * the card offers one number and no way to argue with it: a pro who thinks
 * 32 m² of woodchip is four hours and not six has nowhere to say so, and a
 * customer who asks what the 8,50 € covers gets an answer only the app knows.
 *
 * Every quantity here is editable and goes back as `qty_overrides`, keyed by
 * rate key — the estimator has taken that parameter since the beginning and
 * nothing on this screen ever sent one. The unit price is not editable and
 * that is deliberate: what a unit costs is the rate card, one rate key at a
 * time, and folding it in here would silently fork a business's pricing per
 * quote. A line the pro has moved says so, because a corrected estimate and a
 * model's own estimate are different claims.
 */
function Breakdown({ est, overrides, rates, excluded, onQty, onRate, onInclude, t, tid,
                     crew, ek, onCrew, onEk, problems = {} }) {
  /* The Mindesteinsatz as the card prices it now, not as the server first
     wrote it — see `included`. */
  const lines = est ? included(est, excluded).display : [];
  if (!lines.length) return null;
  const moved = new Set(est.qty_adjusted || []);
  const out = new Set(excluded || []);
  const kept = lines.filter((ln) => !out.has(ln.rate_key));
  return (
    <div className="mt-3">
      <p className="text-[12px] lg:text-[9px] font-extrabold uppercase tracking-[.06em] text-ink-muted mb-1.5">
        {t('est_breakdown')}
      </p>
      <div className="rounded-[11px] border border-rule overflow-hidden">
        {lines.map((ln) => {
          const own = overrides?.[ln.rate_key];
          const rate = rates?.[ln.rate_key];
          const qty = own !== undefined && own !== '' ? (parseDecimal(String(own)) ?? 0) : ln.qty;
          const price = rate !== undefined && rate !== '' ? (parseDecimal(String(rate)) ?? 0) : ln.unit_price;
          const sum = printedCents({ ...ln, qty, unit_price: price }) / 100;
          const qtyBad = problems[`q:${ln.rate_key}`];
          const rateBad = problems[`r:${ln.rate_key}`];
          const on = !out.has(ln.rate_key);
          /* Worked out, not typed: the gap to the trade's minimum. To do
             without it the pro unticks it. */
          const fixed = ln.line_role === ROLE.minCallout;
          return (
            <div key={ln.rate_key + ln.description}
                 className={`flex gap-2 px-2.5 py-2 border-b border-rule/60 last:border-b-0
                             ${!on ? 'bg-row'
                               : ln.kind === 'material' ? 'bg-teal/[.04]' : 'bg-paper'}`}>
              {/* In the price, or not. An unticked position keeps its figures
                  and stays legible — it is a thing you can put back, not a
                  thing deleted — and it is dropped from the quote entirely
                  rather than written as an option the customer can ask for. */}
              <button type="button" onClick={() => onInclude(ln.rate_key, !on)}
                      aria-pressed={on} aria-label={ln.description}
                      data-testid={`estimate-line-on-${tid}-${ln.rate_key}`}
                      className={`tap-44 mt-[3px] max-lg:ml-[3px] grid h-[19px] w-[19px] shrink-0 place-items-center
                                  rounded-[6px] border-[1.6px] focus-visible:outline-none
                                  focus-visible:ring-4 focus-visible:ring-teal/30
                                  ${on ? 'border-teal bg-teal'
                                       : 'border-ink-faint/50 bg-paper'}`}>
                {on && (
                  <svg viewBox="0 0 12 10" aria-hidden="true"
                       className="h-[8px] w-[10px] fill-none stroke-white stroke-[2.4]">
                    <path d="M1 5l3.2 3.2L11 1.4" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                )}
              </button>
              <div className={`min-w-0 flex-1 ${on ? '' : 'opacity-55'}`}>
              <p className="flex items-center gap-1.5">
                <span className="flex-1 min-w-0 text-[12px] lg:text-[11.5px] font-bold text-ink leading-snug">
                  {ln.description}
                </span>
                <span className={`shrink-0 rounded-full px-1.5 py-[1px] text-[12px] lg:text-[8.5px] font-extrabold
                                  ${ln.kind === 'material' ? 'bg-teal/15 text-teal'
                                    : ln.kind === 'other' ? 'bg-amber/20 text-amber-text'
                                                          : 'bg-navy/10 text-navy'}`}>
                  {/* "other" reads Entsorgung, which the Mindesteinsatz and
                      the fixed fees are not. */}
                  {t(fixed || ln.line_role === ROLE.notdienstFee || ln.line_role === ROLE.fee
                    ? 'est_kind_flat'
                    : ln.kind === 'material' ? 'est_kind_material'
                    : ln.kind === 'other' ? 'est_kind_other' : 'est_kind_labour')}
                </span>
              </p>
              {fixed ? (
                <p className="mt-1.5 flex items-center gap-1.5"
                   data-testid={`estimate-min-callout-${tid}`}>
                  <span className="text-[12px] lg:text-[10px] leading-snug text-ink-muted">
                    {t('est_min_callout_hint')}
                  </span>
                  <em className="ml-auto not-italic text-[13px] font-extrabold text-navy
                                 tabular-nums">{fmtEur(sum)}</em>
                </p>
              ) : (
              <p className="mt-1.5 flex flex-wrap items-center gap-1.5">
                {/* Editable, and filled so it reads as a field rather than as
                    a printed figure. */}
                <span className={`inline-flex items-center rounded-[8px] border pl-1.5 pr-1
                                 ${qtyBad ? BAD : 'border-navy/25 bg-navy/[.05]'}`}>
                  <input
                    type="text" inputMode="decimal" min="0" step="any" aria-invalid={!!qtyBad}
                    value={inField(own !== undefined ? own : ln.qty)}
                    onChange={(e) => onQty(ln.rate_key, e.target.value)}
                    data-testid={`estimate-line-qty-${tid}-${ln.rate_key}`}
                    aria-label={`${ln.description} — ${t('est_qty')}`}
                    className="w-[64px] min-h-[42px] lg:w-[52px] lg:min-h-0 bg-transparent py-1 text-right text-[12px]
                               font-bold text-ink outline-none"
                  />
                  <u className="not-italic no-underline pl-1 text-[12px] lg:text-[9.5px] font-bold text-ink-muted">
                    {unit(ln.unit)}
                  </u>
                </span>
                <b className="text-[12px] lg:text-[11px] font-bold text-ink-muted">×</b>
                {/* The unit price, and it is a field like everything else.
                    Editing it writes this business's rate for this rate key —
                    `maler.stundensatz` really is the hourly rate, and changing
                    it here changes it everywhere, which is why the line below
                    says so. It persists: the estimator has always read
                    `pro_rates` in preference to the catalogue, and until now
                    the only way to put a figure in there was to have a quote
                    accepted or to go and find the settings screen. */}
                <span className={`inline-flex items-center rounded-[8px] border pl-1.5 pr-1
                                 ${rateBad ? BAD : 'border-navy/25 bg-navy/[.05]'}`}>
                  <input
                    type="text" inputMode="decimal" min="0" step="any" aria-invalid={!!rateBad}
                    value={rate !== undefined && typeof rate !== 'number' ? rate
                      : fmtField(rate !== undefined ? rate : ln.unit_price)}
                    onChange={(e) => onRate(ln, e.target.value)}
                    data-testid={`estimate-line-rate-${tid}-${ln.rate_key}`}
                    aria-label={`${ln.description} — ${t('est_unit_price')}`}
                    className="w-[70px] min-h-[42px] lg:w-[54px] lg:min-h-0 bg-transparent py-1 text-right text-[12px]
                               font-bold text-ink outline-none"
                  />
                  <u className="not-italic no-underline pl-1 text-[12px] lg:text-[9.5px] font-bold text-ink-muted">
                    €
                  </u>
                </span>
                <em className="ml-auto not-italic text-[13px] font-extrabold text-navy
                               tabular-nums">{fmtEur(sum)}</em>
              </p>
              )}
              <FieldError bad={qtyBad || rateBad} max={MAX_QTY} t={t} />
              {/* Wave E P03: who does the work (calc_tool-08) — a Helfer at
                  the trade's sourced share of the Facharbeiter rate — and
                  what the material cost the business (calc_tool-04). */}
              {!fixed && on && onCrew && est.crew_ratio && ln.kind === 'labor'
                && ln.line_role !== ROLE.notdienstFee && ln.line_role !== ROLE.fee && (
                <p className="mt-1 flex items-center gap-2 text-[12px] lg:text-[9.5px] text-ink-muted">
                  <button type="button" aria-pressed={crew?.[ln.rate_key] === 'helfer'}
                          onClick={() => onCrew(ln.rate_key,
                            crew?.[ln.rate_key] === 'helfer' ? undefined : 'helfer')}
                          data-testid={`estimate-crew-${tid}-${ln.rate_key}`}
                          className={`tap-44 rounded-full border px-2.5 py-1 lg:px-1.5 lg:py-[1px] text-[12px] lg:text-[9px] font-extrabold
                                      ${crew?.[ln.rate_key] === 'helfer'
                                        ? 'border-teal bg-teal/[.10] text-ink'
                                        : 'border-rule bg-paper text-navy'}`}>
                    {t('est_crew_helfer')}
                  </button>
                  {crew?.[ln.rate_key] === 'helfer' && (
                    <span>{t('est_crew_hint', { pct: Math.round(est.crew_ratio * 100) })}</span>
                  )}
                </p>
              )}
              {!fixed && on && onEk && ln.kind === 'material' && (
                <div className="mt-1">
                  <EkEditor ln={ln} value={ek?.[ln.rate_key]} markup={est.markup_pct}
                            onEk={onEk} t={t} tid={tid} />
                </div>
              )}
              {/* The pooled price index (cov-11): what customers accepted
                  for this position, P25–P75, only where at least five quotes
                  from three businesses stand behind it. */}
              {!fixed && (() => {
                const mb = marketBand(ln, est.market?.[ln.rate_key]);
                if (!mb) return null;
                return (
                  <p className="mt-1 text-[12px] lg:text-[9.5px] leading-snug text-ink-muted"
                     data-testid={`estimate-line-market-${tid}-${ln.rate_key}`}>
                    {t('est_market', { n: mb.n, lo: fmtEur(mb.lo), hi: fmtEur(mb.hi) })}
                    {' · '}
                    {mb.region ? t('est_market_region', { r: mb.region }) : t('est_market_country')}
                  </p>
                );
              })()}
              {(moved.has(ln.rate_key) || own !== undefined) && (
                <p className="mt-1 flex items-center gap-2 text-[12px] lg:text-[9.5px] font-bold text-amber-text">
                  {/* Just "your figure" — not "the catalogue said N". The
                      estimator applies the override and echoes the corrected
                      quantity back on `qty`, so the model's original is not in
                      the response to quote. Reset is what recovers it. */}
                  {t('est_line_yours')}
                  <button type="button" onClick={() => onQty(ln.rate_key, undefined)}
                          className="tap-44 rounded-full border border-rule bg-paper px-2.5 py-1 lg:px-1.5 lg:py-[1px]
                                     text-[12px] lg:text-[9px] font-extrabold text-navy">
                    {t('est_line_reset')}
                  </button>
                </p>
              )}
              {(est.repriced || []).includes(ln.rate_key) && (
                <p className="mt-1 flex items-center gap-2 text-[12px] lg:text-[9.5px] font-bold text-teal">
                  {t('est_rate_yours')}
                  <button type="button" onClick={() => {
                            /* An EK priced it (Wave E P03): reset clears that too. */
                            if (ek?.[ln.rate_key] && onEk) onEk(ln.rate_key, undefined);
                            onRate(ln, undefined);
                          }}
                          data-testid={`estimate-rate-reset-${tid}-${ln.rate_key}`}
                          className="tap-44 rounded-full border border-rule bg-paper px-2.5 py-1 lg:px-1.5 lg:py-[1px]
                                     text-[12px] lg:text-[9px] font-extrabold text-navy">
                    {t('est_line_reset')}
                  </button>
                </p>
              )}
              </div>
            </div>
          );
        })}
        <p className="flex items-baseline gap-2 bg-navy/[.06] px-2.5 py-2 text-[12px]
                      font-extrabold text-ink">
          <span>{t('est_positions')}</span>
          {kept.length < lines.length && (
            <span className="text-[12px] lg:text-[10px] font-bold text-ink-muted">
              {t('est_positions_of', { n: kept.length, total: lines.length })}
            </span>
          )}
          <b className="ml-auto tabular-nums text-navy">
            {fmtEur(kept.reduce((n, ln) => n + lineNet(ln), 0))}
          </b>
        </p>
      </div>
    </div>
  );
}

/**
 * Positions the catalogue offers on top (Wave D, E24): a note used to say
 * "wird gesondert angeboten" and nothing offered it. Unticked by default and
 * outside the price on this card; ticked, each goes on the quote as an "Auf
 * Wunsch zusätzlich beauftragbar" position the customer can pick.
 */
function OptionalOffers({ est, on, onToggle, t, tid }) {
  const offers = optionalOffers(est, on);
  if (!offers.length) return null;
  return (
    <div className="mt-3" data-testid={`estimate-optional-${tid}`}>
      <p className="text-[12px] lg:text-[9px] font-extrabold uppercase tracking-[.06em] text-ink-muted mb-1">
        {t('est_optional_title')}
      </p>
      <p className="text-[12px] lg:text-[10px] leading-snug text-ink-muted mb-1.5">{t('est_optional_hint')}</p>
      <div className="rounded-[11px] border border-dashed border-rule overflow-hidden">
        {offers.map((ln) => (
          <label key={ln.rate_key}
                 className="flex items-center gap-2 px-2.5 py-2 border-b border-rule/60
                            last:border-b-0 bg-paper cursor-pointer">
            <input type="checkbox" checked={ln.on}
                   onChange={(e) => onToggle(ln.rate_key, e.target.checked)}
                   data-testid={`estimate-optional-on-${tid}-${ln.rate_key}`}
                   className="h-4 w-4 accent-teal shrink-0" />
            <span className="flex-1 min-w-0 text-[12px] lg:text-[11.5px] font-bold text-ink leading-snug">
              {ln.description}
              <span className="block text-[12px] lg:text-[9.5px] font-semibold text-ink-muted">
                {t('est_optional_not_in_price')}
              </span>
            </span>
            <em className="not-italic text-[12.5px] font-extrabold text-ink-muted tabular-nums">
              {fmtEur(ln.net)}
            </em>
          </label>
        ))}
      </div>
    </div>
  );
}

/**
 * Wave E P04: what goes with this price, never inside it.
 *
 * "Passt dazu" (market_at-11): other jobs a pro offers on the same visit,
 * with the reason; one tap adds a job this page shows. "Förderung"
 * (heizung-06): the subsidy programmes for this job in the business's
 * country, with the indicative range for the expected application date and
 * how to apply (KfW before the work starts, the Austrian Kesseltausch after
 * it). Both come with the estimate (`cross_sell`, `subsidies`).
 */
const deDate = (iso) => String(iso || '').split('-').reverse().join('.');

function Extras({ est, cross = [], onAddCross, t, tid }) {
  const subs = est?.subsidies || [];
  if (!cross.length && !subs.length) return null;
  return (
    <div className="mt-3 space-y-2" data-testid={`estimate-links-${tid}`}>
      {subs.length > 0 && (
        <div className="rounded-[11px] border border-teal/25 bg-teal/[.05] px-2.5 py-2"
             data-testid={`estimate-subsidies-${tid}`}>
          <p className="text-[12px] lg:text-[9px] font-extrabold uppercase tracking-[.06em] text-ink-muted mb-1">
            {t('est_subsidy_title')}
          </p>
          {subs.map((s) => (
            <div key={s.key} className="text-[12px] lg:text-[11px] leading-snug text-ink mb-1 last:mb-0"
                 data-testid={`estimate-subsidy-${tid}-${s.key}`}>
              <span className="font-bold">{s.label || s.label_de}</span>
              {s.range_eur ? (
                <span className="block tabular-nums">
                  {s.range_eur[0] === s.range_eur[1]
                    ? t('est_subsidy_amount', { v: fmtEur(s.range_eur[0]) })
                    : t('est_subsidy_range', { lo: fmtEur(s.range_eur[0]), hi: fmtEur(s.range_eur[1]) })}
                  {s.valid_until ? ` · ${t('est_subsidy_valid', { d: deDate(s.valid_until) })}` : ''}
                </span>
              ) : (
                <span className="block text-ink-soft">{t('est_subsidy_no_amount')}</span>
              )}
              <span className="block text-[12px] lg:text-[10px] text-ink-muted">
                {s.apply_before_start ? t('est_subsidy_before') : null}
                {s.register_first ? t('est_subsidy_register_first') : null}
                {s.alternative_to?.length ? t('est_subsidy_alternative') : null}
                {s.opens_on ? ` ${t('est_subsidy_opens', { d: deDate(s.opens_on) })}` : null}
              </span>
            </div>
          ))}
          <p className="text-[12px] lg:text-[9.5px] text-ink-muted mt-1">{t('est_subsidy_hint')}</p>
        </div>
      )}
      {cross.length > 0 && (
        <div data-testid={`estimate-cross-sell-${tid}`}>
          <p className="text-[12px] lg:text-[9px] font-extrabold uppercase tracking-[.06em] text-ink-muted mb-1">
            {t('est_cross_sell_title')}
          </p>
          <div className="rounded-[11px] border border-rule overflow-hidden">
            {cross.map((c) => {
              return (
                <div key={c.job_key}
                     className="flex items-center gap-2 px-2.5 py-2 border-b border-rule/60
                                last:border-b-0 bg-paper">
                  <span className="flex-1 min-w-0 text-[12px] lg:text-[11.5px] font-bold text-ink leading-snug">
                    {c.label || c.label_de}
                    <span className="block text-[12px] lg:text-[9.5px] font-semibold text-ink-muted">
                      {c.reason || c.reason_de}
                    </span>
                  </span>
                  {onAddCross && (
                    <button type="button" onClick={() => onAddCross(c)}
                            data-testid={`estimate-cross-add-${tid}-${c.job_key}`}
                            className="tap-44 shrink-0 rounded-[8px] border border-teal/40 px-2.5 py-1.5 lg:px-2 lg:py-1
                                       text-[12px] lg:text-[10.5px] font-extrabold text-teal">
                      {t('est_cross_sell_add')}
                    </button>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

/**
 * The waste, in kilos before it is in euros.
 *
 * The catalogue prices a tonne — `disposal_per_tonne`, 130–260 €/t for Austrian
 * Sperrmüll — and carries `debris_kg_per_unit` per operation, so the euro
 * figure on a small job is genuinely small: 32 m² of woodchip is 25,6 kg and
 * about five euros. A pro reading "4,99 €" with no kilos beside it assumes the
 * app has lost a decimal. With the kilos there they can see it is right, and
 * see the thing the catalogue does *not* price: the trip to the Mistplatz.
 */
function Waste({ est, t }) {
  const kg = est?.debris_kg || [0, 0];
  if (!(kg[1] > 0)) return null;
  /* The euro figure the *positions* carry, not the top of the disposal range.
     The estimator writes one disposal line at the midpoint of that range and
     puts the range itself in `disposal`, so printing `disposal[1]` here made
     this block disagree with the line three rows above it — 9,98 € against
     5,82 € for the same rubbish. */
  const line = (est.lines || []).find((l) => l.kind === 'other');
  const eur = line ? line.qty * (1 + (line.waste_factor || 0)) * line.unit_price
                   : (est.disposal || [0, 0])[1];
  return (
    <div className="mt-3 rounded-[11px] border border-amber/30 bg-amber/[.07] px-2.5 py-2">
      <p className="text-[12px] lg:text-[9px] font-extrabold uppercase tracking-[.06em] text-amber-text">
        {t('est_waste')}
      </p>
      <p className="mt-1 flex items-baseline gap-2 text-[12px] font-bold text-ink">
        <span>{kg[0] === kg[1] ? `${fmtNum(kg[1])} kg`
          : `${fmtNum(kg[0])} – ${fmtNum(kg[1])} kg`}</span>
        <b className="ml-auto tabular-nums text-[13px] font-extrabold text-amber-text">
          {fmtEur(eur)}
        </b>
      </p>
      <p className="mt-1 text-[12px] lg:text-[10px] leading-relaxed text-ink-soft">
        {est.container ? t('est_waste_container', { c: est.container })
          : t('est_waste_no_container')}
      </p>
    </div>
  );
}

/**
 * The check a pro would do in their head, done on the card.
 *
 * `market_band` is what the catalogue says this work goes for. The figure held
 * against it is the net the card arrived at — after unticked positions, typed
 * prices and the Nachlass — divided by the quantity, because the catalogue
 * validates every band per unit of the quantity axis: a `per_unit` band per
 * m², a `total` band per piece ("one window, one WC"). Comparing the whole of
 * a six-detector position with the price of one detector is how eight
 * templates opened "über dem Band" before anything was touched. See
 * `bandReading`.
 */
function BandCheck({ est, job, net, t }) {
  const r = bandReading(est, net);
  if (!r) return null;
  const { value, band, perPiece, verdict } = r;
  const span = band[1] - band[0];
  const pos = span > 0 ? ((value - band[0]) / span) * 100 : 100;
  /* Clamped for the bar only. The figure beside it is never clamped, and the
     sentence says which side it fell off — a marker parked on the end of a
     bar reads as "just about inside", which is the opposite of the truth. */
  const at = Math.max(0, Math.min(100, pos));
  const per = perPiece ? ` / ${unit(job.unit)}` : '';
  return (
    <div className="mb-3 rounded-[11px] border border-navy/15 bg-navy/[.04] px-2.5 py-2"
         data-testid="estimate-band">
      <p className="text-[12px] lg:text-[9px] font-extrabold uppercase tracking-[.06em] text-ink-muted">
        {t('est_check')}
      </p>
      <p className="mt-1 flex items-baseline gap-2">
        <b className="text-[15px] font-extrabold text-navy tabular-nums"
           data-testid="estimate-band-value">
          {fmtEur(value)}{per}
        </b>
        <span data-testid="estimate-band-verdict" data-verdict={verdict}
              className={`ml-auto rounded-full px-1.5 py-[1px] text-[12px] lg:text-[9px] font-extrabold
                          ${verdict === 'in' ? 'bg-green-pos/15 text-green-text'
                                             : 'bg-amber/20 text-amber-text'}`}>
          {verdict === 'in' ? t('est_check_in') : verdict === 'over' ? t('est_check_over')
                                                                    : t('est_check_under')}
        </span>
      </p>
      <div className="relative mt-2 h-[7px] rounded-full bg-navy/10">
        <span className="absolute inset-y-0 left-0 right-0 rounded-full bg-green-pos/30" />
        <span className="absolute -top-[3px] h-[13px] w-[2px] rounded-full bg-navy"
              style={{ left: `${at}%` }} />
      </div>
      <p className="mt-1 text-[12px] lg:text-[10px] text-ink-soft">
        {t('est_check_band', { lo: fmtEur(band[0]), hi: fmtEur(band[1]),
          u: perPiece ? `/ ${unit(job.unit)}` : '' })}
      </p>
    </div>
  );
}

/**
 * Where the band comes from (catalogue Wave D, eng-16): each page, the figure
 * it gives for this work and its date, behind a "Quellen" disclosure so the
 * card stays short. A figure is quoted as the page writes it — German, and
 * net, gross or unstated as the page has it; the band above is net.
 */
function Sources({ job, t, tid }) {
  const rows = sourceRows(job);
  if (!rows.length) return null;
  return (
    <details className="group mb-3 rounded-[11px] border border-rule px-2.5 lg:py-1.5"
             data-testid={`estimate-sources-${tid}`}>
      <summary className="flex cursor-pointer list-none items-center gap-1 max-lg:min-h-[44px] text-[12px] lg:text-[10px]
                          font-extrabold uppercase tracking-[.06em] text-ink-muted
                          focus-visible:outline-none focus-visible:ring-4
                          focus-visible:ring-teal/30 rounded">
        {t('est_sources', { n: rows.length })}
        <ChevronDown size={12} aria-hidden="true"
                     className="ml-auto transition-transform group-open:rotate-180" />
      </summary>
      <ul className="mt-1.5 space-y-1.5 max-lg:space-y-3 max-lg:pb-3">
        {rows.map((r) => (
          <li key={`${r.url}|${r.figure}`} className="text-[12px] lg:text-[11px] leading-snug text-ink">
            <a href={r.url} target="_blank" rel="noopener noreferrer"
               className="tap-44 inline-block font-bold text-navy underline decoration-navy/30
                          underline-offset-2 break-all">
              {r.host}
            </a>
            {/* Which country's market the figure is from: an Austrian band
                read off German pages is the case int-08 is about. */}
            {r.country && <span className="text-ink-muted"> · {r.country}</span>}
            {r.asOf && <span className="text-ink-muted"> · {t('est_source_as_of', { d: r.asOf })}</span>}
            <span className="block text-ink-soft">
              {r.figure || t('est_source_no_figure')}
              {r.figure && r.unit && (
                <span className="text-ink-muted">
                  {' · '}{r.unit === 'psch' ? t('est_source_flat') : `€/${unit(r.unit)}`}
                </span>
              )}
            </span>
          </li>
        ))}
      </ul>
    </details>
  );
}

/**
 * What the price already contains that the positions do not say by
 * themselves (Wave B).
 *
 *  · the Notdienst factor, when the time asked for carries one — the night or
 *    evening rate is in every position, not a surcharge still to come;
 *  · the Mindesteinsatz top-up, when the work comes to less than one visit;
 *  · "Obergrenze erreicht" when the condition, access and answer uplifts hit
 *    the ceiling (`uplift_clamped`, int-14): further hard answers stop moving
 *    the price, so this one wants a look on site.
 */
function PriceNotes({ est, topUp, t, tid }) {
  if (!est) return null;
  const factor = Number(est.notdienst_factor) || 1;
  const items = [];
  if (factor > 1) {
    items.push(['notdienst', t(est.notdienst_slot === 'abend' ? 'est_notdienst_abend'
                                                               : 'est_notdienst_nacht',
                               { f: fmtNum(factor) })]);
  }
  if (topUp > 0) items.push(['min', t('est_min_callout_added', { v: fmtEur(topUp) })]);
  /* The region factor on the catalogue rate (rates-06), only when it is not
     1 — a pro's own Stundensatz is never scaled, so then it reads 1. */
  const reg = regionNote(est);
  if (reg) {
    items.push(['region', t('est_region_factor', { f: fmtNum(reg.factor),
                                                   region: t(`est_region_${reg.region}`) })]);
  }
  if (est.uplift_clamped) items.push(['clamped', t('est_uplift_clamped')]);
  if (!items.length) return null;
  return (
    <div className="mb-3 space-y-1" data-testid={`estimate-price-notes-${tid}`}>
      {items.map(([k, text]) => (
        <p key={k} data-testid={`estimate-price-note-${k}-${tid}`}
           className={`rounded-[9px] border px-2.5 py-1.5 text-[12px] lg:text-[11px] font-bold leading-snug
                       ${k === 'clamped' ? 'border-amber/40 bg-amber/[.09] text-amber-text'
                                         : 'border-navy/15 bg-navy/[.04] text-ink'}`}>
          {text}
        </p>
      ))}
    </div>
  );
}

/**
 * Whether the figures on this card are the price of what is on it (ph-01).
 *
 * "Wird berechnet" while a newer estimate is on its way; "nicht aktuell",
 * with the reason and a way to try again, when the request for these inputs
 * failed. The figures below stay on screen but faded, so the pro can still
 * read them — they are just no longer presented as the price.
 */
function PriceState({ status, online, hasEst, shown, onRetry, t, tid, formMissing }) {
  if (status !== 'pending' && status !== 'error') return null;
  if (status === 'pending' && !hasEst) return null;   // nothing old to warn about
  const err = status === 'error';
  return (
    <div data-testid={`estimate-price-state-${tid}`} data-status={status} role="status"
         className={`mb-3 flex items-center gap-2 rounded-[10px] border px-2.5 py-2 text-[12px] lg:text-[11.5px]
                     font-bold leading-snug ${err ? 'border-red-warn/40 bg-red-warn/[.06] text-ink'
                                                 : 'border-navy/15 bg-navy/[.04] text-ink-soft'}`}>
      {!err && <Loader2 size={13} className="shrink-0 animate-spin text-teal" aria-hidden="true" />}
      <span className="min-w-0 flex-1">
        {err ? (formMissing ? (online ? t('est_form_failed') : t('est_price_offline'))
                            : (online ? t('est_price_stale') : t('est_price_offline')))
             : t('est_price_pending')}
        {err && !formMissing && shown && !online && (
          <span className="block text-[12px] lg:text-[10px] font-semibold text-ink-muted">
            {t('est_price_stale_hint')}
          </span>
        )}
      </span>
      {err && (
        <button type="button" onClick={onRetry} data-testid={`estimate-price-retry-${tid}`}
                className="shrink-0 rounded-full border border-navy/30 bg-paper px-2.5 py-1
                           text-[12px] lg:text-[10.5px] font-extrabold text-navy">
          {t('est_price_retry')}
        </button>
      )}
    </div>
  );
}

/* Per-zone chrome.

   `rest` is the card at rest — not open, not ticked — and it is the only state
   the zone tint applies to. Both other states go white, and that is the point
   rather than a shortcut: inside a tinted panel, `paper` is the lightest
   surface available, so a card that is ticked or open lifts off the zone
   instead of sinking into it.

   The obvious thing — keeping the `bg-teal/[.03]` wash that means "in the
   quote" everywhere else — does the opposite here. A Tailwind opacity utility
   composites over what is behind the element, which inside a zone is the
   panel, not the page; the ticked card came out darker than the untouched
   ones around it, so selecting a template made it recede. */
const ZONE = {
  innen: {
    panel: 'bg-teal/[.09] border-teal/20',
    head: 'text-teal',
    rest: 'border-teal/20 bg-zone-in',
    picked: 'border-teal bg-paper',
    box: 'border-teal/50',
  },
  aussen: {
    panel: 'bg-amber/[.09] border-amber/30',
    head: 'text-amber-text',
    rest: 'border-amber/30 bg-zone-out',
    picked: 'border-teal bg-paper',
    box: 'border-amber/60',
  },
};

/**
 * Wave E P01: what makes one position of a template different from another.
 *
 *  · a label (≤ 60 characters), printed in front of each of its lines on the
 *    quote ("Bad: Wandfliesen verlegen"), so two rooms of one template can be
 *    told apart (calc_tool-01);
 *  · a remark, printed under its first work line (calc_tool-15);
 *  · "Weitere Position / anderer Raum": the same template again, with the
 *    same answers and no quantity yet;
 *  · the Aufmaß on m² and lfm cards (calc_tool-03).
 */
function PositionExtras({ state, job, tid, t, inst, n, onLabel, onNote, onClone, onAufmass,
                          onAufmassSplit, onRemove }) {
  const [showNote, setShowNote] = useState(!!state?.note);
  if (!state) return null;
  const qq = qtyQuestion(state.form || []);
  const measured = state.aufmass && (state.aufmass.rows || []).length > 0;
  const tot = measured ? aufmassTotals(state.aufmass, job.trade) : null;
  const typed = qq ? parseDecimal(String(state.answers?.[qq.key] ?? '')) : null;
  const differs = tot && tot.rows.some((r) => r.floor > 0) && typed !== null
    && Math.abs(typed - tot.qty) > 0.005;
  return (
    <div className="mt-3" data-testid={`estimate-extras-${tid}`}>
      <label className="block">
        <span className="block text-[12px] lg:text-[9px] font-extrabold uppercase tracking-[.06em] text-ink-muted mb-1">
          {t('est_inst_label')}
        </span>
        <input type="text" value={state.label || ''} maxLength={LABEL_MAX}
               placeholder={t('est_inst_label_ph')}
               onChange={(e) => onLabel(inst, e.target.value)}
               data-testid={`estimate-label-${tid}`}
               className="w-full min-h-[44px] lg:min-h-0 rounded-[9px] border border-rule bg-paper px-2.5 py-1.5 text-[12.5px]
                          text-ink outline-none focus:border-navy/40" />
      </label>
      <div className="mt-1 lg:mt-2 flex flex-wrap items-center gap-x-4 lg:gap-x-3 lg:gap-y-1.5 text-[13px] lg:text-[11px] font-bold">
        <button type="button" onClick={() => onClone(inst)} data-testid={`estimate-clone-${tid}`}
                className="flex items-center gap-1 min-h-[44px] lg:min-h-0 text-teal">
          <CopyPlus size={13} aria-hidden="true" /> {t('est_inst_add')}
        </button>
        {!showNote && (
          <button type="button" onClick={() => setShowNote(true)} data-testid={`estimate-note-open-${tid}`}
                  className="flex items-center gap-1 min-h-[44px] lg:min-h-0 text-navy">
            <MessageSquareText size={13} aria-hidden="true" /> {t('est_note')}
          </button>
        )}
        {hasAufmass(job) && !state.aufmass && (
          <button type="button" data-testid={`estimate-aufmass-open-${tid}`}
                  onClick={() => onAufmass(inst, { basis: defaultBasis(job, qq?.label_de),
                                                   rows: [{ id: 'r1', name: state.label || '', l: '',
                                                            b: '', h: '', openings: [] }] })}
                  className="flex items-center gap-1 min-h-[44px] lg:min-h-0 text-navy">
            <Ruler size={13} aria-hidden="true" /> {t('est_auf_open')}
          </button>
        )}
        {n > 1 && (
          <button type="button" onClick={() => onRemove(inst)} data-testid={`estimate-remove-${tid}`}
                  className="ml-auto flex items-center gap-1 min-h-[44px] lg:min-h-0 text-red-warn">
            <Trash2 size={12} aria-hidden="true" /> {t('est_inst_remove')}
          </button>
        )}
      </div>
      {showNote && (
        <label className="mt-2 block">
          <span className="block text-[12px] lg:text-[9px] font-extrabold uppercase tracking-[.06em] text-ink-muted mb-1">
            {t('est_note')}
          </span>
          <textarea value={state.note || ''} maxLength={500} rows={2}
                    placeholder={t('est_note_ph')}
                    onChange={(e) => onNote(inst, e.target.value)}
                    data-testid={`estimate-note-${tid}`}
                    className="w-full rounded-[9px] border border-rule bg-paper px-2.5 py-1.5 text-[12.5px]
                               text-ink outline-none focus:border-navy/40" />
        </label>
      )}
      {state.aufmass && (
        <>
          <AufmassSheet value={state.aufmass} trade={job.trade} tid={tid} t={t}
                        onChange={(a) => onAufmass(inst, a)}
                        onSplit={(i) => onAufmassSplit(inst, i)} />
          {differs && (
            <p className="mt-1 text-[12px] lg:text-[10.5px] font-bold text-amber-text" data-testid={`estimate-aufmass-differs-${tid}`}>
              {t('est_auf_differs', { v: deNum(tot.qty) })}
              <button type="button" onClick={() => onAufmass(inst, { ...state.aufmass }, true)}
                      className="tap-44 ml-2 rounded-full border border-navy/30 bg-paper px-2.5 py-1 lg:px-2 lg:py-[1px] text-navy">
                {t('est_auf_apply')}
              </button>
            </p>
          )}
          <button type="button" onClick={() => onAufmass(inst, null)}
                  data-testid={`estimate-aufmass-close-${tid}`}
                  className="mt-1 min-h-[44px] lg:min-h-0 text-[12px] lg:text-[10.5px] font-bold text-ink-muted">
            {t('est_auf_drop')}
          </button>
        </>
      )}
    </div>
  );
}

/** One template: a checkbox, and everything it needs once it is checked. */
function Card({ job, state, onToggle, onOpen, onAnswer, onLineQty, onLineRate,
                onLineCrew, onLineEk, onInclude, onOptional, onPerUnit, onDiscount, t, zone, alsoIn, section, vat,
                status = 'noqty', online = true, onRetry, onQtyDraft,
                inst = instId(job.key), tradeTag = '', onClone, onLabel, onNote, onAufmass,
                onAufmassSplit, onRemove, crossSell = [], onCrossSell,
                desk = false, pos = 0 }) {
  /* Wave E P01: a card is one instance of a template (`${job_key}#${n}`). */
  const n = instNo(inst);
  /* The €/unit while somebody is typing into it: the typed string, which may
     be empty (ph-02). Null when the field is not being edited, and then it
     shows what the positions come to, with a German decimal comma. */
  const [puEdit, setPuEdit] = useState(null);
  const puSelect = useRef(false);
  /* An estimate can carry its own VAT: a German PV installation is 0 %
     (§ 12 Abs. 3 UStG) whatever the business normally charges. */
  const vatRate = Number((state?.est?.vat || vat)?.rate) || 0;
  const z = ZONE[zone];
  /* A cross-listed template is on the page twice, so its test ids have to say
     which copy. Rows that appear once keep the plain id they always had —
     `alsoIn` is set on every copy of a duplicated template and on nothing
     else, so "has a suffix" and "is duplicated" are the same statement. */
  const tidBase = n > 1 ? `${job.key}-${n}` : job.key;
  const tid = alsoIn ? `${tidBase}@${section}` : tidBase;
  // Ticked, which is not the same as on screen: a card can be open because
  // somebody wanted to read it without putting it in the quote.
  const checked = !!state?.checked;
  const est = state?.est;
  /* Open where it was opened. A cross-listed template shares one state object
     between its two copies, so `state.open` alone would expand both — two
     identical forms, hundreds of pixels apart, for one position. */
  const open = !!state?.open && state.openIn === section;
  // Memoised so the empty-array fallback is not a new array on every
  // render, which would make the summary below recompute continuously.
  const form = useMemo(() => state?.form || [], [state]);
  const qq = qtyQuestion(form);
  /* `lines_net`, not `total_net[1]`.
   *
   * The estimator returns two different things. `total_net` is a *range* —
   * what the model says the work is worth, low to high — and `lines_net` is
   * what the positions it wrote actually come to. Both are real and the
   * estimator's own docstring says they are allowed to disagree.
   *
   * This screen showed the top of the range and then built the quote out of
   * the positions, so a Wohnung priced at 3.387,74 € here arrived as a
   * 2.247,81 € quote — a third lower, with nothing on screen to explain it.
   * The number beside a tick-box that becomes a quote has to be the number
   * the quote will carry. The range still has a place, but it is on the
   * single-job page, which prints it as a guide beside the same `lines_net`. */
  const inc = included(est, state?.excluded);
  const qtyNow = Number(est?.qty) || 0;
  /* What the included positions come to, divided by the quantity — so it
     moves when they do, and a position unticked below changes it. Held as the
     typed string while somebody is typing into it. */
  const perUnitNow = qtyNow > 0 && est ? fmtField(inc.workNet / qtyNow) : '';
  const perUnitShown = puEdit !== null ? puEdit : perUnitNow;
  /* Not the price of what is on the card: still being worked out, or the
     request for it failed. Figures stay, faded (see `PriceState`). */
  const stale = !!est && (status === 'pending' || status === 'error');
  const fade = stale ? 'opacity-50' : '';
  const amount = est ? inc.net : null;
  const { pct: disc, eur: discEur } = discountOf(state);
  const price = est ? positionPrice(state, vatRate) : null;
  const net = price ? price.net : null;
  /* The band reads the work: the same Nachlass, without the Mindesteinsatz. */
  const bandNet = price ? Math.round((price.net - inc.topUp) * 100) / 100 : null;
  const given = price ? price.given : 0;
  const problems = problemsOf(state);
  /* The combined figure only when there are two to combine — repeating one
     line's own amount as its "zusammen" says nothing. */
  const both = disc > 0 && discEur > 0;

  /* The answers worth repeating on a collapsed row: the ones that moved the
     price. `answers_applied` is the estimator's own list, so this cannot
     drift from what the arithmetic actually used. */
  const summary = useMemo(() => {
    if (!est) return '';
    const applied = est.answers_applied || [];
    return applied
      .map((key) => {
        const q = form.find((x) => x.key === key);
        if (!q) return null;
        const given = state.answers[key];
        const opt = (q.options || []).find(([v]) => String(v) === String(given));
        return opt ? opt[1] : null;
      })
      .filter(Boolean)
      .slice(0, 3)
      .join(' · ');
  }, [est, form, state]);

  const { byField, always } = est
    ? splitNotes(est, form, state.answers) : { byField: new Map(), always: [] };
  const footer = topNote(always);
  const hidden = (always.length ? always.length - 1 : 0) + Math.max(byField.size - 1, 0);

  /* Fields other than the quantity — Zustand and Zugang first, because they
     move the price most (see `cardFields`). They used to be filtered out here,
     so every card was priced as an empty flat with a lift. */
  const fields = cardFields(form, state?.answers || {});

  return (
    <div data-testid={`estimate-card-${tid}`}
         style={desk ? { borderBottom: `1px solid ${LINE}` } : undefined}
         className={desk ? `transition-colors ${open ? 'bg-paper' : ''}`
           : `scroll-mt-20 rounded-[14px] border overflow-hidden transition-colors
                     ${open ? 'border-navy shadow-[0_2px_10px_rgba(30,84,144,.10)] bg-paper'
                            : checked ? (z?.picked || 'border-transparent bg-teal/[.07]')
                                      : (z?.rest || 'border-transparent bg-row')}`}>
      {desk ? (
        /* Desktop (design screen 06): the card's head as a table row —
           Pos. · Leistung · Menge · Einh. · EP · GP. The same buttons and
           figures as the phone row below; the open part is unchanged. */
        <div className={`grid grid-cols-[20px_22px_minmax(0,1fr)_50px_30px_58px_80px_18px] items-center gap-x-2 pl-3 pr-2 py-2.5 ${
          open ? 'bg-[#d9e7eb]' : 'hover:bg-[#fcf6ea]'}`}>
          <button type="button" onClick={() => onToggle(inst, section)}
                  aria-pressed={checked} aria-label={lbl(job)}
                  data-testid={`estimate-check-${tid}`}
                  className={`h-5 w-5 shrink-0 rounded-[6px] border-[1.6px] flex items-center
                              justify-center focus-visible:outline-none focus-visible:ring-4
                              focus-visible:ring-teal/30
                              ${checked ? 'border-teal bg-teal' : 'border-ink-faint/50 bg-paper'}`}>
            {checked && (
              <svg width="10" height="8" viewBox="0 0 10 8" aria-hidden="true">
                <path d="M1 4l2.5 2.5L9 1" stroke="#fff" strokeWidth="2"
                      fill="none" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            )}
          </button>
          <span className="text-[13px] tabular-nums text-ink-muted">{String(pos).padStart(2, '0')}</span>
          <button type="button" onClick={() => onOpen(inst, section)}
                  data-testid={`estimate-open-${tid}`}
                  className="min-w-0 text-left focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-teal/30 rounded">
            <span className="block line-clamp-2 text-[14px] font-semibold leading-5 text-ink">
              {lbl(job)}
              {(state?.label || n > 1) && (
                <span className="text-teal-deep" data-testid={`estimate-inst-label-${tid}`}>
                  {' · '}{state?.label || t('est_inst_n', { n })}
                </span>
              )}
            </span>
            <span className="flex items-center gap-1 min-w-0 text-[12px] leading-4 text-ink-muted">
              {tradeTag && (
                <span className="shrink-0 rounded bg-teal/10 px-1 text-[12px] lg:text-[10.5px] font-semibold text-teal-deep"
                      data-testid={`estimate-trade-tag-${tid}`}>{tradeTag}</span>
              )}
              {checked && state?.ai && !state.ai.ok && (
                <span data-testid={`estimate-ai-${tid}`}
                      className="shrink-0 rounded bg-amber/20 px-1 text-[12px] lg:text-[10.5px] font-semibold text-amber-text">
                  {t('b5ai_mark')}
                </span>
              )}
              {needsCheck(job) && (
                <span data-testid={`estimate-richtwert-${tid}`}
                      className="shrink-0 rounded bg-amber/20 px-1 text-[12px] lg:text-[10.5px] font-semibold text-amber-text">
                  {t('est_richtwert')}
                </span>
              )}
              <span className="truncate">
                {checked && summary ? summary
                  : bandText(job, unit(job.unit))}
                {job.site_visit_required && <span className="text-red-warn"> · {t('est_site_visit')}</span>}
              </span>
            </span>
          </button>
          {est ? (
            <>
              <span className={`text-right text-[13.5px] tabular-nums ${fade}`}>{fmtField(qtyNow).replace(/,00$/, '')}</span>
              <span className="text-[12.5px] text-ink-muted truncate">{unit(job.unit)}</span>
              <span className={`text-right text-[13.5px] tabular-nums text-ink-muted ${fade}`}>{perUnitNow}</span>
              <span className="text-right whitespace-nowrap" data-testid={`estimate-row-amount-${tid}`} data-status={status}>
                <span className={`block text-[13.5px] font-semibold tabular-nums ${stale ? 'text-ink-faint' : 'text-ink'}`}>
                  {checked ? fmtEur(net) : `(${fmtEur(net)})`}
                </span>
                {(status === 'error' || status === 'pending') && (
                  <span className={`block text-[12px] lg:text-[11px] ${status === 'error' ? 'font-semibold text-red-warn' : 'text-ink-muted'}`}>
                    {status === 'error' ? t('est_price_stale') : t('est_price_pending')}
                  </span>
                )}
              </span>
            </>
          ) : (
            <span className={`col-span-4 flex items-center justify-end gap-1.5 whitespace-nowrap text-[12px] font-semibold ${
              status === 'error' ? 'text-red-warn' : 'text-amber-text'}`}>
              {status === 'pending' && <Loader2 size={13} className="animate-spin text-teal" />}
              {status === 'noqty' ? t('est_needs_qty')
                : status === 'error' ? t('est_price_stale') : t('est_price_pending')}
            </span>
          )}
          <button type="button" onClick={() => onOpen(inst, section)}
                  aria-expanded={!!open} aria-label={`${lbl(job)} — ${t('est_details')}`}
                  data-testid={`estimate-expand-${tid}`}
                  className="shrink-0 py-1 rounded focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-teal/30">
            <ChevronDown size={15} aria-hidden="true"
                         className={`text-ink-muted transition-transform ${open ? 'rotate-180' : ''}`} />
          </button>
        </div>
      ) : (
      <div className="flex items-center gap-3 px-3 py-2.5">
        <button type="button" onClick={() => onToggle(inst, section)}
                aria-pressed={checked} aria-label={lbl(job)}
                data-testid={`estimate-check-${tid}`}
                className={`tap-44 h-5 w-5 shrink-0 rounded-[6px] border-[1.6px] flex items-center
                            justify-center focus-visible:outline-none focus-visible:ring-4
                            focus-visible:ring-teal/30
                            ${checked ? 'border-teal bg-teal'
                                      : (z?.box || 'border-ink-faint/50')}`}>
          {checked && (
            <svg width="10" height="8" viewBox="0 0 10 8" aria-hidden="true">
              <path d="M1 4l2.5 2.5L9 1" stroke="#fff" strokeWidth="2"
                    fill="none" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          )}
        </button>

        <button type="button" onClick={() => onOpen(inst, section)}
                data-testid={`estimate-open-${tid}`}
                className="min-w-0 flex-1 text-left focus-visible:outline-none
                           focus-visible:ring-4 focus-visible:ring-teal/30 rounded">
          <span className="block font-bold text-ink text-[13px] leading-tight">
            {lbl(job)}
            {/* Wave E P01: which room this instance is, or its number. */}
            {(state?.label || n > 1) && (
              <span className="font-extrabold text-navy" data-testid={`estimate-inst-label-${tid}`}>
                {' · '}{state?.label || t('est_inst_n', { n })}
              </span>
            )}
          </span>
          {tradeTag && (
            <span className="mt-[2px] mr-1 inline-flex items-center rounded-full bg-navy/10 px-1.5
                             py-[1px] text-[12px] lg:text-[9px] font-extrabold text-navy"
                  data-testid={`estimate-trade-tag-${tid}`}>{tradeTag}</span>
          )}
          <span className="block text-[12px] lg:text-[10px] text-ink-muted mt-[2px] leading-snug">
            {checked && summary ? summary
              : bandText(job, unit(job.unit))}
            {job.site_visit_required && (
              <span className="text-red-warn"> · {t('est_site_visit')}</span>
            )}
          </span>
          {/* The same template, seen from its other group. Without this the
              duplicate reads as a second, near-identical template — and the
              pro's next question is which of the two to quote. There is only
              one: same key, same price, one position, and ticking it here
              ticks it there. */}
          {/* eng-16: no page with a figure backs this band in the pro's
              country, so the band is a guide to check, not a reference. */}
          {checked && state?.ai && !state.ai.ok && (
            <span data-testid={`estimate-ai-${tid}`}
                  className="mt-1 mr-1 inline-flex items-center rounded-full bg-amber/20
                             px-1.5 py-[1px] text-[12px] lg:text-[9px] font-extrabold text-amber-text">
              {t('b5ai_mark')}
            </span>
          )}
          {needsCheck(job) && (
            <span data-testid={`estimate-richtwert-${tid}`}
                  className="mt-1 mr-1 inline-flex items-center rounded-full bg-amber/20
                             px-1.5 py-[1px] text-[12px] lg:text-[9px] font-extrabold text-amber-text">
              {t('est_richtwert')}
            </span>
          )}
          {alsoIn && (
            <span className="mt-1 inline-flex items-center gap-1 rounded-full
                             bg-ink/[.05] px-1.5 py-[1px] text-[12px] lg:text-[9px] font-semibold
                             text-ink-muted">
              <Repeat2 size={9} aria-hidden="true" />
              {t('est_also_in', { s: alsoIn })}
            </span>
          )}
        </button>

        {checked && !open && (amount != null ? (
          <span className="text-right whitespace-nowrap" data-testid={`estimate-row-amount-${tid}`}
                data-status={status}>
            <span className={`block font-extrabold text-[13px] ${stale ? 'text-ink-faint' : 'text-ink'}`}>
              {fmtEur(net)}
            </span>
            <span className={`block text-[12px] lg:text-[9px] ${status === 'error' ? 'font-bold text-red-warn'
                                                                     : 'text-ink-muted'}`}>
              {status === 'error' ? t('est_price_stale')
                : status === 'pending' ? t('est_price_pending')
                  : `${fmtField(est.qty).replace(/,00$/, '')} ${unit(job.unit)}`}
            </span>
          </span>
        ) : (
          <span className={`whitespace-nowrap text-[12px] lg:text-[10px] font-bold
                            ${status === 'error' ? 'text-red-warn' : 'text-amber-text'}`}>
            {status === 'noqty' ? t('est_needs_qty')
              : status === 'error' ? t('est_price_stale') : t('est_price_pending')}
          </span>
        ))}
        {status === 'pending' && <Loader2 size={14} className="animate-spin text-teal" />}
        {/* The chevron is what people aim at to expand a row, so it has to be
            the thing that expands it. It was decoration next to a title that
            carried the click, which left the one control that looks like a
            control doing nothing. Its own hit area, not a wider title button:
            44 px of tappable target at the end of the row. */}
        <button type="button" onClick={() => onOpen(inst, section)}
                aria-expanded={!!open} aria-label={`${lbl(job)} — ${t('est_details')}`}
                data-testid={`estimate-expand-${tid}`}
                className="tap-44 -my-2 -mr-1 shrink-0 px-1 py-2 rounded focus-visible:outline-none
                           focus-visible:ring-4 focus-visible:ring-teal/30">
          <ChevronDown size={14} aria-hidden="true"
                       className={`text-ink-faint transition-transform ${open ? 'rotate-180' : ''}`} />
        </button>
      </div>
      )}

      {open && state && (
        <div className={desk ? 'border-t border-rule bg-paper pl-[76px] pr-4 py-4' : 'border-t border-rule bg-paper px-3 py-3'}>
          {/* First, under the title, above the quantity.
              It was the last thing on the card, which put the one line that
              says whether the price is sane below the Brutto that the price
              had already become — you read the verdict after you had read the
              number it was a verdict on. It is a reading of the €/unit
              against the catalogue's own band, so it belongs beside the two
              fields that produce it. */}
          <PriceState status={status} online={online} hasEst={!!est || !state.form} shown={!!est}
                      formMissing={!state.form} onRetry={() => onRetry(inst)} t={t} tid={tid} />
          <div className={fade}>
            <BandCheck est={est} job={job} net={bandNet} t={t} />
            <Sources job={job} t={t} tid={tid} />
            <PriceNotes est={est} topUp={inc.topUp} t={t} tid={tid} />
          </div>

          {/* Until there is a quantity the two fields sit inside a green
              block that says what is missing, directly under the title.
              It was a placeholder further down, in the gap the breakdown
              will fill — which is the right place for a result and the wrong
              place for an instruction: you read it after scrolling past the
              field it is asking you to fill.

              The green wraps the fields rather than sitting above them, so
              the note ends where the work ends and there is no doubt what it
              refers to. Type a quantity and the block turns white.

              green-pos is a fill and the config says it "fails as text
              everywhere it has been used", so the wash is green-pos at 20 %
              and the words are green-text: 4.72:1, comfortably past AA. */}
          <div className={!est ? 'mb-[18px] rounded-[11px] border-[1.5px] border-green-text/25 bg-green-pos/20 px-3 pb-3 pt-2.5' : ''}
               data-testid={!est ? `estimate-awaiting-${tid}` : undefined}>
          {!est && (
            <p className="mb-2 text-[12px] font-extrabold text-green-text">
              {t('est_awaiting_qty', { u: unit(job.unit) })}
            </p>
          )}
          <div className="flex items-end gap-2">
            <label className="flex-1">
              <span className="block text-[12px] lg:text-[9px] font-extrabold uppercase tracking-[.06em]
                               text-ink-muted mb-1">
                {qq ? lbl(qq) : t('est_qty')}
              </span>
              {/* Takes keystrokes from the first frame (acc-02). Until the
                  form has arrived there is no question to answer, so what is
                  typed is held and becomes the answer when it does. */}
              <input
                type="text" inputMode="decimal" min="0"
                value={qq ? (state.answers[qq.key] ?? '')
                  : (!state.form ? (state.qtyDraft ?? '') : '')}
                onChange={(e) => {
                  if (qq) onAnswer(inst, qq.key, e.target.value);
                  else if (!state.form) onQtyDraft(inst, e.target.value);
                }}
                placeholder={unit(job.unit)}
                data-testid={`estimate-qty-${tid}`}
                /* Filled, like every other field on this card you can type
                   into. What you can change and what the app worked out are
                   two different things and they should not look alike. */
                aria-invalid={!!problems.qty}
                className={`w-full rounded-[9px] border px-2.5 py-2 min-h-[44px] lg:min-h-0 text-right text-[13px] font-bold
                           text-ink ${problems.qty ? BAD : 'border-navy/25 bg-navy/[.05]'}`}
              />
            </label>
            {/* Derived, not editable: the positions divided by the quantity,
                across four separate rate keys — labour, covering, material,
                setup — so there is no single number here to type into.
                Changing what a unit costs is what the rate card does, one rate
                key at a time, and it is one tap away rather than silently
                folded in.

                It used to print `per_unit[1]`, which is the top of the
                estimator's *range* over the quantity — 18,87 €/m² beside a
                card totalling 357,81 € on 32 m², a figure that multiplies back
                out to 603,84 €. The plate now divides the same total the card
                quotes, so the three numbers on screen agree. */}
            <div className="flex-1">
              <span className="block text-[12px] lg:text-[9px] font-extrabold uppercase tracking-[.06em]
                               text-ink-muted mb-1">€ / {unit(job.unit)}</span>
              {/* A field now, not a plate.
                  It was derived and locked on the grounds that it is the
                  positions divided by the quantity and there is no single
                  number underneath to type into. True of the arithmetic and
                  wrong about the job: a painter knows they charge 8,50 the m²
                  and wants to say so. Typing one scales every position by the
                  same factor, so the breakdown still adds up to the figure
                  above it, and the scaled prices travel with this position —
                  without touching the rate card the whole business quotes
                  from. */}
              {/* ph-02: the whole figure is selected on focus, so typing
                  replaces it rather than appending to it; the field may be
                  empty while it is edited (it snapped back to the computed
                  figure on every keystroke); the figure is applied on blur or
                  Enter, and the field then shows what the positions come to.
                  The first mouseup after focus would otherwise drop the
                  selection on a tap. */}
              <input
                type="text" inputMode="decimal" min="0" step="any"
                value={perUnitShown}
                onFocus={(e) => { setPuEdit(perUnitNow); puSelect.current = true; e.target.select(); }}
                onMouseUp={(e) => { if (puSelect.current) { e.preventDefault(); puSelect.current = false; } }}
                onBlur={() => {
                  /* Committed on blur or "Fertig", not per keystroke: typing
                     45,50 priced the card at 4, then 45, on the way. */
                  if (puEdit !== null && puEdit !== perUnitNow) {
                    onPerUnit(inst, inc.lines.filter((ln) => ln.line_role !== ROLE.minCallout),
                              qtyNow, puEdit);
                  }
                  setPuEdit(null); puSelect.current = false;
                }}
                onKeyDown={(e) => { if (e.key === 'Enter') e.currentTarget.blur(); }}
                onChange={(e) => { puSelect.current = false; setPuEdit(e.target.value); }}
                placeholder="—"
                data-testid={`estimate-per-unit-${tid}`}
                className="w-full rounded-[9px] border border-navy/25 bg-navy/[.05] px-2.5 py-2 min-h-[44px] lg:min-h-0
                           text-right text-[13px] font-bold text-ink outline-none"
              />
            </div>
          </div>
          <FieldError bad={problems.qty} max={MAX_QTY} t={t} testid={`estimate-bad-qty-${tid}`} />
          </div>

          {/* Wave E P01 (calc_tool-01, -15): which room this is, a remark
              for the quote, another room of the same template, the Aufmaß. */}
          <PositionExtras state={state} job={job} tid={tid} t={t} inst={inst} n={n}
                          onLabel={onLabel} onNote={onNote} onClone={onClone}
                          onAufmass={onAufmass} onAufmassSplit={onAufmassSplit}
                          onRemove={onRemove} />

          {est?.rates_applied > 0 && (
            <p className="mt-1.5 text-[12px] lg:text-[10px] font-bold text-teal">
              {t('est_own_rate')} · {est.rates_applied}/{est.lines.length}
            </p>
          )}

          <div className="mt-3 space-y-2.5">
            {fields.map((q) => {
              /* `price_effect` has been on every question since the form was
                 built and nothing on screen used it, so a question worth
                 +15–30 % looked exactly like one that only writes a sentence
                 into the quote. "note" is the only value that moves nothing. */
              const free = q.price_effect === 'note';
              /* Every answer is a chip: all of them visible, one tap to
                 change. A select hides the answers behind a tap and then makes
                 you aim at a list — on a phone, on a building site, with the
                 other hand holding something.

                 Three or fewer sit in one row. Four or more go two to a row,
                 because "Raufaser, mehrfach überstrichen" is not a thing you
                 can fit four of across 360 px — and the option a painter picks
                 most is the one the shortest label belongs to, so truncating
                 was never an option either. An odd last chip takes the full
                 width rather than leaving a hole. */
              const opts = q.type === 'bool'
                ? [[false, t('no')], [true, t('yes')]]
                : (q.options || []);
              const chips = opts.length > 0;
              const given = q.type === 'bool'
                ? !!state.answers[q.key] : state.answers[q.key] ?? '';
              const pick = (v) => onAnswer(inst, q.key, v);
              /* Zustand and Zugang say what each answer costs, over the
                 cheapest one, in the money the card totals — so "Altbau,
                 bewohnt" reads as "+ 260 €" before it is tapped. */
              const lever = isLever(q);
              const extra = lever ? optionSurcharges(est, q.key) : null;
              return (
                <div key={q.key}>
                  <span className="flex items-center gap-1.5 text-[12px] lg:text-[9px] font-extrabold uppercase
                                   tracking-[.06em] text-ink-muted mb-1">
                    <span className="min-w-0 truncate">{lbl(q)}</span>
                    {lever && (
                      <span className="shrink-0 rounded-full bg-navy/10 px-1.5 py-[1px]
                                       text-[12px] lg:text-[8px] font-extrabold tracking-normal normal-case
                                       text-navy">{t('est_effect_price')}</span>
                    )}
                    {free && (
                      <span className="shrink-0 rounded-full bg-ink/[.06] px-1.5 py-[1px]
                                       text-[12px] lg:text-[8px] font-extrabold tracking-normal normal-case
                                       text-ink-muted">{t('est_effect_note')}</span>
                    )}
                  </span>
                  {chips ? (
                    /* Cards, two to a row.
                       The joined segmented block it replaces was drawn for
                       three short words, and the catalogue's answers are not
                       short words: "Raufaser, mehrfach überstrichen" wrapped
                       to two lines beside a neighbour that took one, so every
                       row came out ragged, and the chosen answer was a heavy
                       navy slab in an otherwise white card.

                       Separate cells of equal minimum height wrap without
                       going ragged, and selection is a tinted fill with a
                       navy edge and a tick — the answer sits in the card
                       rather than on top of it. An odd last card takes the
                       full width instead of leaving a hole. */
                    <div role="group" aria-label={lbl(q)}
                         data-testid={`estimate-field-${tid}-${q.key}`}
                         className="grid grid-cols-2 gap-1.5">
                      {opts.map(([v, l], i) => {
                        const on = String(v) === String(given);
                        const last = i === opts.length - 1;
                        const span = last && opts.length % 2 ? 'col-span-2' : '';
                        return (
                          <button
                            key={String(v)} type="button" aria-pressed={on}
                            onClick={() => pick(v)}
                            data-testid={`estimate-opt-${tid}-${q.key}-${v}`}
                            className={`relative min-h-[46px] min-w-0 rounded-[11px] border
                                        px-2.5 py-2 pr-6 text-left text-[12px] font-bold
                                        leading-tight focus-visible:outline-none
                                        focus-visible:ring-4 focus-visible:ring-teal/30 ${span}
                                        ${on ? 'border-[1.5px] border-navy bg-navy/[.07] text-ink'
                                             : 'border-rule bg-paper text-ink-soft'}`}>
                            {l}
                            {extra && extra.has(String(v)) && (
                              <span data-testid={`estimate-opt-delta-${tid}-${q.key}-${v}`}
                                    className={`mt-0.5 block text-[12px] lg:text-[10.5px] font-extrabold
                                                tabular-nums ${extra.get(String(v)) >= 0.5
                                                  ? 'text-amber-text' : 'text-ink-muted'}`}>
                                {extra.get(String(v)) >= 0.5
                                  ? `+ ${fmtEur(extra.get(String(v)))}` : t('est_opt_base')}
                              </span>
                            )}
                            {on && (
                              <svg viewBox="0 0 12 10" aria-hidden="true"
                                   className="absolute right-2 top-2 h-[9px] w-[11px]
                                              fill-none stroke-navy stroke-[2.2]">
                                <path d="M1 5l3.2 3.2L11 1.4" strokeLinecap="round"
                                      strokeLinejoin="round" />
                              </svg>
                            )}
                          </button>
                        );
                      })}
                    </div>
                  ) : q.type === 'number' ? (
                    /* A second length, a count, a year. It was drawn as a
                       select without options, so nobody could answer it. */
                    <div className="relative">
                      <NumberField
                        value={given === '' ? null : given} min={0} aria-label={lbl(q)}
                        onChange={pick}
                        data-testid={`estimate-field-${tid}-${q.key}`}
                        className={`w-full min-h-[46px] rounded-[10px] border px-2.5 py-2.5
                                    text-[12px] text-ink ${q.unit ? 'pr-12' : ''}
                                    ${free ? 'border-rule bg-paper'
                                           : 'border-navy/25 bg-navy/[.05] font-semibold'}`} />
                      {q.unit && (
                        <span className="pointer-events-none absolute right-3 top-1/2
                                         -translate-y-1/2 text-[12px] lg:text-[11px] text-ink-muted">
                          {unit(q.unit)}
                        </span>
                      )}
                    </div>
                  ) : (
                    <select
                      value={q.type === 'bool' ? String(given) : given}
                      onChange={(e) => pick(q.type === 'bool'
                        ? e.target.value === 'true' : e.target.value)}
                      data-testid={`estimate-field-${tid}-${q.key}`}
                      className={`w-full rounded-[10px] border px-2.5 py-2.5 text-[12px] text-ink
                                  ${free ? 'border-rule bg-paper'
                                         : 'border-navy/25 bg-navy/[.05] font-semibold'}`}>
                      {opts.map(([v, l]) => (
                        <option key={String(v)} value={String(v)}>{l}</option>
                      ))}
                    </select>
                  )}
                  {byField.has(q.key) && (
                    <div className="mt-1.5"><Note note={byField.get(q.key)} /></div>
                  )}
                </div>
              );
            })}
          </div>

          {/* The three blocks the card was missing: what the price is made of,
              what comes out of the flat in kilos, and whether the result still
              sits where the catalogue says this work sits. All three are drawn
              from the estimate that is already on screen — none of them costs
              a request. */}
          <div className={fade}>
            <Breakdown est={est} problems={problems} overrides={state.qtyOverrides} rates={state.rateEdits}
                       excluded={state.excluded} tid={tid} t={t}
                       onQty={(rateKey, v) => onLineQty(inst, rateKey, v)}
                       onRate={(ln, v) => onLineRate(inst, ln, v)}
                       crew={state.crew} ek={state.ekEdits}
                       onCrew={onLineCrew && ((rateKey, v) => onLineCrew(inst, rateKey, v))}
                       onEk={onLineEk && ((rateKey, v) => onLineEk(inst, rateKey, v))}
                       onInclude={(rateKey, on) => onInclude(inst, rateKey, on)} />
            <OptionalOffers est={est} on={state.optionalOn} tid={tid} t={t}
                            onToggle={(rateKey, on) => onOptional(inst, rateKey, on)} />
            <Waste est={est} t={t} />
            <Extras est={est} cross={crossSell} onAddCross={onCrossSell} t={t} tid={tid} />
          </div>

          {footer && <div className="mt-3"><Note note={footer} /></div>}
          {hidden > 0 && (
            <button type="button" onClick={() => onOpen(inst, section, 'notes')}
                    data-testid={`estimate-more-notes-${tid}`}
                    className="mt-2 flex items-center gap-1 min-h-[44px] lg:min-h-0 text-[12px] lg:text-[11px] font-bold text-teal">
              <Info size={12} /> {hidden === 1 ? t('est_one_more_note')
                : t('est_more_notes', { n: hidden })}
            </button>
          )}
          {state.showNotes && (
            <div className="mt-2 space-y-1" data-testid={`estimate-all-notes-${tid}`}>
              {always.filter((n) => n !== footer).map((n) => (
                <Note key={n.key} note={n} tone="flat" />
              ))}
              {[...byField.values()].filter((n) => n !== footer).map((n) => (
                <Note key={`f-${n.key}`} note={n} tone="flat" />
              ))}
            </div>
          )}

          {/* The Nachlass, in its own block rather than as two rows in the
              tax column.

              It is the one thing in this part of the card somebody decides;
              everything under it is arithmetic. As rows in that column the
              two fields never lined up and could not be made to — the boxes
              started after labels of different widths, ended at different
              widths, and carried a % and a € that are not the same width
              either — so the fix is to stop them being rows in it.

              Per position rather than per document, because that is where a
              tradesperson actually gives ground: the painting is keen and the
              scaffolding is not. It writes `quote_lines.discount_pct`, a
              column the schema has carried from the start, that the invoice
              already applies, and that nothing had ever set.

              Neutral until something is entered. A quote with no Nachlass is
              the normal case, and an amber block on every position of every
              card would shout on all of them. Nothing moves when it fills —
              same block, same rows, different colour. */}
          {amount != null && (
            <div data-testid={`estimate-discount-block-${tid}`}
                 className={`mt-3 rounded-xl border px-3 py-2.5 ${given > 0
                   ? 'border-amber/40 bg-amber/[.09]' : 'border-rule bg-row'}`}>
              <p className={`flex items-baseline text-[12px] lg:text-[9.5px] font-extrabold uppercase
                             tracking-[.07em] ${given > 0 ? 'text-amber-text' : 'text-ink-muted'}`}>
                <span>{t('est_discount')}</span>
                {both && (
                  <b className="ml-auto text-[12.5px] font-extrabold normal-case tracking-normal
                                tabular-nums">− {fmtEur(given)}</b>
                )}
              </p>

              {[['discount', '%', disc, discEur > 0 ? positionPrice({ ...state, discountEur: '' }).given : given, 100],
                ['discountEur', '€', discEur, disc > 0 ? given - positionPrice({ ...state, discountEur: '' }).given : given, null]]
                .map(([field, sym, value, off, max]) => (
                  <div key={field} className="mt-1.5">
                  <p className="flex items-center gap-2">
                    {/* Both boxes are the same element at the same width, first
                        in the row, so they start and end on the same two
                        verticals whatever is beside them. */}
                    <span className={`inline-flex w-[104px] lg:w-[78px] items-center rounded-[8px] border
                                      bg-paper pl-2 pr-1.5 ${problems[field] ? 'border-red-warn'
                                        : given > 0 ? 'border-amber/50' : 'border-rule'}`}>
                      <input
                        type="text" inputMode="decimal" min="0" step="any"
                        {...(max ? { max } : {})} aria-invalid={!!problems[field]}
                        value={state[field] ?? ''} placeholder="0"
                        onChange={(e) => onDiscount(inst, field, e.target.value)}
                        data-testid={`estimate-${field === 'discount' ? 'discount' : 'discount-eur'}-${tid}`}
                        aria-label={`${t('est_discount')} ${sym}`}
                        className="w-full min-h-[42px] lg:min-h-0 bg-transparent py-[5px] text-right text-[12px]
                                   font-bold text-ink outline-none"
                      />
                      <u className="not-italic no-underline pl-1.5 w-[11px] text-[12px] lg:text-[10px]
                                    font-bold text-ink-muted">{sym}</u>
                    </span>
                    {value > 0 && (
                      <b className="ml-auto text-[12px] font-extrabold text-ink tabular-nums">
                        − {fmtEur(off)}
                      </b>
                    )}
                  </p>
                  <FieldError bad={problems[field]} max={max || MAX_TOTAL} t={t}
                              testid={`estimate-bad-${field}-${tid}`} />
                  </div>
                ))}
            </div>
          )}

          {/* Netto, USt., Brutto — the last thing on the card, because the
              gross is the number that leaves it. Filled, like everything else
              here the app worked out rather than took from you.

              The rate is the pro's own, fetched with the catalogue: a
              Kleinunternehmer charges nothing and assuming twenty percent
              would be wrong for a large share of this app's users. Where the
              customer could still change the treatment — reverse charge,
              intra-EU — the line says so instead of pretending the gross is
              settled. */}
          {amount != null && (
            <div className={`mt-3 rounded-xl border border-navy/20 bg-navy/[.07] px-3 py-2.5 ${fade}`}
                 data-testid={`estimate-foot-${tid}`} data-status={status}>
              <p className="flex items-baseline text-[12.5px] font-extrabold text-ink">
                <span>{t('est_net_label')}</span>
                <b className={`ml-auto tabular-nums ${disc > 0 || discEur > 0
                  ? 'text-ink-faint line-through decoration-1 font-bold' : ''}`}>
                  {fmtEur(amount)}
                </b>
              </p>
              {(disc > 0 || discEur > 0) && (
                <p className="flex items-baseline text-[12.5px] font-extrabold text-ink mt-1">
                  <span>{t('est_net_after')}</span>
                  <b className="ml-auto tabular-nums">{fmtEur(net)}</b>
                </p>
              )}
              {vatRate > 0 && (
                <p className="flex items-baseline text-[12px] lg:text-[11px] font-bold text-ink-muted mt-0.5">
                  <span>{t('est_vat', { pct: fmtPct(vatRate) })}</span>
                  <b className="ml-auto tabular-nums">{fmtEur(price.vat)}</b>
                </p>
              )}
              <p className="flex items-baseline border-t border-navy/15 mt-1.5 pt-1.5
                            text-[13px] font-extrabold text-ink">
                <span>{vatRate > 0 ? t('est_gross') : t('est_net_total')}</span>
                <b className="ml-auto text-[18px] text-navy tabular-nums">
                  {fmtEur(price.gross)}
                </b>
              </p>
              <p className="mt-1 text-[12px] lg:text-[9.5px] text-ink-muted">
                {vat?.treatment === 'kleinunternehmer' ? t('est_vat_klein')
                  : vat?.final === false ? t('est_vat_provisional') : t('est_net_estimated')}
              </p>
            </div>
          )}

        </div>
      )}
    </div>
  );
}

/** The price bar over the tab bar. It folds to the total and the button while
 *  a field is typed in or the screen is low (it hid the field), and says its
 *  height, so the last row of the page is never under it. */
function useTotalBar() {
  const [el, setEl] = useState(null);
  const [height, setHeight] = useState(132);
  const [typing, setTyping] = useState(false);
  const [low, setLow] = useState(() => window.innerHeight < 500);
  const [own, setOwn] = useState(null);              // folded or open by hand
  useEffect(() => {
    if (!el || !window.ResizeObserver) return undefined;
    /* --dock-h: messages (App.js) stay above the bar, not on its button. */
    const root = document.documentElement.style;
    const ro = new ResizeObserver(() => {
      setHeight(el.offsetHeight);
      root.setProperty('--dock-h', `${el.offsetHeight}px`);
    });
    ro.observe(el);
    return () => { ro.disconnect(); root.removeProperty('--dock-h'); };
  }, [el]);
  useEffect(() => {
    let timer = 0;
    const isField = (x) => !!x?.matches?.('input:not([type=checkbox]):not([type=radio]),textarea,select') && !el?.contains(x);
    /* Opened again a moment later, so a tap on the bar does not miss. */
    const read = () => {
      clearTimeout(timer);
      if (isField(document.activeElement)) setTyping(true);
      else timer = setTimeout(() => setTyping(isField(document.activeElement)), 250);
    };
    const size = () => setLow(window.innerHeight < 500);
    document.addEventListener('focusin', read);
    document.addEventListener('focusout', read);
    window.addEventListener('resize', size);
    return () => {
      clearTimeout(timer);
      document.removeEventListener('focusin', read);
      document.removeEventListener('focusout', read);
      window.removeEventListener('resize', size);
    };
  }, [el]);
  const compact = typing || (own ?? low);
  const toggle = () => {
    /* A keyboard closed with the back key leaves the cursor in the field. */
    if (typing) { document.activeElement?.blur?.(); setTyping(false); }
    setOwn(!compact);
  };
  return { ref: setEl, height, compact, toggle };
}

function PickedSheet({ t, rows, onClose, onGo }) {
  const { panel, dialogProps, close } = useSheetModal(true, onClose, { label: t('rsk_positions') });
  return (
    <div className="fixed inset-0 z-[60] bg-ink/40 flex items-end md:items-center justify-center animate-scrim-in"
         {...dialogProps} onClick={close} data-testid="estimate-picked-sheet">
      <div ref={panel} onClick={(e) => e.stopPropagation()}
           className="w-full max-w-lg bg-cream rounded-t-[22px] md:rounded-[22px] p-4 pb-[calc(16px+env(safe-area-inset-bottom))] max-h-[80vh] overflow-y-auto">
        <div className="flex items-center justify-between gap-3">
          <p className="font-headings font-bold text-[17px] text-ink">{t('rsk_positions')}</p>
          <button type="button" onClick={close} aria-label={t('ui_close')}
                  className="w-11 h-11 -mr-2 shrink-0 grid place-items-center text-ink-muted"><X size={18} /></button>
        </div>
        <ul className="mt-2 rounded-2xl border border-sm-border bg-paper divide-y divide-sm-border">
          {rows.map((r) => (
            <li key={r.id}>
              <button type="button" onClick={() => onGo(r.id)} data-testid={`estimate-picked-${r.id}`}
                      className="w-full min-h-[52px] flex items-center gap-3 px-3 py-2.5 text-left">
                <span className="min-w-0 flex-1">
                  <span className="block text-[14px] font-semibold text-ink break-words">{r.label}</span>
                  <span className="block text-[12.5px] text-ink-muted">{r.qty || t('est_needs_qty')}</span>
                </span>
                {r.net != null && <span className="shrink-0 text-[14px] font-bold tabular-nums text-ink">{fmtEur(r.net)}</span>}
                <ChevronDown size={16} aria-hidden="true" className="shrink-0 -rotate-90 text-ink-muted" />
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

export default function EstimateCards({ jobs, sections, lang, onQuote, quoting,
                                        onSelection, only = null, vat, hourly = null,
                                        market = null,
                                        initialPicked = null, initialMeta = null,
                                        onPickedChange, priceNotice = null, reprice = 0, onShowGroup = null,
                                       match = null, quoteLabel = null, levers = true, sameSite = false,
                                       allJobs = null, trade = '',
                                       tradeLabels = null, addRequest = null,
                                       desk = false, catalogHead = null, asideBottom = null }) {
  const { t } = useLang();
  /* "Mein Stundensatz" (E12, eng-07). Prefilled from Settings and sent with
     every estimate and every position of the quote, so the hourly rate the
     pro typed there finally prices the work. Held as the typed string; an
     empty field means the catalogue's regional rate. Per trade page, because
     the component is keyed by trade. */
  const [ownRate, setOwnRate] = useState(() => (initialMeta?.ownRate !== undefined
    ? initialMeta.ownRate : (hourly > 0 ? String(hourly).replace('.', ',') : '')));
  const rateNum = parseDecimal(String(ownRate));
  const hourlyRate = rateNum != null && rateNum > 0 && rateNum <= 1000 ? rateNum : null;
  const settingsRate = hourly > 0 ? String(hourly).replace('.', ',') : '';
  /* "Ihr Satz vs. Markt" (rates-15): the market band of the rate classes this
     page's templates are priced at, for the business's region, with date and
     source. */
  const marketLines = useMemo(() => marketRows(market, jobs), [market, jobs]);
  const marketWhere = market?.region ? t(`est_region_${market.region}`)
    : t(`est_market_${market?.country || 'AT'}`);
  /* Ein Entwurf aus Angebote › Entwürfe bringt seine Auswahl mit. */
  /* Wave E P01: keyed by instance (`${job_key}#${n}`), across every trade
     of the calculation; a draft from before instances opens as #1. */
  const [picked, setPicked] = useState(() => normalizePicked(initialPicked));
  /* Every trade's templates, not only the open one's: a position ticked in
     another trade keeps its label, trade and site-visit flag (calc_tool-02). */
  const jobByKey = useMemo(() => new Map((allJobs || jobs).map((j) => [j.key, j])),
    [allJobs, jobs]);
  /* What the inputs are *now*, for answers that arrive later. A response is
     checked against these, not against the render it was sent from. */
  const live = useRef({ hourlyRate, lang });
  live.current = { hourlyRate, lang };
  const keyOf = useCallback((p) => priceKey(p, live.current.hourlyRate, live.current.lang), []);
  /* Online or not, for the words on a figure that could not be refreshed. */
  const [online, setOnline] = useState(() => (typeof navigator === 'undefined' || navigator.onLine !== false));

  /* Answers → estimate, one request per card that has a quantity — including
     one only opened to be read, because the price is what somebody opened it
     for. Debounced together rather than per card: typing a quantity in one
     card must not fire five requests for the four that did not change. */
  const [tick, setTick] = useState(0);
  /* Whether the bar leads with net or gross is a fact about the business — a
     Maler quoting private customers thinks in Brutto, one quoting a builder
     thinks in Netto — so it is remembered rather than asked every visit. */
  const [withVat, setWithVat] = useState(() => {
    try { return localStorage.getItem('sm_est_gross') === '1'; } catch { return false; }
  });
  const toggleVat = () => setWithVat((v) => {
    try { localStorage.setItem('sm_est_gross', v ? '0' : '1'); } catch { /* private mode */ }
    return !v;
  });
  const bump = useCallback(() => setTick((n) => n + 1), []);
  /* Every priced position is priced again at the new rate. */
  const changeRate = (value) => {
    setOwnRate(value);
    setPicked((cur) => Object.fromEntries(Object.entries(cur).map(([k, v]) => [
      k, v?.est ? { ...v, loading: true } : v])));
    bump();
  };
  /* Verbindlich or not, per quote. Unverbindlich by default: in Austria a
     Kostenvoranschlag a contract rests on is binding unless the opposite is
     stated expressly (§ 5 Abs. 2 KSchG), and these prices come from a few
     answers given at a distance. The quote prints the clause for the pro's
     country (backend/services/kva_terms.py). */
  const [binding, setBinding] = useState(() => !!initialMeta?.binding);
  /* "Ein Termin, ein Betrieb" (Wave E P03): one setup and one Mindesteinsatz
     across trades. Off unless the pro switches it on — only they know whether
     they carry out every position themselves (Elektro and Sanitär need their
     own licensed business). */
  const [oneVisit, setOneVisit] = useState(() => !!initialMeta?.oneVisit);
  /* KI-Entwurf: its questions and open notes, kept with the draft until they
     are closed. The proposed positions themselves carry `ai`. */
  const [aiInfo, setAiInfo] = useState(() => initialMeta?.ai || null);
  /* Ausführungszeit (Wave E P03, calc_tool-10): null is normal working
     hours; else `{ slot, pct }` with the % as typed. */
  const [workTime, setWorkTime] = useState(() => (WORK_TIME_SLOTS.includes(initialMeta?.workTime?.slot)
    ? initialMeta.workTime : null));

  /* Every answer is bound to the inputs it was asked for (ph-01, acc-01).

     It was a Promise.all over every card, applied whenever it resolved and
     with a failure swallowed: an older, slower answer could overwrite a newer
     one, and a request that failed offline left the last figure standing as
     if it were current. Now each request carries its inputs' key, a newer
     round aborts the older one, an answer is applied only if those are still
     the inputs on screen, and a failure is recorded against the key it failed
     for, so the card and the bar can say "nicht aktuell" instead of showing an
     old number as the price. Positions whose figure is already fresh are not
     asked again. */
  const ctrlRef = useRef(null);
  useEffect(() => {
    const keys = Object.keys(picked).filter((k) => picked[k]?.form && hasQty(picked[k]));
    if (!keys.length) return undefined;
    const id = setTimeout(() => {
      const todo = keys.filter((k) => {
        const p = picked[k];
        return !(p.est && p.estKey === keyOf(p));
      });
      if (!todo.length) return;
      ctrlRef.current?.abort();
      const ctrl = new AbortController();
      ctrlRef.current = ctrl;
      todo.forEach(async (key) => {
        const p = picked[key];
        const sent = keyOf(p);
        const settle = (patch) => setPicked((cur) => {
          const c = cur[key];
          if (!c || !answersCurrent(keyOf(c), sent)) return cur;   // the inputs moved on
          return { ...cur, [key]: { ...c, ...patch, loading: false } };
        });
        try {
          const { data } = await api.post('/api/estimate',
            { job_key: jobOfInst(key), answers: p.answers, tier: 'standard',
              hourly_rate: live.current.hourlyRate,
              qty_overrides: numeric(p.qtyOverrides),
              rate_overrides: numeric(p.rateEdits),
              crew: p.crew || {}, ek_prices: ekPayload(p.ekEdits) },
            { params: { lang: live.current.lang }, signal: ctrl.signal });
          settle({ est: data, estKey: sent, errKey: null });
        } catch {
          if (ctrl.signal.aborted) return;          // superseded by a newer round
          settle({ errKey: sent });
        }
      });
    }, 320);
    return () => clearTimeout(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tick, lang]);

  /* The server priced the quote differently from the screen (409 on
     create): every position is asked again, so what is shown is the
     server's figure before the pro taps again. */
  useEffect(() => {
    if (!reprice) return;
    setPicked((cur) => Object.fromEntries(Object.entries(cur).map(([k, v]) => [
      k, v?.est ? { ...v, estKey: null } : v])));
    bump();
  }, [reprice, bump]);

  /* Back online: price again whatever could not be priced, and fetch the
     forms that could not be loaded offline (Wave E P01, calc_tool-18: a
     position ticked offline is priced once there is a connection). */
  const [reconnected, setReconnected] = useState(0);
  useEffect(() => {
    if (!reconnected) return;
    Object.entries(picked).forEach(([k, p]) => {
      if (p && !p.form && p.formError) {
        load(k, { checked: p.checked, open: p.open, openIn: p.openIn, qtyDraft: p.qtyDraft,
                  label: p.label, note: p.note, aufmass: p.aufmass, answers: p.answers || {} });
      }
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reconnected]);
  useEffect(() => {
    const up = () => { setOnline(true); setReconnected((n) => n + 1); bump(); };
    const down = () => setOnline(false);
    window.addEventListener('online', up);
    window.addEventListener('offline', down);
    return () => { window.removeEventListener('online', up); window.removeEventListener('offline', down); };
  }, [bump]);

  /* A €/unit the pro typed stays what they typed when the quantity changes
     (ph-02): the setup line and fixed fees do not scale, so the same
     per-line prices come to a different €/unit at a new quantity. Once the
     estimate for the new inputs is in, the line prices are brought back to
     the target. `retargetPerUnit` returns null when there is nothing left to
     do, which is what ends this. */
  useEffect(() => {
    const fixes = {};
    Object.entries(picked).forEach(([k, p]) => {
      if (!(p?.perUnitTarget > 0) || !p.est || p.estKey !== keyOf(p)) return;
      const edits = retargetPerUnit(p.est, p.excluded, p.perUnitTarget, p.rateEdits);
      if (edits) fixes[k] = edits;
    });
    if (!Object.keys(fixes).length) return;
    setPicked((cur) => {
      const out = { ...cur };
      Object.entries(fixes).forEach(([k, e]) => {
        if (out[k]) out[k] = { ...out[k], rateEdits: { ...(out[k].rateEdits || {}), ...e }, loading: true };
      });
      return out;
    });
    bump();
  }, [picked, keyOf, bump]);

  /* An entry in `picked` is a card that is doing something — ticked, or open,
     or both. `checked` is what puts a position in the quote; `open` is only
     what is on screen. Keeping them apart is what lets somebody read a
     template's options without silently adding it to the quote, which with the
     unpriced-position gate would have locked the quote button on a row they
     only looked at. */
  const drop = (key) => setPicked(({ [key]: _gone, ...rest }) => rest);

  /* ── Wave E P01: instances, labels, notes, Aufmaß ─────────────────────── */

  /** A position's state with its Aufmaß applied: the quantity from the
      measured rooms, and the room-edge positions (sqrt:4, Sockelleisten,
      Silikonfugen) at the measured edge instead of one square room's. The
      overrides it set itself are remembered (`edgeKeys`), so taking the
      Aufmaß away gives the catalogue's figures back. */
  function measuredState(c, a) {
    const qo = { ...(c.qtyOverrides || {}) };
    (c.edgeKeys || []).forEach((k) => { delete qo[k]; });
    if (!a) return { aufmass: null, qtyOverrides: qo, edgeKeys: [] };
    const tot = aufmassTotals(a, jobByKey.get(jobOfInst(c.inst))?.trade || c.trade);
    const qq = qtyQuestion(c.form || []);
    let { answers } = c;
    let edgeKeys = [];
    if (qq && tot.qty > 0) {
      answers = { ...(answers || {}), [qq.key]: deNum(tot.qty) };
      const eo = edgeOverrides(c.ops, tot.edge);
      Object.assign(qo, eo);
      edgeKeys = Object.keys(eo);
    }
    return { aufmass: a, answers, qtyOverrides: qo, edgeKeys };
  }

  const setAufmass = (key, a) => {
    setPicked((cur) => {
      const c = cur[key];
      if (!c) return cur;
      const next = { ...c, ...measuredState({ ...c, inst: key }, a) };
      return { ...cur, [key]: { ...next, loading: !!next.form && hasQty(next) } };
    });
    bump();
  };

  /** "Weitere Position / anderer Raum": the same template again, its answers
      kept and the quantity left empty — a second room is another size. */
  const clone = (key) => {
    const c = picked[key];
    if (!c) return undefined;
    const id = nextInst(picked, jobOfInst(key));
    if (!c.form) return load(id, { checked: true, open: true, openIn: c.openIn });
    const qq = qtyQuestion(c.form);
    const answers = { ...(c.answers || {}) };
    if (qq) delete answers[qq.key];
    setPicked((cur) => ({ ...cur, [key]: { ...cur[key], open: false },
      [id]: { checked: true, open: true, openIn: c.openIn, form: c.form, ops: c.ops,
              answers, loading: false } }));
    return undefined;
  };

  /** An Aufmaß room becomes its own position, named after the room. */
  const splitAufmass = (key, i) => {
    setPicked((cur) => {
      const c = cur[key];
      const rows = c?.aufmass?.rows || [];
      if (!c || !rows[i] || rows.length < 2) return cur;
      const id = nextInst(cur, jobOfInst(key));
      const room = rows[i];
      const rest = { ...c.aufmass, rows: rows.filter((_, j) => j !== i) };
      const mine = { basis: c.aufmass.basis, threshold: c.aufmass.threshold, rows: [room] };
      const base = { checked: true, open: false, openIn: c.openIn, form: c.form, ops: c.ops,
                     answers: { ...(c.answers || {}) }, label: cleanLabel(room.name),
                     ...(c.ai ? { ai: c.ai } : {}) };
      const a = { ...c, ...measuredState({ ...c, inst: key }, rest) };
      const b = { ...base, ...measuredState({ ...base, inst: id }, mine) };
      return { ...cur, [key]: { ...a, loading: !!a.form && hasQty(a) },
               [id]: { ...b, loading: !!b.form && hasQty(b) } };
    });
    bump();
  };

  /* Words only: nothing the estimator prices changes. */
  const setLabel = (key, value) => setPicked((cur) => (cur[key]
    ? { ...cur, [key]: { ...cur[key], label: String(value).slice(0, LABEL_MAX) } } : cur));
  const setNote = (key, value) => setPicked((cur) => (cur[key]
    ? { ...cur, [key]: { ...cur[key], note: String(value).slice(0, 500) } } : cur));

  /* Independent toggles, not an accordion.
     This was an accordion: opening a card closed whichever one was open, on
     the argument that two open cards is 940 px and the other rows and the
     running total should stay visible. That is a real cost and it is not the
     one that matters — a quote is several positions and they get set up
     together, so closing the one you just filled in to look at the next is the
     app taking work away from you. Comparing two templates side by side was
     impossible, and every reopen re-read a form you had already answered.
     Cards now stay open until they are closed, and the ones that are neither
     open nor ticked are still dropped, because those have nothing to keep. */
  const openOnly = (cur, key, patch) => {
    const rest = Object.fromEntries(Object.entries(cur)
      .filter(([k, v]) => k === key || v.checked || v.open));
    return { ...rest, [key]: { ...(cur[key] || {}), ...patch } };
  };

  const load = async (key, init) => {
    setPicked((cur) => openOnly(cur, key, { answers: {}, loading: true, formError: false, ...init }));
    try {
      const { data } = await api.get(`/api/estimate/jobs/${jobOfInst(key)}`, { params: { lang } });
      /* Seed the form's own defaults — except the quantity, which is left
         empty on purpose.

         `survey()` synthesises a quantity question whose default is the
         template's typical size, and `test_estimator` asserts that default is
         exactly what the estimator uses when nothing is answered. That
         invariant is worth keeping: it is what stops the number on screen
         disagreeing with the number in the price. So the field is not zeroed —
         zero would still price as 57,5 m² and the screen would be lying — it
         is left blank, and a position with no quantity is simply not priced
         yet. A quote is a promise about a number somebody typed. */
      const seed = seedAnswers(data.form || []);
      /* The spinner has to mean "a price is coming". A Pauschale job prices
         straight away and keeps spinning until it does; a job that wants a
         quantity is not waiting on anything until one is typed, and a spinner
         that never resolves is worse than no spinner. */
      setPicked((cur) => {
        if (!cur[key]) return cur;
        /* A quantity typed while the form was still on its way (acc-02). The
           field takes keystrokes from the first frame; they wait here and
           become the answer once there is a question to answer. */
        const qq = qtyQuestion(data.form || []);
        const typed = cur[key].qtyDraft;
        const answers = qq && typed !== undefined && typed !== '' ? { ...seed, [qq.key]: typed } : seed;
        /* `operations` says which positions are a room edge (sqrt:4), for
           the Aufmaß. */
        const next = { ...cur[key], form: data.form || [], ops: data.operations || [],
                       answers: cur[key].answers && Object.keys(cur[key].answers).length
                         ? { ...answers, ...cur[key].answers } : answers,
                       qtyDraft: undefined };
        /* A position that arrived with its Aufmaß (a package, a split room)
           takes its quantity from it now that there is a form. */
        if (next.aufmass) Object.assign(next, measuredState({ ...next, inst: key }, next.aufmass));
        return { ...cur, [key]: { ...next, loading: hasQty(next) } };
      });
      bump();
    } catch {
      /* Kept, with a way to try again. Dropping the row made a tick with no
         signal look like a tap that did nothing (ph-01). */
      setPicked((cur) => (cur[key]
        ? { ...cur, [key]: { ...cur[key], loading: false, formError: true } } : cur));
    }
  };

  /** Try again: the form if it never arrived, otherwise the price. */
  const retry = (key) => {
    const cur = picked[key];
    if (cur && !cur.form) {
      return load(key, { checked: cur.checked, open: cur.open, openIn: cur.openIn,
                         qtyDraft: cur.qtyDraft,
                         // Wave E P01: what makes this instance this one.
                         label: cur.label, note: cur.note, aufmass: cur.aufmass,
                         answers: cur.answers || {} });
    }
    return bump();
  };

  /** Keystrokes in Menge before the form is there. */
  const qtyDraft = (key, value) => setPicked((cur) => (cur[key]
    ? { ...cur, [key]: { ...cur[key], qtyDraft: value } } : cur));

  /** The checkbox: what goes in the quote. Ticking a fresh row opens it too. */
  const toggle = (key, section) => {
    const cur = picked[key];
    if (!cur) return load(key, { checked: true, open: true, openIn: section });
    if (!cur.checked) {
      return setPicked((s) => ({ ...s, [key]: { ...s[key], checked: true } }));
    }
    // Unticked: it stays on screen only while it is still open.
    return cur.open
      ? setPicked((s) => ({ ...s, [key]: { ...s[key], checked: false } }))
      : drop(key);
  };

  /** The chevron and the title: what is on screen. Never ticks anything. */
  const open = (key, section, what) => {
    const cur = picked[key];
    if (!cur) return load(key, { checked: false, open: true, openIn: section });
    if (what === 'notes') {
      return setPicked((s) => ({ ...s, [key]: { ...s[key], showNotes: !s[key].showNotes } }));
    }
    /* Clicking the other copy of a cross-listed template moves it there rather
       than closing it. Reading "auch unter Fassade" and tapping it there should
       show you the template, not collapse the one you were already looking at. */
    const elsewhere = cur.open && cur.openIn !== section;
    if (cur.open && !elsewhere && !cur.checked) return drop(key);
    return setPicked((s) => openOnly(s, key,
      elsewhere ? { open: true, openIn: section }
                : { open: !s[key].open, openIn: section }));
  };

  const answer = (key, qk, value) => {
    setPicked((cur) => {
      if (!cur[key]) return cur;
      const next = { ...cur[key], answers: { ...cur[key].answers, [qk]: value } };
      /* Clearing the quantity cancels the price rather than requesting one,
         and the last estimate goes with it — a figure left on screen for a
         quantity that is no longer there is the one number nobody should
         trust, and it would still have been counted into the total. */
      if (!hasQty(next)) return { ...cur, [key]: { ...next, est: null, loading: false } };
      return { ...cur, [key]: { ...next, loading: true } };
    });
    bump();
  };

  /* A quantity the pro corrected on one position of one template.
     Keyed by rate key, which is what `/api/estimate` has always taken and what
     the estimator matches its own lines on. Passing `undefined` clears the
     correction and the line goes back to what the model says. */
  const lineQty = (key, rateKey, value) => {
    setPicked((cur) => {
      if (!cur[key]) return cur;
      const next = { ...(cur[key].qtyOverrides || {}) };
      if (value === undefined || value === '') delete next[rateKey];
      else next[rateKey] = value;
      return { ...cur, [key]: { ...cur[key], qtyOverrides: next, loading: true } };
    });
    bump();
  };

  /* A unit price the pro typed. It is not a per-quote override — it is this
     business's rate for that rate key, written to `pro_rates` and marked
     manual, which is the record the estimator has always preferred to the
     catalogue and which learning never overwrites afterwards. So the next
     quote starts from it, on this template and every other one that prices
     the same key.

     Debounced by the same tick the estimate is: typing "4" on the way to "46"
     must not write a four-euro hourly rate to the profile. `undefined` clears
     the override and the rate falls back to what the accepted quotes measured,
     or to the catalogue. */
  /* A unit price the pro typed, for this position on this job.
     It goes to the estimator as `rate_overrides` and travels with the quote.
     It is deliberately *not* the rate card: `maler.stundensatz` is the hourly
     rate every template in the trade prices from, and setting the price per
     m² on one job scales every position on it — writing those scaled figures
     into the profile would silently reprice the whole business off one job.
     The rate card is still what the estimator falls back to, still learned
     from accepted quotes, and still editable in settings.
     Clearing the field drops the override. */
  const lineRate = (key, ln, value) => {
    setPicked((cur) => {
      if (!cur[key]) return cur;
      const next = { ...(cur[key].rateEdits || {}) };
      if (value === undefined || value === '') delete next[ln.rate_key];
      else next[ln.rate_key] = value;
      /* The typed €/unit is abandoned: it was a target for a different set of
         prices, and keeping it would leave the field disagreeing with the
         positions under it. */
      return { ...cur, [key]: { ...cur[key], rateEdits: next, perUnitTarget: null, loading: true } };
    });
    bump();
  };

  /* Wave E P03 (calc_tool-08): a labour line given to a Helfer, or back to
     the Facharbeiter (undefined). Priced by the server; sent as `crew`. */
  const lineCrew = (key, rateKey, cls) => {
    setPicked((cur) => {
      if (!cur[key]) return cur;
      const next = { ...(cur[key].crew || {}) };
      if (!cls) delete next[rateKey];
      else next[rateKey] = cls;
      return { ...cur, [key]: { ...cur[key], crew: next, perUnitTarget: null, loading: true } };
    });
    bump();
  };

  /* Wave E P03 (calc_tool-04): an Einkaufspreis and Aufschlag for a material
     line, as typed. It replaces a unit price typed on the same line: the EK
     is now what the price is made from. */
  const lineEk = (key, rateKey, value) => {
    setPicked((cur) => {
      if (!cur[key]) return cur;
      const next = { ...(cur[key].ekEdits || {}) };
      if (value === undefined) delete next[rateKey];
      else next[rateKey] = value;
      const rates = { ...(cur[key].rateEdits || {}) };
      delete rates[rateKey];
      return { ...cur, [key]: { ...cur[key], ekEdits: next, rateEdits: rates,
                                perUnitTarget: null, loading: true } };
    });
    bump();
  };

  /* In the price, or out of it. Held as rate keys because that is what both
     the estimate lines and the quote payload are keyed on, so what the card
     drops and what the document drops cannot drift apart. */
  const include = (key, rateKey, on) => {
    setPicked((cur) => {
      if (!cur[key]) return cur;
      const was = cur[key].excluded || [];
      const next = on ? was.filter((k) => k !== rateKey)
                      : (was.includes(rateKey) ? was : [...was, rateKey]);
      return { ...cur, [key]: { ...cur[key], excluded: next, perUnitTarget: null } };
    });
  };

  /* An optional position on the quote or not (E24). Its own list: these
     lines are not in the price, so "excluded" (out of the price) would read
     the wrong way round for them. */
  const optional = (key, rateKey, on) => {
    setPicked((cur) => {
      if (!cur[key]) return cur;
      const was = cur[key].optionalOn || [];
      const next = on ? (was.includes(rateKey) ? was : [...was, rateKey])
                      : was.filter((k) => k !== rateKey);
      return { ...cur, [key]: { ...cur[key], optionalOn: next } };
    });
  };

  /* A price per unit, turned into per-position prices.
     The target is `value × qty` for the positions that are in the price; every
     one of them is scaled by the same factor, so the breakdown still adds up
     to what the field says. Sent as `rate_overrides`, which the estimator
     applies to the lines it wrote — including the disposal line, which is
     priced from the tonne rate and never consulted a rate card at all. */
  const perUnit = (key, lines, qty, value) => {
    setPicked((cur) => {
      if (!cur[key]) return cur;
      const target = parseDecimal(String(value)) ?? NaN;
      /* The work lines absorb the target; the Stundensatz, the Mindesteinsatz,
         the container and fixed fees keep their price (eng-14). An empty or
         half-typed field changes nothing: the card keeps its prices until
         there is a figure to aim at, and shows them again on blur (ph-02). */
      const edits = Number.isFinite(target) && target > 0 ? perUnitEdits(lines, qty, target) : null;
      if (!edits) return cur;
      const next = { ...(cur[key].rateEdits || {}), ...edits };
      /* The target is kept, so a later change of quantity re-aims at it
         rather than leaving the field at a figure nobody typed. */
      return { ...cur, [key]: { ...cur[key], perUnitTarget: target, rateEdits: next, loading: true } };
    });
    bump();
  };

  /* Kept as the typed string so "1," on the way to "12,5" does not snap back
     to 1 under the cursor. Local only — a Nachlass changes nothing the
     estimator computes, so there is nothing to re-fetch. */
  const setDiscount = (key, field, value) => setPicked((cur) => (
    cur[key] ? { ...cur, [key]: { ...cur[key], [field]: value } } : cur));

  /* The single percentage that produces the same net as the two figures the
     pro typed — see `discountOf` — applied to what is still in the price. */
  const chosen = Object.entries(picked).filter(([, p]) => p.checked && p.est);
  /* One visit, charged once (E6, E7, E11): the setup per trade merged, one
     Mindesteinsatz per trade, one container and one Notdienst-Anfahrt per
     quote — the same rules the quote applies (estimate_merge.py), so this bar
     is the document's total. Each position's Nachlass applies to what the
     merge left of it; the trade top-ups carry none. */
  const [matPositions, setMatPositions] = useState(null);
  const [pickedOpen, setPickedOpen] = useState(false);
  const bar = useTotalBar();
  /* Only offered when the positions span two trades or more; one trade
     already shares its setup and minimum. */
  const multiTrade = new Set(chosen.map(([, p]) => tradeOf(p.est))).size > 1;
  const oneVisitOn = levers && oneVisit && multiTrade;
  /* Wave E P03 (calc_tool-10): the Ausführungszeit, only with a % typed. */
  const wtPct = workTime ? parseDecimal(String(workTime.pct ?? '')) : null;
  const workTimeOn = levers && workTime && wtPct != null && wtPct > 0 && wtPct <= 200
    ? { slot: workTime.slot, pct: wtPct } : null;
  const merged = mergeQuote(chosen.map(([, p]) => ({ est: p.est, excluded: p.excluded })),
                            { oneVisit: oneVisitOn, workTime: workTimeOn, sameSite });
  const rateOf = (p) => Number((p?.est?.vat || vat)?.rate) || 0;
  /* Per line in whole cents, as the quote stores them, so bar, cards, saved
     list and document are one figure. The extras take no Nachlass. */
  const priced = new Map(chosen.map(([k, p], i) => [k, priceLines(merged.positions[i]?.lines || [],
    { ...discountOf(p), rate: rateOf(p) })]));
  const extras = priceOfExtras(merged.extras, (e) => rateOf(chosen[e.after]?.[1]));
  const addUp = (field) => Math.round(([...priced.values()].reduce((n, x) => n + x[field], 0)
    + extras[field]) * 100) / 100;

  // Same figure as the cards, for the same reason: this bar sits directly
  // above the button that creates the quote, so it is a promise about it.
  const gross = addUp('before');
  const total = addUp('net');
  const given = Math.round((gross - total) * 100) / 100;
  /* The quote has always stored net, VAT and gross — the `quote_lines`
     trigger computes all three on insert — but this bar reported the net
     while the card foot above it reported the gross, so the figure read just
     before pressing the button was not the figure on the document. */
  /* Per position, because a position can be taxed apart from the business's
     standard rate (German PV, 0 %). The label shows the one rate when all
     chosen positions share it, else the standard rate. */
  const rates = new Set(chosen.map(([, p]) => rateOf(p)));
  const vatRate = rates.size === 1 ? [...rates][0] : (Number(vat?.rate) || 0);
  const taxedNet = addUp('gross');
  const grossShown = withVat ? addUp('grossBefore') : gross;
  const totalShown = withVat ? taxedNet : total;
  /* § 35a EStG (E26): what a German household gets back from the labour
     share. Only a German business's figure, and said "für Privatkunden":
     the customer may not be chosen yet, and a business customer gets none. */
  const tax35a = vat?.country === 'DE' && chosen.length > 0
    ? credit35a(chosen.map(([k, p], i) => ({
      lines: merged.positions[i]?.lines || [], steps: priced.get(k).steps, rate: rateOf(p),
      cls: p.est?.tax_35a_class })))
    : null;
  /* What the merge did, said under the total so the figure is not a mystery
     beside the sum of the cards. */
  const mergeNotes = [
    merged.sameSiteCut > 0.005 && t('est_merge_same_site', { v: fmtEur(merged.sameSiteCut) }),
    merged.setupCut > 0.005 && t(oneVisitOn ? 'est_merge_one_visit' : 'est_merge_setup',
                                 { v: fmtEur(merged.setupCut) }),
    merged.dropped > 0.005 && t('est_merge_once', { v: fmtEur(merged.dropped) }),
    ...merged.extras.map((e) => t(e.workTime ? 'est_merge_work_time' : 'est_merge_min',
                                  { v: fmtEur(e.amount) })),
  ].filter(Boolean);

  /* Ticked, but no quantity typed yet, so it has no price and cannot go into
     the quote. Somebody who ticks a position means to send it — dropping it
     out of the total silently would hand them a quote that is short a line
     they thought they had added. Count it, name it, and hold the button. */
  const pending = Object.entries(picked).filter(([, p]) => p.checked && p.form && !hasQty(p));

  /* Where each card's price stands (see `priceStatus`). A ticked position
     whose figure is not fresh — still being worked out, or not refreshed
     because the request failed — holds the button: the quote is written from
     these inputs by the server, so the figure above the button has to be the
     one for these inputs, or there must be no button to press (ph-01,
     acc-01). */
  const statusOf = (p) => priceStatus(p, keyOf(p), p?.form ? hasQty(p) : true);
  const ticked = Object.entries(picked).filter(([, p]) => p.checked);
  const unsure = ticked.map(([, p]) => statusOf(p)).filter((s) => s === 'pending' || s === 'error');
  const stale = unsure.length > 0;
  const failed = unsure.includes('error');
  /* Proposed by the AI and not confirmed: they hold the button too. */
  const unconfirmed = aiOpen(picked);

  /* Typed figures that do not count, and a total that is no quote: the
     button waits and the line above it says why. */
  const bad = ticked.filter(([, p]) => Object.keys(problemsOf(p)).length > 0);
  const rateBad = fieldProblem(ownRate, rateNum, 1000) || (rateNum === 0 ? 'num' : null);
  const wtBad = levers && workTime
    ? (String(workTime.pct ?? '').trim() === '' || wtPct === 0 ? 'empty' : fieldProblem(workTime.pct, wtPct, 200)) : null;
  const blocked = bad.length || rateBad ? t('est_block_fields')
    : wtBad ? t('est_block_work_time')
      : chosen.length && !stale && !pending.length && total <= 0 ? t('est_block_zero')
        : total > MAX_TOTAL ? t('est_block_max', { max: fmtEur(MAX_TOTAL) }) : '';

  /* Tell the page above what is on the table, so leaving the screen can offer
     to keep it. The page owns the back button and this component owns the
     ticks, and without this the back button cannot know there is anything to
     lose.

     Keyed on a signature rather than on `chosen`, which is a fresh array on
     every render and would loop for ever. The answers are in the signature
     because changing one changes the draft that would be saved. */
  /* One position as `PositionIn` takes it. The instance id is the card's;
     the server is sent the template (Wave E P01), with the position's label,
     remark and Aufmaß. */
  const toPosition = (key, p) => {
    const label = cleanLabel(p.label);
    const note = String(p.note || '').trim();
    const aufmass = aufmassForApi(p.aufmass);
    return {
      job_key: jobOfInst(key), answers: p.answers, tier: 'standard',
      hourly_rate: hourlyRate,
      qty_overrides: numeric(p.qtyOverrides),
      rate_overrides: numeric(p.rateEdits),
      crew: p.crew || {}, ek_prices: ekPayload(p.ekEdits),
      excluded: p.excluded || [],
      optional_on: p.optionalOn || [],
      ...(label ? { label } : {}),
      ...(note ? { note } : {}),
      ...(aufmass ? { aufmass } : {}),
      ...aiFlag(p),
    };
  };
  const positions = chosen.map(([key, p]) => toPosition(key, p));
  /* What the quote button sends, and what the saved list sends for a draft
     (CalcDraftList): one request, built once. `expected` and `expectedNet`
     are the figures on screen before and after Nachlass; the server refuses
     to write others (estimate_routes, price_changed). A position priced only
     after a site visit cannot be binding (_validity). */
  const visitNeeded = chosen.some(([k]) => jobByKey.get(jobOfInst(k))?.site_visit_required);
  const bindingNow = binding && !visitNeeded;
  const request = {
    positions: chosen.map(([key, p]) => {
      const { pct, eur } = discountOf(p);
      return { ...toPosition(key, p), discount_pct: pct, ...(eur ? { discount_eur: eur } : {}) };
    }),
    opts: { binding: bindingNow, oneVisit: !!oneVisitOn, workTime: workTimeOn, sameSite,
            expected: gross, expectedNet: total },
    gross: taxedNet,
    ready: chosen.length > 0 && !stale && !pending.length && !unconfirmed.length && !blocked,
  };
  /* `pending.length` goes up too, and leaving that out is what made the first
     version of this useless: a card ticked with no quantity yet has no
     estimate, so it is not in `chosen` — and that is precisely the state a pro
     is in halfway through, which is precisely when they hit back. */
  const signature = JSON.stringify([positions, Math.round(total * 100), pending.length, ticked.length]);
  /* Vor onSelection, damit die Seite beim Sichern des Entwurfs schon die
     aktuelle Auswahl hat (Effekte laufen in Reihenfolge). Nur Angehaktes —
     mit Nachlass und Ziel-€/Einheit, damit ein Neuladen die Arbeit so
     zurückbringt, wie sie war (ph-08). `estKey` wird nicht gesichert: ein
     wiederhergestellter Preis wird erst neu berechnet, bevor er als aktuell
     gilt. */
  useEffect(() => {
    if (!onPickedChange) return;
    const keep = {};
    Object.entries(picked).forEach(([k, v]) => {
      if (v?.checked) {
        keep[k] = { checked: true, open: false, answers: v.answers, qtyOverrides: v.qtyOverrides,
                    rateEdits: v.rateEdits, excluded: v.excluded,
                    crew: v.crew, ekEdits: v.ekEdits,
                    optionalOn: v.optionalOn, form: v.form, est: v.est,
                    discount: v.discount, discountEur: v.discountEur,
                    perUnitTarget: v.perUnitTarget, qtyDraft: v.qtyDraft,
                    // Wave E P01
                    label: v.label, note: v.note, aufmass: v.aufmass, ops: v.ops,
                    edgeKeys: v.edgeKeys, ai: v.ai };
      }
    });
    onPickedChange(keep, { binding, ownRate, oneVisit, workTime, ...(aiInfo ? { ai: aiInfo } : {}) }, request);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [picked, binding, ownRate, oneVisit, workTime, sameSite, aiInfo]);
  useEffect(() => {
    const [pos, , unpriced, nTicked] = JSON.parse(signature);
    onSelection?.(pos, total, unpriced, nTicked);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [signature]);

  /* A restored position whose form never arrived before the page went away
     fetches it now, keeping what was typed. */
  useEffect(() => {
    Object.entries(normalizePicked(initialPicked)).forEach(([k, v]) => {
      if (v && !v.form) {
        load(k, { checked: !!v.checked, open: false, qtyDraft: v.qtyDraft,
                  answers: v.answers || {}, label: v.label, note: v.note, aufmass: v.aufmass,
                  qtyOverrides: v.qtyOverrides, excluded: v.excluded, optionalOn: v.optionalOn });
      }
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /* Wave E P01: positions handed in from outside the cards — a saved
     package (calc_tool-16) or a search hit in another trade (calc_tool-02).
     Each becomes a new instance, ticked, priced once its form is in. */
  const addPositions = (list, openNew) => {
    const next = {};
    (list || []).forEach((pos) => {
      if (!pos?.job_key || !jobByKey.has(pos.job_key)) return;
      const id = nextInst({ ...picked, ...next }, pos.job_key);
      next[id] = true;
      load(id, { checked: true, open: !!openNew,
                 answers: pos.answers || {}, label: cleanLabel(pos.label), note: pos.note || '',
                 qtyOverrides: pos.qty_overrides || undefined, excluded: pos.excluded || undefined,
                 optionalOn: pos.optional_on || undefined, aufmass: pos.aufmass || undefined });
    });
  };
  const addSeen = useRef(null);
  useEffect(() => {
    if (!addRequest || addSeen.current === addRequest.token) return;
    addSeen.current = addRequest.token;
    addPositions(addRequest.positions, addRequest.open);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [addRequest]);

  /* "Oft dazu" (Wave E P01, calc_tool-02 with P04's `cross_sell`): what the
     estimate says usually goes with a position, one tap from the quote.
     Only templates this business can price and that are not ticked yet; an
     estimate without the field offers nothing. */
  const crossSellFor = (p) => (Array.isArray(p?.est?.cross_sell) ? p.est.cross_sell : [])
    .filter((r) => r?.job_key && jobByKey.has(r.job_key)
      && !instancesOf(picked, r.job_key).some((k) => picked[k]?.checked))
    .slice(0, 4)
    .map((r) => ({ ...r, job: jobByKey.get(r.job_key) }));
  const addCrossSell = (r) => addPositions([{ job_key: r.job_key,
    answers: r.answers_preset && typeof r.answers_preset === 'object' ? r.answers_preset : {} }], true);

  /* Order comes from the section, not from the job array. `sections_for`
     lists "what most people came for" first — a painter opens this for an
     Innenanstrich far more often than for a Wärmedämmverbundsystem — and
     filtering the jobs array instead threw that away and returned whatever
     order the API happened to send. */
  const byKey = jobByKey;
  const say = (de, other) => (lang !== 'de' && other?.[lang]) || de;
  /* Section labels resolved once, so a cross-listing notice can name the other
     group in the reader's own language without the API having to send that
     label twice. The backend deliberately returns section *keys* in `cross`
     for this reason. */
  const secLabel = new Map((sections || []).map((s) => [s.key, say(s.label_de, s.labels)]));

  /* `match` is the picker's search (Wave D words): the found keys, best
     first, as one flat list — a template cross-listed under two groups is
     found once, not twice. The full `jobs` stay in `byKey`, so a position
     ticked before the search keeps its price and its site-visit flag while
     it is off screen. */
  const groups = match
    ? [{ key: '_match', label: '', sub: '', zone: null, also: {},
         rows: match.map((k) => byKey.get(k)).filter(Boolean) }]
    : sections && sections.length
    ? sections
      .map((s) => ({ key: s.key, label: say(s.label_de, s.labels),
                     sub: say(s.sub_de, s.subs),
                     zone: s.zone, zoneLabel: say(s.zone_label_de, s.zone_labels),
                     /* Which other groups each row also appears in, as a
                        readable list. Joined here rather than in the card so
                        a template shown in three places still reads as one
                        sentence. */
                     also: Object.fromEntries(Object.entries(s.cross || {})
                       .map(([k, others]) => [k, others.map((o) => secLabel.get(o))
                         .filter(Boolean).join(', ')])
                       .filter(([, v]) => v)),
                     rows: s.job_keys.map((k) => byKey.get(k)).filter(Boolean) }))
      .filter((s) => s.rows.length)
    : [{ key: '_all', label: '', sub: '', zone: null, also: {}, rows: jobs }];

  /* How many distinct templates each zone holds, counted before the dial's
     filter is applied. The zone heading is a statement about the zone — Innen
     holds sixteen — and computing it from what is on screen would make it say
     three the moment a wedge is open. */
  const zoneTotal = new Map();
  groups.forEach((sec) => {
    if (!sec.zone) return;
    const seen = zoneTotal.get(sec.zone) || new Set();
    sec.rows.forEach((j) => seen.add(j.key));
    zoneTotal.set(sec.zone, seen);
  });

  /* `only` is the dial's open wedge. Filtered here rather than upstream so
     `secLabel` above still holds every section's name: a cross-listing notice
     on a card in the open group has to name the other group it appears in,
     and that group is not being rendered. */
  const shown = only ? groups.filter((s) => s.key === only) : groups;

  /* Consecutive sections sharing a zone become one panel. Runs, not a group-by:
     a zone drawn twice down the page is two panels of one colour, and colour
     that repeats in two places stops saying where you are. The backend lists a
     zone's sections contiguously for exactly this reason; if that ever stops
     being true this renders it as two panels rather than silently reordering
     the sections behind the pro's back. */
  const bands = [];
  shown.forEach((sec) => {
    const last = bands[bands.length - 1];
    if (last && last.zone === sec.zone && sec.zone) last.secs.push(sec);
    else bands.push({ zone: sec.zone, label: sec.zoneLabel, secs: [sec] });
  });

  /* Wave E P01: every instance of a template, under it. The first is always
     there to be ticked; the others exist because somebody added them. */
  const cardsFor = (j, sec, zone) => {
    const ids = instancesOf(picked, j.key);
    const list = ids.includes(instId(j.key)) ? ids : [instId(j.key), ...ids];
    return list.map((id) => (
      <Card key={`${sec.key}/${id}`} inst={id} job={j} state={picked[id]} t={t}
            zone={zone} alsoIn={sec.also?.[j.key]} section={sec.key}
            tradeTag={trade && j.trade !== trade ? (tradeLabels?.[j.trade] || j.trade) : ''}
            onToggle={toggle} onOpen={open} onAnswer={answer}
            onLineQty={lineQty}
            onLineRate={lineRate}
            onLineCrew={lineCrew} onLineEk={lineEk}
            onInclude={include} onOptional={optional} onPerUnit={perUnit}
            onDiscount={setDiscount} vat={vat}
            status={picked[id] ? statusOf(picked[id]) : 'noqty'}
            online={online} onRetry={retry} onQtyDraft={qtyDraft}
            onClone={clone} onLabel={setLabel} onNote={setNote} onAufmass={setAufmass}
            onAufmassSplit={splitAufmass} onRemove={drop}
            crossSell={crossSellFor(picked[id])} onCrossSell={addCrossSell} />
    ));
  };

  /* Wave E P01 (calc_tool-02): one calculation spans the trades. Positions
     ticked under another trade stay in it and on the bar, and are listed
     here so they can be changed without going back to that trade. */
  const shownKeys = new Set(shown.flatMap((sec) => sec.rows.map((j) => j.key)));
  const otherRows = trade && !match
    ? [...new Set(ticked.map(([k]) => jobOfInst(k)))]
      .map((k) => byKey.get(k)).filter((j) => j && j.trade !== trade && !shownKeys.has(j.key))
    : [];
  const nTrades = tradesOf(ticked.map(([k]) => k), byKey).length;

  /* A class without its own word reads as its trade, never as a key. */
  const clsLabel = (k) => {
    const s = t(`est_rate_class_${k}`);
    return s && s !== `est_rate_class_${k}` ? s : (tradeLabels?.[k] || t('est_own_hourly'));
  };

  const ownRateEl = (
    <>
      {/* Mein Stundensatz. One field for the page, above the templates, so
          it is set once and every card and the quote use it. Prefilled from
          Settings; empty means the catalogue's regional rate, which the
          placeholder says. The Notdienst factor still goes on top. */}
      <div data-testid="estimate-own-rate"
           className="mb-3 flex items-center gap-2.5 rounded-[12px] border border-navy/15
                      bg-navy/[.04] px-3 py-2">
        <label htmlFor="est-own-rate" className="min-w-0 flex-1">
          <span className="block text-[12px] lg:text-[9.5px] font-extrabold uppercase tracking-[.06em]
                           text-ink-muted">{t('est_own_hourly')}</span>
          <span className="block text-[12px] lg:text-[10.5px] leading-snug text-ink-soft">
            {hourlyRate ? (ownRate === settingsRate ? t('est_own_hourly_settings')
                                                    : t('est_own_hourly_this'))
              : t('est_own_hourly_catalogue')}
          </span>
          {marketLines.map((m) => (
            <span key={m.cls} data-testid={`estimate-market-rate-${m.cls}`}
                  title={m.sourceUrl || undefined}
                  className="block text-[12px] lg:text-[10px] leading-snug text-ink-muted">
              {marketLines.length > 1 && `${clsLabel(m.cls)} · `}
              {t('est_market_rate', { region: marketWhere, lo: m.lo, hi: m.hi })}
              {m.asOf && `, ${t('est_market_asof', { asof: asOfLabel(m.asOf) })}`}
              {' · '}
              {m.sourced ? t('est_market_source', { src: m.source }) : t('est_market_unsourced')}
            </span>
          ))}
        </label>
        <span className={`inline-flex shrink-0 items-center rounded-[9px] border bg-paper pl-2 pr-1.5
                          ${rateBad ? 'border-red-warn' : 'border-navy/25'}`}>
          <input id="est-own-rate" type="text" inputMode="decimal"
                 value={ownRate} placeholder="—"
                 onChange={(e) => changeRate(e.target.value)}
                 data-testid="estimate-own-rate-input"
                 aria-invalid={!!rateBad}
                 className="w-[64px] min-h-[42px] lg:w-[58px] lg:min-h-0 bg-transparent py-1.5 text-right text-[13px] font-bold
                            text-ink outline-none" />
          <u className="not-italic no-underline pl-1 text-[12px] lg:text-[10px] font-bold text-ink-muted">€/h</u>
        </span>
        {settingsRate && ownRate !== settingsRate && (
          <button type="button" onClick={() => changeRate(settingsRate)}
                  data-testid="estimate-own-rate-reset"
                  className="tap-44 shrink-0 rounded-full border border-rule bg-paper px-2.5 py-1.5 lg:px-2 lg:py-1
                             text-[12px] lg:text-[10px] font-extrabold text-navy">
            {t('est_line_reset')}
          </button>
        )}
      </div>

    </>
  );

  const aiPanel = (
    <AiQuotePanel t={t} info={aiInfo} onClose={() => setAiInfo(null)}
                  rows={unconfirmed.map(([id, p]) => {
                    const job = byKey.get(jobOfInst(id));
                    const qq = qtyQuestion(p.form || []);
                    return { id, label: job ? lbl(job) : jobOfInst(id), unit: unit(job?.unit || ''),
                             reason: p.ai.reason, needsQty: !!qq,
                             qty: qq ? String(p.answers?.[qq.key] ?? '') : '',
                             ready: !!p.form && hasQty(p) };
                  })}
                  onQty={(id, v) => answer(id, qtyQuestion(picked[id].form).key, v)}
                  onConfirm={(id) => setPicked((cur) => confirmAi(cur, id))} onRemove={drop} />
  );

  /* The quote button's call, shared by the phone bar and the desktop
     price column. */
  const sendQuote = () => onQuote(request.positions, request.opts);
  /* The positions as they are now: the sheet keeps what it was opened with. */
  const canList = chosen.length > 0 && !stale && unconfirmed.length === 0;
  const openMaterials = () => setMatPositions(positions);
  const materialSheet = matPositions && (
    <MaterialListSheet t={t} positions={matPositions} onClose={() => setMatPositions(null)} />
  );
  const retryAll = () => {
    ticked.forEach(([k, p]) => { if (!p.form) retry(k); });
    bump();
  };

  /* ── Desktop (≥ 1024 px, design screen 06) ─────────────────────────
     Three columns: the catalogue (this trade's templates, or the search's
     matches), the positions of the calculation (every ticked or open
     instance, whatever trade, as table rows that open in place), and the
     price with the quote button. The same state and the same handlers as
     the phone list: a click in the catalogue is `toggle`/`open`. */
  const renderDesk = () => {
    const deskIds = Object.keys(picked).filter((k) => picked[k]?.checked || picked[k]?.open);
    const tidOf = (id) => (instNo(id) > 1 ? `${jobOfInst(id)}-${instNo(id)}` : jobOfInst(id));
    const showCard = (id) => requestAnimationFrame(() => {
      const el = document.querySelector(`[data-testid="estimate-card-${tidOf(id)}"]`);
      el?.scrollIntoView?.({ block: 'nearest', behavior: 'smooth' });
    });
    const pick = (j) => {
      const ids = instancesOf(picked, j.key);
      const on = ids.find((k) => picked[k]?.checked);
      if (on) {
        if (!picked[on].open) open(on, picked[on].openIn || '_pos');
        showCard(on);
        return;
      }
      const id = ids[0] || instId(j.key);
      toggle(id, picked[id]?.openIn || '_pos');
      showCard(id);
    };
    const catGroups = groups.map((g) => ({ key: g.key, label: g.label, rows: g.rows }));
    const bar = {
      show: chosen.length > 0 || pending.length > 0 || stale,
      chosen: chosen.length, pending: pending.length, aiOpen: unconfirmed.length, stale, failed, online, nTrades,
      withVat, vatRate, pct: fmtPct, total, totalShown, grossShown, given,
      taxedNet,
      tax35a: tax35a && tax35a.credit > 0 ? tax35a.credit : null,
      mergeNotes, priceNotice, blocked, ready: request.ready, wtBad: !!wtBad,
      bindingNow, visitNeeded, setBinding, levers, multiTrade, oneVisitOn,
      toggleOneVisit: () => setOneVisit((v) => !v),
      slots: [null, ...WORK_TIME_SLOTS], workTime,
      pickSlot: (slot) => setWorkTime(slot ? {
        slot,
        pct: workTime?.slot === slot ? workTime.pct
          : String(workTimeSuggestion(chosen[0]?.[1]?.est, slot) ?? ''),
      } : null),
      setPct: (v) => setWorkTime({ ...workTime, pct: v }),
      toggleVat, retryAll, quoting, quoteLabel, onQuote: sendQuote,
      openMaterials: canList ? openMaterials : null,
    };
    return (
      <div className="grid gap-4 items-start grid-cols-[224px_minmax(0,1fr)] xl:grid-cols-[228px_minmax(0,1fr)_284px]"
           data-testid="rsk-editor">
        <KalkCatalog head={catalogHead} groups={catGroups} t={t} unit={unit}
                     searching={!!match}
                     ticked={(k) => instancesOf(picked, k).some((id) => picked[id]?.checked)}
                     tradeTag={(j) => (trade && j.trade !== trade ? (tradeLabels?.[j.trade] || j.trade) : '')}
                     onPick={pick} />
        <div className="min-w-0">
        {aiPanel}
        <section className="bg-paper rounded-xl overflow-hidden min-w-0" style={{ border: `1px solid ${LINE}` }}
                 data-testid="rsk-positions">
          <div className="flex items-center gap-2 px-4 py-3" style={{ borderBottom: `1px solid ${LINE}` }}>
            <h2 className="font-headings text-[18px] font-bold text-ink">{t('rsk_positions')}</h2>
            <span className="h-5 min-w-[20px] px-1.5 rounded-md bg-[#f7ead2] text-[12px] font-semibold text-ink-muted grid place-items-center tabular-nums">
              {ticked.length}
            </span>
            <span className="ml-auto text-[12.5px] text-ink-muted truncate">{t('rsk_positions_hint')}</span>
          </div>
          {deskIds.length > 0 && (
            <div className="grid grid-cols-[20px_22px_minmax(0,1fr)_50px_30px_58px_80px_18px] gap-x-2 pl-3 pr-2 py-1.5 text-[12px] lg:text-[11.5px] font-semibold text-ink-muted bg-[#fdf8ef]"
                 style={{ borderBottom: `1px solid ${LINE}` }} aria-hidden="true">
              <span /><span>{t('rsk_col_pos')}</span><span>{t('rsk_col_item')}</span>
              <span className="text-right">{t('rsk_col_qty')}</span><span>{t('rsk_col_unit')}</span>
              <span className="text-right">{t('rsk_col_ep')}</span><span className="text-right">{t('rsk_col_gp')}</span><span />
            </div>
          )}
          {deskIds.map((id, i) => {
            const j = byKey.get(jobOfInst(id));
            if (!j) return null;
            const st = picked[id];
            return (
              <Card key={id} inst={id} job={j} state={st} t={t} desk pos={i + 1}
                    zone={null} section={st?.openIn || '_pos'}
                    tradeTag={trade && j.trade !== trade ? (tradeLabels?.[j.trade] || j.trade) : ''}
                    onToggle={toggle} onOpen={open} onAnswer={answer}
                    onLineQty={lineQty} onLineRate={lineRate}
                    onLineCrew={lineCrew} onLineEk={lineEk}
                    onInclude={include} onOptional={optional} onPerUnit={perUnit}
                    onDiscount={setDiscount} vat={vat}
                    status={st ? statusOf(st) : 'noqty'}
                    online={online} onRetry={retry} onQtyDraft={qtyDraft}
                    onClone={clone} onLabel={setLabel} onNote={setNote} onAufmass={setAufmass}
                    onAufmassSplit={splitAufmass} onRemove={drop}
                    crossSell={crossSellFor(st)} onCrossSell={addCrossSell} />
            );
          })}
          {deskIds.length === 0 && (
            <div className="px-6 py-14 text-center" data-testid="rsk-positions-empty">
              <p className="text-[15px] font-semibold text-ink">{t('rsk_no_positions')}</p>
              <p className="mt-1 text-[13px] text-ink-muted">{t('rsk_pick_left')}</p>
            </div>
          )}
        </section>
        </div>
        <div className="grid gap-4 min-w-0 col-start-2 xl:col-start-3 xl:row-start-1 xl:sticky xl:top-[80px]">
          <KalkPrice b={bar} t={t} />
          <div className="[&>div]:!mb-0">{ownRateEl}</div>
          {asideBottom}
        </div>
        {materialSheet}
      </div>
    );
  };

  if (desk) return renderDesk();

  /* Every chosen position, whatever group it is filed under; one tap opens
     it where it can be changed. */
  const goTo = (id) => {
    setPickedOpen(false);
    const key = jobOfInst(id);
    const sec = groups.find((g) => g.rows.some((j) => j.key === key));
    if (sec && !match) onShowGroup?.(sec.key);
    if (!picked[id].open) open(id, sec?.key || '_other');
    setTimeout(() => {
      document.querySelector(`[data-testid="estimate-card-${instNo(id) > 1 ? `${key}-${instNo(id)}` : key}"]`)
        ?.scrollIntoView({ block: 'start', behavior: 'smooth' });
    }, 350);
  };

  return (
    <>
      {materialSheet}
      {pickedOpen && ticked.length > 0 && (
        <PickedSheet t={t} onClose={() => setPickedOpen(false)} onGo={goTo}
                     rows={ticked.map(([id, p]) => {
                       const job = byKey.get(jobOfInst(id));
                       const qq = qtyQuestion(p.form || []);
                       return { id, label: [job ? lbl(job) : jobOfInst(id), p.label].filter(Boolean).join(' · '),
                                qty: qq && hasQty(p) ? `${p.answers?.[qq.key] ?? ''} ${unit(job?.unit || '')}` : '',
                                net: priced.get(id)?.net };
                     })} />
      )}
      {aiPanel}
      {ownRateEl}

      {/* With the dial on, the rows follow it with nothing in between: the
          dial already names the open group and says how many are in it, so a
          zone panel and a section heading under it are the same sentence
          twice and 90 px of it. The zone tint goes with them — a band of
          colour round one group says nothing, because there is nothing on
          screen for it to be a different colour from. */}
      {only && bands.flatMap((band) => band.secs).map((sec) => (
        <div key={sec.key} className="space-y-1.5">
          {sec.rows.flatMap((j) => cardsFor(j, sec, null))}
        </div>
      ))}

      {!only && bands.map((band, bi) => {
        const z = ZONE[band.zone];
        /* Distinct templates, not rows. Summing row counts would tell a
           painter the Innen zone holds seventeen templates when it holds
           fifteen and shows two of them twice. */
        const n = (zoneTotal.get(band.zone)
          || new Set(band.secs.flatMap((x) => x.rows.map((j) => j.key)))).size;
        return (
          <div key={`${band.zone || '_'}${bi}`}
               data-testid={band.zone ? `estimate-zone-${band.zone}` : undefined}
               className={z ? `mt-8 first:mt-4 rounded-[18px] border px-3 pt-3 pb-3.5 ${z.panel}`
                            : 'mb-1'}>
            {z && (
              <h2 className={`text-[12px] lg:text-[11px] font-extrabold uppercase tracking-[.16em] ${z.head}`}>
                {band.label}
                <span className="ml-1.5 font-medium normal-case tracking-normal text-ink-muted">
                  {t('est_n_templates', { n })}
                </span>
              </h2>
            )}
            {band.secs.map((sec) => {
              /* h3 under a zone's h2, h2 when there is no zone. The six trades
                 without zones would otherwise get an h3 with no h2 above it,
                 which is a broken outline for anyone reading by headings. */
              const H = z ? 'h3' : 'h2';
              return (
              <div key={sec.key}>
                {sec.key !== '_all' && sec.key !== '_match' && (
                  <H className={`text-[12px] lg:text-[9.5px] font-extrabold uppercase tracking-[.11em]
                                 ${z ? `${z.head} mt-4 first:mt-3` : 'text-ink-muted mt-4'} mb-2 px-0.5`}>
                    {sec.label}
                    <span className="font-medium tracking-normal"> · {sec.rows.length}</span>
                    {sec.sub && (
                      <span className="block font-medium normal-case tracking-normal
                                       text-ink-muted mt-[2px]">{sec.sub}</span>
                    )}
                  </H>
                )}
                <div className="space-y-1.5">
                  {/* Keyed by section *and* instance: a cross-listed template
                      renders twice on one page, and two siblings with the
                      same React key is one of them silently not rendering. */}
                  {sec.rows.flatMap((j) => cardsFor(j, sec, band.zone))}
                </div>
              </div>
              );
            })}
          </div>
        );
      })}

      {otherRows.length > 0 && (
        <div className="mt-6" data-testid="estimate-other-trades">
          <h2 className="text-[12px] lg:text-[9.5px] font-extrabold uppercase tracking-[.11em] text-ink-muted mb-2 px-0.5">
            {t('est_other_trades')}
          </h2>
          <div className="space-y-1.5">
            {otherRows.flatMap((j) => cardsFor(j, { key: '_other', also: {} }, null))}
          </div>
        </div>
      )}

      {/* Docked on phones: fixed above the tab bar (whose height MobileNav
          publishes as --tabbar-h). Sticky at bottom-0 sat behind the tab bar
          until the very end of the list, so the total and the button were
          hidden while you scrolled. The spacer keeps the last row clear.
          Folierung uses the same bar. */}
      {/* `stale` too: a position ticked with a quantity whose first figure is
          still on its way (or failed offline) has no amount yet, and the bar
          says so rather than vanishing until it arrives. */}
      {(chosen.length > 0 || pending.length > 0 || stale) && (
        <div className="md:hidden" style={{ height: bar.height }} aria-hidden="true" />
      )}
      {(chosen.length > 0 || pending.length > 0 || stale) && (
        <div data-testid="estimate-total-bar" ref={bar.ref} data-compact={bar.compact ? '1' : undefined}
             className="fixed left-0 right-0 bottom-[var(--tabbar-h,0px)] z-30
                        md:sticky md:bottom-0 md:-mx-4 md:mt-4 md:z-20
                        max-h-[calc(100dvh-var(--tabbar-h,0px)-72px)] overflow-y-auto
                        border-t border-sm-border bg-paper px-4 pt-2 pb-2.5
                        shadow-[0_-3px_14px_rgba(26,58,82,.07)]">
          {!bar.compact && (<>
          <div role="radiogroup" aria-label={t('est_kva_label')}
               data-testid="estimate-kva"
               className="mb-2 flex flex-wrap items-center gap-1.5 text-[12px]">
            <span className="font-bold text-ink-muted">{t('est_kva_label')}</span>
            {[[false, 'est_kva_nonbinding'], [true, 'est_kva_binding']].map(([v, k]) => (
              <button key={k} type="button" role="radio" aria-checked={bindingNow === v}
                      disabled={v && visitNeeded}
                      onClick={() => setBinding(v)}
                      data-testid={`estimate-kva-${v ? 'binding' : 'nonbinding'}`}
                      className={`tap-44 min-h-[36px] rounded-full border px-2.5 py-1 font-bold
                                  focus-visible:outline-none focus-visible:ring-4
                                  focus-visible:ring-teal/30
                                  disabled:opacity-50
                                  ${bindingNow === v ? 'border-navy bg-navy/[.08] text-ink'
                                                     : 'border-sm-border bg-paper text-ink-muted'}`}>
                {t(k)}
              </button>
            ))}
            {visitNeeded && (
              <span className="min-w-0 text-ink-muted" data-testid="estimate-kva-visit">
                {t('est_kva_visit')}
              </span>
            )}
            {levers && multiTrade && (
              <button type="button" aria-pressed={oneVisitOn}
                      onClick={() => setOneVisit((v) => !v)}
                      title={t('est_one_visit_hint')}
                      data-testid="estimate-one-visit"
                      className={`tap-44 min-h-[36px] ml-auto shrink-0 rounded-full border px-3 py-1 font-bold
                                  focus-visible:outline-none focus-visible:ring-4
                                  focus-visible:ring-teal/30
                                  ${oneVisitOn ? 'border-teal bg-teal/[.10] text-ink'
                                               : 'border-sm-border bg-paper text-ink-muted'}`}>
                {t('est_one_visit')}
              </button>
            )}
          </div>
          {/* Wave E P03 (calc_tool-10, maler-20): planned work outside
              normal hours. The % is the pro's; for evening and Sunday the
              trade's out-of-hours factor is suggested. It becomes its own
              line on the labour (estimate_merge, rule 4). */}
          {levers && (
          <div role="radiogroup" aria-label={t('est_work_time')}
               data-testid="estimate-work-time"
               className="-mx-4 -mt-1 px-4 pt-1 pb-1.5 mb-1 flex items-center gap-1.5 overflow-x-auto [scrollbar-width:none] text-[12px]">
            <span className="shrink-0 font-bold text-ink-muted">{t('est_work_time')}</span>
            {[null, ...WORK_TIME_SLOTS].map((slot) => {
              const on = (workTime?.slot || null) === slot;
              return (
                <React.Fragment key={slot || 'normal'}>
                <button type="button" role="radio" aria-checked={on}
                        onClick={() => setWorkTime(slot ? {
                          slot,
                          pct: workTime?.slot === slot ? workTime.pct
                            : String(workTimeSuggestion(chosen[0]?.[1]?.est, slot) ?? ''),
                        } : null)}
                        data-testid={`estimate-work-time-${slot || 'normal'}`}
                        className={`tap-44 shrink-0 min-h-[36px] rounded-full border px-2.5 py-1 font-bold
                                    focus-visible:outline-none focus-visible:ring-4
                                    focus-visible:ring-teal/30
                                    ${on ? 'border-navy bg-navy/[.08] text-ink'
                                         : 'border-sm-border bg-paper text-ink-muted'}`}>
                  {t(`est_wt_${slot || 'normal'}`)}
                </button>
            {on && workTime && (
              <span className={`shrink-0 inline-flex items-center rounded-[8px] border pl-1.5 pr-1
                                ${wtBad ? BAD : 'border-navy/25 bg-navy/[.05]'}`} title={t('est_wt_hint')}>
                <input type="text" inputMode="decimal" value={workTime.pct}
                       onChange={(e) => setWorkTime({ ...workTime, pct: e.target.value })}
                       aria-label={t('est_wt_pct')}
                       data-testid="estimate-work-time-pct"
                       aria-invalid={!!wtBad}
                       className="w-[48px] min-h-[34px] bg-transparent py-0.5 text-right text-[12px] font-bold
                                  text-ink outline-none" />
                <u className="not-italic no-underline pl-1 text-[12px] lg:text-[9.5px] font-bold text-ink-muted">
                  %
                </u>
              </span>
            )}
                </React.Fragment>
              );
            })}
          </div>
          )}
          {(canList || (chosen.length > 0 && vatRate > 0)) && (
          <div className="mb-2 flex items-center gap-2">
          {canList && (
            <button type="button" onClick={openMaterials} data-testid="estimate-materials"
                    className="flex-1 min-w-0 min-h-[44px] rounded-[10px] border border-sm-border bg-cream-soft
                               flex items-center justify-center gap-2 text-[13px] font-semibold text-teal">
              <ShoppingCart size={15} aria-hidden="true" />{t('mat_open')}
            </button>
          )}
          {chosen.length > 0 && vatRate > 0 && (
            <button type="button" onClick={toggleVat} aria-pressed={withVat}
                    data-testid="estimate-with-vat"
                    className="tap-44 ml-auto shrink-0 flex items-center gap-1.5 rounded-[10px] border
                               border-sm-border bg-cream-soft px-3 min-h-[44px]">
              <span className={`grid h-[15px] w-[15px] place-items-center rounded-[4px]
                                border-[1.5px] ${withVat ? 'border-teal bg-teal'
                                                         : 'border-ink-faint/50 bg-paper'}`}>
                {withVat && (
                  <svg viewBox="0 0 12 10" aria-hidden="true"
                       className="h-[8px] w-[10px] fill-none stroke-white stroke-[2.4]">
                    <path d="M1 5l3.2 3.2L11 1.4" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                )}
              </span>
              <span className="text-[12px] font-bold text-ink whitespace-nowrap">
                {t('est_vat_short', { pct: fmtPct(vatRate) })}
              </span>
            </button>
          )}
          </div>
          )}
          </>)}
            <p className="text-[12px] leading-4 text-ink-muted">
              {chosen.length > 0 && (
                <>
                  {/* "3 Gewerke · 7 Positionen" (calc_tool-02). */}
                  {nTrades > 1 && (
                    <span data-testid="estimate-bar-trades">{t('est_n_trades', { n: nTrades })} · </span>
                  )}
                  <button type="button" onClick={() => setPickedOpen(true)} data-testid="estimate-bar-positions"
                          className="tap-44 font-bold text-teal underline underline-offset-2">
                    {chosen.length === 1 ? t('est_one_position')
                      : t('est_n_positions', { n: chosen.length })}
                  </button>
                  {' · '}
                  {withVat && vatRate > 0 ? t('est_incl_vat', { pct: fmtPct(vatRate) })
                    : t('est_net_estimated')}
                </>
              )}
              {pending.length > 0 && (
                <span className="font-bold text-amber-text">
                  {chosen.length > 0 ? ' · ' : ''}
                  {chosen.length > 0 ? t('est_missing_qty', { n: pending.length }) : (
                    <button type="button" onClick={() => setPickedOpen(true)} data-testid="estimate-bar-positions"
                            className="tap-44 font-bold underline underline-offset-2">
                      {t('est_missing_qty', { n: pending.length })}
                    </button>
                  )}
                </span>
              )}
              {unconfirmed.length > 0 && (
                <span className="font-bold text-amber-text" data-testid="estimate-bar-ai">
                  {chosen.length > 0 || pending.length > 0 ? ' · ' : ''}{t('b5ai_bar', { n: unconfirmed.length })}
                </span>
              )}
            </p>
            {/* The total is only the price while every ticked position's
                figure is (ph-01, acc-01). */}
            {stale && (
              <p className={`flex flex-wrap items-center gap-1.5 text-[12px] font-bold
                             ${failed ? 'text-red-warn' : 'text-ink-muted'}`}
                 data-testid="estimate-bar-state" role="status">
                {!failed && <Loader2 size={11} className="animate-spin" aria-hidden="true" />}
                {failed ? (online ? t('est_price_stale') : t('est_price_offline'))
                        : t('est_price_pending')}
                {failed && (
                  <button type="button" onClick={retryAll} data-testid="estimate-bar-retry"
                          className="tap-44 rounded-full border border-navy/30 bg-paper px-2.5 py-1
                                     text-[12px] lg:text-[10px] font-extrabold text-navy">
                    {t('est_price_retry')}
                  </button>
                )}
              </p>
            )}
            {blocked && (
              <p className="text-[12px] leading-4 font-bold text-red-warn" data-testid="estimate-blocked" role="status">{blocked}</p>
            )}
            {!bar.compact && (<>
            {priceNotice && (
              <p className="text-[12px] lg:text-[10px] font-bold text-amber-text" data-testid="estimate-price-changed"
                 role="alert">
                {priceNotice}
              </p>
            )}
            {given > 0 && (
              <p className="text-[12px] lg:text-[9.5px] font-bold text-amber-text">
                {t('est_discount_given', { v: fmtEur(given) })}
              </p>
            )}
            {tax35a && tax35a.credit > 0 && (
              <p className="text-[12px] lg:text-[9.5px] font-bold text-ink-muted" data-testid="estimate-35a">
                {t('est_35a_line', { v: fmtEur(tax35a.credit) })}
              </p>
            )}
            {mergeNotes.length > 0 && (
              <p className="text-[12px] lg:text-[9.5px] font-bold text-teal" data-testid="estimate-merge-notes">
                {mergeNotes.join(' · ')}
              </p>
            )}
            </>)}
          <div className="mt-1 flex items-center justify-between gap-2">
          <div className="min-w-0 flex-1">
            {/* No amount while nothing is priced. A 0,00 € under two ticked
                positions reads as a total, and it is not one. */}
            {chosen.length > 0 && (
              <p className="flex flex-wrap items-baseline gap-x-2 leading-[22px]">
                {given > 0 && (
                  <span className="font-headings text-[13px] font-bold tabular-nums
                                   text-ink-muted line-through decoration-1">
                    {fmtEur(grossShown)}
                  </span>
                )}
                <span className={`font-headings text-[17px] font-extrabold tabular-nums whitespace-nowrap
                                  ${stale ? 'text-ink-faint' : 'text-ink'}`}
                      data-testid="estimate-total" data-status={stale ? (failed ? 'error' : 'pending') : 'fresh'}>
                  {fmtEur(totalShown)}
                </span>
              </p>
            )}
          </div>
            <button type="button" onClick={bar.toggle} aria-expanded={!bar.compact} data-testid="estimate-bar-fold"
                    aria-label={t(bar.compact ? 'est_bar_more' : 'est_bar_less')}
                    className="tap-44 shrink-0 h-9 w-9 grid place-items-center rounded-[9px] border border-sm-border text-ink-muted">
              <ChevronDown size={16} aria-hidden="true" className={bar.compact ? 'rotate-180' : ''} />
            </button>

          <button type="button" disabled={quoting || !request.ready}
                  title={unconfirmed.length ? t('b5ai_confirm_first') : stale ? t('est_quote_wait') : undefined}
                  onClick={sendQuote}
                  data-testid="estimate-multi-quote"
                  className="btn-amber shrink-0 !px-3.5 !py-2.5 !text-[13px] min-h-[44px]
                             disabled:opacity-50 disabled:cursor-not-allowed">
            {quoting ? <Loader2 size={14} className="animate-spin" /> : (quoteLabel || t('est_create_quote'))}
          </button>
          </div>
        </div>
      )}
    </>
  );
}
