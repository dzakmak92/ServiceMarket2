import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { toast } from 'sonner';
import api from '../../api/client';
import NumberField from '../../components/NumberField';
import { useLang } from '../../contexts/LangContext';
import { fmtEur, fmtEur0, fmtNum, fmtDate } from '../../utils/money';
import ConvertSheet from '../../components/pro/ConvertSheet';
import QuoteDocumentPanel from '../../components/pro/QuoteDocumentPanel';
import { groupTitles, oz } from '../../utils/quoteTitles';
import {
  ArrowLeft, Loader2, Plus, Trash2, Save, FileDown, Check, Ban,
  AlertCircle, CalendarPlus, Pencil, Repeat, Copy, GitBranch, Calculator,
} from 'lucide-react';


const BLANK_LINE = {
  kind: 'labor', description: '', qty: 1, unit: 'Stk',
  unit_price: 0, waste_factor: 0, discount_pct: 0, is_optional: false, is_selected: true,
};

// Which statuses can be changed from here. Only a draft is changed in place;
// the other three are with the customer, so saving them makes a new version
// (POST /revise) and the one they hold stays exactly as they saw it.
const EDITABLE = ['draft', 'sent', 'viewed', 'negotiating'];

/* The document's own order. Labour first because it is what the customer
   argues about, then what it is made of, then getting there, then the rest —
   the order a written Angebot has used since before any of this was software.
   A line's kind is now chosen by which section it is added to, so this list is
   also the set of sections that can exist. */
const KINDS = ['labor', 'material', 'travel', 'other'];

/* The one button shape this screen uses below the document. Written once
   because there are seven of them and they must not drift apart. */
const CHIP = 'min-h-[38px] px-3 rounded-[10px] border text-[13px] font-semibold '
  + 'inline-flex items-center gap-1.5 disabled:opacity-50';
const CHIP_PLAIN = 'border-sm-border bg-paper text-ink';

/** Whether a line is in the price: the rule of the recalc_quote_totals
 *  trigger (migration 088). Deselected optional extras, Bedarfspositionen and
 *  alternatives not chosen are on the document as an offer, not in the sum. */
const counts = (l) => (l.contingent ? false
  : l.alt_group ? !!l.is_selected : !(l.is_optional && !l.is_selected));
const rawNet = (l) => Number(l.qty || 0) * (1 + Number(l.waste_factor || 0))
  * Number(l.unit_price || 0) * (1 - Number(l.discount_pct || 0) / 100);
/** What one line contributes. */
const lineNet = (l) => (counts(l) ? rawNet(l) : 0);

/**
 * One quote, editable.
 *
 * The quote engine — line editing, versioned revisions, the branded PDF —
 * has been complete in the backend since Phase 3 and none of it was reachable.
 * The list page could create a quote and send it, and after that the document
 * was frozen from the pro's side: a customer who rang up asking for a
 * different tap could not be answered without starting over, and nobody could
 * see the Angebot the customer was looking at.
 *
 * **Save** replaces the lines in place only while the quote is a draft.
 * Once it has been sent, the customer is holding it: saving in place used to
 * let the portal show € 1.200,00 while "Annehmen" bound the customer to the
 * € 2.280,00 the pro had typed since. A sent quote is now saved as version
 * N+1 through `revise`, a draft; N stays with the customer until N+1 is sent,
 * which supersedes it, and both remain. Changing an accepted quote is a
 * Nachtrag, on the job.
 */
export default function QuoteEditorPage() {
  const { quoteId } = useParams();
  const { t } = useLang();
  const navigate = useNavigate();

  const [quote, setQuote] = useState(null);
  const [lines, setLines] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [dirty, setDirty] = useState(false);
  // Turning the quote into work. This used to live on the quotes list as a
  // full-width amber bar on every row; the row is a summary now, so the sheet
  // opens from here — the page you are on when you decide the work is real.
  const [converting, setConverting] = useState(false);
  // Index of the one line whose fields are open. One at a time on purpose:
  // every line open at once is what made this screen a wall of inputs.
  const [editing, setEditing] = useState(null);

  const load = useCallback(async () => {
    setLoading(true); setError('');
    try {
      const { data } = await api.get(`/api/quotes/${quoteId}`);
      setQuote(data);
      setLines((data.lines || []).map((l) => ({
        ...l,
        qty: Number(l.qty ?? 1),
        unit_price: Number(l.unit_price ?? 0),
        waste_factor: Number(l.waste_factor ?? 0),
        discount_pct: Number(l.discount_pct ?? 0),
      })));
      setDirty(false);
    } catch (e) {
      setError(e?.response?.data?.detail || t('generic_error'));
    } finally {
      setLoading(false);
    }
  }, [quoteId, t]);

  useEffect(() => { load(); }, [load]);

  /* E25: a won quote for maintenance work (Thermenwartung, Kaminkehrung,
     Rasenmähen …) offers the recurring contract it implies. Asked only once
     the quote is accepted; the Wartungsverträge screen opens pre-filled. */
  const [contractOffer, setContractOffer] = useState(false);
  const won = quote?.status === 'accepted';
  useEffect(() => {
    if (!won || !quoteId) { setContractOffer(false); return undefined; }
    let live = true;
    api.get('/api/recurring/suggest', { params: { quote_id: quoteId } })
      .then(({ data }) => { if (live) setContractOffer((data.suggestions || []).length > 0); })
      .catch(() => { if (live) setContractOffer(false); });
    return () => { live = false; };
  }, [won, quoteId]);

  const setLine = (i, k, v) => {
    /* "Optional" takes the line out of the total (dsk-06). It only set
       `is_optional`, and every line already carries `is_selected: true`, so
       the ticked line stayed in the sum, printed as a normal position and was
       pre-ticked on the portal. An optional line is an offer the customer
       chooses on acceptance, so it starts deselected; unticking puts it back
       into the price. The server applies the same rule on save. */
    let patch = k === 'is_optional' ? { is_optional: !!v, is_selected: !v } : { [k]: v };
    /* A Bedarfsposition is outside the total by its own flag, never also an
       add-on or one of a set of alternatives (the server applies the same). */
    if (k === 'contingent' && v) patch = { contingent: true, is_optional: false, is_selected: true };
    if (k === 'is_optional' && v) patch = { ...patch, contingent: false };
    setLines((ls) => ls.map((l, idx) => (idx === i ? { ...l, ...patch } : l)));
    setDirty(true);
  };

  /* "Als Alternative anbieten" (calc_tool-05): a copy of the line right
     below it, in the same group, not in the total until the customer picks
     it. The copy carries no rate key — it is a different product, and its
     price must not be learned as the original's. */
  const addAlternative = (i) => {
    setLines((ls) => {
      const base = ls[i];
      const group = base.alt_group || `alt-${Date.now().toString(36)}`;
      const copy = {
        ...base, id: undefined, alt_group: group, alt_of: undefined,
        is_optional: false, contingent: false, is_selected: false,
        rate_key: undefined, uplift: undefined,
        description: `${base.description || ''} ${t('quote_alt_suffix')}`.trim(),
      };
      const next = ls.map((l, idx) => (idx === i
        ? { ...l, alt_group: group, is_optional: false, contingent: false,
            is_selected: base.alt_group ? l.is_selected : true }
        : l));
      next.splice(i + 1, 0, copy);
      setEditing(i + 1);
      return next;
    });
    setDirty(true);
  };

  // A new line lands in the section it was added from, and opens straight
  // away — it has no description yet, so there is nothing to read and every
  // reason to be typing.
  const addLine = (kind, trade) => {
    setLines((ls) => {
      setEditing(ls.length);
      return [...ls, { ...BLANK_LINE, kind, ...(trade ? { trade } : {}) }];
    });
    setDirty(true);
  };

  // Preview only, and net only. VAT depends on the customer — Kleinunternehmer,
  // §13b reverse charge, cross-border — and the client has no business
  // guessing at that, so the server's figures are shown once it has recomputed.
  const previewNet = useMemo(
    () => {
      const net = lines.reduce((sum, l) => sum + lineNet(l), 0);
      /* The document discount belongs here too. Without it this screen showed
         the pro € 2.000,00 on a quote the customer would receive for
         € 1.600,00 — the two numbers that must never disagree, disagreeing by
         the size of the discount. */
      return net * (1 - Number(quote?.discount_pct || 0) / 100);
    },
    [lines, quote],
  );

  /* The sections, in KINDS order, carrying the indices into `lines` so an edit
     still writes to the right row. Only kinds with lines get a section: an
     empty "MATERIAL — € 0,00" heading is a subtotal of nothing. */
  /* A quote from two or more trades reads by Titel instead (E23), as its PDF
     does: one heading per Gewerk, OZ numbers 1.1, 1.2 …, a subtotal each.
     utils/quoteTitles.js holds the rule; a line added here joins the Titel
     it was added from. */
  const sections = useMemo(() => {
    const pairs = lines.map((l, i) => [l, i]);
    const titles = groupTitles(pairs, ([l]) => l.trade);
    if (titles) {
      return titles.map((g) => {
        const name = t(`qt_title_${g.trade}`);
        return {
          key: `titel-${g.trade}`, kind: 'labor', trade: g.trade, n: g.n,
          label: `${g.n} · ${name === `qt_title_${g.trade}` ? g.trade : name}`,
          rows: g.items,
        };
      });
    }
    return KINDS
      .map((kind) => ({
        key: kind, kind, label: t(kind),
        rows: pairs.filter(([l]) => (l.kind || 'labor') === kind),
      }))
      .filter((sec) => sec.rows.length);
  }, [lines, t]);

  const payload = () => lines
    .filter((l) => (l.description || '').trim())
    .map((l, i) => ({
      position: i + 1,
      kind: l.kind || 'labor',
      description: l.description.trim(),
      detail: l.detail || undefined,
      qty: Number(l.qty) || 0,
      unit: l.unit || 'Stk',
      unit_price: Number(l.unit_price) || 0,
      waste_factor: Number(l.waste_factor) || 0,
      discount_pct: Number(l.discount_pct) || 0,
      is_optional: !!l.is_optional,
      // Never pre-selected by the business: the customer chooses (dsk-06).
      // Of a group of alternatives the server selects the first.
      is_selected: !l.is_optional,
      // Wave E P02 (migration 088): Alternativ- and Bedarfspositionen and
      // the "geschätzt" mark of a Regie quantity.
      alt_group: l.alt_group || undefined,
      contingent: !!l.contingent,
      estimated: !!l.estimated,
      // Carried through untouched. It is the join back to the business's own
      // rates, so dropping it on an edit would mean accepting the quote taught
      // the estimator nothing — silently, and only for quotes that were edited.
      rate_key: l.rate_key || undefined,
      // The surcharge factor the estimator priced this line with. Same reason:
      // without it an accepted Altbau price would be learned as the normal one.
      uplift: Number(l.uplift) > 0 ? Number(l.uplift) : undefined,
      // The catalogue job and Gewerk (migration 085): the Titel of a
      // multi-trade quote, on this screen and on its PDF.
      job_key: l.job_key || undefined,
      trade: l.trade || undefined,
      // Wave E P03 (migration 090): the Einkaufspreis and the rate class,
      // kept through an edit so the margin view and learning still read them.
      ek_net: l.ek_net !== null && l.ek_net !== undefined && l.ek_net !== ''
        ? Number(l.ek_net) : undefined,
      crew_class: l.crew_class || undefined,
    }));

  const run = async (what, fn) => {
    setBusy(what); setError('');
    try { await fn(); } catch (e) {
      setError(e?.response?.data?.detail || t('generic_error'));
    } finally { setBusy(''); }
  };

  const save = () => run('save', async () => {
    if (quote.status !== 'draft') {
      /* The customer has this version. Changes become the next one, a draft
         until it is sent, and this screen moves on to it. */
      const { data } = await api.post(`/api/quotes/${quoteId}/revise`, { lines: payload() });
      toast.success(t('quote_revised_ok', { v: data.version }));
      navigate(`/quotes/${data.id}`, { replace: true });
      return;
    }
    const { data } = await api.put(`/api/quotes/${quoteId}/lines`, { lines: payload() });
    setQuote(data); setDirty(false);
  });

  const act = (path, body) => run(path, async () => {
    await api.post(`/api/quotes/${quoteId}/${path}`, body || {});
    await load();
  });

  const openPdf = () => run('pdf', async () => {
    const r = await api.get(`/api/quotes/${quoteId}/pdf`, { responseType: 'blob' });
    const url = window.URL.createObjectURL(new Blob([r.data], { type: 'application/pdf' }));
    // A new tab rather than a download: the pro checks it on the phone before
    // it goes out, and a forced download makes that two taps and a file
    // manager. Revoked late so the tab has had time to fetch it.
    window.open(url, '_blank', 'noopener');
    setTimeout(() => window.URL.revokeObjectURL(url), 60_000);
  });

  if (loading) {
    return (
      <div className="min-h-screen bg-cream flex items-center justify-center">
        <Loader2 size={26} className="text-teal animate-spin" />
      </div>
    );
  }
  if (!quote) {
    return (
      <div className="min-h-screen bg-cream p-6">
        <div className="card-lg text-center" data-testid="quote-editor-missing">
          <AlertCircle size={26} className="text-red-warn mx-auto mb-2" />
          <p className="text-ink">{error || t('quote_not_found')}</p>
          <Link to="/quotes" className="btn-secondary mt-4 inline-flex">
            <ArrowLeft size={14} /> {t('quotes')}
          </Link>
        </div>
      </div>
    );
  }

  /* With a next version already in the works, that draft is where changes
     go. Editing this one too would overwrite the draft with edits made on the
     older text, so this version is read-only and links to it instead. */
  const pending = quote.pending_revision_id;
  const editable = EDITABLE.includes(quote.status) && !pending;

  return (
    <div className="min-h-screen bg-cream pb-28">
      <div className="max-w-3xl mx-auto px-4 pt-6">
        <Link to="/quotes" className="text-sm text-ink-muted hover:text-ink inline-flex items-center gap-1 mb-3">
          <ArrowLeft size={14} /> {t('quotes')}
        </Link>

        <div className="card-lg mb-4">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <h1 className="font-headings font-bold text-ink text-xl leading-tight">
                {quote.title || quote.job_title || t('quote')}
              </h1>
              {/* `job_number` too: a draft has no `quote_number` yet — it is
                  given one when it is sent (AN-…, migration 036) — and the
                  job number (A-…) is what ties the two together. */}
              <p className="text-sm text-ink-muted">
                {[quote.quote_number, quote.job_number, quote.customer_name,
                  `v${quote.version || 1}`].filter(Boolean).join(' · ')}
              </p>
              {/* When it was written and when it went out. The list has carried
                  the created date since the dashboard work; opening the quote
                  used to lose it, which is the wrong way round — this is the
                  screen where "have they had it a fortnight?" gets asked. */}
              <p className="text-sm text-ink-muted">
                {t('quote_created_on', { d: fmtDate(quote.created_at) })}
                {quote.sent_at ? ` · ${t('quote_sent_on', { d: fmtDate(quote.sent_at) })}` : ''}
              </p>
            </div>
            <div className="text-right shrink-0">
              <div className="font-headings font-bold text-ink text-lg">
                {fmtEur0(quote.gross_total)}
              </div>
              <div className="text-xs text-ink-muted">
                {t('net')} {fmtEur0(quote.net_total)}
              </div>
            </div>
          </div>

          <QuoteTerms quote={quote} t={t} onSaved={setQuote}
                      onError={(e) => setError(e?.response?.data?.detail || t('generic_error'))} />
          <QuoteDocumentPanel quote={quote} t={t} onSaved={setQuote}
                              onError={(e) => setError(e?.response?.data?.detail || t('generic_error'))} />

          {editable && quote.status !== 'draft' && (
            <p className="text-xs text-ink-muted mt-3 flex items-start gap-1.5"
               data-testid="quote-revision-note">
              <AlertCircle size={13} className="mt-0.5 shrink-0" />
              {t('quote_revision_note')}
            </p>
          )}
          {pending && (
            <p className="text-xs mt-3" data-testid="quote-pending-revision">
              <Link to={`/quotes/${pending}`}
                    className="text-teal underline font-semibold">
                {t('quote_pending_revision', { v: (quote.version || 1) + 1 })}
              </Link>
            </p>
          )}
          {!editable && !pending && (
            <p className="text-xs text-ink-muted mt-3 flex items-start gap-1.5"
               data-testid="quote-frozen-note">
              <AlertCircle size={13} className="mt-0.5 shrink-0" />
              {quote.status === 'accepted' ? t('quote_accepted_note') : t('quote_frozen_note')}
            </p>
          )}
        </div>

        {error && (
          <div className="card mb-3 flex items-start gap-2 text-sm text-red-warn"
               data-testid="quote-editor-error">
            <AlertCircle size={16} className="mt-0.5 shrink-0" /><span>{error}</span>
          </div>
        )}

        {/* The document, grouped the way a written Angebot is grouped, and one
            line at a time under the pen.

            Every line used to be open at once: five stacked cards of five
            inputs each, so a three-position quote was a wall of twenty-odd
            fields and the amounts — the thing anybody actually opens a quote
            to check — were not on the screen at all, only their factors. Now a
            line reads as a sentence with its own total, and editing is a
            deliberate act on one row. */}
        <div data-testid="quote-editor-lines">
          {sections.map((sec) => (
            <div key={sec.key}>
              <div className="flex items-baseline justify-between px-1 mt-4 mb-1.5">
                <span className="text-[10px] font-extrabold uppercase tracking-[.12em]
                                 text-ink-muted"
                      data-testid={sec.trade ? `quote-editor-titel-${sec.trade}` : undefined}>
                  {sec.label}
                </span>
                {/* The subtotal is why the grouping is worth having: "wie viel
                    davon ist Material" is a question with an answer now. */}
                <span className="text-[13px] font-bold text-ink tabular-nums"
                      data-testid={`quote-editor-subtotal-${sec.trade || sec.kind}`}>
                  {fmtEur(sec.rows.reduce((s, [l]) => s + lineNet(l), 0))}
                </span>
              </div>

              <div className="card !p-0 overflow-hidden">
                {sec.rows.map(([l, i], row) => {
                  const open = editing === i;
                  return (
                    <div key={l.id || i} data-testid="quote-editor-line"
                         className="border-b border-sm-border last:border-b-0">
                      <div className="flex items-start gap-2.5 px-3.5 py-3">
                        <div className="min-w-0 flex-1">
                          <div className="text-[14px] font-bold text-ink leading-snug">
                            {sec.n && (
                              <span className="text-ink-muted tabular-nums mr-1.5">
                                {oz(sec.n, row + 1)}
                              </span>
                            )}
                            {(l.description || '').trim() || t('description')}
                          </div>
                          {/* How the amount was arrived at, in the notation a
                              quote is read in. Waste and discount only appear
                              when they are not zero — a row of "0 %" on every
                              line teaches nobody anything. */}
                          <div className="text-[12px] text-ink-muted mt-0.5">
                            {fmtNum(l.qty, 2)} {l.unit} × {fmtEur(l.unit_price)}
                            {Number(l.waste_factor) > 0
                              && ` · +${fmtNum(Number(l.waste_factor) * 100, 0)} % ${t('waste_short')}`}
                            {Number(l.discount_pct) > 0
                              && ` · −${fmtNum(l.discount_pct, 0)} %`}
                          </div>
                          {l.alt_group && (
                            <div className="text-[11px] font-bold text-teal mt-0.5"
                                 data-testid={`quote-editor-alt-${i}`}>
                              {l.is_selected ? t('quote_line_alt_base') : t('quote_line_alt')}
                            </div>
                          )}
                          {l.contingent && (
                            <div className="text-[11px] font-bold text-amber-text mt-0.5"
                                 data-testid={`quote-editor-contingent-${i}`}>
                              {t('quote_line_contingent')}
                              <span className="block font-semibold text-ink-muted">
                                {t('quote_line_contingent_hint')}
                              </span>
                            </div>
                          )}
                          {l.is_optional && (
                            <div className="text-[11px] font-bold text-amber-text mt-0.5"
                                 data-testid={`quote-editor-optional-${i}`}>
                              {t('quote_line_optional')}
                              <span className="block font-semibold text-ink-muted">
                                {t('quote_line_optional_hint')}
                              </span>
                            </div>
                          )}
                        </div>
                        {/* An optional line's own price, outside the total:
                            "+ 120,00" in grey rather than 0,00, which read as
                            a line that costs nothing. */}
                        <div className={`text-[14px] font-bold tabular-nums shrink-0 pt-0.5
                                         ${!counts(l) ? 'text-ink-muted' : 'text-ink'}`}>
                          {!counts(l) ? `+ ${fmtEur(rawNet(l))}` : fmtEur(lineNet(l))}
                        </div>
                        {editable && (
                          <button type="button"
                                  onClick={() => setEditing(open ? null : i)}
                                  aria-expanded={open}
                                  aria-label={t('quote_line_edit')}
                                  title={t('quote_line_edit')}
                                  data-testid={`quote-editor-pen-${i}`}
                                  /* Tinted whether or not it is open, as the
                                     mockup draws it. A white square with a
                                     hairline reads as one more cell in a row
                                     of numbers; the wash is what says "this
                                     one is a control". Open just deepens it. */
                                  className={`shrink-0 min-h-[38px] min-w-[38px] rounded-[10px]
                                              border text-teal flex items-center justify-center
                                              ${open ? 'bg-teal/[.16] border-teal/45'
                                                     : 'bg-teal/[.07] border-teal/25'}`}>
                            <Pencil size={15} aria-hidden="true" />
                          </button>
                        )}
                      </div>

                      {open && (
                        /* The fields sit on a tint of the brand teal so it is
                           visible at a glance which parts of the row are the
                           editable ones — the amount and the sentence above
                           are computed, these five are typed. */
                        <div className="px-3.5 pb-3.5 pt-1 space-y-2.5"
                             data-testid={`quote-editor-fields-${i}`}>
                          <label className="block">
                            <span className="block text-[10px] font-extrabold uppercase
                                             tracking-[.1em] text-ink-muted mb-1">
                              {t('description')}
                            </span>
                            <input className="input text-sm w-full bg-teal/[.06] border-teal/25"
                                   value={l.description || ''}
                                   onChange={(e) => setLine(i, 'description', e.target.value)} />
                          </label>
                          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                            <label className="block">
                              <span className="block text-[10px] font-extrabold uppercase
                                               tracking-[.1em] text-ink-muted mb-1">{t('qty')}</span>
                              <NumberField className="input text-sm w-full bg-teal/[.06] border-teal/25"
                                           min={0} value={l.qty}
                                           onChange={(v) => setLine(i, 'qty', v ?? '')} />
                            </label>
                            <label className="block">
                              <span className="block text-[10px] font-extrabold uppercase
                                               tracking-[.1em] text-ink-muted mb-1">{t('unit')}</span>
                              <input className="input text-sm w-full bg-teal/[.06] border-teal/25"
                                     value={l.unit || ''}
                                     onChange={(e) => setLine(i, 'unit', e.target.value)} />
                            </label>
                            <label className="block">
                              <span className="block text-[10px] font-extrabold uppercase
                                               tracking-[.1em] text-ink-muted mb-1">
                                {t('unit_price')}
                              </span>
                              <NumberField className="input text-sm w-full bg-teal/[.06] border-teal/25"
                                           min={0} value={l.unit_price}
                                           onChange={(v) => setLine(i, 'unit_price', v ?? '')} />
                            </label>
                            {/* The line discount had no control anywhere in the
                                app before it had one here: it was in the blank
                                line, in the preview arithmetic and in the save
                                payload, so a quote could carry one and the pro
                                could neither see why the figures did not
                                multiply out nor remove it. */}
                            <label className="block">
                              <span className="block text-[10px] font-extrabold uppercase
                                               tracking-[.1em] text-ink-muted mb-1">
                                {t('line_discount_short')}
                              </span>
                              <NumberField className="input text-sm w-full bg-teal/[.06] border-teal/25"
                                           min={0} max={100} title={t('line_discount')}
                                           value={l.discount_pct}
                                           data-testid={`quote-line-discount-${i}`}
                                           onChange={(v) => setLine(i, 'discount_pct', v ?? '')} />
                            </label>
                          </div>
                          {/* Verschnitt: 0.10 = 10 % extra material ordered.
                              Below the four, because it is the one of the five
                              that only some trades ever touch. */}
                          <label className="block sm:w-1/4">
                            <span className="block text-[10px] font-extrabold uppercase
                                             tracking-[.1em] text-ink-muted mb-1">
                              {t('waste_short')}
                            </span>
                            <NumberField className="input text-sm w-full bg-teal/[.06] border-teal/25"
                                         min={0} max={1} title={t('waste_factor')}
                                         value={l.waste_factor}
                                         onChange={(v) => setLine(i, 'waste_factor', v ?? '')} />
                          </label>
                          <div className="flex flex-wrap items-center justify-between gap-3 pt-0.5">
                            <label className="flex items-center gap-2 text-xs text-ink-muted">
                              <input type="checkbox" checked={!!l.is_optional}
                                     disabled={!!l.alt_group}
                                     data-testid={`quote-editor-optional-toggle-${i}`}
                                     onChange={(e) => setLine(i, 'is_optional', e.target.checked)} />
                              {t('quote_line_optional')}
                            </label>
                            <label className="flex items-center gap-2 text-xs text-ink-muted">
                              <input type="checkbox" checked={!!l.contingent}
                                     disabled={!!l.alt_group}
                                     data-testid={`quote-editor-contingent-toggle-${i}`}
                                     onChange={(e) => setLine(i, 'contingent', e.target.checked)} />
                              {t('quote_line_contingent')}
                            </label>
                            {quote.pricing_mode === 'regie' && (
                              <label className="flex items-center gap-2 text-xs text-ink-muted">
                                <input type="checkbox" checked={!!l.estimated}
                                       data-testid={`quote-editor-estimated-toggle-${i}`}
                                       onChange={(e) => setLine(i, 'estimated', e.target.checked)} />
                                {t('quote_line_estimated')}
                              </label>
                            )}
                            {!l.is_optional && !l.contingent && (
                              <button type="button"
                                      className="text-xs font-semibold text-teal flex items-center gap-1"
                                      data-testid={`quote-editor-alt-add-${i}`}
                                      onClick={() => addAlternative(i)}>
                                <GitBranch size={13} />{t('quote_line_alt_add')}
                              </button>
                            )}
                            {lines.length > 1 && (
                              <button type="button"
                                      className="text-xs font-semibold text-ink-muted
                                                 hover:text-red-text flex items-center gap-1"
                                      data-testid={`quote-editor-remove-${i}`}
                                      onClick={() => {
                                        setLines((ls) => ls.filter((_, x) => x !== i));
                                        setEditing(null); setDirty(true);
                                      }}>
                                <Trash2 size={13} />{t('remove')}
                              </button>
                            )}
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })}

                {editable && (
                  <button type="button"
                          data-testid={`quote-editor-add-${sec.trade || sec.kind}`}
                          onClick={() => addLine(sec.kind, sec.trade)}
                          className="w-full min-h-[42px] text-[13px] font-bold text-teal
                                     border-t border-sm-border flex items-center
                                     justify-center gap-1.5">
                    <Plus size={14} />{t('add_line')}
                  </button>
                )}
              </div>
            </div>
          ))}

          {/* There is deliberately nothing here for a kind the quote has no
              section for. Four "+ Anfahrt / + Sonstiges" chips sat under every
              document for the sake of the rare quote that needs a kind it does
              not already have, and they were noise on all the others. The
              consequence, stated because it is a real one: a quote written with
              only labour cannot gain a material line from this screen. Adding
              such a line means calculating the position, which is where the
              lines come from in the first place. */}
        </div>

        {/* A document discount was invisible on this screen: it is set when
            the quote is created and there is no field for it anywhere, so a
            pro could neither see it nor remove it, while the customer's copy
            was reduced by it. Shown here at least — an editable field needs
            an endpoint that does not exist yet. */}
        {Number(quote.discount_pct || 0) > 0 && (
          <div className="card mt-4 flex items-center justify-between text-sm">
            <span className="text-ink-muted">
              {t('quote_doc_discount').replace('{pct}',
                String(Number(quote.discount_pct).toFixed(0)))}
            </span>
            <span className="font-bold text-amber-text" data-testid="quote-editor-discount">
              −{fmtEur((dirty ? previewNet : Number(quote.net_total))
                / (1 - Number(quote.discount_pct) / 100)
                - (dirty ? previewNet : Number(quote.net_total)))}
            </span>
          </div>
        )}

        {/* What is done to the document, as chips rather than pills.
            `btn-secondary` is a full 48 px rounded-full button, and five of
            them wrap into four rows on a phone — a block of shouting under a
            document whose loudest thing should be its total. Same size and
            shape as the "+ Anfahrt / + Sonstiges" chips above, because these
            are the same weight of action. */}
        <div className="flex flex-wrap gap-2 mt-4">
          {/* Accepting and planning are one decision — the sheet asks whether
              it is a job or a project and books it — so this is the one chip
              that is filled, wherever a quote can still be won, and the way to
              schedule one that already was. */}
          {['draft', 'sent', 'viewed', 'negotiating', 'accepted'].includes(quote.status) && (
            <button type="button" className={`${CHIP} bg-teal text-paper border-teal`}
                    disabled={!!busy} onClick={() => setConverting(true)}
                    data-testid="quote-editor-convert">
              {quote.status === 'accepted' ? <CalendarPlus size={14} /> : <Check size={14} />}
              {quote.status === 'accepted' ? t('conv_cta_plain') : t('conv_cta_accept')}
            </button>
          )}
          {contractOffer && (
            <button type="button" className={`${CHIP} ${CHIP_PLAIN}`}
                    onClick={() => navigate(`/recurring?from_quote=${quoteId}`)}
                    data-testid="quote-editor-make-contract">
              <Repeat size={14} />{t('quote_make_contract')}
            </button>
          )}
          {/* Aus Kalkulation hinzufügen (calc_tool-17): priced positions
              from the estimate screen onto this draft, the setup merged. */}
          {quote.status === 'draft' && (
            <button type="button" className={`${CHIP} ${CHIP_PLAIN}`}
                    disabled={!!busy || dirty} data-testid="quote-editor-append"
                    title={dirty ? t('quote_append_save_first') : undefined}
                    onClick={() => navigate(`/estimate?into=${quoteId}&job=${quote.job_id}`)}>
              <Calculator size={14} />{t('quote_append')}
            </button>
          )}
          {/* Angebot kopieren (calc_tool-17): a new draft with the same
              lines and terms, on the same job. */}
          <button type="button" className={`${CHIP} ${CHIP_PLAIN}`}
                  disabled={!!busy} data-testid="quote-editor-duplicate"
                  onClick={() => run('duplicate', async () => {
                    const { data } = await api.post(`/api/quotes/${quoteId}/duplicate`, {});
                    toast.success(t('quote_duplicated'));
                    navigate(`/quotes/${data.id}`);
                  })}>
            <Copy size={14} />{t('quote_duplicate')}
          </button>
          {['draft', 'sent', 'viewed', 'negotiating'].includes(quote.status) && (
            <>
              <button type="button" className={`${CHIP} ${CHIP_PLAIN}`}
                      disabled={!!busy} onClick={() => act('accept')} data-testid="quote-editor-accept">
                <Check size={14} />{t('mark_accepted')}
              </button>
              <button type="button" className={`${CHIP} ${CHIP_PLAIN}`}
                      disabled={!!busy} onClick={() => act('reject', { reason: '' })}
                      data-testid="quote-editor-reject">
                <Ban size={14} />{t('mark_rejected')}
              </button>
            </>
          )}
        </div>
      </div>

      {/* The total and the two things done to a finished document, on a rail
          that does not scroll away. The net figure used to be a card halfway
          down a page of inputs, so on a five-position quote the number the
          edits were being made *for* was off-screen while they were made.

          Lifted clear of the mobile tab bar rather than sticking to the
          viewport bottom, which would have put Speichern underneath it. */}
      <div className="sticky bottom-[calc(56px+env(safe-area-inset-bottom))] md:bottom-0 z-30"
           data-testid="quote-editor-bar">
        <div className="max-w-3xl mx-auto px-4">
          <div className="flex items-center justify-between gap-3 rounded-t-[16px]
                          border border-b-0 border-sm-border bg-paper px-4 py-2.5
                          shadow-[0_-3px_14px_rgba(26,58,82,.09)]">
            <div className="min-w-0">
              <p className="text-[10px] font-extrabold uppercase tracking-[.12em] text-ink-muted">
                {t('net_preview')}
              </p>
              <p className="font-headings text-[19px] font-extrabold text-ink tabular-nums"
                 data-testid="quote-editor-net">
                {fmtEur(dirty ? previewNet : quote.net_total)}
              </p>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <button type="button" onClick={openPdf} disabled={!!busy}
                      data-testid="quote-editor-pdf"
                      className="min-h-[42px] px-3.5 rounded-xl border border-sm-border
                                 bg-paper text-[13px] font-bold text-ink flex items-center gap-1.5">
                {busy === 'pdf' ? <Loader2 size={14} className="animate-spin" />
                                : <FileDown size={14} />}
                {t('quote_pdf')}
              </button>
              {editable && (
                /* Amber, and only here. This is the one action on the screen
                   that is genuinely urgent — unsaved edits are lost edits —
                   and it greys out the moment there is nothing to save. */
                <button type="button" onClick={save} disabled={!!busy || !dirty}
                        data-testid="quote-editor-save"
                        className="min-h-[42px] px-4 rounded-xl bg-amber text-on-amber
                                   text-[13px] font-bold flex items-center gap-1.5
                                   disabled:opacity-45">
                  {busy === 'save' ? <Loader2 size={14} className="animate-spin" />
                                   : <Save size={14} />}
                  {quote.status === 'draft' ? t('save') : t('quote_save_revision')}
                </button>
              )}
            </div>
          </div>
        </div>
      </div>

      {converting && (
        <ConvertSheet
          quote={quote}
          onClose={() => setConverting(false)}
          onDone={() => { setConverting(false); load(); }}
        />
      )}
    </div>
  );
}


/** Validity date and "unverbindlich, vorbehaltlich Besichtigung".

    Neither could be changed after the estimator wrote the quote, and a quote
    without a date stayed acceptable for ever. Editable on a draft and saved
    as soon as it changes; a sent quote shows what the customer holds. */
function QuoteTerms({ quote, t, onSaved, onError }) {
  const [saving, setSaving] = useState(false);
  const draft = quote.status === 'draft';
  const patch = async (body) => {
    setSaving(true);
    try {
      const { data } = await api.patch(`/api/quotes/${quote.id}`, body);
      onSaved(data);
    } catch (e) { onError(e); } finally { setSaving(false); }
  };
  const kva = quote.kva_clause;
  if (!draft) {
    if (!quote.valid_until && !quote.subject_to_site_visit && !kva) return null;
    return (
      <p className="text-xs text-ink-muted mt-3" data-testid="quote-terms">
        {[quote.valid_until && `${t('valid_until')} ${fmtDate(quote.valid_until)}`,
          quote.subject_to_site_visit ? t('cp_q_nonbinding') : kva?.label]
          .filter(Boolean).join(' · ')}
      </p>
    );
  }
  const today = new Date().toISOString().slice(0, 10);
  return (
    <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-[13px]" data-testid="quote-terms">
      <label className="flex items-center gap-2">
        <span className="text-ink-muted">{t('valid_until')}</span>
        <input type="date" className="input !h-9 !py-1 !w-auto" min={today}
               value={quote.valid_until ? String(quote.valid_until).slice(0, 10) : ''}
               disabled={saving}
               onChange={(e) => patch({ valid_until: e.target.value || null })}
               data-testid="quote-valid-until" />
      </label>
      <label className="flex items-center gap-2 cursor-pointer">
        <input type="checkbox" className="h-4 w-4 accent-teal" disabled={saving}
               checked={!!quote.subject_to_site_visit}
               onChange={(e) => patch({ subject_to_site_visit: e.target.checked })}
               data-testid="quote-site-visit" />
        <span className="text-ink">{t('cp_q_nonbinding')}</span>
      </label>
      {/* Verbindlicher Kostenvoranschlag or not (migration 080). Locked to
          unverbindlich while the site-visit reservation is on. */}
      <div role="radiogroup" aria-label={t('est_kva_label')}
           className="flex items-center gap-1.5" data-testid="quote-kva">
        <span className="text-ink-muted">{t('est_kva_label')}</span>
        {[[false, 'est_kva_nonbinding'], [true, 'est_kva_binding']].map(([v, k]) => (
          <button key={k} type="button" role="radio"
                  aria-checked={quote.kva_binding === v}
                  disabled={saving || (v && !!quote.subject_to_site_visit)}
                  onClick={() => patch({ kva_binding: v })}
                  data-testid={`quote-kva-${v ? 'binding' : 'nonbinding'}`}
                  className={`rounded-full border px-2.5 py-1 text-[12px] font-bold
                              disabled:opacity-50
                              ${quote.kva_binding === v ? 'border-navy bg-navy/[.08] text-ink'
                                                        : 'border-sm-border text-ink-muted'}`}>
            {t(k)}
          </button>
        ))}
      </div>
      {kva && (
        <p className="basis-full text-[11.5px] text-ink-soft" data-testid="quote-kva-clause">
          <b>{kva.label}:</b> {kva.text}
        </p>
      )}
    </div>
  );
}
