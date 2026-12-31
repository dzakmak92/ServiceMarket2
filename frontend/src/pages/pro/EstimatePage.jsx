import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, Navigate, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import api from '../../api/client';
import { useLang } from '../../contexts/LangContext';
import useIsBoss from '../../hooks/useIsBoss';
import PlanUsage from '../../components/plan/PlanUsage';
import NumberField from '../../components/NumberField';
import EstimateCards from './EstimateCards';
import GroupDial from '../../components/pro/GroupDial';
import DialSwipe from '../../components/pro/DialSwipe';
import TradeRow from '../../components/pro/TradeRow';
import InviteTradeWait from '../../components/pro/InviteTradeWait';
import CustomerPicker from '../../components/pro/CustomerPicker';
import AiQuoteButton from '../../components/pro/aiquote/AiQuoteButton';
import { aiOpen } from '../../components/pro/aiquote/aiQuoteLogic';
import FolierungPanel, { DIAL as FOL_DIAL } from '../../folierung/FolierungPanel';
import SuccessCheck from '../../components/motion/SuccessCheck';
import { getDraft, saveDraft, removeDraft, newDraftId, currentDraftId, setCurrentDraft,
         clearCurrentDraft, connectDraftServer, syncDrafts } from '../../utils/calcDrafts';
import { scopedKey } from '../../utils/userScope';
import { toast } from 'sonner';
import { notifyDraftSaved } from '../../utils/draftToast';
import { SURFACES as FOL_SURFACES } from '../../folierung/catalog';
import { fmtEur0 as fmtEur, fmtEur as fmtEur2, fmtNum as fmtNumRaw } from '../../utils/money';

import {
  Loader2, AlertTriangle, ArrowLeft, TrendingUp,
  RefreshCw, Coins, Pencil, RotateCcw, Check, Search, X, Package, History, Plus, Lock, UserRound,
} from 'lucide-react';
import { searchJobs, jobOfInst, cleanLabel } from './estimateCardLogic';
import { anfDraftId, anfrageDraft, canPrefill, priceState, grossRange } from './anfragen/anfragenLogic';
import { rangeText } from './anfragen/format';
import { useWide, Tag, Btn, TINT } from './arbeit/ui';
import KalkOverview from './kalk/KalkOverview';
import { StepStrip } from './kalk/ui';
import { customerName } from './kalk/kalkLogic';
import OwnerLink from '../../components/OwnerLink';

/* The estimator writes hours and square metres with one decimal;
   money.js defaults to none. */
const fmtNum = (v, d = 1) => fmtNumRaw(v, d);

const FOL_KEY = 'folierung';

/* "Zuletzt verwendet" (Wave E P01, calc_tool-16): the templates of the last
   quotes this browser made, newest first, per account. */
const RECENT_KEY = 'sm_est_recent_v1';
const RECENT_MAX = 8;
function readRecent() {
  const key = scopedKey(RECENT_KEY);
  if (!key) return [];
  try {
    const v = JSON.parse(localStorage.getItem(key) || '[]');
    return Array.isArray(v) ? v.filter((k) => typeof k === 'string') : [];
  } catch { return []; }
}
function rememberRecent(jobKeys) {
  const key = scopedKey(RECENT_KEY);
  if (!key) return;
  const fresh = [...new Set((jobKeys || []).filter(Boolean))];
  const next = [...fresh, ...readRecent().filter((k) => !fresh.includes(k))].slice(0, RECENT_MAX);
  try { localStorage.setItem(key, JSON.stringify(next)); } catch { /* privat oder voll */ }
}

/* Desktop (≥ 1024 px) at a bare `/estimate`: the list of calculations
   (design screen 05). Any query — ?job=, ?customer=, ?into=, ?draft= … —
   and every phone still go through the calculator's doorway below, as
   before. Two components, so the calculator mounts fresh (and reads its
   URL afresh) when a calculation is opened from the list. */
export default function EstimatePage() {
  const wide = useWide();
  const { trade = '' } = useParams();
  const { search } = useLocation();
  if (wide && !trade && !search) return <KalkOverview />;
  return <EstimateWorkspace wide={wide} />;
}

function EstimateWorkspace({ wide }) {
  const { t, lang } = useLang();
  // Entered from a job or from the quote form, the target is already known.
  // Making the pro pick it again from a list they just came from is the kind
  // of small friction that stops a tool being used on site.
  const [params, setParams] = useSearchParams();
  const [meta, setMeta] = useState(null);
  const folAllowed = !!meta?.enabled_trades?.includes(FOL_KEY);
  const [jobs, setJobs] = useState([]);
  // The trade lives in the URL, not in component state: `/estimate/maler` is
  // Maler's templates. That makes every trade a real address — the back button
  // works, the page can be shared, and a reload does not throw the pro back to
  // the start. `/estimate` itself is now only a doorway; see the redirect
  // below.
  const navigate = useNavigate();
  const { trade = '' } = useParams();
  /* Folierung ist ein Gewerk auf dieser Seite, aber kein Katalog-Gewerk des
     Servers: es hat seinen eigenen Rechner (src/folierung) und erscheint nur
     für freigeschaltete Profile als achte Karte, also zweite Reihe 4 + 4. */
  /* Which calculators this pro may use is set by the admin (per
     Gewerbeschein) and arrives with the catalogue: `meta.trades` holds only
     the enabled catalogue trades, `meta.enabled_trades` also says whether
     Folierung is on. */
  const folRef = useRef(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  /* How this trade's templates are chunked, from the API. Null for a search
     and for the seventeen trades small enough to read as a flat list. */
  const [sections, setSections] = useState(null);

  /* Which group the dial has open. Null means "the first one" and is resolved
     against `sections` at render, because the trade can change under this
     state and a key from the previous trade would open nothing. */
  const [group, setGroup] = useState(null);

  /* `/estimate` is a doorway, not a screen.
     
     It used to be a grid of seven cards under "Kalkulation · Wofür rechnen
     Sie?" — a whole screen whose only job was to get you to the next one. The
     seven trades are now a row on the working screen, so there is nothing left
     for this address to show and it forwards to a trade instead.

     `replace: true` matters: without it, going back from `/estimate/maler`
     lands on `/estimate`, which forwards straight to `/estimate/maler` again,
     and the back button never escapes the estimator.

     Which trade: the last one used on this device, because a tiler opens this
     to price tiling. Falling back to the first offered rather than to a
     hardcoded `maler`, so hiding a trade on the server cannot send anybody to
     an address with nothing at it. */
  useEffect(() => {
    if (!meta) return;
    /* The first trade chosen at onboarding, not whichever the catalogue
       lists first (E22, eng-12): an Elektriker used to land on Maler. */
    const first = meta.chosen_trades?.find((k) => meta.trades?.some((x) => x.key === k))
      || meta.trades?.[0]?.key || (folAllowed ? FOL_KEY : null);
    /* A trade switched off by the admin (or typed into the address bar) goes
       to the first one that is on, rather than to a 403. */
    if (trade) {
      const ok = meta.trades?.some((x) => x.key === trade) || (trade === FOL_KEY && folAllowed);
      if (!ok && first) navigate(`/estimate/${first}${window.location.search}`, { replace: true });
      return;
    }
    if (!first) return;
    const last = localStorage.getItem('est_trade');
    const known = meta.trades.some((x) => x.key === last) || (last === FOL_KEY && folAllowed);
    /* Keep the query. /estimate?customer=… is how the contacts page hands a
       customer over, and this redirect ran before anything read it — the
       customer was chosen, then dropped on the way to the trade. */
    const qs = window.location.search;
    navigate(`/estimate/${known ? last : first}${qs}`, { replace: true });
  }, [trade, meta, navigate, folAllowed]);

  useEffect(() => {
    if (trade) localStorage.setItem('est_trade', trade);
  }, [trade]);


  const [targetJob] = useState(params.get('job') || '');
  /* "Kalkulieren" on an enquiry (Anfragen inbox): /estimate?job=<id>&from=
     anfrage. The enquiry's estimate (Leistung and the estimator's answers,
     GET /api/jobs/{id}/inquiry) opens as a draft through the same restore
     path as any other calculation (`?draft=`, utils/calcDrafts), attached to
     the enquiry's job and so to its customer. Until that is read the cards
     wait, so no other open calculation is shown or tied to this job. */
  const [fromAnfrage] = useState(params.get('from') === 'anfrage' && !!params.get('job'));
  const [anfrageReady, setAnfrageReady] = useState(!fromAnfrage);
  const [anfrage, setAnfrage] = useState(null);
  const [anfLive, setAnfLive] = useState(null);
  const anfKeyRef = useRef(null);
  /* Wave E P02. `?into={quoteId}`: "Aus Kalkulation hinzufügen", the
     positions go onto that draft (calc_tool-17). `?nachtrag=1` with `?job=`:
     a priced Nachtrag on that job (calc_tool-13); "auf derselben Baustelle"
     leaves out the setup, the Mindesteinsatz and the Notdienst-Anfahrt. */
  const [intoQuote] = useState(params.get('into') || '');
  const [nachtrag] = useState(params.get('nachtrag') === '1' && !!params.get('job'));
  const [sameSite, setSameSite] = useState(true);
  /* Arrived from the contacts page with somebody chosen. It is what the quote
     is for, and it is also what settles the tax: `quotes_repo.create` resolves
     the treatment from the customer, which is why the card feet say the rate
     is provisional until there is one. */
  const [customer, setCustomer] = useState(null);
  const customerId = customer?.id || params.get('customer') || '';
  /* The sheet, and what to do once somebody is chosen: a quote waiting on
     the answer, or nothing (just choosing). */
  const [picker, setPicker] = useState(null);

  /* Who the quote is for. The `?customer=` hand-over from the contacts page
     carries only an id, and a job picked as the target may already have its
     customer — either way the bar should show a name, not nothing. */
  const urlCustomer = params.get('customer') || '';
  useEffect(() => {
    let live = true;
    (async () => {
      try {
        let id = urlCustomer;
        const fromJob = !id && !!targetJob;
        if (fromJob) {
          const { data: j } = await api.get(`/api/jobs/${targetJob}`);
          id = j?.customer_id || '';
        }
        if (!id) {
          /* A customer taken over from the previously targeted job is that
             job's, not the pro's choice: kept, the quote would hand them
             this job as well. One the pro picked stays. */
          if (live) setCustomer((cur) => (cur?.fromJob ? null : cur));
          return;
        }
        const { data: c } = await api.get(`/api/customers/${id}`);
        if (live && c?.id) setCustomer(fromJob ? { ...c, fromJob: true } : c);
      } catch { /* the bar then offers to choose */ }
    })();
    return () => { live = false; };
  }, [urlCustomer, targetJob]);
  const [creating, setCreating] = useState(false);
  const [notice, setNotice] = useState('');
  const [createdQuote, setCreatedQuote] = useState(false);
  // The quote that was just made, for the dialog that says so. Null until one
  // exists, which is also what closes the dialog.
  const [created, setCreated] = useState(null);
  /* What is currently ticked in the card picker, reported up from it, and
     whether we are asking about it on the way out. The picker owns the ticks
     and this page owns the back button, so leaving with work on the table can
     only be caught if the two know about each other. */
  const [selection, setSelection] = useState({ positions: [], total: 0, unpriced: 0 });
  /* Entwürfe (utils/calcDrafts): Die Auswahl wird nach jeder Änderung als
     Entwurf gesichert und liegt unter Angebote › Entwürfe. Beim Verlassen
     kommt nur ein Hinweis, kein Dialog mehr. `?draft={id}` öffnet einen. */
  const draftParam = params.get('draft');
  /* Not only `?draft=`: coming back to /estimate/{trade} — reload, back, a
     look at another screen — reopens the calculation that is open for that
     trade (ph-08). Read once per trade (and per discard), not on every
     render: the pointer is written as soon as the work is saved, and
     following it live would remount the cards under the pro's thumb. */
  const [discarded, setDiscarded] = useState(0);
  /* Wave E P01 (calc_tool-18): the drafts are on the server too. A draft
     opened by its address (`?draft=`) on a device that has not seen it yet
     is there once the first sync is in. */
  const [draftsSynced, setDraftsSynced] = useState(0);
  /* Wave E P01 (calc_tool-02): one calculation for every trade. The draft
     no longer belongs to the trade it was started in, and changing trade is
     a filter, not a new calculation: neither the draft nor the cards change
     when the trade does. */
  /* From an enquiry, only the enquiry's own draft is restored: an enquiry
     typed in by hand starts with empty cards rather than with whatever
     other calculation happened to be open. */
  const restoredDraft = useMemo(() => {
    const d = getDraft(draftParam) || (fromAnfrage ? null : getDraft(currentDraftId()));
    return d?.kind === 'estimate' ? d : null;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [draftParam, discarded, draftsSynced]);
  const estDraftId = useRef(null);
  const pickedRef = useRef({});
  const metaRef = useRef({});
  const reported = useRef(false);
  const selRef = useRef(selection);
  /* Set during render, not in an effect: the cards report their first
     selection from their own effects, which run before this page's, and a
     draft id set afterwards made every reopened draft save itself a second
     time under a new id. */
  const restoreToken = `${restoredDraft?.id || ''}|${discarded}`;
  const tokenRef = useRef(null);
  if (tokenRef.current !== restoreToken) {
    tokenRef.current = restoreToken;
    estDraftId.current = restoredDraft?.id || null;
    reported.current = false;
  }
  const [restoredShown, setRestoredShown] = useState(null);
  useEffect(() => { setRestoredShown(restoredDraft?.id || null); }, [restoredDraft]);
  const restoredRef = useRef(restoredDraft);
  restoredRef.current = restoredDraft;
  useEffect(() => {
    connectDraftServer(api);
    let live = true;
    syncDrafts().then((answered) => {
      /* Only into an empty calculator: cards being worked on are not
         remounted under the pro's thumb by a sync that comes in late. */
      if (!live || !answered || restoredRef.current) return;
      if (Object.keys(pickedRef.current || {}).length) return;
      if (getDraft(draftParam) || currentDraftId()) setDraftsSynced((n) => n + 1);
    });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  /* A price that changed between the screen and the document (409 from the
     server): said at the button, with both figures. */
  const [priceNotice, setPriceNotice] = useState('');
  const [reprice, setReprice] = useState(0);
  const custRef = useRef(customer);
  custRef.current = customer;
  /* The customer comes back with the calculation, unless the address names
     one (a hand-over from the contacts page or a job). */
  useEffect(() => {
    const c = restoredDraft?.payload?.customer;
    if (c?.id && !params.get('customer') && !params.get('job')) setCustomer(c);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [restoredDraft]);
  const [accuracy, setAccuracy] = useState(null);
  const [showAccuracy, setShowAccuracy] = useState(false);
  const [calibrating, setCalibrating] = useState(false);
  // The rate card and the tier comparison: both endpoints existed, were
  // tested, and had no caller anywhere in the frontend.
  const [rates, setRates] = useState(null);
  const [showRates, setShowRates] = useState(false);

  useEffect(() => {
    let live = true;
    (async () => {
      try {
        /* `lang` on both. Neither call sent it, so the trade tiles and every
           template row came back German whatever the interface was set to —
           an English page with a German list on it. */
        const [{ data: m }, { data: j }] = await Promise.all([
          api.get('/api/estimate/catalogue', { params: { lang } }),
          api.get('/api/estimate/jobs', { params: { lang } }),
        ]);
        if (!live) return;
        setMeta(m);
        setJobs(j.jobs || []);
        // Not awaited with the rest: the picker must not wait on a panel that
        // is empty until the business has finished a few jobs.
        api.get('/api/estimate/accuracy')
          .then(({ data }) => { if (live) setAccuracy(data); })
          .catch(() => {});
        api.get('/api/profile/pro/rates')
          .then(({ data }) => { if (live) setRates(data.rates || []); })
          .catch(() => { if (live) setRates([]); });
      } catch (e) {
        if (live) setError(e?.response?.data?.detail || t('est_err_catalogue'));
      } finally {
        if (live) setLoading(false);
      }
    })();
    return () => { live = false; };
    /* `lang` is in the deps and `t` is not. Switching language has to refetch,
       because the trade names and the template titles are server strings; the
       error text in the catch is resolved when it fires and needs no reload. */
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lang]);

  /* The enquiry behind ?job= (Kalkulieren in the inbox, or its draft
     reopened later): read once the catalogue is in, so its job can be
     looked up. A first visit turns the enquiry's estimate into its draft
     and moves to that trade with `?draft=`; the banner above the cards says
     where the figures came from. */
  useEffect(() => {
    if (!targetJob || loading) return undefined;
    const anfId = anfDraftId(targetJob);
    if (!fromAnfrage && draftParam !== anfId) return undefined;
    let live = true;
    const done = (next) => {
      if (!live) return;
      if (next) navigate(next, { replace: true });
      setAnfrageReady(true);
    };
    api.get(`/api/jobs/${targetJob}/inquiry`).then(({ data }) => {
      if (!live) return;
      const est = data?.estimate;
      const job = canPrefill(est) ? jobs.find((j) => j.key === est.job_key) : null;
      anfKeyRef.current = job ? `${job.key}#1` : null;
      setAnfrage({
        id: data.id, number: data.job_number,
        name: data.contact?.name || data.customer?.name || '',
        price: priceState(est), status: data.status,
        notOffered: canPrefill(est) && !job,
      });
      if (!fromAnfrage) { done(null); return; }
      const q = new URLSearchParams(window.location.search);
      q.delete('from');
      if (job) {
        /* Kept if the pro has worked on it since: a second Kalkulieren
           reopens that calculation instead of resetting it. */
        if (!getDraft(anfId)) {
          const tradeLabel = meta?.trades?.find((x) => x.key === job.trade)?.label;
          const d = anfrageDraft({ jobId: targetJob, jobNumber: data.job_number, estimate: est,
                                   trade: job.trade, tradeLabel });
          if (d) saveDraft(d);
        }
        q.set('draft', anfId);
        done(`/estimate/${job.trade}?${q}`);
      } else {
        done(`${window.location.pathname}${q.toString() ? `?${q}` : ''}`);
      }
    }).catch(() => {
      /* Not readable (gone, another business's id): the calculator opens
         as it would with ?job= alone, empty. */
      const q = new URLSearchParams(window.location.search);
      q.delete('from');
      done(fromAnfrage ? `${window.location.pathname}${q.toString() ? `?${q}` : ''}` : null);
    });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [targetJob, loading]);

  /* The section layout comes from the server, which is where the mapping
     lives — the catalogue's own `group` cannot do this: all 19 Maler
     templates share the group "Maler & Tapezierer".

     Cached per trade and per language, and the other six prefetched once the
     first one has arrived. Seven small responses bought once means switching
     trade redraws from memory instead of waiting on a round trip, which is
     the difference between the ring changing and the ring disappearing and
     coming back. */
  /* The cache holds promises, not values. A value would need a second
     "in flight" set to stop the prefetch and a switch racing each other into
     two requests; a promise is both the claim and the result. An already
     resolved one settles in a microtask, before the browser paints, so a
     cached trade draws in the same frame as the tap. */
  const secCache = useRef({});
  const [sectionsFor, setSectionsFor] = useState(null);
  const loadSections = useCallback((key, tradeKey) => {
    if (!(key in secCache.current)) {
      secCache.current[key] = api
        .get('/api/estimate/jobs', { params: { trade: tradeKey, lang } })
        .then(({ data }) => data.sections || null)
        .catch(() => { delete secCache.current[key]; return null; });
    }
    return secCache.current[key];
  }, [lang]);

  useEffect(() => {
    if (!trade) { setSections(null); setSectionsFor(null); return undefined; }
    let live = true;
    loadSections(`${trade}|${lang}`, trade).then((secs) => {
      /* `sectionsFor` is what stops a stale layout being drawn against new
         jobs. Maler's six groups filtered by Fliesen's job keys come to zero
         wedges, which is the ring vanishing for one frame — the thing this
         whole arrangement exists to prevent. */
      if (live) { setSections(secs); setSectionsFor(trade); }
    });
    return () => { live = false; };
    /* `lang` is read in the request and so it belongs here. It was left out
       when the language was added to this call, which made the lint rule warn
       — and a warning is a build failure on Vercel, where CI is set. Every
       deploy from that commit onward failed, so the site kept serving the last
       build that happened to be clean. Refetching on a language change is
       cheap and this list is small; the alternative, dropping `lang` from the
       request, would mean reasoning about which fields of the response are
       language-dependent every time somebody reads a new one from it.
       `loadSections` is memoised on `lang`, so listing it changes nothing at
       runtime and keeps the rule quiet — which matters, because a warning is
       a build failure on Vercel and this is the exact effect that caused the
       last one. */
  }, [trade, lang, loadSections]);

  /* The other six, quietly, so the first switch is as instant as the second.
     Fired only after the current trade's own layout is in, so it never
     competes with the request the screen is actually waiting on. */
  const [secsBy, setSecsBy] = useState({});
  useEffect(() => {
    if (!sectionsFor || !meta?.trades?.length) return undefined;
    let live = true;
    for (const tr of meta.trades) {
      /* The same promise the open trade waited on: already resolved for it,
         one request each for the rest, and nothing is fetched twice. */
      loadSections(`${tr.key}|${lang}`, tr.key).then((secs) => {
        if (live) setSecsBy((m) => (m[tr.key] === secs ? m : { ...m, [tr.key]: secs }));
      });
    }
    return () => { live = false; };
  }, [sectionsFor, meta, lang, loadSections]);

  /* Maler's "fassade" is not a group Fliesen has, so the open group cannot
     survive a change of trade — it would open an empty dial. */
  useEffect(() => { setGroup(null); }, [trade]);

  const visible = useMemo(() => {
    if (!trade) return [];
    return jobs.filter((j) => j.trade === trade);
  }, [jobs, trade]);

  /* The picker's search (Wave D words, cov-12). The customer's words find the
     template — "Wasserhahn tropft", "E-Check", "Sicherungskasten" — through
     the aliases /api/estimate/jobs sends with every row, umlauts and accents
     folded. It searches every trade at once: a match here is listed on the
     cards, a match in another trade is a row that goes there, and the query
     stays so the template is waiting when you arrive. `null` is no search. */
  const [searchOpen, setSearchOpen] = useState(false);
  /* Desktop catalogue: the trades behind "Weitere Gewerke" shown. */
  const [moreOpen, setMoreOpen] = useState(false);
  const [query, setQuery] = useState('');
  const found = useMemo(() => (query.trim() ? searchJobs(jobs, query) : null), [jobs, query]);
  const foundHere = useMemo(
    () => (found ? found.filter((j) => j.trade === trade).map((j) => j.key) : null),
    [found, trade],
  );
  const foundElsewhere = useMemo(
    () => (found ? found.filter((j) => j.trade !== trade).slice(0, 8) : []),
    [found, trade],
  );
  const closeSearch = () => { setQuery(''); setSearchOpen(false); };
  /* Wave E P01 (calc_tool-02): one calculation spans the trades, so a hit
     in another trade is a card here, ticked like any other, rather than a
     row that leaves for that trade. This trade's matches first. */
  const foundCards = useMemo(
    () => (foundHere ? [...foundHere, ...foundElsewhere.map((j) => j.key)] : null),
    [foundHere, foundElsewhere],
  );
  const tradeLabels = useMemo(
    () => Object.fromEntries((meta?.trades || []).map((x) => [x.key, x.label])),
    [meta],
  );

  /* Positions handed to the cards from outside them: a saved package, a
     recently used template (calc_tool-16). A fresh token each time. */
  const [addRequest, setAddRequest] = useState(null);
  const addPositions = (positions, open = false) => {
    const known = new Set(jobs.map((j) => j.key));
    const list = (positions || []).filter((p) => p?.job_key && known.has(p.job_key));
    if (list.length) setAddRequest({ token: `${Date.now()}_${Math.random()}`, positions: list, open });
    return list.length;
  };

  /* The dial's wedges, and which one is open.
   *
   * A search turns the dial off rather than filtering it: typing "fassade"
   * should find the template wherever it lives, and a dial that narrowed to
   * one wedge while the list narrowed underneath it would be saying the same
   * thing twice. Nine of the twenty-two trades have no sections at all and
   * get no dial, which is the existing flat list unchanged.
   *
   * `count` is the number of rows the wedge opens, cross-listings included —
   * the same rows the list below will show. It is deliberately not the
   * trade's distinct total, which the heading above already carries.
   */
  const dial = useMemo(() => {
    /* `sectionsFor !== trade` means the layout on hand belongs to the trade
       we just left. Drawing it would filter its groups by the new trade's job
       keys, get zero wedges, and blink the ring out for a frame. */
    if (sectionsFor !== trade) return null;
    if (!trade || !sections || sections.length < 2) return null;
    const have = new Set(visible.map((j) => j.key));
    const wedges = sections
      .map((s) => ({
        key: s.key,
        label: (lang !== 'de' && s.labels?.[lang]) || s.label_de,
        count: s.job_keys.filter((k) => have.has(k)).length,
      }))
      .filter((s) => s.count);
    return wedges.length >= 2 ? wedges : null;
  }, [trade, sections, sectionsFor, visible, lang]);

  /* The same reduction the open dial does, for any trade whose layout is in.
     The carousel needs its neighbours' wedges, and a trade with fewer than two
     groups has no dial at all and is simply not in the swipe. */
  const wedgesOf = useCallback((tradeKey) => {
    const secs = secsBy[tradeKey];
    if (!secs || secs.length < 2) return null;
    const have = new Set(jobs.filter((j) => j.trade === tradeKey).map((j) => j.key));
    const wedges = secs
      .map((s) => ({
        key: s.key,
        label: (lang !== 'de' && s.labels?.[lang]) || s.label_de,
        count: s.job_keys.filter((k) => have.has(k)).length,
      }))
      .filter((s) => s.count);
    return wedges.length >= 2 ? wedges : null;
  }, [secsBy, jobs, lang]);

  /* Identity matters here, not just value. GroupDial fits every wedge label by
     bisection and memoises on the array it was given, so handing it a fresh
     array re-runs that work for all five mounted dials. `wedgesOf` builds a new
     array each call, so the previous one is kept whenever the content is the
     same — which is why this map does not depend on the open trade at all.

     It also cannot depend on `dial`: that is null for the one render after a
     trade change, and a null here would swap the branch below and remount the
     whole carousel mid-animation. `secsBy` is keyed by trade, so it is never
     stale and needs no such guard. */
  const wedgeCache = useRef({});
  useEffect(() => { wedgeCache.current = {}; }, [lang]);
  const dials = useMemo(() => {
    const same = (a, b) => a && b && a.length === b.length
      && a.every((x, i) => x.key === b[i].key && x.label === b[i].label
        && x.count === b[i].count);
    const out = {};
    for (const tr of meta?.trades || []) {
      const w = wedgesOf(tr.key);
      if (!w) continue;
      const prev = wedgeCache.current[tr.key];
      out[tr.key] = same(prev, w) ? prev : w;
      wedgeCache.current[tr.key] = out[tr.key];
    }
    /* Folierung has its own calculator, but its surfaces dial belongs in the
       same carousel; it was missing here, so a swipe skipped it. */
    if (folAllowed) out[FOL_KEY] = FOL_DIAL;
    return out;
  }, [meta, wedgesOf, folAllowed]);

  /* Order is the trades that actually have a dial, so a swipe never lands on
     an empty pane. */
  /* The trades chosen at onboarding first, in the order they were chosen;
     the others after them and, on the trade row, behind "Weitere Gewerke"
     (E22). Without a choice on the profile the row is what it always was. */
  const [primaryTrades, moreTrades] = useMemo(() => {
    const all = meta?.trades || [];
    const chosen = (meta?.chosen_trades || []).filter((k) => all.some((x) => x.key === k));
    const fol = folAllowed
      ? [{ key: FOL_KEY, label: t('nav_folierung'), count: FOL_SURFACES.length }] : [];
    if (!chosen.length) return [[...all, ...fol], []];
    const first = chosen.map((k) => all.find((x) => x.key === k));
    const rest = all.filter((x) => !chosen.includes(x.key));
    return [[...first, ...fol], rest];
  }, [meta, folAllowed, t]);
  const tradeList = useMemo(() => [...primaryTrades, ...moreTrades],
    [primaryTrades, moreTrades]);

  const swipeOrder = useMemo(
    () => tradeList.map((tr) => tr.key).filter((k) => dials[k]),
    [tradeList, dials],
  );

  /* Resolved, not stored: `group` can name a section that this trade does not
     have, or one whose templates have all been retired. */
  const openGroup = (dial && dial.some((w) => w.key === group) ? group : dial?.[0]?.key) || null;

  /**
   * Leaving the picker with positions ticked.
   *
   * Nothing on this screen is stored until a quote is made, so navigating away
   * throws an afternoon's ticking away without a word. Both exits — the back
   * arrow and the trade carousel — go through here, because a guard that
   * covers one of two doors is a guard that is going to be reported as data
   * loss on the other. `onDiscard` is where the pro ends up if they choose to
   * lose the work, which is not always where the tap was pointing: back has
   * always dropped them home rather than at the trade list.
   */
  /* The draft, written after every change: what is ticked, with its answers,
     Nachlass and €/unit, the KVA choice, the hourly rate and the customer
     (ph-08). Nothing ticked any more means nothing to keep: the draft goes,
     rather than coming back on the next visit with work the pro removed. */
  const persist = () => {
    if (!reported.current) return;            // the cards have not said what they hold yet
    const picked = pickedRef.current || {};
    const n = Object.keys(picked).length;
    if (!n) {
      if (estDraftId.current) {
        removeDraft(estDraftId.current);
        clearCurrentDraft();
        estDraftId.current = null;
      }
      return;
    }
    if (!estDraftId.current) estDraftId.current = newDraftId();
    const sel = selRef.current;
    /* Wave E P01: one calculation, every trade of its positions in the
       title ("Fliesen + Sanitär · 3 Positionen"); it reopens at the first. */
    const posTrades = [];
    Object.keys(picked).forEach((k) => {
      const tr = jobs.find((j) => j.key === jobOfInst(k))?.trade;
      if (tr && !posTrades.includes(tr)) posTrades.push(tr);
    });
    const tradeName = (k) => tradeList.find((x) => x.key === k)?.label || k;
    const label = (posTrades.length ? posTrades : [trade]).map(tradeName).join(' + ');
    const unpriced = sel.unpriced || 0;
    const c = custRef.current;
    saveDraft({
      id: estDraftId.current, kind: 'estimate', trade: posTrades[0] || trade,
      jobId: targetJob || null,
      title: `${label} · ${n} ${n === 1 ? 'Position' : 'Positionen'}`,
      sub: unpriced ? `${unpriced} noch ohne Menge` : 'bereit für ein Angebot',
      step: unpriced ? 1 : 2, steps: 2, net: sel.total,
      payload: {
        picked, positions: sel.positions, meta: metaRef.current,
        customer: c && !c.fromJob ? { id: c.id, name: c.name, company_name: c.company_name,
                                      postal_code: c.postal_code, city: c.city } : null,
      },
    });
    setCurrentDraft(estDraftId.current);
  };

  const onSelectionChange = (positions, total, unpriced, n) => {
    const sel = { positions, total, unpriced, n: n || 0 };
    setSelection(sel);
    selRef.current = sel;
    persist();
  };

  const onPickedChange = (picked, meta) => {
    /* The enquiry's position as priced now, for the banner's comparison
       with the range the visitor saw. */
    if (anfKeyRef.current) {
      const e = picked?.[anfKeyRef.current]?.est;
      const live = e?.total_net ? { net: e.total_net, vat: e.vat?.rate ?? 0 } : null;
      setAnfLive((cur) => (JSON.stringify(cur) === JSON.stringify(live) ? cur : live));
    }
    pickedRef.current = picked;
    metaRef.current = meta || {};
    reported.current = true;
    persist();
  };

  /* "Verwerfen": the open calculation is dropped and the cards start empty. */
  const discard = () => {
    if (estDraftId.current) removeDraft(estDraftId.current);
    clearCurrentDraft();
    estDraftId.current = null;
    pickedRef.current = {};
    selRef.current = { positions: [], total: 0, unpriced: 0 };
    setSelection(selRef.current);
    setPriceNotice('');
    if (!urlCustomer) setCustomer(null);
    if (params.get('draft')) {
      const next = new URLSearchParams(params);
      next.delete('draft');
      setParams(next, { replace: true });
    }
    setDiscarded((n) => n + 1);
  };

  /* A customer chosen (or changed) is part of the calculation too. */
  useEffect(() => {
    persist();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [customer?.id]);

  /* The draft id is kept: back to this trade reopens its calculation (ph-08). */
  /* Another trade of the same calculation: a filter, not a way out, so
     nothing is said about a draft and the address keeps its query
     (customer, job, draft). Folierung has its own calculator. */
  const switchTrade = (k) => {
    if (trade === FOL_KEY || k === FOL_KEY) { leave(`/estimate/${k}`); return; }
    navigate(`/estimate/${k}${window.location.search}`);
  };

  /* ── Meine Pakete / Zuletzt verwendet (Wave E P01, calc_tool-16) ── */
  const [packages, setPackages] = useState(null);
  const [recent, setRecent] = useState(readRecent);
  useEffect(() => {
    let live = true;
    api.get('/api/calc/packages')
      .then(({ data }) => { if (live) setPackages(data.packages || []); })
      .catch(() => { if (live) setPackages([]); });
    return () => { live = false; };
  }, []);
  /* The ticked positions as a package: what they are and how they were
     answered, without prices (priced again when opened) and without the
     edge figures an Aufmaß set, which belong to that customer's rooms. */
  const packagePositions = () => Object.entries(pickedRef.current || {}).map(([k, v]) => {
    const qo = { ...(v.qtyOverrides || {}) };
    (v.edgeKeys || []).forEach((e) => { delete qo[e]; });
    const label = cleanLabel(v.label);
    const note = String(v.note || '').trim().slice(0, 500);
    return {
      job_key: jobOfInst(k), answers: v.answers || {}, qty_overrides: qo,
      excluded: v.excluded || [], optional_on: v.optionalOn || [],
      ...(label ? { label } : {}), ...(note ? { note } : {}),
    };
  }).slice(0, 40);
  const savePackage = async (name) => {
    const positions = packagePositions();
    if (!positions.length) return false;
    /* A package is used again and again: nothing unchecked goes in. */
    if (aiOpen(pickedRef.current).length) { toast.error(t('b5ai_confirm_first')); return false; }
    try {
      const { data } = await api.post('/api/calc/packages', { name: name.slice(0, 80), positions });
      setPackages((ps) => [data, ...(ps || [])]);
      toast.success(t('est_pkg_saved', { name: data.name }));
      return true;
    } catch (e) {
      const d = e?.response?.data?.detail;
      toast.error(typeof d === 'string' ? d : t('est_pkg_save_failed'));
      return false;
    }
  };
  const openPackage = (pkg) => {
    if (!addPositions(pkg.positions, false)) return;
    api.post(`/api/calc/packages/${pkg.id}/used`)
      .then(({ data }) => setPackages((ps) => [data, ...(ps || []).filter((x) => x.id !== pkg.id)]))
      .catch(() => {});
    toast(t('est_pkg_added', { name: pkg.name, n: pkg.positions.length }));
  };
  const deletePackage = async (pkg) => {
    try {
      await api.delete(`/api/calc/packages/${pkg.id}`);
    } catch { toast.error(t('est_pkg_delete_failed')); return; }
    setPackages((ps) => (ps || []).filter((x) => x.id !== pkg.id));
    toast(t('est_pkg_deleted', { name: pkg.name }), {
      duration: 5000,
      action: { label: t('undo'), onClick: async () => {
        try {
          const { data } = await api.post('/api/calc/packages',
            { name: pkg.name, positions: pkg.positions });
          setPackages((ps) => [data, ...(ps || [])]);
        } catch { /* gone */ }
      } },
    });
  };
  const openRecent = (jobKey) => { addPositions([{ job_key: jobKey }], true); };

  const leave = (to) => {
    if (trade === FOL_KEY) { folRef.current?.requestLeave(to); navigate(to); return; }
    const s0 = selRef.current;
    if ((s0.positions.length || s0.unpriced) && estDraftId.current) notifyDraftSaved(estDraftId.current, navigate);
    navigate(to);
  };

  /* Auch über die Navigationsleiste: wer mit Auswahl geht, erfährt, wo sie liegt. */
  useEffect(() => () => {
    const s0 = selRef.current;
    if ((s0.positions.length || s0.unpriced) && estDraftId.current) notifyDraftSaved(estDraftId.current, navigate);
  }, [navigate]);

  /** Wave E P02: the positions onto an existing draft, or as a Nachtrag.
      The same price check as a new quote (price_changed). */
  const createTargeted = async (positions, expected, { oneVisit = false, workTime = null } = {}) => {
    setCreating(true); setError(''); setNotice(''); setPriceNotice('');
    try {
      if (intoQuote) {
        await api.post(`/api/estimate/quote/${intoQuote}/append`, {
          positions, lang, expected_lines_net: expected });
      } else {
        /* The bar's "Ein Termin" and Ausführungszeit (Wave E P03) price the
           Nachtrag too, or the server's total would not be the bar's. */
        await api.post('/api/estimate/change-order', {
          positions, lang, job_id: targetJob, same_site: sameSite,
          one_visit: !!oneVisit, work_time: workTime || null,
          expected_lines_net: expected });
      }
      if (estDraftId.current) removeDraft(estDraftId.current);
      clearCurrentDraft();
      estDraftId.current = null;
      reported.current = false;
      rememberRecent(positions.map((p) => p.job_key));
      selRef.current = { positions: [], total: 0, unpriced: 0 };
      toast.success(t(intoQuote ? 'est_into_done' : 'est_nachtrag_done'));
      navigate(intoQuote ? `/quotes/${intoQuote}` : `/projects/${targetJob}?tab=billing`);
      return true;
    } catch (e) {
      const detail = e?.response?.data?.detail;
      if (e?.response?.status === 409 && detail?.code === 'price_changed') {
        setPriceNotice(t('est_price_changed', { new: fmtEur2(detail.actual),
                                                old: fmtEur2(detail.expected) }));
        setReprice((n) => n + 1);
        return null;
      }
      setError((typeof detail === 'string' && detail) || detail?.message || t('est_err_multi'));
      window.scrollTo({ top: 0, behavior: 'smooth' });
      return null;
    } finally { setCreating(false); }
  };

  /** Several ticked templates, one quote.

      The only quote path on this screen. The single-job screen it used to sit
      beside (a guided form, tier comparison and one-position quote) could not
      be reached — nothing opened it — and was removed in Wave B (E12); a
      bathroom is tiling and plumbing and painting, and quoting it as three
      documents is something nobody does by hand. */
  const createMultiQuote = async (positions, { then = 'confirm', who, ask = true,
                                              binding = false, expected = null,
                                              oneVisit = false, workTime = null } = {}) => {
    if ((intoQuote || nachtrag) && then !== 'home') {
      return createTargeted(positions, expected, { oneVisit, workTime });
    }
    /* Ask who it is for before the quote exists. Without a customer the PDF
       opens "Guten Tag," with no address, and the invoice drawn from it
       later has no recipient. Going on without one stays possible — a quote
       can be assigned later on the job — but it is a choice, not the
       default. Not asked on the way out of an abandoned calculation, where
       the draft is being kept on the way somewhere else. */
    const forId = who === undefined ? customerId : (who?.id || '');
    if (!forId && ask && then !== 'home') {
      setPicker({ run: (c) => createMultiQuote(positions, { then, who: c, ask: false, binding, expected,
                                                            oneVisit, workTime }) });
      return null;
    }
    setCreating(true); setError(''); setNotice(''); setPriceNotice('');
    try {
      const { data } = await api.post('/api/estimate/quote/multi', {
        positions, job_id: targetJob || null, customer_id: forId || null, lang,
        kva_binding: !!binding,
        /* "Ein Termin, ein Betrieb" (Wave E P03): the bar merged across trades. */
        one_visit: !!oneVisit,
        /* Ausführungszeit (Wave E P03): the surcharge the bar added. */
        work_time: workTime || null,
        /* The net the bar showed (before Nachlass). The server prices the
           positions again and refuses to write a different figure (ph-01,
           acc-01); the quote is then exactly what the pro saw. */
        expected_lines_net: expected,
      });
      /* Report the outcome where the button is.

         This used to set a notice and stay put, and the notice renders at the
         top of the page while the button that triggers it is pinned to the
         bottom of a list that is around four thousand pixels tall. The quote
         was created every time — it just happened entirely off screen, so the
         only readable outcome of pressing "create quote" was that nothing
         appeared to happen.

         It then navigated straight into the new quote, which fixed that but
         skipped past the fact that a quote had been made at all. Now it says
         so, in a dialog, and goes to the list when the pro is ready — except
         on the way out of an abandoned calculation, where the draft is being
         kept on the way to somewhere else and a second dialog would be one
         more thing to dismiss. */
      const q = data?.quotes?.[0];
      if (q?.id) {
        /* The calculation became a quote: it is no longer open (ph-08). */
        if (estDraftId.current) removeDraft(estDraftId.current);
        clearCurrentDraft();
        estDraftId.current = null;
        reported.current = false;
        rememberRecent(positions.map((p) => p.job_key));
        setRecent(readRecent());               // nothing more is saved from this screen
        selRef.current = { positions: [], total: 0, unpriced: 0 };
      }
      if (q?.id && then === 'home') { navigate('/'); return data; }
      if (q?.id) {
        /* The gross too. `quotes` has always carried `vat_total` and
           `gross_total` — the trigger on `quote_lines` fills them on insert —
           and this dialog reported only the net, so a quote stored at 453,67
           announced itself as 378,06 and read as one written without VAT. */
        setCreated({ id: q.id, number: q.quote_number, net: q.net_total,
                     gross: q.gross_total, vat: q.vat_total,
                     n: positions.length });
        api.get('/api/estimate/accuracy').then(({ data: a }) => setAccuracy(a)).catch(() => {});
        return data;
      }
      // No id came back, so there is nothing to navigate to and the notice is
      // the only thing left that can report the outcome.
      setNotice(t('est_multi_created', { n: positions.length }));
      setCreatedQuote(true);
      api.get('/api/estimate/accuracy').then(({ data: a }) => setAccuracy(a)).catch(() => {});
      return data;
    } catch (e) {
      const detail = e?.response?.data?.detail;
      if (e?.response?.status === 409 && detail?.code === 'price_changed') {
        /* The server's price for these positions is not the one on screen.
           Nothing was created: the cards are priced again and the bar says
           what changed, so the next tap creates what is then shown. */
        setPriceNotice(t('est_price_changed', { new: fmtEur2(detail.actual),
                                                old: fmtEur2(detail.expected) }));
        setReprice((n) => n + 1);
        return null;
      }
      /* The failure has to be visible from where the button is. Without this
         the error message lands at the top of the page too, and a quote that
         failed looks exactly like a quote that succeeded: nothing happens. */
      setError((typeof detail === 'string' && detail) || detail?.message || t('est_err_multi'));
      window.scrollTo({ top: 0, behavior: 'smooth' });
      return null;
    } finally { setCreating(false); }
  };

  /** Rebuild the speed correction from every finished, timed job.
      Rebuilt rather than nudged, so correcting one bad timer entry actually
      fixes the number instead of leaving it baked in. */
  const recalibrate = async () => {
    setCalibrating(true); setError('');
    try {
      const { data } = await api.post('/api/estimate/calibrate');
      const { data: a } = await api.get('/api/estimate/accuracy');
      setAccuracy(a);
      const n = data.jobs_measured;
      setNotice(n === 1 ? t('est_recalibrated_one')
        : t('est_recalibrated_many', { n }));
    } catch (e) {
      setError(e?.response?.data?.detail || t('est_err_recalibrate'));
    } finally { setCalibrating(false); }
  };

  const saveRate = async (key, amount, label, unit) => {
    const { data } = await api.put('/api/profile/pro/rates',
                                   { key, amount, label, unit });
    setRates((rs) => rs.map((r) => (r.key === key ? { ...r, ...data } : r)));
  };

  const resetRate = async (key) => {
    await api.delete(`/api/profile/pro/rates/${encodeURIComponent(key)}`);
    const { data } = await api.get('/api/profile/pro/rates');
    setRates(data.rates || []);
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-cream flex items-center justify-center">
        <Loader2 className="animate-spin text-ink-muted" size={24} />
      </div>
    );
  }

  /* No trade yet. A business sees only the catalogue of its own trade
     (migration 091) and chooses it once in Settings; a change after that is
     a request with the Gewerbeschein. */
  if (meta && !meta.trades?.length && !folAllowed) {
    return (
      <div className="min-h-screen bg-paper px-4 pt-10" data-testid="estimate-none-enabled">
        <div className="max-w-md mx-auto rounded-[14px] bg-row px-4 py-5 text-center">
          <p className="font-bold text-ink text-[15px]">{t('est_no_trade')}</p>
          <p className="text-[13px] text-ink-muted mt-1.5">{t('est_no_trade_hint')}</p>
          <InviteTradeWait t={t} />
          <OwnerLink to="/settings?tab=services_areas" className="btn-primary inline-flex mt-4 !text-[13px]">{t('est_no_trade_go')}</OwnerLink>
        </div>
      </div>
    );
  }

  if (trade === FOL_KEY) {
    if (!folAllowed) return <Navigate to="/estimate" replace />;
    return (
      <div className="min-h-screen bg-paper pb-24">
        <div className="max-w-4xl mx-auto px-4 pt-2">
          <div className="mb-3">
            <button type="button" onClick={() => leave('/')}
                    className="flex items-center gap-1.5 -ml-2 px-2 min-h-[44px]
                               text-ink-muted hover:text-ink font-bold text-[13px]"
                    data-testid="estimate-back">
              <ArrowLeft size={16} />
              {t('back')}
            </button>
            <TradeRow trades={primaryTrades} more={moreTrades} value={trade}
                      onChange={(k) => leave(`/estimate/${k}`)}
                      moreLabel={t('est_more_trades')} lessLabel={t('est_fewer_trades')}
                      label={t('est_pick_trade')} unit={t('est_templates')} />
          </div>
          <FolierungPanel ref={folRef} renderDial={swipeOrder.length > 1 ? ({ surface, onSurface }) => (
            <DialSwipe order={swipeOrder} value={FOL_KEY}
                       onChange={(k) => leave(`/estimate/${k}`)}
                       dials={dials} group={surface} onGroup={onSurface}
                       label={t('est_groups')}
                       promise={t('est_promise_lead')}
                       seconds={t('est_promise_time')}
                       swipeLabel={t('est_swipe_trades')}
                       prevLabel={t('est_prev_trade')}
                       nextLabel={t('est_next_trade')} />
          ) : undefined} />
        </div>
      </div>
    );
  }

  /* The pieces both layouts show (phone list, desktop editor). */
  const anfrageEl = (
    <>
      {trade && anfrage && (
          <AnfrageBanner a={anfrage} live={anfLive} t={t}
                         priced={!!anfKeyRef.current && restoredDraft?.id === anfDraftId(targetJob)} />
        )}
    </>
  );
  const aiFresh = aiOpen(restoredDraft?.payload?.picked).length > 0;
  const restoredEl = (
    <>
      {trade && restoredShown && restoredShown === restoredDraft?.id
          && !(anfrage && restoredDraft?.id === anfDraftId(targetJob)) && (
          <div className="mb-3 flex items-center gap-2 rounded-[12px] border border-teal/30
                          bg-teal/[.06] px-3 py-2" data-testid="estimate-restored" role="status">
            <div className="min-w-0 flex-1">
              <p className="text-[12.5px] font-bold text-ink">{t(aiFresh ? 'b5ai_loaded' : 'est_restored')}</p>
              <p className="text-[11px] text-ink-muted">{t(aiFresh ? 'b5ai_loaded_hint' : 'est_restored_hint')}</p>
            </div>
            <button type="button" onClick={discard} data-testid="estimate-discard"
                    className="shrink-0 min-h-[36px] rounded-[10px] border border-sm-border
                               bg-paper px-3 text-[12px] font-bold text-red-warn">
              {t('est_discard')}
            </button>
            <button type="button" onClick={() => setRestoredShown(null)}
                    aria-label={t('ui_close')} data-testid="estimate-restored-close"
                    className="shrink-0 min-h-[36px] min-w-[36px] rounded-[10px] text-ink-muted">
              <X size={15} aria-hidden="true" className="mx-auto" />
            </button>
          </div>
        )}
    </>
  );
  const pickerEl = (
    <>
      {picker && (
          <CustomerPicker t={t} lang={lang} current={customer}
                          title={picker.run ? t('cp_for_quote') : undefined}
                          onClose={() => setPicker(null)}
                          onNone={picker.run ? () => { const { run } = picker; setPicker(null); run(null); } : undefined}
                          onPick={(c) => {
                            const { run } = picker;
                            setCustomer(c); setPicker(null);
                            if (run) run(c);
                          }} />
        )}
    </>
  );
  const errorEl = (
    <>
      {error && (
          <div className="card mb-3 flex items-start gap-2 text-sm text-red-warn" data-testid="estimate-error">
            <AlertTriangle size={16} className="mt-0.5 shrink-0" /><span>{error}</span>
          </div>
        )}
    </>
  );
  const targetEl = (
    <>
      {(intoQuote || nachtrag) && (
          <div className="card mb-3 text-sm text-ink" data-testid="estimate-target">
            <p className="font-semibold">{t(intoQuote ? 'est_into_banner' : 'est_nachtrag_banner')}</p>
            {nachtrag && (
              <label className="mt-2 flex items-start gap-2 text-[13px] cursor-pointer">
                <input type="checkbox" className="h-4 w-4 accent-teal mt-0.5" checked={sameSite}
                       onChange={(e) => setSameSite(e.target.checked)}
                       data-testid="estimate-same-site" />
                <span>
                  <span className="text-ink">{t('est_same_site')}</span>
                  <span className="block text-[11.5px] text-ink-muted">{t('est_same_site_hint')}</span>
                </span>
              </label>
            )}
          </div>
        )}
    </>
  );
  const noticeEl = (
    <>
      {notice && (
          <div className="card mb-3 text-sm text-ink flex items-center justify-between gap-3"
               data-testid="estimate-notice">
            <span>{notice}</span>
            {createdQuote && (
              <Link to="/quotes" className="btn-secondary shrink-0 text-xs py-1 px-3">
                {t('est_to_quotes')}
              </Link>
            )}
          </div>
        )}
    </>
  );
  const createdEl = (
    <>
      {created && (
        <div className="fixed inset-0 z-50 flex items-center justify-center px-6 bg-ink/40 animate-scrim-in"
             role="dialog" aria-modal="true" data-testid="estimate-created">
          <div className="w-full max-w-sm rounded-2xl bg-paper p-4 shadow-xl text-center animate-dialog-in">
            <SuccessCheck />
            <p className="font-headings font-bold text-ink text-[17px]">
              {t('est_created_title')}
            </p>
            <p className="text-[14px] text-ink-muted mt-1.5">
              {[created.number,
                Number(created.vat) > 0
                  ? t('est_created_gross', { n: fmtEur(created.net),
                                             g: fmtEur(created.gross) })
                  : t('est_created_net', { v: fmtEur(created.net) })]
                .filter(Boolean).join(' · ')}
            </p>
            <button type="button" onClick={() => navigate('/quotes')}
                    data-testid="estimate-created-go"
                    className="w-full min-h-[46px] mt-4 rounded-xl bg-teal text-paper
                               font-bold text-[14px]">
              {t('est_created_go')}
            </button>
          </div>
        </div>
      )}
    </>
  );
  const accuracyEl = (
    <AccuracyCard data={accuracy} open={showAccuracy}
                            onToggle={() => setShowAccuracy((o) => !o)}
                            onRecalibrate={recalibrate} calibrating={calibrating} />
  );
  const packagesEl = (wrap) => (
    <PackagesRow t={t} packages={packages || []} wrap={wrap}
                 recent={recent.map((k) => jobs.find((j) => j.key === k)).filter(Boolean)}
                 canSave={selection.positions.length > 0 || selection.unpriced > 0}
                 onSave={savePackage} onOpen={openPackage} onDelete={deletePackage}
                 onRecent={openRecent} />
  );

  const aiButton = (className) => (
    <AiQuoteButton jobId={targetJob || null} customer={customer} params={params.toString()} className={className} />
  );

  /* What the cards get in both layouts. */
  const cardProps = {
    jobs: visible, sections, vat: meta?.vat,
    hourly: meta?.hourly_rate || null, market: meta?.market_rates || null,
    match: foundCards, allJobs: jobs, trade, tradeLabels, addRequest,
    lang, quoting: creating, onQuote: createMultiQuote,
    /* Appending to a draft merges with lines the bar cannot see: no
       one-visit or Ausführungszeit lever there. */
    levers: !intoQuote,
    quoteLabel: intoQuote ? t('est_into_cta') : nachtrag ? t('est_nachtrag_cta') : null,
    /* Desk and phone mount the cards in different places, so crossing
       1024 px (an iPad turned, a window resized) mounts them anew. Once the
       cards have reported, seed them from what is on screen; the restored
       draft only on a fresh start (a new restore token resets `reported`).
       Seeding from the draft again would bring back an older version and
       the next report would overwrite or delete the saved draft. */
    initialPicked: (reported.current ? pickedRef.current : restoredDraft?.payload?.picked) || null,
    initialMeta: (reported.current ? metaRef.current : restoredDraft?.payload?.meta) || null,
    onPickedChange, priceNotice, reprice, onSelection: onSelectionChange,
  };

  /* ── Desktop (≥ 1024 px): the editor of design screen 06 ─────────────
     Head (what, for whom, where it stands), the strip of steps, the
     banners, then catalogue | positions | price (EstimateCards, desk). The
     state, the handlers and the URL params are the ones above; only the
     arrangement differs from the phone list below. Folierung keeps its own
     calculator. */
  if (wide && trade) {
    const picked = pickedRef.current || {};
    const keys = Object.keys(picked);
    const firstJob = keys.length ? jobs.find((j) => j.key === jobOfInst(keys[0])) : null;
    const nPos = selection.n || keys.length;
    const title = firstJob
      ? `${firstJob.label || firstJob.label_de}${nPos > 1 ? ` + ${nPos - 1}` : ''}`
      : t('rsk_new_title');
    const cust = customer ? customerName(customer) : '';
    const where = customer ? [customer.postal_code, customer.city].filter(Boolean).join(' ') : '';
    const tradeNames = [...new Set(keys.map((k) => jobs.find((j) => j.key === jobOfInst(k))?.trade)
      .filter(Boolean))].map((k) => tradeLabels[k] || k);
    const ownTrades = (meta?.trades || []).filter((x) => x.key === trade);
    const nTemplates = jobs.filter((j) => j.trade === trade).length;
    const steps = [
      anfrage || targetJob
        ? { key: 'anfrage', state: 'done', kicker: t('rsk_k_done'), label: t('rsk_s_anfrage'),
            sub: anfrage ? [anfrage.number, anfrage.name].filter(Boolean).join(' · ') : t('rsk_job_linked') }
        : { key: 'anfrage', state: 'opt', kicker: t('rsk_k_none'), label: t('rsk_s_anfrage'), sub: '–' },
      { key: 'kalk', state: 'now', kicker: t('rsk_k_now'), label: t('rsk_s_kalk'),
        sub: !nPos ? t('rsk_k_empty') : selection.unpriced
          ? t('rsk_k_qty', { n: nPos, m: selection.unpriced })
          : nPos === 1 ? t('rsk_k_pos_one') : t('rsk_k_pos', { n: nPos }) },
      { key: 'angebot', state: 'next', kicker: t('rsk_k_next'), label: t('rsk_s_angebot'),
        sub: intoQuote ? t('rsk_k_into') : nachtrag ? t('rsk_k_nachtrag') : t('rsk_k_take') },
      { key: 'auftrag', state: nachtrag ? 'done' : 'next', kicker: t(nachtrag ? 'rsk_k_running' : 'rsk_k_later'),
        label: t('rsk_s_auftrag'), sub: '–' },
      { key: 'rechnung', state: 'next', kicker: t('rsk_k_later'), label: t('rsk_s_rechnung'), sub: '–' },
    ];
    const catalogHead = (
      <>
        {tradeList.length > 1 && (
          <div className="flex flex-wrap gap-1.5" role="group" aria-label={t('est_pick_trade')}
               data-testid="estimate-trade-row">
            {[...primaryTrades, ...(moreOpen || moreTrades.some((x) => x.key === trade) ? moreTrades : [])].map((tr) => (
              <button key={tr.key} type="button" onClick={() => switchTrade(tr.key)}
                      aria-pressed={tr.key === trade} data-testid={`estimate-trade-${tr.key}`}
                      className={`h-7 px-2.5 rounded-full text-[12px] font-semibold border ${
                        tr.key === trade ? 'bg-teal text-paper border-teal' : 'bg-paper text-ink border-[#e6d6b8] hover:border-[#9c8866]'}`}>
                {tr.label}
              </button>
            ))}
            {moreTrades.length > 0 && !moreTrades.some((x) => x.key === trade) && (
              <button type="button" onClick={() => setMoreOpen((o) => !o)} aria-expanded={moreOpen}
                      data-testid="estimate-trade-more"
                      className="h-7 px-1.5 text-[12px] font-semibold text-teal">
                {moreOpen ? t('est_fewer_trades') : `${t('est_more_trades')} (${moreTrades.length})`}
              </button>
            )}
          </div>
        )}
        <label className="flex items-center gap-2 h-[34px] pl-2.5 rounded-[9px] bg-paper focus-within:outline focus-within:outline-2 focus-within:outline-teal"
               style={{ border: '1px solid #9c8866' }}>
          <Search size={15} className="shrink-0 text-ink-muted" aria-hidden="true" />
          <input type="search" value={query}
                 onChange={(e) => { setQuery(e.target.value); setSearchOpen(true); }}
                 onKeyDown={(e) => { if (e.key === 'Escape') closeSearch(); }}
                 placeholder={t('rsk_cat_search')} aria-label={t('est_search_ph')}
                 enterKeyHint="search" autoComplete="off" spellCheck={false}
                 className="flex-1 min-w-0 bg-transparent outline-none text-[13.5px] text-ink placeholder:text-ink-muted [&::-webkit-search-cancel-button]:hidden"
                 data-testid="estimate-search-input" />
          {query && (
            <button type="button" onClick={closeSearch} aria-label={t('est_search_clear')}
                    className="shrink-0 w-8 h-8 grid place-items-center text-ink-muted hover:text-ink"
                    data-testid="estimate-search-clear">
              <X size={15} />
            </button>
          )}
        </label>
        <p className="flex items-start gap-1.5 rounded-md px-2 py-[5px] text-[11.5px] leading-[15px] font-semibold text-teal-deep"
           style={{ background: TINT }} data-testid="rsk-trade-lock">
          <Lock size={13} className="shrink-0 mt-px" aria-hidden="true" />
          {t('rsk_lock', { trade: (ownTrades[0]?.label || tradeLabels[trade] || trade), n: nTemplates })}
        </p>
        {packagesEl(true)}
      </>
    );
    return (
      <div className="min-h-screen bg-cream pb-12" data-testid="rsk-workspace">
        <div className="px-6 xl:px-8 py-5 max-w-[1500px] mx-auto">
          <button type="button" onClick={() => leave('/estimate')} data-testid="estimate-back"
                  className="inline-flex items-center gap-1.5 h-8 -ml-1 px-1 text-[13px] font-semibold text-teal hover:text-teal-deep">
            <ArrowLeft size={15} aria-hidden="true" />{t('rsk_all_calcs')}
          </button>
          <div className="flex items-start gap-4 mt-1 mb-3">
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2 flex-wrap">
                <Tag tone={nPos ? 'info' : 'muted'} testid="rsk-tag">
                  {t('rsk_tag_calc', { s: t(nPos ? 'rsk_tag_open' : 'rsk_tag_new') })}
                </Tag>
                <span className="text-[13px] text-ink-muted">
                  {[tradeNames.join(' + ') || tradeLabels[trade],
                    estDraftId.current ? t('rsk_autosaved') : null].filter(Boolean).join(' · ')}
                </span>
              </div>
              <h1 className="mt-1.5 font-headings font-bold text-[28px] leading-tight text-ink truncate" data-testid="rsk-title">
                {title}
              </h1>
              <p className="mt-1 text-[14px] text-ink-muted truncate" data-testid="estimate-customer">
                {cust ? <span className="text-ink font-semibold">{cust}</span> : t('cp_nobody')}
                {where && ` · ${where}`}
                {anfrage && ` · ${t('rsk_from_enquiry', { n: anfrage.number || '' })}`}
              </p>
            </div>
            {aiButton('shrink-0 mt-1')}
            <Btn onClick={() => setPicker({ run: null })} data-testid="estimate-customer-pick" className="shrink-0 mt-1">
              <UserRound size={16} aria-hidden="true" />{customer ? t('rsk_customer_change') : t('job_cust_pick')}
            </Btn>
          </div>
          <StepStrip steps={steps} testid="rsk-steps" />
          <div className="mt-3 [&>div]:mb-3">
            {anfrageEl}
            {restoredEl}
            {pickerEl}
            {errorEl}
            {targetEl}
            {noticeEl}
          </div>
          <div className="mt-1">
            {!anfrageReady ? (
              <div className="flex justify-center py-10" data-testid="estimate-anfrage-loading">
                <Loader2 size={22} className="text-teal animate-spin" />
              </div>
            ) : (
              <EstimateCards {...cardProps} key={restoreToken} only={null} desk
                             catalogHead={catalogHead} asideBottom={accuracyEl} />
            )}
          </div>
        </div>
        {createdEl}
      </div>
    );
  }

  /* White, not the app's cream. The ring's unselected wedges are a cool
     near-white; on cream they measure 1.01:1 against the page, so the fill
     does nothing and the shape is carried entirely by a 1 px hairline. That is
     why this screen never looked like its drawing. It is the one page in the
     app that is not cream, and the row treatment below pays for it. */
  return (
    <div className="min-h-screen bg-paper pb-24">
      {/* pt-2, not pt-6. The cream app bar is a banner with its own weight;
          24 px of white under it before the back link read as the page not
          having started yet, and it pushed the trade row and the ring down for
          nothing. */}
      <div className="max-w-4xl mx-auto px-4 pt-2">
        {/* Inside a trade the heading is the trade, and it is a control. A
            page title reading "Kalkulation" over a subtitle reading "Maler ·
            19 Vorlagen" spent the top of the screen saying what the screen
            was, to somebody who had just tapped Maler to get here. The survey
            keeps the plain heading: there the title is the job, and the trade
            circles would be offering to leave a form half-answered. */}
        {trade ? (
          <div className="mb-3">
            {/* This said "Alle Gewerke" and went to `/estimate`. Both halves
                stopped being true at once: every trade is on the screen right
                below it, and `/estimate` now forwards back to here, so the
                link was a loop as well as a lie. It goes home instead — the
                estimator still needs one way out that is not the tab bar.

                The search sits in this bar as an icon (Wave D words), where
                the note that removed the old 50 px field said it belonged:
                closed, it costs the screen nothing; open, it takes the row
                the back link shares with it. */}
            <div className="flex items-center gap-2 min-h-[44px]">
              {!searchOpen && (
                <button type="button" onClick={() => leave('/')}
                        className="flex items-center gap-1.5 -ml-2 px-2 min-h-[44px]
                                   text-ink-muted hover:text-ink font-bold text-[13px]"
                        data-testid="estimate-back">
                  <ArrowLeft size={16} />
                  {t('back')}
                </button>
              )}
              {searchOpen ? (
                <div className="flex-1 min-w-0 flex items-center gap-2 h-11 pl-3 mb-2 rounded-xl
                                border border-ink/15 bg-white focus-within:border-ink/40">
                  <Search size={16} className="shrink-0 text-ink-muted" aria-hidden="true" />
                  <input type="search" value={query} autoFocus
                         onChange={(e) => setQuery(e.target.value)}
                         onKeyDown={(e) => { if (e.key === 'Escape') closeSearch(); }}
                         placeholder={t('est_search_placeholder')}
                         aria-label={t('est_search_ph')}
                         enterKeyHint="search" autoComplete="off" spellCheck={false}
                         className="flex-1 min-w-0 bg-transparent outline-none text-[16px] text-ink
                                    placeholder:text-ink-muted [&::-webkit-search-cancel-button]:hidden"
                         data-testid="estimate-search-input" />
                  <button type="button" onClick={closeSearch}
                          aria-label={t('est_search_clear')}
                          className="shrink-0 w-11 h-11 flex items-center justify-center
                                     text-ink-muted hover:text-ink"
                          data-testid="estimate-search-clear">
                    <X size={18} />
                  </button>
                </div>
              ) : (
                <button type="button" onClick={() => setSearchOpen(true)}
                        aria-label={t('est_search_ph')} title={t('est_search_ph')}
                        className="ml-auto -mr-2 w-11 h-11 flex items-center justify-center
                                   text-ink-muted hover:text-ink"
                        data-testid="estimate-search">
                  <Search size={18} />
                </button>
              )}
            </div>
            <TradeRow trades={primaryTrades} more={moreTrades} value={trade}
                      onChange={(k) => switchTrade(k)}
                      moreLabel={t('est_more_trades')} lessLabel={t('est_fewer_trades')}
                      label={t('est_pick_trade')} unit={t('est_templates')} />
          </div>
        ) : (
          <div className="flex items-center gap-3 mb-4">
            <div className="flex-1">
              <h1 className="font-headings font-bold text-ink text-2xl">
                {t('estimate') || 'Schnellkalkulation'}
              </h1>
              <p className="text-sm text-ink-muted">
                {t('est_pick_trade')}
              </p>
            </div>
            <PlanUsage section="kalkulationen" className="shrink-0" />
          </div>
        )}

        {trade && (
          <CustomerBar customer={customer} t={t}
                       onPick={() => setPicker({ run: null })} />
        )}
        {aiButton('w-full mb-3 !h-11')}
        {anfrageEl}
        {restoredEl}
        {trade && packagesEl(false)}
        {pickerEl}

        {errorEl}
        {targetEl}
        {noticeEl}

        <>
            <JobPicker jobs={visible}
                       sections={sections}
                       t={t} lang={lang}
                       found={found} foundHere={foundCards}
                       elsewhere={[]}
                       dial={found ? null : dials[trade] || dial ? (
                         /* No card. It had one to lift the ring off the
                            cream; the page is white now, so a white card on it
                            would be a border drawn round nothing. */
                         <div className="mb-3 -mx-1" data-testid="estimate-dial">
                           {/* Gated on `dials`, not on `dial`. `dial` is null
                               for the render after a trade change, and using it
                               here unmounted the carousel and remounted it —
                               which is a jump, not a swipe. */}
                           {swipeOrder.length > 1 && swipeOrder.includes(trade) ? (
                             /* The dial is the biggest thing on the screen and
                                the thumb is already on it, so it switches trade
                                as well. The row of cards above still does, and
                                both write the same URL. */
                             <DialSwipe order={swipeOrder} value={trade}
                                        onChange={(k) => switchTrade(k)}
                                        dials={dials} group={openGroup} onGroup={setGroup}
                                        label={t('est_groups')}
                                        promise={t('est_promise_lead')}
                                        seconds={t('est_promise_time')}
                                        swipeLabel={t('est_swipe_trades')}
                                        prevLabel={t('est_prev_trade')}
                                        nextLabel={t('est_next_trade')} />
                           ) : (
                             /* Same reason: `dial` can be null for a render
                                while `dials` already has this trade. */
                             <GroupDial groups={dial || dials[trade]} value={openGroup}
                                        onChange={setGroup}
                                        label={t('est_groups')}
                                        promise={t('est_promise_lead')}
                                        seconds={t('est_promise_time')} />
                           )}
                         </div>
                       ) : sectionsFor !== trade ? (
                         /* Only ever seen on the first visit to a trade, and
                            only for as long as one request takes — every
                            later switch draws from the cache in the same
                            frame. It is here so that first request cannot
                            pull the list up and drop it again: the aspect
                            ratio is the ring's own 354 x 288, so the space it
                            holds is exactly the space the ring will take. */
                         <div className="mb-3 -mx-1 aspect-[354/288]"
                              data-testid="estimate-dial-pending" aria-hidden="true" />
                       ) : null}
                       cards={trade && !anfrageReady ? (
                         <div className="flex justify-center py-10" data-testid="estimate-anfrage-loading">
                           <Loader2 size={22} className="text-teal animate-spin" />
                         </div>
                       ) : trade ? (
                         <EstimateCards {...cardProps} key={restoreToken}
                                        only={found ? null : dial ? openGroup : null} />
                       ) : null} />
            {/* The learned-rates card is off this screen. It is an expert
                tool — a list of the hourly and unit rates the app has inferred
                from accepted quotes, with an override on each — and it was the
                last thing under a page whose job is "pick a template and get a
                number". Nobody scrolling past nineteen templates is looking
                for it, and having it there made the screen end on machinery.

                Not deleted: `RateCard`, `saveRate` and `resetRate` are intact
                and `/api/profile/pro/rates` is still fetched, because the
                learned rate is still what the estimate is priced with — the
                per-position override inside an open template reads the same
                data. Only the panel is gone, so it can come back behind a
                control on the settings screen without being rebuilt.

                Accuracy stays. It answers "should I trust this number", which
                is a question about the thing the screen just produced. */}
            <div className="mt-6">
              {accuracyEl}
            </div>
        </>
      </div>

      {/* The quote exists. Said here rather than by arriving somewhere new,
          because "did that work?" is the question, and a screen you did not
          ask for is not an answer to it. */}
      {createdEl}
    </div>
  );
}

function JobPicker({ jobs, sections, t, lang, cards, dial, found = null, foundHere = null,
                    elsewhere = [] }) {
  /* The seven-card grid that used to stand here is gone. It was a whole screen
     whose only job was to get you to the next one: you read "Kalkulation ·
     Wofür rechnen Sie?", tapped a card, and only then saw anything you could
     price. The seven trades now sit as a row above the dial on the screen that
     does the work, so that first tap buys a trade *and* a group instead of
     just a trade — and `/estimate` sends you straight there. */

  // ── /estimate/:trade — that trade's templates ─────────────────────
  //
  // Nineteen rows that differ only in their wording is a list nobody scans;
  // they read it top to bottom or give up. Two things fix that and neither is
  // decoration: a search box, because typing three letters beats scrolling,
  // and headings, because a painter already sorts this work into indoors and
  // outdoors before they open the app.
  const byKey = new Map(jobs.map((j) => [j.key, j]));
  const groups = sections
    ? sections
        .map((sec) => ({
          ...sec,
          rows: sec.job_keys.map((k) => byKey.get(k)).filter(Boolean),
        }))
        .filter((sec) => sec.rows.length)
    : [{ key: '_all', rows: jobs }];

  return (
    <div data-testid="estimate-job-list">
      {/* The search is back as an icon in the bar above (Wave D words). It is
          the way to a template without knowing which group it is filed under,
          and it knows the customer's words. While it holds a query the dial
          steps aside and the cards below are the matches, best first.

          The dial takes its place: nineteen templates under six headings is a
          page you scroll past, and the same nineteen behind six wedges is a
          page where the first thing you do is choose. `EstimateCards` draws
          only the open group's rows. */}
      {dial}

      {/* The rows themselves. Nineteen templates that differ only in their
          wording is a list nobody scans — they read it top to bottom or give
          up — and picking one of them was all this list ever let you do.
          `EstimateCards` renders the same rows as something you can tick,
          configure in place and total up, which is what quoting a real job
          needs: a bathroom is tiling and plumbing and painting. */}
      {cards}

      {/* Under the cards, not over them: the rate field at the top of the
          cards stays where it always is, and the sentence sits where the
          rows would have been. */}
      {found && foundHere && foundHere.length === 0 && (
        <p className="text-sm text-ink-muted text-center py-4" data-testid="estimate-search-none">
          {elsewhere.length ? t('est_search_here_none') : t('est_search_none')}
        </p>
      )}

      {elsewhere.length > 0 && (
        <div className="mt-5" data-testid="estimate-search-elsewhere">
          <h2 className="text-[9.5px] font-extrabold uppercase tracking-[.11em] text-ink-muted mb-2 px-0.5">
            {t('est_search_other')}
          </h2>
          <ul className="space-y-1.5">
            {elsewhere.map((j) => (
              <li key={j.key}>
                <button type="button" onClick={j.go}
                        className="w-full min-h-[48px] flex items-center gap-3 px-3 py-2 rounded-xl
                                   border border-ink/10 bg-white text-left hover:border-ink/30">
                  <span className="flex-1 min-w-0">
                    <span className="block text-[14px] font-bold text-ink truncate">{j.label}</span>
                    <span className="block text-[12px] text-ink-muted truncate">{j.tradeLabel}</span>
                  </span>
                  <ArrowLeft size={16} className="shrink-0 rotate-180 text-ink-muted" aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}

      {jobs.length === 0 && !found && (
        <p className="text-sm text-ink-muted text-center py-8" data-testid="estimate-empty">
          {t('est_no_templates')}
        </p>
      )}
    </div>
  );
}

/** The section heading in the interface language, German as the fallback —
 *  the catalogue is written in German and that is a real answer, not a
 *  missing one. */
function sectionLabel(sec, lang) {
  return (lang && lang !== 'de' && sec.labels?.[lang]) || sec.label_de;
}
function Chip({ active, onClick, children }) {
  return (
    <button type="button" onClick={onClick}
            className={`shrink-0 text-xs px-3 py-1.5 rounded-full border transition ${
              active ? 'bg-ink text-paper border-ink' : 'bg-paper text-ink-muted border-sm-border'}`}>
      {children}
    </button>
  );
}

/** "Meine Pakete" and "Zuletzt verwendet" (Wave E P01, calc_tool-16): the
 *  position sets this business saved, most recently used first, and the
 *  templates of its last quotes, each one tap from the calculation; and
 *  "Als Paket speichern" for what is ticked now. Nothing at all while there
 *  is nothing to offer. */
function PackagesRow({ t, packages, recent, canSave, onSave, onOpen, onDelete, onRecent, wrap = false }) {
  const [naming, setNaming] = useState(false);
  const [name, setName] = useState('');
  const [busy, setBusy] = useState(false);
  if (!packages.length && !recent.length && !canSave) return null;
  const chip = 'shrink-0 inline-flex items-center gap-1 rounded-full border px-2.5 min-h-[32px] '
    + 'text-[12px] font-bold';
  const save = async () => {
    const n = name.replace(/\s+/g, ' ').trim();
    if (!n || busy) return;
    setBusy(true);
    const done = await onSave(n);
    setBusy(false);
    if (done) { setNaming(false); setName(''); }
  };
  return (
    <div className={wrap ? 'space-y-1.5' : 'mb-3 space-y-1.5'} data-testid="estimate-packages">
      {packages.length > 0 && (
        <div className={`flex items-center gap-1.5 pb-0.5 ${wrap ? 'flex-wrap' : 'overflow-x-auto'}`}>
          <span className="shrink-0 flex items-center gap-1 text-[10px] font-extrabold uppercase
                           tracking-[.06em] text-ink-muted">
            <Package size={12} aria-hidden="true" /> {t('est_pkg_mine')}
          </span>
          {packages.map((p) => (
            <span key={p.id} className={`${chip} border-teal/35 bg-paper text-teal pr-1 max-w-full`}>
              <button type="button" onClick={() => onOpen(p)} data-testid={`estimate-pkg-${p.id}`}
                      className="min-w-0 truncate"
                      title={t('est_pkg_open_hint', { n: p.positions.length })}>
                {p.name} <span className="font-semibold text-ink-muted">· {p.positions.length}</span>
              </button>
              <button type="button" onClick={() => onDelete(p)} aria-label={t('est_pkg_delete')}
                      title={t('est_pkg_delete')} data-testid={`estimate-pkg-delete-${p.id}`}
                      className="ml-0.5 h-6 w-6 rounded-full text-ink-muted hover:text-red-warn">
                <X size={12} className="mx-auto" aria-hidden="true" />
              </button>
            </span>
          ))}
        </div>
      )}
      {recent.length > 0 && (
        <div className={`flex items-center gap-1.5 pb-0.5 ${wrap ? 'flex-wrap' : 'overflow-x-auto'}`}>
          <span className="shrink-0 flex items-center gap-1 text-[10px] font-extrabold uppercase
                           tracking-[.06em] text-ink-muted">
            <History size={12} aria-hidden="true" /> {t('est_recent')}
          </span>
          {recent.map((j) => (
            <button key={j.key} type="button" onClick={() => onRecent(j.key)}
                    data-testid={`estimate-recent-${j.key}`}
                    className={`${chip} border-sm-border bg-paper text-ink max-w-full`}>
              <Plus size={11} aria-hidden="true" className="shrink-0" /> <span className="truncate">{j.label || j.label_de}</span>
            </button>
          ))}
        </div>
      )}
      {canSave && !naming && (
        <button type="button" onClick={() => setNaming(true)} data-testid="estimate-pkg-save"
                className="flex items-center gap-1 text-[11.5px] font-bold text-navy">
          <Package size={12} aria-hidden="true" /> {t('est_pkg_save')}
        </button>
      )}
      {canSave && naming && (
        <div className="flex items-center gap-1.5">
          <input type="text" value={name} maxLength={80} autoFocus
                 onChange={(e) => setName(e.target.value)}
                 onKeyDown={(e) => { if (e.key === 'Enter') save(); if (e.key === 'Escape') setNaming(false); }}
                 placeholder={t('est_pkg_name_ph')} aria-label={t('est_pkg_name')}
                 data-testid="estimate-pkg-name"
                 className="min-w-0 flex-1 rounded-[9px] border border-rule bg-paper px-2.5 py-1.5
                            text-[13px] text-ink outline-none focus:border-navy/40" />
          <button type="button" onClick={save} disabled={!name.trim() || busy}
                  data-testid="estimate-pkg-save-confirm"
                  className="shrink-0 min-h-[34px] rounded-[9px] bg-teal px-3 text-[12px] font-bold
                             text-paper disabled:opacity-50">
            {busy ? <Loader2 size={13} className="animate-spin" /> : t('est_pkg_save_short')}
          </button>
          <button type="button" onClick={() => setNaming(false)} aria-label={t('ui_close')}
                  className="shrink-0 h-[34px] w-[34px] rounded-[9px] text-ink-muted">
            <X size={14} className="mx-auto" aria-hidden="true" />
          </button>
        </div>
      )}
    </div>
  );
}

/** Who this calculation is for, with the one control that changes it. */
function CustomerBar({ customer, t, onPick }) {
  const name = customer ? (customer.company_name || customer.name) : '';
  const where = customer ? [customer.postal_code, customer.city].filter(Boolean).join(' ') : '';
  return (
    <div className="mb-3 flex items-center gap-3 rounded-[12px] border border-sm-border bg-row px-3 py-2"
         data-testid="estimate-customer">
      <div className="min-w-0 flex-1">
        <p className="text-[10px] font-extrabold uppercase tracking-[0.05em] text-ink-muted">
          {t('cp_for')}
        </p>
        <p className={`text-[13.5px] font-bold truncate ${customer ? 'text-ink' : 'text-ink-muted'}`}>
          {customer ? [name, where].filter(Boolean).join(' · ') : t('cp_nobody')}
        </p>
      </div>
      <button type="button" onClick={onPick} data-testid="estimate-customer-pick"
              className="shrink-0 min-h-[40px] px-3 rounded-[10px] border border-teal/35 bg-paper
                         text-[12.5px] font-bold text-teal">
        {customer ? t('job_cust_change') : t('job_cust_pick')}
      </button>
    </div>
  );
}


function AccuracyCard({ data, open, onToggle, onRecalibrate, calibrating }) {
  const boss = useIsBoss();
  // Its own translator, for the same reason as its siblings above: `t` lives
  // in the default export's scope and this is not a child of it.
  const { t } = useLang();
  if (!data || !data.jobs_measured) return null;
  const o = data.overall;
  const enough = o?.applies;
  return (
    <div className="card-lg mb-4" data-testid="estimate-accuracy">
      <button type="button" onClick={onToggle} className="w-full text-left">
        <p className="text-xs text-ink-muted flex items-center gap-1">
          <TrendingUp size={12} />{t('est_accuracy_title')}
        </p>
        <div className="flex items-baseline justify-between gap-3 mt-1">
          <p className="font-headings font-bold text-ink text-xl">
            {data.realised_hourly_all != null
              ? `${fmtEur2(data.realised_hourly_all)} / h tatsächlich`
              : `${data.jobs_measured} Aufträge gemessen`}
          </p>
          <span className="text-xs text-ink-muted">
            {data.jobs_measured === 1 ? t('est_jobs_one')
              : t('est_jobs_many', { n: data.jobs_measured })}
          </span>
        </div>
        {/* The gap between the rate on the quote and the rate the hours
            actually earned is the number almost nobody computes for
            themselves, and it is usually the lower one. */}
        {o && (
          <p className="text-xs text-ink-muted mt-1">
            {enough
              ? t('est_factor_help', { f: fmtNum(o.hours_factor, 2) })
              : t('est_factor_pending', { n: data.min_samples - (o.samples || 0) })}
          </p>
        )}
      </button>

      {open && (
        <div className="mt-3 space-y-1">
          {/* Rebuilt from scratch, not nudged — so correcting one bad timer
              entry actually fixes the figure. The endpoint existed and had no
              caller, which left the loop closed on the server and open on the
              screen. */}
          {boss && <button type="button" onClick={onRecalibrate} disabled={calibrating}
                  className="btn-ghost text-xs mb-2" data-testid="estimate-recalibrate">
            {calibrating
              ? <Loader2 size={12} className="animate-spin" />
              : <RefreshCw size={12} />}
            {t('est_recalculate')}
          </button>}
          {data.jobs.map((j) => (
            <div key={j.estimate_id}
                 className={`flex items-baseline justify-between gap-2 text-xs py-1
                             border-b border-sm-border/60 ${j.excluded ? 'opacity-50' : ''}`}>
              <span className="text-ink truncate">{j.job_number || j.title}</span>
              <span className="text-ink-muted whitespace-nowrap">
                {fmtNum(j.predicted_hours)} → {fmtNum(j.actual_hours)} h
                {j.excluded
                  ? ' · ausgeschlossen'
                  : ` · ×${fmtNum(j.ratio, 2)}`}
              </span>
            </div>
          ))}
          {data.jobs.some((j) => j.excluded) && (
            // Shown rather than silently dropped, so a forgotten timer can be
            // found and corrected instead of quietly skewing nothing.
            <p className="text-[11px] text-ink-muted pt-1">
              {t('est_excluded_help')}
            </p>
          )}
        </div>
      )}
    </div>
  );
}


/**
 * What this business charges, and the evidence for it.
 *
 * `GET/PUT/DELETE /api/profile/pro/rates` were mounted, tested and called by
 * nothing — so the input every estimate, quote line and invoice default
 * depends on had no screen at all. The rates are learned from accepted quotes
 * (median over samples), which means the cold start is covered; what was
 * missing was any way to see them or correct one.
 */
function RateCard({ rates, open, onToggle, onSave, onReset }) {
  /* Its own translator. `t` lives in the default export's scope and these
     are siblings, not children of it — calling it here threw
     "t is not defined" the instant a template was opened, and the error
     boundary took the whole calculation screen with it. Every trade,
     every one of the 109 templates. */
  const { t } = useLang();

  const [editing, setEditing] = useState(null);
  const [value, setValue] = useState('');
  const [busy, setBusy] = useState(false);

  if (!rates || rates.length === 0) return null;

  const commit = async (r) => {
    const amount = parseFloat(value);
    if (!(amount > 0)) { setEditing(null); return; }
    setBusy(true);
    try { await onSave(r.key, amount, r.label, r.unit); }
    finally { setBusy(false); setEditing(null); }
  };

  const manual = rates.filter((r) => r.is_manual).length;

  return (
    <div className="card-lg mb-4" data-testid="estimate-rates">
      <button type="button" onClick={onToggle} className="w-full text-left">
        <p className="text-xs text-ink-muted flex items-center gap-1">
          <Coins size={12} />{t('est_rates_title')}
        </p>
        <div className="flex items-baseline justify-between gap-3 mt-1">
          <p className="font-headings font-bold text-ink text-xl">
            {rates.length === 1 ? t('est_prices_one')
              : t('est_prices_many', { n: rates.length })}
          </p>
          <span className="text-xs text-ink-muted">
            {manual > 0 ? t('est_rates_manual', { n: manual }) : t('est_rates_learned')}
          </span>
        </div>
      </button>

      {open && (
        <div className="mt-3 space-y-1">
          {rates.map((r) => (
            <div key={r.key}
                 className="flex items-center justify-between gap-2 text-xs py-1.5
                            border-b border-sm-border/60"
                 data-testid={`estimate-rate-${r.key}`}>
              <span className="text-ink min-w-0">
                {r.label || r.key}
                <span className="block text-[11px] text-ink-muted">
                  {/* The spread, because a rate built from prices between 38
                      and 92 means something different from one built from
                      prices between 61 and 64. */}
                  {r.n_samples > 0
                    ? (r.n_samples === 1 ? t('est_quotes_one')
                      : t('est_quotes_many', { n: r.n_samples }))
                      + (r.low != null && r.high != null && r.low !== r.high
                          ? ` · ${fmtEur2(r.low)}–${fmtEur2(r.high)}` : '')
                    : 'ohne Belege'}
                  {r.is_manual && ' · selbst gesetzt'}
                </span>
              </span>
              {editing === r.key ? (
                <span className="flex items-center gap-1 shrink-0">
                  {/* NumberField: "65,50" in type="number" arrived as 6550. */}
                  <NumberField
                    min={0} autoFocus
                    className="input h-8 w-24 text-xs" value={value === '' ? null : Number(value)}
                    onChange={(v) => setValue(v == null ? '' : String(v))}
                    onKeyDown={(e) => { if (e.key === 'Enter') commit(r); }}
                    aria-label={r.label || r.key}
                  />
                  <button type="button" className="btn-primary h-8 px-2 text-xs"
                          disabled={busy} onClick={() => commit(r)}>
                    <Check size={12} />
                  </button>
                </span>
              ) : (
                <span className="flex items-center gap-2 shrink-0">
                  <span className="text-ink font-medium whitespace-nowrap">
                    {fmtEur2(r.amount)}{r.unit ? ` / ${r.unit}` : ''}
                  </span>
                  <button type="button"
                          className="text-ink-muted hover:text-teal p-1"
                          aria-label={t('est_change_price')} title={t('est_change_price')}
                          onClick={() => { setEditing(r.key); setValue(String(r.amount)); }}>
                    <Pencil size={12} />
                  </button>
                  {r.is_manual && (
                    // Reverting restores the learned median; the samples kept
                    // accruing underneath the override the whole time.
                    <button type="button"
                            className="text-ink-muted hover:text-red-warn p-1"
                            aria-label={t('est_reset_learned')}
                            title={t('est_reset_learned')}
                            onClick={() => onReset(r.key)}>
                      <RotateCcw size={12} />
                    </button>
                  )}
                </span>
              )}
            </div>
          ))}
          <p className="text-[11px] text-ink-muted pt-2">
            {t('est_manual_price_help')}
          </p>
        </div>
      )}
    </div>
  );
}



/* Above the cards when the calculation belongs to an enquiry: whose it is,
   what the website showed the visitor, and whether the figure here is the
   same one — the same answers priced with the same rates give the same
   range (anfragenLogic.grossRange is the widget's rounding). */
function AnfrageBanner({ a, live, t, priced }) {
  const p = a.price || { kind: 'none' };
  const now = priced && live ? grossRange(live.net, live.vat) : null;
  const compared = p.kind === 'shown' || p.kind === 'unknown';
  const same = now && compared && now.low === p.low && now.high === p.high;
  return (
    <div className="mb-3 rounded-[12px] border border-teal/30 bg-teal/[.06] px-3 py-2.5 grid gap-1"
         data-testid="estimate-anfrage" role="status">
      <div className="flex items-start gap-2">
        <p className="min-w-0 flex-1 text-[13px] font-bold text-ink">
          {t('anf_est_from', { n: a.number || '', name: a.name || '' })}
        </p>
        <Link to={`/anfragen/${a.id}`} className="shrink-0 text-[12.5px] font-semibold text-teal"
              data-testid="estimate-anfrage-back">{t('anf_est_back')}</Link>
      </div>
      {(p.kind === 'shown' || p.kind === 'unknown') && (
        <p className="text-[12.5px] text-ink" data-testid="estimate-anfrage-shown">
          {t(p.kind === 'shown' ? 'anf_est_shown' : 'anf_est_recomputed', { r: rangeText(p.low, p.high) })}
        </p>
      )}
      {p.kind === 'visit' && <p className="text-[12.5px] text-ink">{t('anf_est_visit')}</p>}
      {a.notOffered && <p className="text-[12.5px] text-amber-text font-semibold">{t('anf_est_not_offered')}</p>}
      {!a.notOffered && !priced && <p className="text-[12.5px] text-ink-muted">{t('anf_est_none')}</p>}
      {now && (
        <p className={`text-[12.5px] font-semibold ${!compared ? 'text-ink' : same ? 'text-green-text' : 'text-amber-text'}`}
           data-testid="estimate-anfrage-now" data-same={same ? '1' : '0'}>
          {t(!compared ? 'anf_est_now' : same ? 'anf_est_now_same' : 'anf_est_now_diff', { r: rangeText(now.low, now.high) })}
        </p>
      )}
    </div>
  );
}
