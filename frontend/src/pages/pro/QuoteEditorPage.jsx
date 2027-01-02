import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { toast } from 'sonner';
import api from '../../api/client';
import { useLang } from '../../contexts/LangContext';
import useUnsavedGuard from '../../hooks/useUnsavedGuard';
import useBusy from '../../hooks/useBusy';
import useDockHeight from '../../hooks/useDockHeight';
import LoadError from '../../components/LoadError';
import { focusFirstError, showError } from '../../utils/showError';
import { openQuotePdf } from '../../utils/openPdf';
import { fmtEur, fmtEur0, fmtDate, fmtPct, fmtQty } from '../../utils/money';
import ConvertSheet from '../../components/pro/ConvertSheet';
import QuoteDocumentPanel from '../../components/pro/QuoteDocumentPanel';
import { groupTitles, oz } from '../../utils/quoteTitles';
import SendQuoteSheet from '../../components/pro/SendQuoteSheet';
import DocumentMailPanel from '../../components/pro/DocumentMailPanel';
import { Tag, useWide } from './arbeit/ui';
import {
  counts, rawNet, lineNet, discountEur, bottomDiscounts, lostError, lostSub, headTagParts, tagOf, verdictOf, unnamedLine, TIER_KEY,
} from './angebote/angeboteLogic';
import { say, telOf } from './angebote/AkteParts';
import { listHref } from './angebote/listPlace';
import LineFields from './angebote/LineFields';
import EditorDesk from './angebote/EditorDesk';
import LostDialog from './angebote/LostDialog';
import ArticlePicker from './kataloge/ArticlePicker';
import {
  ArrowLeft, Loader2, Plus, Save, FileDown, Check, Ban,
  AlertCircle, BookOpen, Briefcase, CalendarPlus, Pencil, Phone, Repeat, Copy, Calculator, RotateCcw, Send,
} from 'lucide-react';


const BLANK_LINE = {
  kind: 'labor', description: '', qty: 1, unit: 'Stk',
  unit_price: 0, waste_factor: 0, discount_pct: 0, is_optional: false, is_selected: true,
};

// Which statuses can be changed from here. Only a draft is changed in place;
// the other three are with the customer, so saving them makes a new version
// (POST /revise) and the one they hold stays exactly as they saw it.
const EDITABLE = ['draft', 'sent', 'viewed', 'negotiating'];
// "Per E-Mail senden" (W2-DOCS): once the quote is with the customer.
const MAILABLE = ['sent', 'viewed', 'negotiating', 'accepted'];

/* The document's own order. Labour first because it is what the customer
   argues about, then what it is made of, then getting there, then the rest —
   the order a written Angebot has used since before any of this was software.
   A line's kind is now chosen by which section it is added to, so this list is
   also the set of sections that can exist. */
const KINDS = ['labor', 'material', 'travel', 'other'];

/* The one button shape this screen uses below the document. Written once
   because there are seven of them and they must not drift apart. */
const CHIP = 'tap-44 min-h-[38px] px-3 rounded-[10px] border text-[13px] font-semibold '
  + 'inline-flex items-center gap-1.5 disabled:opacity-50';
const CHIP_PLAIN = 'border-sm-border bg-paper text-ink';
const CHIP_MAIN = 'bg-teal text-paper border-teal';

/** Server lines as the editor holds them: every figure a number. */
const toLines = (lines) => (lines || []).map((l) => ({
  ...l,
  qty: Number(l.qty ?? 1),
  unit_price: Number(l.unit_price ?? 0),
  waste_factor: Number(l.waste_factor ?? 0),
  discount_pct: Number(l.discount_pct ?? 0),
}));

/* Whether a line is in the price, and what it contributes (the rule of the
   recalc_quote_totals trigger, migration 088): counts / rawNet / lineNet in
   angebote/angeboteLogic.js, shared with the desk Akte. */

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
  const dock = useDockHeight();
  const { quoteId } = useParams();
  const { t } = useLang();
  const navigate = useNavigate();

  const [quote, setQuote] = useState(null);
  const [lines, setLines] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState('');
  const [losing, setLosing] = useState(false);   // "Verloren": the reason dialog
  const [error, setError] = useState('');
  const [dirty, setDirty] = useState(false);
  // Texts, discount and terms typed in the document panel but not saved there.
  const [docDirty, setDocDirty] = useState(false);
  const unsaved = dirty || docDirty;
  const leave = useUnsavedGuard(unsaved);
  const [failed, setFailed] = useState(null);      // the load that did not work
  const [missing, setMissing] = useState(-1);      // the line that needs a description
  const linesNow = useRef(lines);
  linesNow.current = lines;
  const shownId = useRef(null);
  // Turning the quote into work. This used to live on the quotes list as a
  // full-width amber bar on every row; the row is a summary now, so the sheet
  // opens from here — the page you are on when you decide the work is real.
  const [converting, setConverting] = useState(false);
  // Index of the one line whose fields are open. One at a time on purpose:
  // every line open at once is what made this screen a wall of inputs.
  const [editing, setEditing] = useState(null);

  const load = useCallback(async () => {
    // Read again after an action on the same quote, the page stays where it is.
    if (shownId.current !== quoteId) { setLoading(true); setQuote(null); }
    setError(''); setFailed(null);
    try {
      const { data } = await api.get(`/api/quotes/${quoteId}`);
      shownId.current = quoteId;
      setQuote(data);
      setLines(toLines(data.lines));
      // What is open may no longer be editable (accepted, sent, replaced).
      setEditing(null); setMissing(-1);
      setDirty(false); setDocDirty(false);
    } catch (e) {
      if (shownId.current === quoteId) setError(showError(e, t('generic_error')));
      else setFailed(e);
    } finally {
      setLoading(false);
    }
  }, [quoteId, t]);

  useEffect(() => { load(); }, [load]);

  /* Desk (≥ 1024 px, design 08): the Angebot as a document with its Akte.
     The job (address, dates, Nachträge, invoices) and the letterhead are read
     only for that view; nothing here writes to them. */
  const wide = useWide();
  const [job, setJob] = useState(null);
  const [profile, setProfile] = useState(null);
  const jobId = quote?.job_id;
  const won = verdictOf(quote) === 'won';
  useEffect(() => {
    // The phone asks for the job only once there is one to go to.
    if (!jobId || !(wide || won)) { setJob(null); return undefined; }
    let live = true;
    api.get(`/api/jobs/${jobId}`).then(({ data }) => { if (live) setJob(data); }).catch(() => { if (live) setJob(null); });
    return () => { live = false; };
  }, [wide, jobId, won, quote?.status]);
  useEffect(() => {
    if (!wide) return undefined;
    let live = true;
    api.get('/api/profile/pro').then(({ data }) => { if (live) setProfile(data || null); }).catch(() => {});
    return () => { live = false; };
  }, [wide]);
  // The send sheet (WhatsApp, e-mail, link), as on the list.
  const [sending, setSending] = useState(false);

  /* E25: a won quote for maintenance work (Thermenwartung, Kaminkehrung,
     Rasenmähen …) offers the recurring contract it implies. Asked only once
     the quote is accepted; the Wartungsverträge screen opens pre-filled. */
  const [contractOffer, setContractOffer] = useState(false);
  const accepted = quote?.status === 'accepted';
  useEffect(() => {
    if (!accepted || !quoteId) { setContractOffer(false); return undefined; }
    let live = true;
    api.get('/api/recurring/suggest', { params: { quote_id: quoteId } })
      .then(({ data }) => { if (live) setContractOffer((data.suggestions || []).length > 0); })
      .catch(() => { if (live) setContractOffer(false); });
    return () => { live = false; };
  }, [accepted, quoteId]);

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
    if (k === 'description' && i === missing) setMissing(-1);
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

  const removeLine = (i) => {
    setLines((ls) => ls.filter((_, x) => x !== i));
    setMissing(-1); setEditing(null); setDirty(true);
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

  /* A material line from a wholesaler's catalogue (Artikelkataloge). Its
     Einkaufspreis travels as ek_net, which no customer document shows. On a
     quote with Titel it joins the last one, which is where it is listed. */
  const [picking, setPicking] = useState(false);
  const addArticle = (line) => {
    const trade = sections[sections.length - 1]?.trade;
    setLines((ls) => [...ls, { ...BLANK_LINE, ...line, ...(trade ? { trade } : {}) }]);
    setPicking(false); setDirty(true);
  };
  const picker = picking && (
    <ArticlePicker t={t} mode="line" onPick={addArticle} onClose={() => setPicking(false)} />
  );

  // Preview only, and net only. VAT depends on the customer — Kleinunternehmer,
  // §13b reverse charge, cross-border — and the client has no business
  // guessing at that, so the server's figures are shown once it has recomputed.
  const cut = useMemo(() => bottomDiscounts(lines), [lines]);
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

  const [, once] = useBusy();
  const run = (what, fn) => once(async () => {
    setBusy(what); setError('');
    try { await fn(); } catch (e) {
      // At the top of the page too, but the buttons are at its end.
      setError(showError(e, t('generic_error')));
    } finally { setBusy(''); }
  });

  const save = () => run('save', async () => {
    /* A line with a price and no words was left out of the saved quote, and
       its price with it, while the screen still showed both. */
    const bare = unnamedLine(lines);
    if (bare >= 0) {
      setEditing(bare); setMissing(bare);
      setError(showError(t('qf_need_desc')));
      focusFirstError();
      return;
    }
    const sent = lines;
    if (quote.status !== 'draft') {
      /* The customer has this version. Changes become the next one, a draft
         until it is sent, and this screen moves on to it. */
      const { data } = await api.post(`/api/quotes/${quoteId}/revise`, { lines: payload() });
      toast.success(t('quote_revised_ok', { v: data.version }));
      leave();
      navigate(`/quotes/${data.id}`, { replace: true });
      return;
    }
    const { data } = await api.put(`/api/quotes/${quoteId}/lines`, { lines: payload() });
    setQuote(data);
    // Typed on while it was saving: that stays, and stays unsaved.
    if (linesNow.current === sent) {
      const next = toLines(data.lines);
      if (next.length !== sent.length) setEditing(null);
      setLines(next); setDirty(false);
    }
  });

  /* Everything that takes the quote further, or copies or prints it, works on
     what the server has. With unsaved changes on the screen it would be the
     old price, and an accepted quote cannot be edited any more: save first. */
  const locked = unsaved ? t('rsq_save_first') : '';
  const go = (fn) => { if (locked) showError(locked); else fn(); };

  const act = (path, body) => run(path, async () => {
    await api.post(`/api/quotes/${quoteId}/${path}`, body || {});
    await load();
  });
  /* "Abgelehnt / verloren" asks why first (optional), then rejects. */
  const actOrAsk = (path, body) => go(() => (path === 'reject' ? setLosing(true) : act(path, body)));
  const lostDialog = losing && (
    <LostDialog q={quote} t={t} onClose={() => setLosing(false)}
                onSave={async (body) => {
                  // Errors stay in the dialog (LostDialog), not on the page under it.
                  setBusy('reject');
                  try {
                    await api.post(`/api/quotes/${quoteId}/reject`, body);
                  } catch (e) {
                    // Passed its date meanwhile: the editor shows it as abgelaufen.
                    if (e?.response?.status === 409) load();
                    return lostError(e?.response);
                  } finally {
                    setBusy('');
                  }
                  await load();
                  return true;
                }} />
  );

  /* Sending from the Akte, the list's path: with a customer link the sheet
     opens and its choice marks the quote sent (POST /send, which also moves
     a lead's job to "quoted"); a quote from before share links is sent
     directly. */
  const send = () => go(() => {
    if (quote.share_token) { setSending(true); return; }
    if (quote.status === 'draft') act('send');
  });

  // Angebot kopieren (calc_tool-17): a new draft with the same lines and
  // terms, on the same job.
  const duplicate = () => run('duplicate', async () => {
    const { data } = await api.post(`/api/quotes/${quoteId}/duplicate`, {});
    toast.success(t('quote_duplicated'));
    navigate(`/quotes/${data.id}`);
  });

  // A new tab rather than a download: the pro checks it on the phone before
  // it goes out (utils/openPdf).
  const openPdf = () => run('pdf', () => openQuotePdf(quoteId));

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
          {failed && ![403, 404, 422].includes(failed.response?.status)
            ? <LoadError error={failed} onRetry={load} className="!p-0 !border-0 !shadow-none !bg-transparent" />
            : (
              <>
                <AlertCircle size={26} className="text-red-warn mx-auto mb-2" />
                <p className="text-ink">{t('quote_not_found')}</p>
              </>
            )}
          <Link to={listHref()} state={{ back: true }} className="btn-secondary mt-4 inline-flex">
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

  const onDocError = (e) => setError(showError(e, t('generic_error')));
  const convertSheet = converting && (
    <ConvertSheet
      quote={quote}
      onClose={() => setConverting(false)}
      onDone={() => { setConverting(false); load(); }}
    />
  );

  const sendSheet = sending && (
    <SendQuoteSheet q={quote} t={t} onClose={() => setSending(false)}
                    onSend={(q) => { if (q.status === 'draft') act('send'); }} />
  );
  const docPanel = (
    <QuoteDocumentPanel key={quote.id} quote={quote} lineDiscount={cut.off} t={t} onSaved={setQuote} onError={onDocError} onDirty={setDocDirty} />
  );

  if (wide) {
    return (
      <>
        <EditorDesk
          t={t} quote={quote} lines={lines} sections={sections} job={job} profile={profile}
          editing={editing} setEditing={setEditing} setLine={setLine} addLine={addLine}
          addAlternative={addAlternative} removeLine={removeLine} fromCatalog={() => setPicking(true)}
          editable={editable} pending={pending} dirty={dirty} previewNet={previewNet}
          busy={busy} error={error} contractOffer={contractOffer}
          locked={locked} missing={missing}
          on={{
            save, act: actOrAsk, openPdf: () => go(openPdf), duplicate: () => go(duplicate), send,
            convert: () => go(() => setConverting(true)),
            contract: () => navigate(`/recurring?from_quote=${quoteId}`),
            append: () => navigate(`/estimate?into=${quoteId}&job=${quote.job_id}`),
          }}
          terms={<QuoteTerms quote={quote} t={t} onSaved={setQuote} onError={onDocError} />}
          docPanel={(
            <>
              {docPanel}
              <DocumentMailPanel kind="quote" id={quote.id} t={t} enabled={MAILABLE.includes(quote.status)} className="mt-3" />
            </>
          )} />
        {convertSheet}
        {lostDialog}
        {picker}
        {sendSheet}
      </>
    );
  }

  /* Once the job has its date or is under way, "Arbeit planen" is done and the
     job itself is the next stop. */
  const jobHref = won && quote.job_id ? `/projects/${quote.job_id}` : null;
  const planned = won && !!job && (!!job.scheduled_start || !['accepted', 'quoted', 'lead'].includes(job.status));
  const open = verdictOf(quote) === 'open';
  const lost = verdictOf(quote) === 'lost';
  const why = quote.status === 'rejected' ? say(t, lostSub(quote)) : '';
  const call = open && quote.status !== 'draft' ? telOf(quote.customer_phone) : null;
  const lockable = `disabled:opacity-50 ${locked ? 'opacity-50' : ''}`;

  return (
    <div className="min-h-screen bg-cream pb-28">
      <div className="max-w-3xl mx-auto px-4 pt-6">
        <Link to={listHref()} state={{ back: true }} className="tap-44 text-sm text-ink-muted hover:text-ink inline-flex items-center gap-1 mb-3">
          <ArrowLeft size={14} /> {t('quotes')}
        </Link>

        <div className="card-lg mb-4">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <span className="flex flex-wrap gap-1.5 mb-1.5">
                <Tag tone={tagOf(quote).tone} testid="quote-editor-tag">
                  {headTagParts(quote).map(([k, vars]) => t(k, vars)).join(' · ')}
                </Tag>
                {quote.has_tiers && TIER_KEY[quote.tier] && <Tag testid="quote-editor-tier">{t(TIER_KEY[quote.tier])}</Tag>}
              </span>
              <h1 className="font-headings font-bold text-ink text-xl leading-tight break-words">
                {quote.title || quote.job_title || t('quote')}
              </h1>
              {/* `job_number` too: a draft has no `quote_number` yet — it is
                  given one when it is sent (AN-…, migration 036) — and the
                  job number (A-…) is what ties the two together. */}
              <p className="text-sm text-ink-muted [overflow-wrap:anywhere]">
                {quote.quote_number ? `${quote.quote_number} · ` : ''}
                {quote.job_number && (jobHref
                  ? <><Link to={jobHref} className="text-teal underline font-semibold" data-testid="quote-editor-job">{quote.job_number}</Link> · </>
                  : `${quote.job_number} · `)}
                {[quote.customer_name, `v${quote.version || 1}`].filter(Boolean).join(' · ')}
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

          {why && (
            <p className="mt-3 rounded-[10px] bg-red-warn/[.08] px-3 py-2 text-[13.5px] text-ink [overflow-wrap:anywhere]"
               data-testid="quote-editor-lost">
              <b>{t('rsq_step_rejected')}:</b> {why}
            </p>
          )}

          <QuoteTerms quote={quote} t={t} onSaved={setQuote} onError={onDocError} />
          {docPanel}
          <DocumentMailPanel kind="quote" id={quote.id} t={t} enabled={MAILABLE.includes(quote.status)} className="mt-3" />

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
              {t(won ? 'quote_accepted_note' : lost ? 'qf_frozen_lost' : 'qf_frozen_old')}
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
                <span className="text-[12px] font-bold uppercase tracking-[.06em]
                                 text-ink-muted"
                      data-testid={sec.trade ? `quote-editor-titel-${sec.trade}` : undefined}>
                  {sec.label}
                </span>
                {/* The subtotal is why the grouping is worth having: "wie viel
                    davon ist Material" is a question with an answer now. */}
                <span className="text-[13px] font-bold text-ink tabular-nums"
                      data-testid={`quote-editor-subtotal-${sec.trade || sec.kind}`}>
                  {fmtEur(sec.rows.reduce((s, [l]) => s + (cut.of(l) ?? lineNet(l)), 0))}
                </span>
              </div>

              <div className="card !p-0 overflow-hidden">
                {sec.rows.map(([l, i], row) => {
                  const open = editable && editing === i;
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
                            {fmtQty(l.qty, l.unit, t)} × {fmtEur(l.unit_price)}
                            {Number(l.waste_factor) > 0
                              && ` · +${fmtPct(Number(l.waste_factor) * 100)} ${t('waste_short')}`}
                            {Number(l.discount_pct) > 0 && cut.of(l) == null
                              && (discountEur(l, lines) != null
                                ? ` · −${fmtEur(discountEur(l, lines))} ${t('est_discount')}`
                                : ` · −${fmtPct(l.discount_pct)}`)}
                          </div>
                          {l.alt_group && (
                            <div className="text-[12px] font-bold text-teal mt-0.5"
                                 data-testid={`quote-editor-alt-${i}`}>
                              {l.is_selected ? t('quote_line_alt_base') : t('quote_line_alt')}
                            </div>
                          )}
                          {l.contingent && (
                            <div className="text-[12px] font-bold text-amber-text mt-0.5"
                                 data-testid={`quote-editor-contingent-${i}`}>
                              {t('quote_line_contingent')}
                              <span className="block font-semibold text-ink-muted">
                                {t('quote_line_contingent_hint')}
                              </span>
                            </div>
                          )}
                          {l.is_optional && (
                            <div className="text-[12px] font-bold text-amber-text mt-0.5"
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
                          {!counts(l) ? `+ ${fmtEur(rawNet(l))}` : fmtEur(cut.of(l) ?? lineNet(l))}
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
                                  className={`tap-44 shrink-0 min-h-[38px] min-w-[38px] rounded-[10px]
                                              border text-teal flex items-center justify-center
                                              ${open ? 'bg-teal/[.16] border-teal/45'
                                                     : 'bg-teal/[.07] border-teal/25'}`}>
                            <Pencil size={15} aria-hidden="true" />
                          </button>
                        )}
                      </div>

                      {open && (
                        <LineFields l={l} i={i} t={t} setLine={setLine} addAlternative={addAlternative}
                                    removeLine={removeLine} canRemove={lines.length > 1} missing={missing === i}
                                    regie={quote.pricing_mode === 'regie'} />
                      )}
                    </div>
                  );
                })}

                {editable && (
                  <button type="button"
                          data-testid={`quote-editor-add-${sec.trade || sec.kind}`}
                          onClick={() => addLine(sec.kind, sec.trade)}
                          className="w-full min-h-[44px] text-[13px] font-bold text-teal
                                     border-t border-sm-border flex items-center
                                     justify-center gap-1.5">
                    <Plus size={14} />{t('add_line')}
                  </button>
                )}
              </div>
            </div>
          ))}

          {editable && (
            <button type="button" onClick={() => setPicking(true)} data-testid="quote-editor-catalog"
                    className={`${CHIP} ${CHIP_PLAIN} mt-3 min-h-[42px]`}>
              <BookOpen size={15} aria-hidden="true" />{t('b5da_from_catalog')}
            </button>
          )}

          {/* There is deliberately nothing here for a kind the quote has no
              section for. Four "+ Anfahrt / + Sonstiges" chips sat under every
              document for the sake of the rare quote that needs a kind it does
              not already have, and they were noise on all the others. The
              consequence, stated because it is a real one: a quote written with
              only labour gains a material line here only from a catalogue (the
              button above). Any other such line means calculating the position, which is where the
              lines come from in the first place. */}
        </div>

        {/* The calculator's Nachlass, one amount as on the PDF. */}
        {cut.off > 0 && (
          <div className="card mt-4 flex items-center justify-between text-sm">
            <span className="text-ink-muted">
              {cut.pct ? t('quote_doc_discount').replace('{pct}', fmtQty(cut.pct)) : t('disc_line')}
            </span>
            <span className="font-bold text-amber-text" data-testid="quote-editor-cut">−{fmtEur(cut.off)}</span>
          </div>
        )}

        {/* A document discount was invisible on this screen: it is set when
            the quote is created and there is no field for it anywhere, so a
            pro could neither see it nor remove it, while the customer's copy
            was reduced by it. Shown here at least — an editable field needs
            an endpoint that does not exist yet. */}
        {Number(quote.discount_pct || 0) > 0 && (
          <div className="card mt-4 flex items-center justify-between text-sm">
            <span className="text-ink-muted">
              {t('quote_doc_discount').replace('{pct}', fmtQty(quote.discount_pct))}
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
        {locked && (
          <p className="mt-4 text-[13px] font-semibold text-amber-text flex items-start gap-1.5" data-testid="quote-editor-locked">
            <AlertCircle size={15} className="mt-0.5 shrink-0" aria-hidden="true" />{locked}
          </p>
        )}
        <div className={`flex flex-wrap gap-2 ${locked ? 'mt-2' : 'mt-4'}`}>
          {/* The next step, as on the desk (QuoteNext): a draft is sent, a sent
              one followed up, a lost one opened again, a won one is its job. */}
          {quote.status === 'draft' && (
            <button type="button" className={`${CHIP} ${CHIP_MAIN} ${lockable}`} disabled={!!busy} onClick={send}
                    data-testid="quote-editor-send">
              <Send size={14} />{t('quote_row_send')}
            </button>
          )}
          {planned && jobHref && (
            <Link to={jobHref} className={`${CHIP} ${CHIP_MAIN}`} data-testid="quote-editor-to-job">
              <Briefcase size={14} />{t('rsq_nx_to_job')}
            </Link>
          )}
          {/* Accepting and planning are one decision — the sheet asks whether
              it is a job or a project and books it — so this is the one chip
              that is filled, wherever a quote can still be won, and the way to
              schedule one that already was. */}
          {['draft', 'sent', 'viewed', 'negotiating', 'accepted'].includes(quote.status) && (
            <button type="button"
                    className={`${CHIP} ${quote.status === 'draft' || planned ? CHIP_PLAIN : CHIP_MAIN} ${lockable}`}
                    disabled={!!busy} onClick={() => go(() => setConverting(true))}
                    data-testid="quote-editor-convert">
              {quote.status === 'accepted' ? <CalendarPlus size={14} /> : <Check size={14} />}
              {quote.status === 'accepted' ? t('conv_cta_plain') : t('conv_cta_accept')}
            </button>
          )}
          {!planned && jobHref && (
            <Link to={jobHref} className={`${CHIP} ${CHIP_PLAIN}`} data-testid="quote-editor-to-job">
              <Briefcase size={14} />{t('rsq_nx_to_job')}
            </Link>
          )}
          {jobHref && (
            <Link to={`${jobHref}?tab=billing`} className={`${CHIP} ${CHIP_PLAIN}`} data-testid="quote-editor-co">
              <Plus size={14} />{t('rsq_change_orders_open')}
            </Link>
          )}
          {open && quote.status !== 'draft' && quote.share_token && (
            <button type="button" className={`${CHIP} ${CHIP_PLAIN} ${lockable}`} disabled={!!busy} onClick={send}
                    data-testid="quote-editor-remind">
              <Send size={14} />{t('rsq_nx_remind')}
            </button>
          )}
          {call && (
            <a href={call} className={`${CHIP} ${CHIP_PLAIN}`} data-testid="quote-editor-call">
              <Phone size={14} />{t('rsq_nx_call')}
            </a>
          )}
          {lost && (
            <button type="button" className={`${CHIP} ${CHIP_MAIN}`} disabled={!!busy} onClick={() => act('reopen')}
                    data-testid="quote-editor-reopen">
              <RotateCcw size={14} />{t('rsq_nx_reopen')}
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
                    disabled={!!busy || unsaved} data-testid="quote-editor-append"
                    title={unsaved ? t('quote_append_save_first') : undefined}
                    onClick={() => navigate(`/estimate?into=${quoteId}&job=${quote.job_id}`)}>
              <Calculator size={14} />{t('quote_append')}
            </button>
          )}
          {/* Angebot kopieren (calc_tool-17): a new draft with the same
              lines and terms, on the same job. */}
          <button type="button" className={`${CHIP} ${CHIP_PLAIN} ${lockable}`}
                  disabled={!!busy} data-testid="quote-editor-duplicate"
                  onClick={() => go(duplicate)}>
            <Copy size={14} />{t('quote_duplicate')}
          </button>
          {['draft', 'sent', 'viewed', 'negotiating'].includes(quote.status) && (
            <>
              <button type="button" className={`${CHIP} ${CHIP_PLAIN} ${lockable}`}
                      disabled={!!busy} onClick={() => actOrAsk('accept')} data-testid="quote-editor-accept">
                <Check size={14} />{t('mark_accepted')}
              </button>
              <button type="button" className={`${CHIP} ${CHIP_PLAIN} ${lockable}`}
                      disabled={!!busy} onClick={() => actOrAsk('reject')}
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
      <div ref={dock} className="sticky bottom-[var(--tabbar-h,72px)] md:bottom-0 z-30"
           data-testid="quote-editor-bar">
        <div className="max-w-3xl mx-auto px-4">
          <div className="flex items-center justify-between gap-3 rounded-t-[16px]
                          border border-b-0 border-sm-border bg-paper px-3 min-[380px]:px-4 py-2.5
                          shadow-[0_-3px_14px_rgba(26,58,82,.09)]">
            <div className="shrink-0">
              <p className="text-[12px] font-bold text-ink-muted whitespace-nowrap">
                {t('net_preview')}
              </p>
              <p className="font-headings text-[19px] font-extrabold text-ink tabular-nums whitespace-nowrap"
                 data-testid="quote-editor-net">
                {fmtEur(dirty ? previewNet : quote.net_total)}
              </p>
            </div>
            <div className="flex items-center gap-2 min-w-0">
              <button type="button" onClick={() => go(openPdf)} disabled={!!busy}
                      data-testid="quote-editor-pdf" aria-label={t('quote_pdf')}
                      className="tap-44 shrink-0 min-h-[42px] min-w-[42px] justify-center px-3 rounded-xl border border-sm-border
                                 bg-paper text-[13px] font-bold text-ink flex items-center gap-1.5">
                {busy === 'pdf' ? <Loader2 size={14} className="animate-spin" />
                                : <FileDown size={16} />}
                {/* Beside "Speichern" the total needs the room more. */}
                <span className={editable ? 'hidden min-[430px]:inline' : ''}>{t('quote_pdf')}</span>
              </button>
              {editable && (
                /* Amber, and only here. This is the one action on the screen
                   that is genuinely urgent — unsaved edits are lost edits —
                   and it greys out the moment there is nothing to save. */
                <button type="button" onClick={save} disabled={!!busy || !dirty}
                        data-testid="quote-editor-save"
                        className="tap-44 min-h-[42px] px-3.5 min-[380px]:px-4 rounded-xl bg-amber text-on-amber
                                   text-[13px] font-bold flex items-center gap-1.5
                                   disabled:opacity-45">
                  {busy === 'save' ? <Loader2 size={14} className="animate-spin" />
                                   : <Save size={14} />}
                  {quote.status === 'draft' ? t('save') : (
                    <>
                      <span className="sm:hidden whitespace-nowrap">{t('qf_new_version')}</span>
                      <span className="hidden sm:inline">{t('quote_save_revision')}</span>
                    </>
                  )}
                </button>
              )}
            </div>
          </div>
        </div>
      </div>

      {convertSheet}
      {lostDialog}
      {picker}
      {sendSheet}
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
  const until = quote.valid_until ? String(quote.valid_until).slice(0, 10) : '';
  // Typed by hand the date passes through year 2 and "nothing": only a whole
  // date still ahead is saved at once, anything else when the field is left.
  const [day, setDay] = useState(until);
  useEffect(() => { setDay(until); }, [until]);
  const patch = async (body) => {
    setSaving(true);
    try {
      const { data } = await api.patch(`/api/quotes/${quote.id}`, body);
      onSaved(data);
    } catch (e) { setDay(until); onError(e); } finally { setSaving(false); }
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
  const d = new Date();
  const today = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  return (
    <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-[13px]" data-testid="quote-terms">
      <label className="flex items-center gap-2 min-h-[44px] lg:min-h-0">
        <span className="text-ink-muted">{t('valid_until')}</span>
        <input type="date" className="input !h-9 !py-1 !w-auto" min={today}
               value={day}
               disabled={saving}
               onChange={(e) => {
                 setDay(e.target.value);
                 if (e.target.value >= today) patch({ valid_until: e.target.value });
               }}
               onBlur={(e) => {
                 if (e.target.validity.badInput) { setDay(until); return; }
                 if (e.target.value !== until) patch({ valid_until: e.target.value || null });
               }}
               data-testid="quote-valid-until" />
      </label>
      <label className="flex items-center gap-2 cursor-pointer min-h-[44px] lg:min-h-0">
        <input type="checkbox" className="h-5 w-5 lg:h-4 lg:w-4 accent-teal" disabled={saving}
               checked={!!quote.subject_to_site_visit}
               onChange={(e) => patch({ subject_to_site_visit: e.target.checked })}
               data-testid="quote-site-visit" />
        <span className="text-ink">{t('cp_q_nonbinding')}</span>
      </label>
      {/* Verbindlicher Kostenvoranschlag or not (migration 080). Locked to
          unverbindlich while the site-visit reservation is on. */}
      <div role="radiogroup" aria-label={t('est_kva_label')}
           className="flex flex-wrap items-center gap-x-1.5 gap-y-1 min-h-[44px] lg:min-h-0" data-testid="quote-kva">
        <span className="text-ink-muted">{t('est_kva_label')}</span>
        {[[false, 'est_kva_nonbinding'], [true, 'est_kva_binding']].map(([v, k]) => (
          <button key={k} type="button" role="radio"
                  aria-checked={quote.kva_binding === v}
                  disabled={saving || (v && !!quote.subject_to_site_visit)}
                  onClick={() => patch({ kva_binding: v })}
                  data-testid={`quote-kva-${v ? 'binding' : 'nonbinding'}`}
                  className={`tap-44 rounded-full border px-2.5 py-1 text-[12px] font-bold
                              disabled:opacity-50
                              ${quote.kva_binding === v ? 'border-navy bg-navy/[.08] text-ink'
                                                        : 'border-sm-border text-ink-muted'}`}>
            {t(k)}
          </button>
        ))}
      </div>
      {kva && (
        <p className="basis-full text-[12px] text-ink-soft" data-testid="quote-kva-clause">
          <b>{kva.label}:</b> {kva.text}
        </p>
      )}
    </div>
  );
}
