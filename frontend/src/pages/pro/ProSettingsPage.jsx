import React, { useState, useEffect } from 'react';
import NumberField from '../../components/NumberField';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { useLang } from '../../contexts/LangContext';
import { useAuth } from '../../contexts/AuthContext';
import api, { fieldErrors } from '../../api/client';
import ServiceRadiusPicker from '../../components/ServiceRadiusPicker';
import PrivacySettings from '../../components/PrivacySettings';
import PriceIndexSetting from '../../components/pro/PriceIndexSetting';
import SkontoSetting from '../../components/pro/SkontoSetting';
import TradeLockCard from '../../components/pro/TradeLockCard';
import ScrollSnapTabStrip from '../../components/ScrollSnapTabStrip';
import { followIban, isBicOk, lookupBankFromIban, isValidIban } from '../../utils/ibanBicLookup';
import { focusFirstError, showError } from '../../utils/showError';
import useUnsavedGuard from '../../hooks/useUnsavedGuard';
import useBusy from '../../hooks/useBusy';
import LoadError from '../../components/LoadError';
import { isPremiumTier, planLabel } from '../../utils/tier';
import { usePlan } from '../../contexts/PlanContext';
import { PRO_TRADES } from '../../utils/trade';
import { changedFields } from '../../utils/changedFields';
import { moneyLocale } from '../../utils/money';
import {
  AlertCircle, ArrowLeft, BookOpen, Check, CheckCircle2, ChevronRight, Globe, Loader2, MapPin, RotateCcw, Trash2,
} from 'lucide-react';
import { Btn, useWide } from './arbeit/ui';
import {
  SECTIONS, PROFILE_SECTIONS, SAVE_SECTIONS, SAVE_TESTID, resolveTab, safeReturn, withTab,
} from './einstellungen/sections';
import SettingsNav, { SECTION_LABEL } from './einstellungen/SettingsNav';
import ProfileSummary from './einstellungen/ProfileSummary';
import DocumentsCard from './einstellungen/DocumentsCard';
import LogoSection from './einstellungen/LogoSection';
import PlanSection from './einstellungen/PlanSection';
import StaffSection from './einstellungen/StaffSection';
import InvoiceNumberSection from './einstellungen/InvoiceNumberSection';
import CompanyRegisterBox from './einstellungen/CompanyRegisterBox';
import { registerValues } from './einstellungen/registerFields';
import { FIELD_AT, TAX_RATE, profileProblems, taxCountryNote } from './einstellungen/profileCheck';
import PortfolioTab from './einstellungen/PortfolioTab';
import { ChangePassword, LogoutEverywhere } from './einstellungen/AccountSecurity';
import { reviewUrlOk } from '../../components/pro/followupLogic';
import { SetBox, Field, FormGrid, Switch, SetRow, ChipToggle } from './einstellungen/ui';
import './einstellungen/einstellungen.css';

/* Einstellungen in the "Baustelle mit Akte" design (screen 21): the section
   list on the left, one section on the right, Verwerfen / Speichern in the
   head. Sections are the old tabs, opened by ?tab=<key> (see sections.js);
   on phones the list is the old scrolling tab strip.

   No 'portfolio' section: it posted photos to /api/profile/pro/portfolio,
   which the API does not mount, so every upload failed. PortfolioTab stays
   for when there is a public profile to show the photos on. */
const APP_LANG_OPTIONS = [
  { code: 'en', name: 'English' },
  { code: 'de', name: 'Deutsch' },
  { code: 'tr', name: 'Türkçe' },
  { code: 'es', name: 'Español' },
];
const SPOKEN_OPTIONS = [
  { code: 'en', label: 'English' },
  { code: 'de', label: 'Deutsch' },
  { code: 'tr', label: 'Türkçe' },
  { code: 'es', label: 'Español' },
  { code: 'fr', label: 'Français' },
  { code: 'it', label: 'Italiano' },
  { code: 'pl', label: 'Polski' },
  { code: 'sr', label: 'Srpski / Hrvatski' },
  { code: 'ro', label: 'Română' },
  { code: 'ar', label: 'العربية' },
];
/* The same trades, words and order as onboarding. This used to be fourteen
   English marketplace categories in lower case ("pest control"), none of
   which matched what onboarding had just asked. */
const TRADE_KEY = Object.fromEntries(PRO_TRADES.map((x) => [x.cat, x.key]));
const COUNTRIES = ['AT', 'DE', 'CH', 'IT', 'SI', 'SK', 'CZ', 'HU'];


/* Everything the settings form can write to /api/profile/pro, in the shape
   the API takes. Used twice: once on the profile as loaded (the baseline) and
   once on the form at Save, so only the fields the pro changed are sent. */
function buildProPayload(form, cats, langs) {
  return {
    business_name: form.business_name,
    tagline: form.tagline,
    /* Migration 102: pre-filled from an invite and confirmed at onboarding;
       editable and removable here ("" removes it). */
    website: form.website.trim(),
    /* Migration 114; absent until it ran, and then not sent. */
    ...(form.review_url === undefined ? {} : { review_url: form.review_url.trim() }),
    description: form.description,
    hourly_rate: form.hourly_rate ? Number(form.hourly_rate) : 0,
    years_experience: form.years_experience ? parseInt(form.years_experience) : 0,
    service_categories: cats,
    service_areas: form.service_areas.split(',').map((s) => s.trim()).filter(Boolean),
    languages_spoken: langs,
    is_kleinunternehmer: !!form.is_kleinunternehmer,
    bank_account_holder: form.bank_account_holder,
    bank_iban: form.bank_iban,
    bank_bic: form.bank_bic,
    bank_name: form.bank_name,
    /* The columns are vat_id and tax_number. This sent one field called
       `invoice_tax_id`, which the API never had: it was dropped, the save
       said "saved", and no invoice ever carried the UID. */
    vat_id: form.vat_id,
    tax_number: form.tax_number,
    invoice_footer: form.invoice_footer,
    ...registerValues(form),
    business_address: form.business_address,
    business_postal_code: form.business_postal_code,
    business_city: form.business_city,
    business_country: form.business_country,
    service_center_lat: form.service_center_lat,
    service_center_lng: form.service_center_lng,
    service_radius_km: form.service_radius_km ? parseInt(form.service_radius_km) : 0,
  };
}

/* The account fields and the switches as the server has them. */
const userSeed = (u) => ({ name: u?.name || '', phone: u?.phone || '', city: u?.city || '', lang: u?.lang || 'en' });
const notifSeed = (u) => ({
  notif_email: u?.notif_email ?? true,
  notif_sms: u?.notif_sms ?? false,
  notif_new_message: u?.notif_new_message ?? true,
  notif_new_review: u?.notif_new_review ?? true,
  notif_new_job_match: u?.notif_new_job_match ?? true,
  notif_quote_accepted: u?.notif_quote_accepted ?? true,
  notif_booking_confirmed: u?.notif_booking_confirmed ?? true,
  notif_job_status: u?.notif_job_status ?? true,
  notif_payment_receipt: u?.notif_payment_receipt ?? true,
});
/* `next`, except where the form no longer holds what `prev` put there. */
const takeUntouched = (form, prev, next) => Object.fromEntries(
  Object.keys(next).map((k) => [k, form[k] === prev[k] ? next[k] : form[k]]));

export default function ProSettingsPage() {
  const { user, refreshUser } = useAuth();
  const { t, lang, changeLang } = useLang();
  const location = useLocation();
  const navigate = useNavigate();
  const wide = useWide();

  /* The open section is the address: ?tab=<key> (with the old aliases), so
     deep links from other pages and the section list are the same thing.
     Switching replaces the entry, as the old tabs did not add history. */
  const params = new URLSearchParams(location.search);
  const tab = resolveTab(params.get('tab')) || 'about_me';
  const hrefFor = (k) => `${location.pathname}${withTab(location.search, k)}`;
  const setTab = (k) => navigate(hrefFor(k), { replace: true });
  /* Where the pro came from to fix something, e.g. an invoice draft whose
     readiness list linked here. Only a path inside the app. */
  const returnTo = safeReturn(params.get('return'));
  const firstTab = React.useRef(true);
  useEffect(() => {
    if (firstTab.current) { firstTab.current = false; return; }
    window.scrollTo({ top: 0 });
  }, [tab]);
  /* Set by "Konto löschen": the privacy section opens at its delete box. */
  const toDelete = React.useRef(false);
  const [tradePending, setTradePending] = useState(false);
  const [proProfile, setProProfile] = useState(null);
  const [userForm, setUserForm] = useState(() => userSeed(user));
  const [proForm, setProForm] = useState({
    business_name: '', tagline: '', website: '', description: '', hourly_rate: '',
    years_experience: '', service_areas: '',
    is_kleinunternehmer: false,
    bank_account_holder: '', bank_iban: '', bank_bic: '', bank_name: '',
    vat_id: '', tax_number: '', invoice_footer: '', ...registerValues(),
    business_address: '', business_postal_code: '', business_city: '', business_country: 'AT',
    service_center_lat: null, service_center_lng: null, service_radius_km: 0,
  });
  const [selectedCats, setSelectedCats] = useState([]);
  const [spokenLangs, setSpokenLangs] = useState([]);
  const [notifForm, setNotifForm] = useState(() => notifSeed(user));
  const [saving, once] = useBusy();
  /* Whether the pro touched the language select on this visit — see save(). */
  const [langTouched, setLangTouched] = useState(false);
  const [saved, setSaved] = useState(false);
  /* Shown under the save buttons. A failed save used to be swallowed, so a
     rejected field looked exactly like a successful one. */
  const [saveError, setSaveError] = useState('');

  /* Run when the user loads or changes (what was typed stays), and by
     Verwerfen (`all`). */
  const [account, setAccount] = useState(() => ({ u: userSeed(user), n: notifSeed(user) }));
  const seeded = React.useRef(account);
  seeded.current = account;
  const seedFromUser = React.useCallback((u, all) => {
    if (!u) return;
    const prev = seeded.current;
    const next = { u: userSeed(u), n: notifSeed(u) };
    setAccount(next);
    setUserForm((f) => (all ? next.u : takeUntouched(f, prev.u, next.u)));
    setNotifForm((f) => (all ? next.n : takeUntouched(f, prev.n, next.n)));
  }, []);
  useEffect(() => { seedFromUser(user); }, [user, seedFromUser]);

  /* Wrong fields, named at the field: { field: sentence }. */
  const [errs, setErrs] = useState({});
  /* The IBAN that BIC and bank name on screen belong to. */
  const bankFor = React.useRef('');

  /* The profile as it was loaded, in buildProPayload's shape. null until the
     first GET /api/profile/pro succeeded: until then the form only holds its
     empty defaults, so it stays locked and Save is disabled. */
  const [baseline, setBaseline] = useState(null);
  const [loadFailed, setLoadFailed] = useState(null);
  /* Counts the loads of the profile. The map is keyed on it, so it starts
     from the loaded centre and radius, not from what it showed before. */
  const [loadGen, setLoadGen] = useState(0);

  const fetchProProfile = React.useCallback(() => {
    setLoadFailed(null);
    api.get('/api/profile/pro').then((r) => {
      const p = r.data;
      setProProfile(p);
      const nextForm = {
        business_name: p.business_name || '',
        tagline: p.tagline || '',
        website: p.website || '',
        review_url: 'review_url' in p ? p.review_url || '' : undefined,
        description: p.description || '',
        hourly_rate: p.hourly_rate || '',
        years_experience: p.years_experience || '',
        service_areas: (p.service_areas || []).join(', '),
        is_kleinunternehmer: !!p.is_kleinunternehmer,
        bank_account_holder: p.bank_account_holder || '',
        bank_iban: p.bank_iban || '',
        bank_bic: p.bank_bic || '',
        bank_name: p.bank_name || '',
        vat_id: p.vat_id || '',
        tax_number: p.tax_number || '',
        invoice_footer: p.invoice_footer || '',
        ...registerValues(p),
        business_address: p.business_address || '',
        business_postal_code: p.business_postal_code || '',
        business_city: p.business_city || '',
        business_country: p.business_country || 'AT',
        service_center_lat: p.service_center_lat ?? null,
        service_center_lng: p.service_center_lng ?? null,
        service_radius_km: p.service_radius_km || 0,
      };
      const cats = p.service_categories || [];
      const langs = p.languages_spoken || [user?.lang || 'en'];
      setProForm(nextForm);
      setSelectedCats(cats);
      setSpokenLangs(langs);
      setBaseline(buildProPayload(nextForm, cats, langs));
      setErrs({});
      bankFor.current = nextForm.bank_iban;
      setLoadGen((g) => g + 1);
    }).catch((e) => {
      /* Was .catch(() => {}): the form stayed empty and Save wrote it over
         the saved profile. Now the page says so and offers a retry. A failed
         re-fetch after an earlier good load keeps that load (and its
         baseline), so only real changes can still be sent. */
      setLoadFailed(e);
    });
    // Once per account: loading again on every change of `user` (after a save,
    // a changed switch) would drop what is typed.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.id]);
  const profileReady = baseline !== null;

  useEffect(() => { fetchProProfile(); }, [fetchProProfile]);

  /* After a change of the trade: the trades from the server, everything typed
     on the page stays. */
  const reloadTrades = async () => {
    try {
      const { data } = await api.get('/api/profile/pro');
      const cats = data.service_categories || [];
      setProProfile(data);
      setSelectedCats(cats);
      setBaseline((b) => (b ? { ...b, service_categories: cats } : b));
    } catch { fetchProProfile(); }
  };

  const current = buildProPayload(proForm, selectedCats, spokenLangs);
  const changed = baseline ? changedFields(baseline, current) : {};
  const dirty = Object.keys(changed).length > 0 || Object.keys(changedFields(account.u, userForm)).length > 0
    || Object.keys(changedFields(account.n, notifForm)).length > 0;
  useUnsavedGuard(dirty);

  /* Named under the button, marked at the field, and the page goes there. */
  const refuse = (wrong) => {
    setErrs(wrong);
    const first = Object.keys(wrong)[0];
    setSaveError(Object.keys(wrong).map((k) => `${t(FIELD_AT[k][1])}: ${wrong[k]}`).join(' '));
    const at = FIELD_AT[first][0];
    if (at !== tab) setTab(at);
    focusFirstError();
  };
  /* A corrected field is no longer marked. */
  useEffect(() => {
    setErrs((e) => {
      const keys = Object.keys(e);
      if (!keys.length) return e;
      const still = profileProblems(changedFields(baseline, buildProPayload(proForm, selectedCats, spokenLangs)));
      const left = keys.filter((k) => still[k]);
      if (left.length === keys.length) return e;
      if (!left.length) setSaveError('');
      return Object.fromEntries(left.map((k) => [k, e[k]]));
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [proForm]);

  const toggleCat = (cat) => {
    setSelectedCats((prev) => prev.includes(cat) ? prev.filter((c) => c !== cat) : [...prev, cat]);
  };
  const toggleSpokenLang = (code) => {
    setSpokenLangs((prev) => prev.includes(code) ? prev.filter((c) => c !== code) : [...prev, code]);
  };

  const countryName = (c) => t(`co_${String(c || 'AT').toLowerCase()}`);
  const taxVars = (c) => ({
    country: countryName(c),
    rate: proForm.is_kleinunternehmer || !TAX_RATE[c] ? '' : ` (${TAX_RATE[c]} %)`,
  });
  const showProfile = (data) => {
    if (proProfile && data.invoice_country !== proProfile.invoice_country) {
      toast.success(t('sf_tax_done', taxVars(data.invoice_country)), { duration: 9000 });
    }
    setProProfile(data);
  };

  const saveProfile = () => profileReady && once(async () => {
    setSaveError('');
    /* Only what the pro changed since the profile loaded. Settings used to
       PATCH its whole form, and when GET /api/profile/pro had failed the
       form was still its empty default: one Save wrote '' over the business
       name, address, UID and IBAN and reset the country to AT. */
    const wrong = profileProblems(changed);
    if (Object.keys(wrong).length) {
      refuse(Object.fromEntries(Object.entries(wrong).map(([k, key]) => [k, t(key)])));
      return;
    }
    try {
      await api.patch('/api/profile', { ...userForm, ...notifForm });
      setAccount({ u: userForm, n: notifForm });
      if (Object.keys(changed).length) {
        const { data } = await api.patch('/api/profile/pro', changed);
        setBaseline(current);
        showProfile(data);
      }
      /* Only when the pro actually touched the language field.
         `userForm.lang` is seeded from `users.lang` in the database, which
         can differ from the language the app is currently rendering in —
         the header switcher writes localStorage and never the server. So
         saving a phone number or an hourly rate silently flipped the whole
         interface to whatever the DB happened to hold, and the two stores
         stayed permanently out of step. `langTouched` is set by the select's
         own onChange and by nothing else. */
      if (langTouched && userForm.lang !== lang) changeLang(userForm.lang);
      await refreshUser();
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch (e) {
      const named = Object.fromEntries(Object.entries(fieldErrors(e)).filter(([k]) => FIELD_AT[k]));
      if (Object.keys(named).length) refuse(named);
      else setSaveError(showError(e, t('inv_set_save_failed')));
    }
  });

  /* A business saved with an address in one country and the tax rules of the
     other (before the two were tied together). */
  const fixTaxCountry = (c) => once(async () => {
    try {
      const { data } = await api.patch('/api/profile/pro', { invoice_country: c });
      showProfile(data);
    } catch (e) { showError(e, t('inv_set_save_failed')); }
  });

  /* Verwerfen: back to what the server has. The account and the switches
     from the user, the profile fields by loading it again (which also
     restarts the map from the saved centre). */
  const discard = () => {
    seedFromUser(user, true);
    setLangTouched(false);
    setSaveError('');
    fetchProProfile();
    toast(t('rse_discarded'));
  };

  /* Whether a trade change waits for the admin: the "Antrag" tag in the
     list. TradeLockCard keeps it current once the Gewerk section is open. */
  useEffect(() => {
    if (user?.role !== 'tradesperson') return undefined;
    let live = true;
    api.get('/api/profile/trades')
      .then((r) => { if (live) setTradePending(!!r.data?.pending); })
      .catch(() => {});
    return () => { live = false; };
  }, [user?.role]);

  const isPro = isPremiumTier(proProfile?.plan_tier);
  const { plan: planState } = usePlan();
  const isTrades = user?.role === 'tradesperson';
  const businessName = proForm.business_name || user?.name || '';
  const firstCat = selectedCats[0];
  const catLabel = firstCat ? (TRADE_KEY[firstCat] ? t(`trade_${TRADE_KEY[firstCat]}`) : firstCat.replace('_', ' ')) : '';
  const initials = (businessName || '?').split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase();
  const canSave = SAVE_SECTIONS.includes(tab);
  const saveLabel = saving ? t('btn_saving') : saved ? t('settings_saved_check') : t('rse_save');
  const setPro = (key) => (e) => setProForm((f) => ({ ...f, [key]: e.target.value }));

  const saveError_ = saveError && (
    <p role="alert" className="text-sm text-red-warn" data-testid="settings-save-error">{saveError}</p>
  );
  /* Phones keep a full-width Save under each section; the desktop has it in the head. */
  const saveRow = (testid) => (!wide ? (
    <div className="space-y-2">
      {dirty && <p className="text-[13px] text-amber-text" role="status" data-testid="settings-unsaved">{t('sf_unsaved')}</p>}
      <div className="flex gap-2">
        {dirty && (
          <button type="button" onClick={discard} disabled={saving || !profileReady}
                  className="btn-ghost shrink-0" data-testid="rse-discard-phone">
            <RotateCcw size={16} aria-hidden="true" />{t('rse_discard')}
          </button>
        )}
        <button type="button" onClick={saveProfile} disabled={saving || !profileReady}
                className="btn-primary flex-1 min-w-0" data-testid={testid}>
          {saveLabel}
        </button>
      </div>
      {saveError_}
    </div>
  ) : null);

  /* Confirms the Kleinunternehmer answer as the switch shows it, saved or
     not, and records when (tax_status_confirmed_at). */
  const confirmTaxStatus = () => once(async () => {
    setSaveError('');
    try {
      const klein = !!proForm.is_kleinunternehmer;
      const { data } = await api.patch('/api/profile/pro', { is_kleinunternehmer: klein, tax_status_confirmed: true });
      setProProfile(data);
      setBaseline((b) => (b ? { ...b, is_kleinunternehmer: klein } : b));
    } catch (e) {
      setSaveError(showError(e, t('inv_set_save_failed')));
    }
  });

  const kleinunternehmer = (testRow, testToggle) => (
    <div className="rounded-xl p-3 bg-[#fdf8ef]" style={{ border: '1px solid #e6d6b8' }} data-testid={testRow}>
      <label className="flex items-start gap-3 cursor-pointer">
        <input
          type="checkbox"
          checked={!!proForm.is_kleinunternehmer}
          onChange={(e) => setProForm((f) => ({ ...f, is_kleinunternehmer: e.target.checked }))}
          className="h-[18px] w-[18px] mt-0.5 shrink-0"
          data-testid={testToggle}
        />
        <div>
          <p className="text-sm font-semibold text-ink">{t('settings_kleinunternehmer')}</p>
          <p className="text-[12.5px] leading-[17px] text-ink-muted">{t('settings_kleinunternehmer_help')}</p>
        </div>
      </label>
      {/* Whether the answer above was ever given (migration 097). Saving a
          changed switch confirms it too; this is for "it is right as it is". */}
      {profileReady && (
        <div className="flex flex-wrap items-center gap-2 mt-2.5 pl-[30px]" data-testid={`${testRow}-confirm`}>
          {proProfile?.tax_status_confirmed_at ? (
            <span className="text-[12px] text-teal flex items-center gap-1">
              <CheckCircle2 size={12} aria-hidden="true" />
              {t('w1s_tax_confirmed', { d: new Date(proProfile.tax_status_confirmed_at).toLocaleDateString(moneyLocale()) })}
            </span>
          ) : (
            <>
              <span className="text-[12px] text-amber-text">{t('w1s_tax_unconfirmed')}</span>
              <button type="button" onClick={confirmTaxStatus} disabled={saving}
                      className="btn-ghost text-xs" data-testid={`${testToggle}-confirm`}>
                {t('w1s_confirm_tax')}
              </button>
            </>
          )}
        </div>
      )}
    </div>
  );


  const ibanClean = proForm.bank_iban.replace(/\s/g, '');
  const ibanHint = (() => {
    if (ibanClean.length >= 15 && isValidIban(ibanClean)) {
      const match = lookupBankFromIban(ibanClean);
      return match ? (
        <p className="text-xs text-teal flex items-center gap-1" data-testid="bank-detect-hint">
          <CheckCircle2 size={11} /> {t('sf_bank_found', { name: match.name })}
        </p>
      ) : (
        <p className="text-xs text-green-text flex items-center gap-1">
          <CheckCircle2 size={11} /> {t('set_valid_iban')}
        </p>
      );
    }
    if (ibanClean.length > 10 && !isValidIban(ibanClean)) {
      return <p className="text-xs text-red-warn">{t('set_invalid_iban')}</p>;
    }
    return null;
  })();
  const bicBad = !isBicOk(proForm.bank_bic);

  const de = proForm.business_country === 'DE';
  const tax = taxCountryNote(proForm.business_country, proProfile?.business_country, proProfile?.invoice_country);
  const taxLine = (
    <div className={`mt-3 rounded-xl px-3 py-2 text-[13px] leading-[18px] ${tax.kind === 'now' ? 'bg-[#fcf6ea] text-ink-muted' : 'bg-[#fbebcb] text-amber-text'}`}
         role="status" data-testid={`tax-country-${tax.kind}`}>
      {t({ now: 'sf_tax_now', next: 'sf_tax_next', other: 'sf_tax_other', fix: 'sf_tax_now' }[tax.kind],
        taxVars(tax.kind === 'fix' ? proProfile?.invoice_country : tax.country))}
      {tax.kind === 'fix' && (
        <button type="button" className="btn-secondary mt-2" disabled={saving} onClick={() => fixTaxCountry(tax.country)}
                data-testid="tax-country-fix-btn">{t('sf_tax_fix', { country: countryName(tax.country) })}</button>
      )}
    </div>
  );

  const notifRows = (items, gated) => items.map((item) => (
    <SetRow key={item.key} title={item.label} desc={item.desc}>
      <Switch on={gated ? notifForm[item.key] && notifForm.notif_email : notifForm[item.key]}
              disabled={gated && !notifForm.notif_email} label={item.label}
              testid={`notif-toggle-${item.key}`}
              onClick={() => setNotifForm((f) => ({ ...f, [item.key]: !f[item.key] }))} />
    </SetRow>
  ));

  const content = (
    <>
      {!profileReady && PROFILE_SECTIONS.includes(tab) && (
        loadFailed ? (
          <div data-testid="settings-load-error">
            <LoadError error={loadFailed} title={t('settings_load_failed_title')} onRetry={fetchProProfile} />
          </div>
        ) : (
          <div className="flex items-center gap-2 text-sm text-ink-muted" data-testid="settings-loading">
            <Loader2 size={14} className="animate-spin" /> {t('loading')}
          </div>
        )
      )}
      {wide && saveError_}

      {/* Locked until the profile has loaded: editing empty defaults
          invites a Save over the real data. Account, privacy and the
          package stay usable (password, sign out everywhere, data export). */}
      <fieldset
        disabled={!profileReady && PROFILE_SECTIONS.includes(tab)}
        className="contents space-y-4"
        data-testid="settings-form-fieldset"
      >
        {tab === 'about_me' && (
          <>
            <ProfileSummary t={t} name={businessName} logoUrl={proProfile?.logo_url}
                            sub={[catLabel, user?.name].filter(Boolean).join(' · ')}
                            isPro={isPro} proProfile={proProfile} />
            <SetBox title={t('rse_box_business')}>
              <FormGrid>
                <Field label={t('settings_business_name')} htmlFor="rse-business-name" error={errs.business_name}>
                  <input id="rse-business-name" value={proForm.business_name} onChange={setPro('business_name')}
                         className="sm-input" placeholder="Weber Installations" />
                </Field>
                <Field label={t('name')} htmlFor="rse-name">
                  <input id="rse-name" value={userForm.name} onChange={(e) => setUserForm((f) => ({ ...f, name: e.target.value }))}
                         className="sm-input" data-testid="pro-name-input" />
                </Field>
                <Field label={t('settings_tagline')} htmlFor="rse-tagline">
                  <input id="rse-tagline" value={proForm.tagline} onChange={setPro('tagline')}
                         className="sm-input" placeholder={t('settings_tagline_placeholder')} />
                </Field>
                <Field label={t('w2h_website')} htmlFor="rse-website" error={errs.website}
                       hint={profileProblems({ website: proForm.website }).website
                         ? <p className="text-[12.5px] text-red-warn">{t('w2h_website_bad')}</p> : null}>
                  <input id="rse-website" value={proForm.website} onChange={setPro('website')} inputMode="url" maxLength={500}
                         className="sm-input" placeholder="www.beispiel.at" data-testid="settings-website" />
                </Field>
                <Field label={t('settings_about_me')} htmlFor="rse-description" span="full">
                  <textarea id="rse-description" value={proForm.description} onChange={setPro('description')}
                            className="sm-textarea" rows={4} placeholder={t('settings_about_me_placeholder')} />
                </Field>
                <Field label={t('settings_hourly_rate')} htmlFor="rse-hourly" error={errs.hourly_rate}>
                  {/* NumberField, and no parseInt on save: "65,50" in type="number"
                      arrived as 6550, and parseInt dropped any cents. */}
                  <NumberField id="rse-hourly" value={proForm.hourly_rate === '' ? null : Number(proForm.hourly_rate)}
                               onChange={(v) => setProForm((f) => ({ ...f, hourly_rate: v ?? '' }))}
                               className="sm-input" min={0} data-testid="settings-hourly-rate" />
                </Field>
                <Field label={t('settings_years_exp')} htmlFor="rse-years" error={errs.years_experience}>
                  <input id="rse-years" type="number" value={proForm.years_experience} onChange={setPro('years_experience')} inputMode="numeric"
                         className="sm-input" min="0" />
                </Field>
                <Field label={<><Globe size={13} aria-hidden="true" />{t('change_language')}</>} htmlFor="rse-lang">
                  <select id="rse-lang" value={userForm.lang}
                          onChange={(e) => {
                            setLangTouched(true);
                            setUserForm((f) => ({ ...f, lang: e.target.value }));
                          }}
                          className="sm-select" data-testid="pro-lang-select">
                    {APP_LANG_OPTIONS.map((l) => <option key={l.code} value={l.code}>{l.name}</option>)}
                  </select>
                </Field>
              </FormGrid>
              <div className="mt-4">
                {/* Kleinunternehmer status (Austrian tax) */}
                {kleinunternehmer('kleinunternehmer-row', 'kleinunternehmer-toggle')}
              </div>
            </SetBox>

            {proForm.review_url !== undefined && (
              <SetBox title={t('b5jo_rev_card')} testid="settings-review">
                <Field label={t('b5jo_url_label')} htmlFor="rse-review-url" error={errs.review_url}
                       hint={!reviewUrlOk(proForm.review_url)
                         ? <p className="text-[12.5px] text-red-warn" data-testid="settings-review-url-bad">{t('b5jo_url_bad')}</p> : null}>
                  <input id="rse-review-url" type="url" value={proForm.review_url} onChange={setPro('review_url')} inputMode="url" maxLength={500}
                         className="sm-input" placeholder="https://" data-testid="settings-review-url" />
                </Field>
                <p className="text-[12.5px] leading-[17px] text-ink-muted mt-2">{t('b5jo_url_hint')}</p>
              </SetBox>
            )}

            <SetBox title={t('settings_languages_spoken')} testid="languages-spoken-section">
              <p className="text-[13px] leading-[18px] text-ink-muted -mt-1 mb-3">{t('settings_languages_spoken_help')}</p>
              <div className="flex flex-wrap gap-2">
                {SPOKEN_OPTIONS.map((l) => (
                  <ChipToggle key={l.code} on={spokenLangs.includes(l.code)} onClick={() => toggleSpokenLang(l.code)}
                              testid={`lang-spoken-${l.code}`}>
                    {l.label}
                  </ChipToggle>
                ))}
              </div>
            </SetBox>
            {saveRow('pro-save-btn')}
          </>
        )}

        {tab === 'services_areas' && (
          <>
            {/* Below the desk width there is no section list to hold the link. */}
            {!wide && isTrades && (
              <Link to="/settings/artikelkataloge" data-testid="settings-open-kataloge"
                    className="bg-paper rounded-2xl px-[18px] py-3.5 flex items-center gap-3" style={{ border: '1px solid #e6d6b8' }}>
                <BookOpen size={18} className="text-teal shrink-0" aria-hidden="true" />
                <span className="min-w-0 flex-1">
                  <b className="block text-[14px] text-ink">{t('b5da_title')}</b>
                  <small className="block text-[12.5px] leading-[17px] text-ink-muted">{t('b5da_settings_card')}</small>
                </span>
                <ChevronRight size={16} className="text-ink-muted shrink-0" aria-hidden="true" />
              </Link>
            )}
            {/* The trade decides which catalogue the business sees: chosen
                once, changed only with the Gewerbeschein and an admin's
                approval (migration 091). Only "Sonstiges" and old
                marketplace words stay free to switch here. */}
            <TradeLockCard t={t} onChanged={reloadTrades} onLoaded={(d) => setTradePending(!!d?.pending)} />

            <SetBox title={t('settings_services')}>
              <p className="text-[13px] leading-[18px] text-ink-muted -mt-1 mb-3">{t('trade_lock_other_hint')}</p>
              <div className="flex flex-wrap gap-2">
                {['other', ...selectedCats.filter((c) => !TRADE_KEY[c] && c !== 'other')].map((cat) => (
                  <ChipToggle key={cat} on={selectedCats.includes(cat)} onClick={() => toggleCat(cat)}
                              testid={`service-cat-${cat}`}>
                    {TRADE_KEY[cat] ? t(`trade_${TRADE_KEY[cat]}`) : cat.replace('_', ' ')}
                  </ChipToggle>
                ))}
              </div>
            </SetBox>

            <SetBox title={t('settings_service_areas')}>
              <Field label={t('settings_areas_help')} htmlFor="rse-areas">
                <input id="rse-areas" value={proForm.service_areas} onChange={setPro('service_areas')}
                       className="sm-input" placeholder={de ? '80331, 80333, 81667 …' : '1010, 1020, 4020 …'} />
              </Field>
            </SetBox>

            <SetBox title={<><MapPin size={14} className="text-teal" aria-hidden="true" />{t('settings_geo_fence_title')}</>}
                    testid="geo-fence-card" className="isolate">
              <p className="text-[13px] leading-[18px] text-ink-muted -mt-1 mb-3">{t('ops_geo_fence_help')}</p>
              {profileReady ? (
                <ServiceRadiusPicker key={loadGen} proForm={proForm} setProForm={setProForm} user={user} t={t} />
              ) : (
                <div className="h-[280px] rounded-xl bg-[#f7ead2]" aria-hidden="true" />
              )}
            </SetBox>

            <DocumentsCard t={t} proProfile={proProfile} onUpdated={setProProfile} />
            {saveRow(undefined)}
          </>
        )}

        {tab === 'invoice_details' && (
          <div className="space-y-4" data-testid="invoice-details-tab">
            <SetBox title={t('settings_business_address_title')} right={t('rse_on_invoices')}>
              <p className="text-[13px] leading-[18px] text-ink-muted -mt-1 mb-3">{t('settings_business_address_help')}</p>
              <FormGrid>
                <Field label={t('settings_address_street')} htmlFor="rse-street" span={2} error={errs.business_address}>
                  <input id="rse-street" value={proForm.business_address} onChange={setPro('business_address')}
                         className="sm-input" placeholder="Hauptstraße 12" data-testid="business-address-input" />
                </Field>
                <Field label={t('settings_postal_code')} htmlFor="rse-postal">
                  <input id="rse-postal" value={proForm.business_postal_code} onChange={setPro('business_postal_code')}
                         className="sm-input" placeholder={de ? '80331' : '1010'} inputMode="numeric" data-testid="business-postal-input" />
                </Field>
                <Field label={t('settings_city')} htmlFor="rse-city" span={2}>
                  <input id="rse-city" value={proForm.business_city} onChange={setPro('business_city')}
                         className="sm-input" placeholder={de ? 'München' : 'Wien'} data-testid="business-city-input" />
                </Field>
                <Field label={t('settings_country')} htmlFor="rse-country">
                  <select id="rse-country" value={proForm.business_country || 'AT'} onChange={setPro('business_country')}
                          className="sm-select" data-testid="business-country-input">
                    {COUNTRIES.map((c) => <option key={c} value={c}>{countryName(c)}</option>)}
                  </select>
                </Field>
              </FormGrid>
              {profileReady && taxLine}
            </SetBox>

            <SetBox title={t('rse_box_tax')}>
              <FormGrid>
                <Field label={t('inv_set_vat_id')} htmlFor="set-vat-id" error={errs.vat_id}>
                  <input id="set-vat-id" value={proForm.vat_id}
                         onChange={(e) => setProForm((f) => ({ ...f, vat_id: e.target.value.toUpperCase() }))}
                         className="sm-input font-mono text-sm"
                         placeholder={proForm.business_country === 'DE' ? 'DE123456789' : 'ATU12345678'}
                         data-testid="invoice-vat-id-input" />
                </Field>
                <Field label={t('inv_set_tax_number')} htmlFor="set-tax-number">
                  <input id="set-tax-number" value={proForm.tax_number} onChange={setPro('tax_number')}
                         className="sm-input font-mono text-sm"
                         placeholder={proForm.business_country === 'DE' ? '12/345/67890' : '12 345/6789'}
                         data-testid="invoice-tax-number-input" />
                </Field>
                <p className="text-[12px] leading-4 text-ink-muted self-end pb-1 sm:col-span-2 lg:col-span-1">{t('inv_set_tax_ids_help')}</p>
              </FormGrid>
              {/* Beside the UID, because it decides whether one is needed.
                  It was only on "Über mich", so an Austrian Kleinunternehmer
                  sent here by a draft asking for a UID found the help text
                  but not the switch. */}
              <div className="mt-4">{kleinunternehmer('kleinunternehmer-row-invoice', 'kleinunternehmer-toggle-invoice')}</div>
            </SetBox>

            <CompanyRegisterBox t={t} form={proForm} setPro={setPro}
                                country={TAX_RATE[proForm.business_country] ? proForm.business_country : proProfile?.invoice_country} />

            <SetBox title={t('settings_bank_section_title')}>
              <p className="text-[13px] leading-[18px] text-ink-muted -mt-1 mb-3">{t('settings_invoice_details_help')}</p>
              <FormGrid>
                <Field label={t('settings_bank_account_holder')} htmlFor="rse-holder">
                  <input id="rse-holder" value={proForm.bank_account_holder} onChange={setPro('bank_account_holder')}
                         className="sm-input" placeholder="Max Mustermann" data-testid="bank-holder-input" />
                </Field>
                <Field label={t('settings_iban')} htmlFor="rse-iban" hint={ibanHint} error={errs.bank_iban}>
                  <input id="rse-iban" value={proForm.bank_iban}
                         onChange={(e) => {
                           const r = followIban(proForm, e.target.value.toUpperCase(), bankFor.current, baseline || {});
                           bankFor.current = r.of;
                           setProForm(r.form);
                         }}
                         className="sm-input font-mono text-sm" placeholder="AT12 3456 7890 1234 5678"
                         data-testid="bank-iban-input" />
                </Field>
                <Field label={t('settings_bic')} htmlFor="rse-bic" error={errs.bank_bic}
                       hint={bicBad ? <p className="text-xs text-red-warn">{t('set_bic_format')}</p> : null}>
                  <input id="rse-bic" value={proForm.bank_bic}
                         onChange={(e) => setProForm((f) => ({ ...f, bank_bic: e.target.value.replace(/\s/g, '').toUpperCase() }))}
                         className={`sm-input font-mono text-sm ${bicBad ? '!border-red-warn' : ''}`}
                         placeholder="BKAUATWWXXX" data-testid="bank-bic-input" />
                </Field>
                <Field label={t('settings_bank_name')} htmlFor="rse-bank">
                  <input id="rse-bank" value={proForm.bank_name} onChange={setPro('bank_name')}
                         className="sm-input" placeholder="Erste Bank" data-testid="bank-name-input" />
                </Field>
              </FormGrid>
            </SetBox>

            <SetBox title={t('rse_box_footer')}>
              <Field label={t('settings_invoice_footer')} htmlFor="rse-footer">
                <textarea id="rse-footer" value={proForm.invoice_footer} onChange={setPro('invoice_footer')}
                          className="sm-textarea" rows={2} placeholder={t('settings_invoice_footer_ph')}
                          data-testid="invoice-footer-input" />
              </Field>
            </SetBox>

            {/* Format of new invoice numbers (W3-DATA). Saved on its own. */}
            <InvoiceNumberSection t={t} />

            {/* Default Skonto for new quotes (Wave E P02). Saved on its own. */}
            <SkontoSetting />

            <LogoSection t={t} proProfile={proProfile} initials={initials}
                         onLogo={(logo_url) => setProProfile((p) => ({ ...p, logo_url }))} />

            {!proProfile?.has_invoice_toolkit && proProfile && (
              <div className="rounded-xl p-3 text-sm text-amber-text flex items-center gap-2 bg-[#fbebcb]"
                   style={{ border: '1px solid #f0d9a8' }}>
                <AlertCircle size={14} className="shrink-0" />
                <span>{t('settings_invoice_needs_toolkit')} <Link to="/billing" className="underline font-semibold">{t('settings_get_toolkit_link')}</Link></span>
              </div>
            )}
            {saveRow('invoice-details-save')}
            {!wide && returnTo && (
              <Link to={returnTo} className="btn-secondary w-full" data-testid="settings-return">
                {t('settings_back_to_invoice')}
              </Link>
            )}
          </div>
        )}

        {tab === 'notifications' && (
          <>
            <SetBox title={t('settings_notif_channels')}>
              {notifRows([
                { key: 'notif_email', label: t('settings_email_notif'), desc: t('settings_email_notif_desc') },
                { key: 'notif_sms', label: t('settings_sms_notif'), desc: t('settings_sms_notif_desc') },
              ], false)}
            </SetBox>
            <SetBox title={t('settings_notif_events')}>
              {notifRows([
                { key: 'notif_new_job_match', label: t('settings_notif_new_job_match'), desc: t('settings_notif_new_job_match_desc') },
                { key: 'notif_new_message', label: t('settings_notif_new_message'), desc: t('settings_notif_new_message_desc') },
                { key: 'notif_quote_accepted', label: t('settings_notif_quote_accepted'), desc: t('settings_notif_quote_accepted_desc') },
                { key: 'notif_new_review', label: t('settings_notif_new_review'), desc: t('settings_notif_new_review_desc') },
                { key: 'notif_booking_confirmed', label: t('settings_notif_booking_confirmed'), desc: t('settings_notif_booking_confirmed_desc') },
                { key: 'notif_job_status', label: t('settings_notif_job_status'), desc: t('settings_notif_job_status_desc') },
                { key: 'notif_payment_receipt', label: t('settings_notif_payment_receipt'), desc: t('settings_notif_payment_receipt_desc') },
              ], true)}
              {!notifForm.notif_email && (
                <p className="text-[12px] text-amber-text mt-2">{t('settings_notif_master_off')}</p>
              )}
            </SetBox>
            {saveRow('notif-save-btn')}
          </>
        )}

        {tab === 'portfolio' && (
          <PortfolioTab proProfile={proProfile} onChange={setProProfile} t={t} />
        )}

        {tab === 'team' && <StaffSection t={t} />}

        {tab === 'plan' && <PlanSection t={t} proProfile={proProfile} showRechner={isTrades} />}

        {tab === 'account' && (
          <>
            <SetBox title={t('account')}>
              <FormGrid cols={2}>
                <Field label={t('email')} htmlFor="rse-email">
                  <input id="rse-email" value={user?.email || ''} disabled className="sm-input opacity-60" />
                </Field>
                <Field label={t('phone')} htmlFor="rse-phone">
                  <input id="rse-phone" value={userForm.phone} onChange={(e) => setUserForm((f) => ({ ...f, phone: e.target.value }))}
                         className="sm-input" placeholder={de ? '+49 ...' : '+43 ...'} type="tel" inputMode="tel" />
                </Field>
              </FormGrid>
            </SetBox>
            {saveRow(undefined)}
            <SetBox title={t('rse_box_security')}>
              <div className="space-y-4">
                <ChangePassword t={t} />
                <div className="pt-4" style={{ borderTop: '1px solid #e6d6b8' }}>
                  <LogoutEverywhere t={t} />
                </div>
              </div>
            </SetBox>
            <SetBox title={t('rse_box_close')}>
              <p className="text-[13px] leading-[18px] text-ink-muted mb-3">{t('settings_delete_redirect_help')}</p>
              <button type="button" className="btn-ghost !text-red-warn" data-testid="pro-delete-account-btn"
                      onClick={() => { toDelete.current = true; setTab('privacy'); }}>
                <Trash2 size={14} aria-hidden="true" /> {t('settings_delete_account')}
              </button>
            </SetBox>
          </>
        )}

        {tab === 'privacy' && (
          <>
            <PriceIndexSetting />
            <PrivacySettings toDelete={toDelete} />
          </>
        )}
      </fieldset>
    </>
  );

  return (
    <div className="rse min-h-screen bg-cream pb-28 md:pb-12">
      <div className="px-4 md:px-6 xl:px-8 py-5 lg:py-6 max-w-[1500px] mx-auto">
        {/* On the desktop the head stays in view, so Speichern is at hand at
            the end of a long section too. */}
        <header className="flex items-end justify-between gap-4 flex-wrap mb-4 lg:mb-2 lg:sticky lg:top-16 lg:z-20 lg:bg-cream lg:pt-1 lg:pb-3"
                data-testid="rse-head">
          <div className="min-w-0">
            <p className="text-[13px] leading-[18px] text-ink-muted mb-1 flex flex-wrap gap-x-1.5" data-testid="rse-crumb">
              <span>{t('rse_crumb_business')}</span>
              {businessName && <><span aria-hidden="true">·</span><span>{businessName}</span></>}
              {proProfile && <><span aria-hidden="true">·</span><span>{t('rse_crumb_plan')}: {planLabel(proProfile.plan_tier, t, planState?.plan_name)}</span></>}
            </p>
            <h1 className="font-headings font-bold text-[28px] lg:text-[32px] leading-tight text-ink" data-testid="rse-title">
              {t('side_settings')}
            </h1>
          </div>
          {wide && (
            <div className="flex items-center gap-2 flex-wrap">
              {returnTo && (
                <Btn as={Link} to={returnTo} data-testid="settings-return">
                  <ArrowLeft size={16} aria-hidden="true" />{t('settings_back_to_invoice')}
                </Btn>
              )}
              {canSave && (
                <>
                  <Btn type="button" className="disabled:opacity-50" onClick={discard} disabled={saving || !profileReady} data-testid="rse-discard">
                    <RotateCcw size={16} aria-hidden="true" />{t('rse_discard')}
                  </Btn>
                  <Btn type="button" primary className="disabled:opacity-50" onClick={saveProfile} disabled={saving || !profileReady}
                       data-testid={SAVE_TESTID[tab] || 'rse-save'}>
                    {saving ? <Loader2 size={16} className="animate-spin" aria-hidden="true" /> : <Check size={17} aria-hidden="true" />}
                    {saveLabel}
                  </Btn>
                </>
              )}
            </div>
          )}
        </header>

        {wide ? (
          <div className="grid grid-cols-[232px_minmax(0,1fr)] gap-[22px] items-start">
            <SettingsNav t={t} sections={SECTIONS} active={tab} hrefFor={hrefFor}
                         tradePending={tradePending} showRechner={isTrades} />
            <div className="min-w-0 space-y-4" data-testid="swipeable-tab-panel">{content}</div>
          </div>
        ) : (
          <>
            <ScrollSnapTabStrip
              tabs={SECTIONS.map((k) => ({ key: k, label: t(SECTION_LABEL[k]) }))}
              activeKey={tab}
              onChange={setTab}
              testidPrefix="pro-settings-tab"
              variant="underline"
              className="mb-4"
            />
            <div className="min-w-0 space-y-4" data-testid="swipeable-tab-panel">{content}</div>
          </>
        )}
      </div>
    </div>
  );
}
