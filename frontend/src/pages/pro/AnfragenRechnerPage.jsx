import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import {
  AlertCircle, ArrowLeft, Calculator, Check, CheckCircle2, Circle, Copy, ExternalLink, Globe,
  KeyRound, Loader2, MessageSquare, Palette, Phone, Plus, RefreshCw, ShieldCheck, Trash2, X,
} from 'lucide-react';
import api, { apiBase, formatError } from '../../api/client';
import { useLang } from '../../contexts/LangContext';
import { usePlan } from '../../contexts/PlanContext';
import { joinNames, planNamesFor } from '../../utils/planLogic';
import { savedOf, draftOf, sameDraft, jobKeysPatch } from './rechnerDraft.js';
import LoadError from '../../components/LoadError';
import useBusy from '../../hooks/useBusy';
import useDockHeight from '../../hooks/useDockHeight';
import useUnsavedGuard from '../../hooks/useUnsavedGuard';
import { showError } from '../../utils/showError';
import { clearanceItems, clearanceBlocksSwitchOn, licenceKey, dateDe } from '../../utils/speedToLead';

/**
 * Anfragen-Rechner settings (/settings/anfragen-rechner).
 *
 * The business's own website calculator: a visitor picks one of the
 * business's Leistungen, answers the questions the app's calculator asks,
 * sees a gross range from the business's own rates and sends an enquiry that
 * lands in its Anfragen. This page switches it on, lists the websites it may
 * run on, picks the Leistungen, sets headline / privacy URL / colour, shows
 * the snippet with a live preview and rotates the key.
 *
 * API: GET/PUT /api/calculator, POST /api/calculator/rotate-key (see the
 * backend's routes/calculator_routes.py). The server is the judge of what
 * blocks switching on (`missing`: trades, no_jobs, privacy_url,
 * allowed_origins); the page mirrors it live so each missing item is
 * explained where it is fixed.
 *
 * "Was zeigt das Widget?" (`mode`, migration 095): the price calculator, a
 * plain contact form (no prices, no Leistung, no trade needed) or both. It
 * saves at once; the embed snippet stays the same for every mode.
 *
 * "Freigabe" (migration 100): switching on also needs a confirmed e-mail
 * address and, where the widget shows prices, a verified Gewerbeschein and
 * "Preise bestätigt" (POST /api/calculator/confirm-rates). The server sends
 * `clearance_missing`; a widget that already runs is never switched off for
 * it, the page only says so (`flagged`) and the admin sees it in a list.
 *
 * "Kontakt für Besucher" is the only e-mail / phone the widget and the
 * snippet show. Until the Betrieb has saved it once, the fields hold the
 * profile's details as a suggestion; nothing is published before a save.
 */

const HEX = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i;
const EMAIL = /^[^\s@<>"',;]+@[^\s@<>"',;]+\.[^\s@<>"',;]{2,}$/;
const PHONE = /^[0-9+()\-/. ]{5,40}$/;
const WIDGET_PATH = '/widget/anfragen.js';
const MODES = ['calculator', 'contact', 'both'];
const modeOf = (d) => (MODES.includes(d?.mode) ? d.mode : 'calculator');

/* The draft holds only the fields saved with the "Speichern" bar. Websites
   and the on/off switch save at once: a website typed in and then forgotten
   in an unsaved draft would be the classic "it does not work on my site". */
/* www and non-www are stored as two origins and shown as one website. */
const siteKey = (origin) => origin.replace(/^(https?:\/\/)www\./i, '$1').toLowerCase();
const siteLabel = (origin) => siteKey(origin).replace(/^https:\/\//, '');

function groupSites(origins) {
  const map = new Map();
  (origins || []).forEach((o) => {
    const k = siteKey(o);
    if (!map.has(k)) map.set(k, []);
    map.get(k).push(o);
  });
  return [...map.entries()].map(([k, list]) => ({ key: k, label: siteLabel(k), origins: list }));
}

function plainDomain(raw) {
  return String(raw || '').trim().replace(/^https?:\/\//i, '').replace(/^www\./i, '').replace(/[/?#].*$/, '').toLowerCase();
}

function Section({ id, icon: Icon, title, hint, children, testid }) {
  return (
    <section id={id} className="card-lg hover:shadow-none" data-testid={testid} aria-labelledby={`${id}-h`}>
      <div className="flex items-start gap-3 mb-4">
        <span className="w-9 h-9 rounded-[12px] bg-teal/10 text-teal flex items-center justify-center shrink-0">
          <Icon size={18} />
        </span>
        <div className="min-w-0">
          <h2 id={`${id}-h`} className="font-headings font-bold text-ink text-lg leading-tight">{title}</h2>
          {hint && <p className="text-sm text-ink-muted mt-1">{hint}</p>}
        </div>
      </div>
      {children}
    </section>
  );
}

function Switch({ on, busy, onClick, label, describedBy }) {
  return (
    <button
      type="button" role="switch" aria-checked={on} aria-label={label} aria-describedby={describedBy}
      onClick={onClick} disabled={busy} data-testid="ar-switch"
      className={`relative inline-flex h-8 w-14 shrink-0 items-center rounded-full transition-colors
                  focus:outline-none focus-visible:ring-2 focus-visible:ring-teal focus-visible:ring-offset-2
                  disabled:opacity-60 ${on ? 'bg-teal' : 'bg-ink/25'}`}>
      <span className={`inline-block h-6 w-6 rounded-full bg-paper shadow transition-transform
                        ${on ? 'translate-x-7' : 'translate-x-1'}`} />
    </button>
  );
}

/* The real widget, loaded from this app's own origin and pointed at this
   app's API (whose own origin is always allowed), so the preview is exactly
   what a visitor gets. A fresh host element per mount: a shadow root cannot
   be attached twice. */
function WidgetPreview({ publicKey, lang, nonce }) {
  const box = useRef(null);
  useEffect(() => {
    const el = box.current;
    if (!el || !publicKey) return undefined;
    el.innerHTML = '';
    const host = document.createElement('div');
    host.setAttribute('data-sm-rechner', publicKey);
    host.setAttribute('data-api', apiBase || window.location.origin);
    if (lang !== 'de') host.setAttribute('data-lang', 'en');
    el.appendChild(host);
    if (window.SMRechner && window.SMRechner.mount) {
      window.SMRechner.mount(host);
    } else if (!document.querySelector('script[data-sm-widget]')) {
      const s = document.createElement('script');
      s.src = `${window.location.origin}${process.env.PUBLIC_URL || ''}${WIDGET_PATH}`;
      s.async = true;
      s.setAttribute('data-sm-widget', '');
      document.body.appendChild(s);
    } // else: the script is still loading and scans the page when it runs.
    return () => { el.innerHTML = ''; };
  }, [publicKey, lang, nonce]);
  return <div ref={box} data-testid="ar-preview-box" />;
}

export default function AnfragenRechnerPage() {
  const dock = useDockHeight();
  const { t, lang } = useLang();
  const { plan } = usePlan();
  const [data, setData] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [, once] = useBusy();
  const [draft, setDraft] = useState(null);
  const [saving, setSaving] = useState(false);
  const [toggling, setToggling] = useState(false);
  const [saveError, setSaveError] = useState('');
  const [switchNote, setSwitchNote] = useState('');
  const [site, setSite] = useState('');
  const [siteError, setSiteError] = useState('');
  const [siteBusy, setSiteBusy] = useState(false);
  const [jobFilter, setJobFilter] = useState('');
  const [confirmRotate, setConfirmRotate] = useState(false);
  const [rotating, setRotating] = useState(false);
  const [nonce, setNonce] = useState(0);
  const [contactTouched, setContactTouched] = useState(false);
  const [modeBusy, setModeBusy] = useState(false);
  const [modeError, setModeError] = useState('');
  const [confirming, setConfirming] = useState(false);
  const [rateError, setRateError] = useState('');
  const siteInput = useRef(null);
  const privacyInput = useRef(null);
  const jobsBox = useRef(null);

  /* `keepDraft`: a save that does not come from the save bar (mode,
     websites) keeps what the Betrieb typed and has not saved yet. */
  const apply = useCallback((d, keepDraft = false) => {
    setData(d);
    if (!keepDraft) {
      setDraft(draftOf(d));
      setContactTouched(false);
    }
    setNonce((n) => n + 1);
  }, []);

  const load = useCallback(async () => {
    setLoadError(null);
    try {
      const { data: d } = await api.get('/api/calculator', { params: { lang } });
      apply(d);
    } catch (e) {
      setLoadError(e);
    }
  }, [lang, apply]);
  useEffect(() => { load(); }, [load]);

  const saved = useMemo(() => (data ? savedOf(data) : null), [data]);
  const dirty = !!(draft && saved && !sameDraft(draft, saved));
  // A website typed in but not added yet counts too.
  useUnsavedGuard(dirty || !!site.trim());
  const jobsInvalid = !!(draft && modeOf(data) !== 'contact' && !draft.allJobs && draft.job_keys.length === 0);
  const accentInvalid = !!(draft && draft.accent && !HEX.test(draft.accent.trim()));
  const emailInvalid = !!(draft && draft.contact_email.trim() && !EMAIL.test(draft.contact_email.trim()));
  const phoneInvalid = !!(draft && draft.contact_phone.trim()
    && (!PHONE.test(draft.contact_phone.trim()) || draft.contact_phone.replace(/\D/g, '').length < 5));
  const contactInvalid = emailInvalid || phoneInvalid;
  const blocked = jobsInvalid || accentInvalid || contactInvalid;
  /* The suggestion is on screen but not published yet. */
  const contactPending = !!(data && !data.contact_saved && draft && contactTouched
    && (draft.contact_email.trim() || draft.contact_phone.trim()));
  const suggestion = data?.contact_suggestion || {};
  const canAdopt = !!(data && !data.contact_saved && !contactTouched && draft
    && !draft.contact_email.trim() && !draft.contact_phone.trim()
    && (suggestion.email || suggestion.phone));

  /* What still blocks switching on, live: the server's trades flag, the
     Leistungen as ticked, the websites as saved, and the privacy URL as
     typed. */
  const mode = modeOf(data);
  const missing = useMemo(() => {
    if (!data || !draft) return [];
    const m = [];
    // Trades and Leistungen matter only for the calculator alone: the
    // contact form always has something to offer.
    if (modeOf(data) === 'calculator') {
      if (!data.trades_set) m.push('trades');
      else {
        const offered = new Set((data.available_jobs || []).map((j) => j.key));
        const chosen = draft.allJobs ? [...offered] : draft.job_keys.filter((k) => offered.has(k));
        if (!chosen.length) m.push('no_jobs');
      }
    }
    if (!(data.allowed_origins || []).length) m.push('allowed_origins');
    if (!draft.privacy_url.trim()) m.push('privacy_url');
    return m;
  }, [data, draft]);

  // "Bitte zuerst …" goes once nothing is missing any more.
  useEffect(() => { if (!missing.length) setSwitchNote(''); }, [missing.length]);

  /* `withContact`: the visitor contact is published only by a save the
     Betrieb makes on purpose — the save bar, or the switch after they
     edited the contact themselves; never the untouched suggestion. */
  const payloadFromDraft = (withContact = true) => ({
    headline: draft.headline.trim() || null,
    privacy_url: draft.privacy_url.trim() || null,
    accent: draft.accent.trim() ? (draft.accent.trim().startsWith('#') ? draft.accent.trim() : `#${draft.accent.trim()}`) : null,
    ...jobKeysPatch(draft, saved),
    ...(withContact ? {
      contact_email: draft.contact_email.trim() || null,
      contact_phone: draft.contact_phone.trim() || null,
    } : {}),
  });

  const put = async (body, keepDraft = false) => {
    const { data: d } = await api.put('/api/calculator', body, { params: { lang } });
    apply(d, keepDraft);
    return d;
  };

  const save = () => once(async () => {
    if (blocked) return;
    setSaving(true); setSaveError('');
    try {
      await put(payloadFromDraft(contactTouched || !!data.contact_saved));
      toast.success(t('rch_saved'));
    } catch (e) {
      setSaveError(showError(e));
    } finally { setSaving(false); }
  });

  const focusMissing = (what) => {
    if (what === 'allowed_origins') { siteInput.current?.focus(); siteInput.current?.scrollIntoView({ block: 'center' }); }
    if (what === 'privacy_url') { privacyInput.current?.focus(); privacyInput.current?.scrollIntoView({ block: 'center' }); }
    if (what === 'no_jobs') {
      const box = jobsBox.current;
      box?.scrollIntoView({ block: 'start' });
      box?.querySelector('input')?.focus({ preventScroll: true });
    }
  };

  const toggle = () => once(async () => {
    if (!data) return;
    const next = !data.enabled;
    setSwitchNote('');
    if (next && missing.length) {
      setSwitchNote(t('rch_needs_first'));
      focusMissing(missing.find((m) => m !== 'trades'));
      return;
    }
    if (next && clearanceBlocksSwitchOn(data)) {
      setSwitchNote(t('w2l_clear_first'));
      return;
    }
    setToggling(true);
    try {
      // Unsaved text goes with it, so "on" is never switched on a stale privacy URL.
      const body = dirty && !blocked
        ? { ...payloadFromDraft(contactTouched || !!data.contact_saved), enabled: next }
        : { enabled: next };
      await put(body);
      toast.success(next ? t('rch_switched_on') : t('rch_switched_off'));
    } catch (e) {
      setSwitchNote(showError(e));
    } finally { setToggling(false); }
  });

  const addSite = (ev) => { ev.preventDefault(); once(sendSite); };
  const sendSite = async () => {
    setSiteError('');
    const raw = site.trim();
    if (!raw) { setSiteError(t('rch_site_empty_input')); siteInput.current?.focus(); return; }
    const dom = plainDomain(raw);
    if (groupSites(data.allowed_origins).some((g) => plainDomain(g.label) === dom)) {
      setSiteError(t('rch_site_exists')); return;
    }
    setSiteBusy(true);
    try {
      await put({ allowed_origins: [...(data.allowed_origins || []), raw] }, true);
      setSite('');
      toast.success(t('rch_site_added'));
    } catch (e) {
      setSiteError(formatError(e));
      siteInput.current?.focus();
    } finally { setSiteBusy(false); }
  };

  const removeSite = async (group) => {
    setSiteError('');
    const rest = (data.allowed_origins || []).filter((o) => !group.origins.includes(o));
    if (data.enabled && rest.length === 0) { setSiteError(t('rch_site_last_enabled')); return; }
    setSiteBusy(true);
    try {
      await put({ allowed_origins: rest }, true);
      toast.success(t('rch_site_removed'));
    } catch (e) {
      setSiteError(formatError(e));
    } finally { setSiteBusy(false); }
  };

  const changeMode = async (next) => {
    if (!data || next === mode || modeBusy) return;
    setModeError('');
    setModeBusy(true);
    try {
      await put({ mode: next }, true);
      toast.success(t('w1c_mode_saved'));
    } catch (e) {
      setModeError(formatError(e));
    } finally { setModeBusy(false); }
  };

  /* "Preise bestätigt am …": the business checked the prices the
     calculator shows; confirming again moves the date. */
  const confirmRates = () => once(async () => {
    setConfirming(true); setRateError('');
    try {
      const { data: d } = await api.post('/api/calculator/confirm-rates', null, { params: { lang } });
      apply(d, true);
      toast.success(t('w2l_clear_rates_saved'));
    } catch (e) {
      setRateError(formatError(e));
    } finally { setConfirming(false); }
  });

  const copySnippet = async () => {
    try {
      await navigator.clipboard.writeText(data.embed_snippet);
      toast.success(t('rch_copied'));
    } catch {
      toast.error(t('rch_copy_failed'));
    }
  };

  const rotate = () => once(async () => {
    setRotating(true);
    try {
      const { data: d } = await api.post('/api/calculator/rotate-key', null, { params: { lang } });
      apply(d);
      setConfirmRotate(false);
      toast.success(t('rch_rotated'));
    } catch (e) {
      showError(e);
    } finally { setRotating(false); }
  });

  const jobsByTrade = useMemo(() => {
    const out = new Map();
    const q = jobFilter.trim().toLowerCase();
    (data?.available_jobs || []).forEach((j) => {
      if (q && !`${j.label} ${j.trade_label || ''}`.toLowerCase().includes(q)) return;
      const k = j.trade_label || j.trade;
      if (!out.has(k)) out.set(k, []);
      out.get(k).push(j);
    });
    return [...out.entries()];
  }, [data, jobFilter]);

  const setD = (patch) => setDraft((d) => ({ ...d, ...patch }));
  const toggleJob = (key) => setDraft((d) => ({
    ...d, job_keys: d.job_keys.includes(key) ? d.job_keys.filter((k) => k !== key) : [...d.job_keys, key],
  }));

  if (loadError && !data) {
    return (
      <div className="min-h-screen bg-cream pb-24 md:pb-12">
        <div className="page-container py-6 max-w-3xl">
          <div data-testid="ar-load-error">
            <LoadError error={loadError} title={t('rch_load_failed')} onRetry={load} />
          </div>
        </div>
      </div>
    );
  }

  if (!data || !draft) {
    return (
      <div className="min-h-screen bg-cream flex items-center justify-center" data-testid="ar-loading">
        <Loader2 className="animate-spin text-teal" size={28} aria-label={t('rch_loading')} />
      </div>
    );
  }

  const sites = groupSites(data.allowed_origins);
  const allJobs = data.available_jobs || [];
  const needs = {
    trades: { text: t('rch_need_trades'), action: <Link to="/settings?tab=services_areas" className="font-semibold text-teal underline">{t('rch_need_trades_link')}</Link> },
    allowed_origins: { text: t('rch_need_sites'), action: <button type="button" className="font-semibold text-teal underline" onClick={() => focusMissing('allowed_origins')}>{t('rch_fix')}</button> },
    privacy_url: { text: t('rch_need_privacy'), action: <button type="button" className="font-semibold text-teal underline" onClick={() => focusMissing('privacy_url')}>{t('rch_fix')}</button> },
    no_jobs: allJobs.length
      ? { text: t('rch_need_jobs'), action: <button type="button" className="font-semibold text-teal underline" onClick={() => focusMissing('no_jobs')} data-testid="ar-fix-jobs">{t('rch_need_jobs_link')}</button> }
      : { text: t('rch_need_jobs_none'), action: <Link to="/settings?tab=services_areas" className="font-semibold text-teal underline">{t('rch_need_trades_link')}</Link> },
  };
  const checklist = mode === 'calculator'
    ? ['trades', 'no_jobs', 'allowed_origins', 'privacy_url']
    : ['allowed_origins', 'privacy_url'];
  // "no_jobs" is open whenever there is no trade either: nothing is on offer.
  const isOpen = (k) => missing.includes(k) || (k === 'no_jobs' && missing.includes('trades'));
  const brokenWhileOn = data.enabled && (data.missing || []).length > 0;
  const clearance = clearanceItems(data);
  const clearanceText = {
    email_verified: (done) => t(done ? 'w2l_clear_email' : 'w2l_clear_email_open'),
    licence: (done, item) => t(licenceKey(item.status)),
    rates: (done, item) => (done
      ? t('w2l_clear_rates_done', { date: dateDe(item.date) })
      : t('w2l_clear_rates_open')),
  };
  const clearanceAction = {
    email_verified: null,
    licence: <Link to="/settings?tab=services_areas" className="font-semibold text-teal underline">{t('w2l_clear_licence_link')}</Link>,
    rates: <Link to="/estimate" className="font-semibold text-teal underline">{t('w2l_clear_rates_link')}</Link>,
  };
  const accentShown = HEX.test(draft.accent.trim()) ? (draft.accent.trim().startsWith('#') ? draft.accent.trim() : `#${draft.accent.trim()}`) : '#1e405a';

  return (
    <div className="min-h-screen bg-cream pb-32 md:pb-24" data-testid="anfragen-rechner-page">
      <div className="page-container py-6 max-w-3xl">
        <Link to="/settings" className="inline-flex items-center gap-1.5 min-h-[44px] text-sm text-ink-muted hover:text-ink -mt-2 mb-1"
              data-testid="ar-back">
          <ArrowLeft size={15} />{t('rch_back')}
        </Link>
        <div className="mb-6">
          <h1 className="text-3xl font-headings font-bold text-ink">{t('rch_title')}</h1>
          <p className="text-ink-muted text-sm mt-1">{t('rch_subtitle')}</p>
        </div>

        {/* The widget is in Solo Plus and Team Plus (and the trial). On any
            other plan enquiries are accepted but held until it changes (P5). */}
        {plan && !plan.features?.widget && (
          <Link to="/billing" data-testid="ar-widget-plan-note"
                className="mb-5 block rounded-[14px] px-4 py-3 text-[14px] leading-5 text-[#7a4a10] bg-[#fbeee0] border border-[#ecd2ad]">
            <span className="font-semibold">{t('w1t_widget_note', { plans: joinNames(planNamesFor(plan, 'widget'), t('w1t_or')) })}</span>
            {' '}{t('w1t_widget_note_held')}
          </Link>
        )}

        <div className="space-y-5">
          {/* 1 · On / off, with what is still missing */}
          <Section id="ar-status" icon={Calculator} title={t('rch_status_title')} testid="ar-status">
            <div className="flex items-center justify-between gap-4 rounded-[14px] border border-sm-border bg-cream-soft px-4 py-3">
              <div className="min-w-0">
                <p className="font-semibold text-ink" data-testid="ar-state">{data.enabled ? t('rch_on') : t('rch_off')}</p>
                <p id="ar-state-hint" className="text-sm text-ink-muted mt-0.5">{data.enabled ? t('rch_on_hint') : t('rch_off_hint')}</p>
              </div>
              <Switch on={data.enabled} busy={toggling} onClick={toggle} label={t('rch_switch_label')} describedBy="ar-state-hint ar-checklist" />
            </div>
            {switchNote && (
              <p role="alert" className="mt-3 text-sm text-red-text flex items-start gap-2" data-testid="ar-switch-note">
                <AlertCircle size={16} className="shrink-0 mt-0.5" />{switchNote}
              </p>
            )}
            {brokenWhileOn && (
              <p role="alert" className="mt-3 text-sm text-red-text flex items-start gap-2" data-testid="ar-on-broken">
                <AlertCircle size={16} className="shrink-0 mt-0.5" />{t('rch_on_but_missing')}
              </p>
            )}
            {(!data.enabled || brokenWhileOn) && (
              <div id="ar-checklist" className="mt-4" data-testid="ar-checklist">
                <p className="text-sm font-semibold text-ink mb-2">{missing.length ? t('rch_needs_title') : t('rch_ready')}</p>
                <ul className="space-y-2">
                  {checklist.map((k) => {
                    const done = !isOpen(k);
                    return (
                      <li key={k} className="flex items-start gap-2.5 text-sm" data-testid={`ar-need-${k}`}>
                        {done
                          ? <CheckCircle2 size={18} className="text-green-text shrink-0 mt-0.5" aria-label={t('rch_done')} />
                          : <Circle size={18} className="text-ink-faint shrink-0 mt-0.5" aria-label={t('rch_open')} />}
                        <span className={done ? 'text-ink-muted' : 'text-ink'}>
                          {needs[k].text}{!done && <> {needs[k].action}</>}
                        </span>
                      </li>
                    );
                  })}
                </ul>
              </div>
            )}
          </Section>

          {/* 1a · Freigabe: confirmed address, Gewerbeschein, prices (migration 100) */}
          <Section id="ar-clearance" icon={ShieldCheck} title={t('w2l_clear_title')} hint={t('w2l_clear_hint')} testid="ar-clearance">
            {data.flagged && (
              <p role="alert" className="mb-3 text-sm text-amber-text flex items-start gap-2" data-testid="ar-flagged">
                <AlertCircle size={16} className="shrink-0 mt-0.5" />{t('w2l_clear_flagged')}
              </p>
            )}
            <ul className="space-y-2">
              {clearance.map((item) => (
                <li key={item.key} className="flex items-start gap-2.5 text-sm" data-testid={`ar-clear-${item.key}`}>
                  {item.done
                    ? <CheckCircle2 size={18} className="text-green-text shrink-0 mt-0.5" aria-label={t('rch_done')} />
                    : <Circle size={18} className="text-ink-faint shrink-0 mt-0.5" aria-label={t('rch_open')} />}
                  <span className={item.done ? 'text-ink-muted' : 'text-ink'}>
                    {clearanceText[item.key](item.done, item)}
                    {!item.done && clearanceAction[item.key] && <> {clearanceAction[item.key]}</>}
                  </span>
                </li>
              ))}
            </ul>
            {clearance.some((i) => i.key === 'rates') && (
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <button type="button" className="btn-secondary" onClick={confirmRates} disabled={confirming}
                        data-testid="ar-confirm-rates">
                  {confirming ? <Loader2 size={15} className="animate-spin" /> : <Check size={15} />}
                  {t('w2l_clear_rates_confirm')}
                </button>
                <span className="text-xs text-ink-muted">{t('w2l_clear_rates_confirm_hint')}</span>
              </div>
            )}
            {rateError && (
              <p role="alert" className="mt-3 text-sm text-red-text flex items-start gap-2" data-testid="ar-rates-error">
                <AlertCircle size={16} className="shrink-0 mt-0.5" />{rateError}
              </p>
            )}
          </Section>

          {/* 1b · What the widget shows */}
          <Section id="ar-mode" icon={MessageSquare} title={t('w1c_mode_title')} hint={t('w1c_mode_hint')} testid="ar-mode">
            <fieldset disabled={modeBusy} aria-describedby={modeError ? 'ar-mode-err' : undefined}>
              <legend className="sr-only">{t('w1c_mode_title')}</legend>
              <div className="grid gap-2">
                {MODES.map((m) => (
                  <label key={m} className={`flex items-start gap-3 rounded-[14px] border px-3.5 py-3 cursor-pointer
                                            ${mode === m ? 'border-teal bg-teal/5' : 'border-sm-border'}`}>
                    <input type="radio" name="ar-mode" className="mt-1 accent-teal" checked={mode === m}
                           onChange={() => changeMode(m)} data-testid={`ar-mode-${m}`} />
                    <span>
                      <span className="block text-sm font-semibold text-ink">{t(`w1c_mode_${m}`)}</span>
                      <span className="block text-xs text-ink-muted mt-0.5">{t(`w1c_mode_${m}_hint`)}</span>
                    </span>
                  </label>
                ))}
              </div>
            </fieldset>
            {modeBusy && <Loader2 size={15} className="animate-spin text-teal mt-2" aria-label={t('rch_saving')} />}
            {modeError && (
              <p id="ar-mode-err" role="alert" className="mt-3 text-sm text-red-text flex items-start gap-2" data-testid="ar-mode-error">
                <AlertCircle size={16} className="shrink-0 mt-0.5" />{modeError}
              </p>
            )}
          </Section>

          {/* 2 · Websites */}
          <Section id="ar-sites" icon={Globe} title={t('rch_sites_title')} hint={t('rch_sites_hint')} testid="ar-sites">
            <form onSubmit={addSite} className="flex flex-col sm:flex-row gap-2" noValidate>
              <label htmlFor="ar-site-input" className="sr-only">{t('rch_site_label')}</label>
              <input id="ar-site-input" ref={siteInput} className="input flex-1" value={site}
                     onChange={(e) => { setSite(e.target.value); setSiteError(''); }}
                     placeholder={t('rch_site_ph')} inputMode="url" autoCapitalize="off" autoCorrect="off" spellCheck={false}
                     aria-invalid={!!siteError} aria-describedby={siteError ? 'ar-site-err' : undefined}
                     data-testid="ar-site-input" />
              <button type="submit" className="btn-primary shrink-0" disabled={siteBusy} data-testid="ar-site-add">
                {siteBusy ? <Loader2 size={15} className="animate-spin" /> : <Plus size={15} />}{t('rch_site_add')}
              </button>
            </form>
            {siteError && <p id="ar-site-err" role="alert" className="text-sm text-red-text mt-2" data-testid="ar-site-error">{siteError}</p>}
            {sites.length === 0 ? (
              <p className="text-sm text-ink-muted mt-3" data-testid="ar-sites-empty">{t('rch_sites_empty')}</p>
            ) : (
              <ul className="mt-3 divide-y divide-sm-border rounded-[14px] border border-sm-border" data-testid="ar-sites-list">
                {sites.map((g) => (
                  <li key={g.key} className="flex items-center gap-3 px-3.5 py-2.5">
                    <Globe size={16} className="text-ink-muted shrink-0" />
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-semibold text-ink truncate">{g.label}</p>
                      {g.origins.length > 1 && <p className="text-xs text-ink-muted">{t('rch_site_both')}</p>}
                    </div>
                    <button type="button" onClick={() => removeSite(g)} disabled={siteBusy}
                            className="tap-44 w-10 h-10 rounded-full flex items-center justify-center text-ink-muted hover:text-red-warn hover:bg-red-warn/10
                                       focus:outline-none focus-visible:ring-2 focus-visible:ring-teal"
                            aria-label={t('rch_site_remove', { host: g.label })} data-testid={`ar-site-remove-${g.label}`}>
                      <Trash2 size={16} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Section>

          {/* 3 · Leistungen */}
          <Section id="ar-jobs" icon={Check} title={t('rch_jobs_title')} hint={t('rch_jobs_hint')} testid="ar-jobs">
            <div ref={jobsBox} className="scroll-mt-24">
            {mode === 'contact' ? (
              <p className="text-sm text-ink-muted" data-testid="ar-jobs-contact">{t('w1c_jobs_contact')}</p>
            ) : (<>
            {data.trades_set && allJobs.length > 0 && missing.includes('no_jobs') && !jobsInvalid && (
              <p role="alert" className="text-sm text-red-text mb-3 flex items-start gap-2" data-testid="ar-jobs-stale">
                <AlertCircle size={16} className="shrink-0 mt-0.5" />{t('rch_jobs_stale')}
              </p>
            )}
            {!data.trades_set || allJobs.length === 0 ? (
              <p className="text-sm text-ink-muted">
                {t('rch_jobs_no_trades')}{' '}
                <Link to="/settings?tab=services_areas" className="font-semibold text-teal underline">{t('rch_need_trades_link')}</Link>
              </p>
            ) : (
              <fieldset>
                <legend className="sr-only">{t('rch_jobs_title')}</legend>
                <div className="grid gap-2">
                  {[[true, t('rch_jobs_all'), t('rch_jobs_all_hint')], [false, t('rch_jobs_some'), null]].map(([v, l, h]) => (
                    <label key={String(v)} className={`flex items-start gap-3 rounded-[14px] border px-3.5 py-3 cursor-pointer
                                                      ${draft.allJobs === v ? 'border-teal bg-teal/5' : 'border-sm-border'}`}>
                      <input type="radio" name="ar-jobs-mode" className="mt-1 accent-teal" checked={draft.allJobs === v}
                             onChange={() => setD({ allJobs: v })} data-testid={`ar-jobs-mode-${v ? 'all' : 'some'}`} />
                      <span>
                        <span className="block text-sm font-semibold text-ink">{l}</span>
                        {h && <span className="block text-xs text-ink-muted mt-0.5">{h}</span>}
                        {!v && !draft.allJobs && (
                          <span className="block text-xs text-ink-muted mt-0.5">
                            {t('rch_jobs_count', { n: draft.job_keys.length, m: allJobs.length })}
                          </span>
                        )}
                      </span>
                    </label>
                  ))}
                </div>
                {!draft.allJobs && (
                  <div className="mt-3">
                    <div className="flex flex-wrap items-center gap-2 mb-2">
                      {allJobs.length > 12 && (
                        <input className="input flex-1 min-w-[180px]" value={jobFilter} onChange={(e) => setJobFilter(e.target.value)}
                               placeholder={t('rch_jobs_filter')} aria-label={t('rch_jobs_filter')} data-testid="ar-jobs-filter" />
                      )}
                      <button type="button" className="btn-secondary !px-4 !py-2" onClick={() => setD({ job_keys: allJobs.map((j) => j.key) })}>
                        {t('rch_jobs_select_all')}
                      </button>
                      <button type="button" className="btn-secondary !px-4 !py-2" onClick={() => setD({ job_keys: [] })}>
                        {t('rch_jobs_select_none')}
                      </button>
                    </div>
                    {jobsInvalid && <p role="alert" className="text-sm text-red-text mb-2" data-testid="ar-jobs-none">{t('rch_jobs_none')}</p>}
                    <div className="max-h-[420px] overflow-y-auto rounded-[14px] border border-sm-border" data-testid="ar-jobs-list">
                      {jobsByTrade.map(([trade, jobs]) => (
                        <div key={trade}>
                          <p className="sticky top-0 bg-cream-soft px-3.5 py-1.5 text-xs font-bold uppercase tracking-wide text-ink-muted border-b border-sm-border">
                            {trade}
                          </p>
                          {jobs.map((j) => (
                            <label key={j.key} className="flex items-center gap-3 px-3.5 py-2.5 min-h-[44px] border-b border-sm-border last:border-b-0 cursor-pointer hover:bg-cream-soft">
                              <input type="checkbox" className="w-4 h-4 accent-teal" checked={draft.job_keys.includes(j.key)}
                                     onChange={() => toggleJob(j.key)} data-testid={`ar-job-${j.key}`} />
                              <span className="text-sm text-ink">{j.label}</span>
                            </label>
                          ))}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </fieldset>
            )}
            </>)}
            </div>
          </Section>

          {/* 4 · Text, privacy, colour */}
          <Section id="ar-look" icon={Palette} title={t('rch_look_title')} testid="ar-look">
            <div className="space-y-4">
              <div>
                <label htmlFor="ar-privacy" className="block text-sm font-semibold text-ink mb-1">
                  {t('rch_privacy')} <span className="text-red-text" aria-hidden="true">*</span>
                </label>
                <input id="ar-privacy" ref={privacyInput} className="input" type="url" inputMode="url" value={draft.privacy_url}
                       onChange={(e) => setD({ privacy_url: e.target.value })} placeholder={t('rch_privacy_ph')} maxLength={500}
                       aria-describedby="ar-privacy-hint" aria-required="true" data-testid="ar-privacy" />
                <p id="ar-privacy-hint" className="text-xs text-ink-muted mt-1 flex flex-wrap items-center gap-x-2">
                  <span><ShieldCheck size={12} className="inline -mt-0.5 mr-1" />{t('rch_privacy_hint')}</span>
                  {/^https?:\/\/\S+\.\S+/.test(draft.privacy_url.trim()) && (
                    <a href={draft.privacy_url.trim()} target="_blank" rel="noopener noreferrer" className="text-teal underline inline-flex items-center gap-1">
                      {t('rch_privacy_check')}<ExternalLink size={11} />
                    </a>
                  )}
                </p>
              </div>
              <div>
                <label htmlFor="ar-headline" className="block text-sm font-semibold text-ink mb-1">{t('rch_headline')}</label>
                <input id="ar-headline" className="input" value={draft.headline} maxLength={120}
                       onChange={(e) => setD({ headline: e.target.value })} placeholder={t('rch_headline_ph')}
                       aria-describedby="ar-headline-hint" data-testid="ar-headline" />
                <p id="ar-headline-hint" className="text-xs text-ink-muted mt-1">{t('rch_headline_hint')}</p>
              </div>
              <div>
                <label htmlFor="ar-accent" className="block text-sm font-semibold text-ink mb-1">{t('rch_accent')}</label>
                <div className="flex flex-wrap items-center gap-2">
                  <input type="color" className="h-11 w-14 shrink-0 rounded-[12px] border border-sm-border bg-paper p-1 cursor-pointer"
                         value={accentShown.length === 4 ? `#${accentShown[1]}${accentShown[1]}${accentShown[2]}${accentShown[2]}${accentShown[3]}${accentShown[3]}` : accentShown}
                         onChange={(e) => setD({ accent: e.target.value })} aria-label={t('rch_accent_pick')} data-testid="ar-accent-picker" />
                  <input id="ar-accent" className="input !w-32 shrink-0 font-mono" value={draft.accent} maxLength={7}
                         onChange={(e) => setD({ accent: e.target.value })} placeholder="#1e405a"
                         aria-invalid={accentInvalid} aria-describedby="ar-accent-hint" data-testid="ar-accent" />
                  {draft.accent && (
                    <button type="button" className="btn-secondary !px-4 !py-2" onClick={() => setD({ accent: '' })}>
                      <X size={14} />{t('rch_accent_reset')}
                    </button>
                  )}
                </div>
                <p id="ar-accent-hint" className={`text-xs mt-1 ${accentInvalid ? 'text-red-text' : 'text-ink-muted'}`}>
                  {accentInvalid ? t('rch_accent_invalid') : t('rch_accent_hint')}
                </p>
              </div>
            </div>
          </Section>

          {/* 5 · Contact for visitors */}
          <Section id="ar-contact" icon={Phone} title={t('rch_contact_title')} hint={t('rch_contact_hint')} testid="ar-contact">
            <div className="grid sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="ar-contact-email" className="block text-sm font-semibold text-ink mb-1">{t('rch_contact_email')}</label>
                <input id="ar-contact-email" className="input" type="email" inputMode="email" autoComplete="off" spellCheck={false}
                       autoCapitalize="off" value={draft.contact_email} maxLength={200}
                       onChange={(e) => { setD({ contact_email: e.target.value }); setContactTouched(true); }}
                       placeholder={t('rch_contact_email_ph')} aria-invalid={emailInvalid}
                       aria-describedby={emailInvalid ? 'ar-contact-email-err' : 'ar-contact-state'} data-testid="ar-contact-email" />
                {emailInvalid && <p id="ar-contact-email-err" className="text-xs text-red-text mt-1">{t('rch_contact_email_invalid')}</p>}
              </div>
              <div>
                <label htmlFor="ar-contact-phone" className="block text-sm font-semibold text-ink mb-1">{t('rch_contact_phone')}</label>
                <input id="ar-contact-phone" className="input" type="tel" inputMode="tel" autoComplete="off"
                       value={draft.contact_phone} maxLength={40}
                       onChange={(e) => { setD({ contact_phone: e.target.value }); setContactTouched(true); }}
                       placeholder={t('rch_contact_phone_ph')} aria-invalid={phoneInvalid}
                       aria-describedby={phoneInvalid ? 'ar-contact-phone-err' : 'ar-contact-state'} data-testid="ar-contact-phone" />
                {phoneInvalid && <p id="ar-contact-phone-err" className="text-xs text-red-text mt-1">{t('rch_contact_phone_invalid')}</p>}
              </div>
            </div>
            {canAdopt && (
              <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-ink-muted" data-testid="ar-contact-offer">
                <span>{t('rch_contact_offer')} {[suggestion.email, suggestion.phone].filter(Boolean).join(' · ')}</span>
                <button type="button" className="btn-secondary !h-8 !px-3 !text-xs" data-testid="ar-contact-adopt"
                        onClick={() => {
                          setD({ contact_email: suggestion.email || '', contact_phone: suggestion.phone || '' });
                          setContactTouched(true);
                        }}>
                  {t('rch_contact_adopt')}
                </button>
              </div>
            )}
            <p id="ar-contact-state" data-testid="ar-contact-state"
               className={`text-xs mt-3 flex items-start gap-1.5 ${contactPending ? 'text-amber-text' : 'text-ink-muted'}`}>
              {contactPending && <AlertCircle size={13} className="shrink-0 mt-0.5" />}
              {contactPending
                ? t(contactTouched ? 'rch_contact_unsaved' : 'rch_contact_suggested')
                : !draft.contact_email.trim() && !draft.contact_phone.trim()
                  ? t('rch_contact_none')
                  : t('rch_contact_shown')}
            </p>
          </Section>

          {/* 6 · Snippet */}
          <Section id="ar-embed" icon={Copy} title={t('rch_embed_title')} testid="ar-embed">
            <p className="text-sm text-ink-muted mb-3" data-testid="ar-embed-same">{t('w1c_embed_same')}</p>
            {/* Site builders (Wix, Jimdo, …) often put custom code in a frame
                on their own host: that host has to be listed as a website,
                and a sandboxed frame cannot send enquiries at all. */}
            <p className="text-xs text-ink-muted mb-3" data-testid="ar-embed-frames">{t('w2l_embed_frames')}</p>
            <ol className="list-decimal pl-5 space-y-1 text-sm text-ink mb-3">
              <li>{t('rch_embed_step1')}</li>
              <li>{t('rch_embed_step2')}</li>
              <li>{t('rch_embed_step3')}</li>
            </ol>
            <div className="relative">
              <pre className="rounded-[14px] bg-ink text-paper text-[12.5px] leading-relaxed p-4 pr-4 overflow-x-auto whitespace-pre-wrap break-all"
                   data-testid="ar-snippet"><code>{data.embed_snippet}</code></pre>
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <button type="button" className="btn-primary" onClick={copySnippet} data-testid="ar-copy">
                <Copy size={15} />{t('rch_copy')}
              </button>
              {!data.enabled && <p className="text-xs text-amber-text">{t('rch_embed_off')}</p>}
            </div>
          </Section>

          {/* 7 · Preview */}
          <Section id="ar-preview" icon={Calculator} title={t('rch_preview_title')} hint={data.enabled ? t('rch_preview_hint') : null} testid="ar-preview">
            {data.enabled ? (
              <>
                <p className="text-xs text-amber-text mb-3 flex items-start gap-1.5">
                  <AlertCircle size={13} className="shrink-0 mt-0.5" />{t('rch_preview_real')}
                </p>
                <div className="rounded-[18px] bg-cream-soft border border-sm-border p-3 sm:p-5">
                  <WidgetPreview publicKey={data.public_key} lang={lang} nonce={nonce} />
                </div>
                <button type="button" className="btn-secondary mt-3" onClick={() => setNonce((n) => n + 1)} data-testid="ar-preview-reload">
                  <RefreshCw size={15} />{t('rch_preview_reload')}
                </button>
              </>
            ) : (
              <p className="text-sm text-ink-muted" data-testid="ar-preview-off">{t('rch_preview_off')}</p>
            )}
          </Section>

          {/* 8 · Key */}
          <Section id="ar-key" icon={KeyRound} title={t('rch_key_title')} hint={t('rch_key_hint')} testid="ar-key">
            <p className="font-mono text-sm text-ink break-all rounded-[12px] bg-cream-soft border border-sm-border px-3.5 py-2.5"
               data-testid="ar-key-value">{data.public_key}</p>
            {!confirmRotate ? (
              <button type="button" className="btn-secondary mt-3" onClick={() => setConfirmRotate(true)} data-testid="ar-rotate">
                <RefreshCw size={15} />{t('rch_rotate')}
              </button>
            ) : (
              <div role="alertdialog" aria-labelledby="ar-rotate-warn" className="mt-3 rounded-[14px] border border-red-warn/40 bg-red-warn/5 p-4"
                   data-testid="ar-rotate-confirm">
                <p id="ar-rotate-warn" className="text-sm text-ink flex items-start gap-2">
                  <AlertCircle size={16} className="text-red-warn shrink-0 mt-0.5" />{t('rch_rotate_warn')}
                </p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <button type="button" className="btn-danger" onClick={rotate} disabled={rotating} data-testid="ar-rotate-yes">
                    {rotating ? <Loader2 size={15} className="animate-spin" /> : <RefreshCw size={15} />}{t('rch_rotate_confirm')}
                  </button>
                  <button type="button" className="btn-secondary" onClick={() => setConfirmRotate(false)} disabled={rotating}>
                    {t('rch_cancel')}
                  </button>
                </div>
              </div>
            )}
          </Section>
        </div>
        {/* Save bar for the draft fields (Leistungen, text, colour, privacy URL, visitor contact). */}
        {dirty && (
          <div ref={dock} className="fixed left-0 right-0 bottom-[var(--tabbar-h,0px)] z-30 border-t border-sm-border bg-paper/95 backdrop-blur
                          shadow-[0_-3px_14px_rgba(26,58,82,.07)]
                          md:sticky md:bottom-3 md:mt-5 md:rounded-[16px] md:border"
               data-testid="ar-savebar">
            <div className="px-4 py-3 flex flex-wrap items-center gap-2">
              <p className="text-sm text-ink font-semibold mr-auto">
                {saveError ? <span role="alert" className="text-red-text">{saveError}</span>
                  : t(contactPending && sameDraft({ ...draft, contact_email: '', contact_phone: '' }, saved) ? 'rch_unsaved_contact' : 'rch_unsaved')}
              </p>
              {/* Discarding drops an unsaved suggestion too: nothing is published. */}
              <button type="button" className="btn-secondary"
                      onClick={() => { setDraft(savedOf(data)); setContactTouched(false); setSaveError(''); }} disabled={saving}>
                {t('rch_discard')}
              </button>
              <button type="button" className="btn-primary" onClick={save} disabled={saving || blocked} data-testid="ar-save">
                {saving ? <Loader2 size={15} className="animate-spin" /> : <Check size={15} />}{saving ? t('rch_saving') : t('rch_save')}
              </button>
            </div>
          </div>
        )}
      </div>

    </div>
  );
}
