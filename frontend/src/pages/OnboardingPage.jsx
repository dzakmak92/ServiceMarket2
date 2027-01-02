import React, { useEffect, useState } from 'react';
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { useLang } from '../contexts/LangContext';
import api, { fieldErrors, formatError } from '../api/client';
import { COUNTRIES, isKnownCity, searchCities } from '../data/cities';
import TradeMark from '../components/TradeMark';
import { uploadFile, uploadErrorMessage } from '../utils/upload';
import { PRO_TRADES as TRADES } from '../utils/trade';
import { isValidIban, normalizeIban } from '../utils/ibanBicLookup';
import { readDraft, stepProblems, writeDraft } from '../utils/onboardingCheck';
import { focusFirstError } from '../utils/showError';
import useBusy from '../hooks/useBusy';
import {
  ChevronRight, ChevronLeft, CheckCircle2, Upload, FileText, Loader2,
  AlertCircle, MapPin, CloudSun, Award, Search, Plus, Check, ShieldCheck, Landmark,
} from 'lucide-react';

/* The five steps and what the bar reads on each. Even fifths — the trade
   step made it five screens, and 20/40/60/80/100 is the reading the bar was
   given rather than one derived from the count, so adding a sixth later is a
   deliberate renumbering rather than a silent shift under everybody. */
const STEPS = [
  { key: 'lang', pct: 20 },
  { key: 'where', pct: 40 },
  { key: 'trades', pct: 60 },
  { key: 'business', pct: 80 },
  { key: 'docs', pct: 100 },
];


/* Only the languages the app is actually translated into. Offering one it is
   not would be a promise the next screen breaks. */
const LANGUAGES = [
  { code: 'de', label: 'Deutsch', note: 'Österreich · Deutschland' },
  { code: 'en', label: 'English', note: 'International' },
  { code: 'tr', label: 'Türkçe', note: 'Türkiye' },
  { code: 'es', label: 'Español', note: 'España' },
];

/* Fields of the business step (step 3), which the server may refuse with a
   422, and the label of each. */
const BUSINESS_LABEL = {
  company_name: 'field_company_name', address: 'field_address', postal_code: 'field_postal_code',
  city: 'field_city', contact_person: 'field_contact_person', phone: 'w2h_phone', website: 'w2h_website',
  is_kleinunternehmer: 'w1s_tax_title', vat_id: 'w1s_vat_id', tax_number: 'w1s_tax_number', bank_iban: 'w1s_iban',
};

/* Invite pre-fill (migration 102): a business that signs up through the
   admin's invite finds what the admin already knows about it filled in:
   name, address, postcode, city, country, phone, website and the trade.
   Every pre-filled field must be confirmed or changed before the step goes
   on; nothing is filled into tax, bank or legal fields. A pre-filled field
   counts as handled when it was confirmed, or when its value no longer
   matches what was filled in. */
const norm = (v) => String(v ?? '').trim().replace(/\s+/g, ' ').toLowerCase();

export default function OnboardingPage() {
  const { user, completeOnboarding, refreshUser } = useAuth();
  const { t, lang, changeLang } = useLang();
  const navigate = useNavigate();

  const location = useLocation();
  const [params] = useSearchParams();

  /* What was typed in this tab before a reload. */
  const [kept] = useState(() => readDraft(user?.id) || {});
  /* 0=lang 1=where 2=trades 3=business 4=docs. In the address, one history
     entry per step: the phone's back button goes one step back. */
  const asked = params.get('step');
  const step = Math.min(STEPS.length, Math.max(1, Number(asked ?? kept.step + 1) || 1)) - 1;
  const goStep = (n) => navigate(`?step=${n + 1}`, { state: { from: step } });
  const back = () => (location.state?.from === step - 1 ? navigate(-1) : navigate(`?step=${step}`, { replace: true }));
  useEffect(() => { window.scrollTo(0, 0); }, [step]);
  /* At least one, and no default: a preselected trade is a guess the pro then
     has to notice and undo, and the whole point of the step is that they say
     it themselves. */
  const [trades, setTrades] = useState(kept.trades || []);
  const [country, setCountry] = useState(kept.country || 'AT');
  const [submitting, once] = useBusy();
  /* Steps on which Weiter was pressed: their open fields are marked. */
  const [tried, setTried] = useState({});
  const [refused, setRefused] = useState({});   // field -> the server's sentence
  const [left, setLeft] = useState({});         // fields the cursor has left
  const [error, setError] = useState('');

  const [form, setForm] = useState({
    address: '', postal_code: '', city: '', contact_person: '', company_name: '', phone: '', website: '',
    licence_file_id: '', insurance_file_id: '', meister_file_id: '',
    licence_filename: '', insurance_filename: '', meister_filename: '', ...kept.form,
  });
  const [uploading, setUploading] = useState({ licence: false, insurance: false, meister: false });
  /* The tax status (migration 097): Kleinunternehmer yes or no must be
     answered; no default, because a preselected "no" is exactly how a
     Kleinunternehmer ended up invoicing with VAT. UID, Steuernummer and IBAN
     are optional here and can be added in Settings. */
  const [klein, setKlein] = useState(kept.klein ?? null);
  const [tax, setTax] = useState({ vat_id: '', tax_number: '', bank_iban: '', ...kept.tax });
  const forget = (k) => setRefused((r) => (k in r ? { ...r, [k]: undefined } : r));
  const setTaxField = (k) => (e) => { forget(k); setTax((x) => ({ ...x, [k]: k === 'vat_id' ? e.target.value.toUpperCase() : e.target.value })); };

  /* Where the business is. `coords` is set only if the pro accepts the
     browser prompt; the town they pick is what everything falls back to. */
  const [coords, setCoords] = useState(kept.coords || null);
  const [locating, setLocating] = useState(false);
  const [locError, setLocError] = useState('');
  const [cityQuery, setCityQuery] = useState('');

  const set = (k, v) => { forget(k); setForm((f) => ({ ...f, [k]: v })); };

  /* The invite's pre-fill, if this account was opened through one. */
  const [pre, setPre] = useState(null);          // { prefill, categories } or null
  const [okd, setOkd] = useState(kept.okd || {});   // field -> confirmed
  const filled = React.useRef(!!kept.filled);    // the invite was filled in already
  /* A failed load is said, with a retry: it must not look like "no invite",
     because the server still keeps an invite trade waiting for the admin. */
  const [preFailed, setPreFailed] = useState(false);
  const [preTry, setPreTry] = useState(0);
  useEffect(() => {
    let live = true;
    setPreFailed(false);
    api.get('/api/auth/handover').then(({ data }) => {
      const h = data?.handover;
      if (!live || !h || h.confirmed) return;
      const pf = h.prefill || {};
      setPre({ prefill: pf, categories: (h.categories || []).filter((c) => TRADES.some((x) => x.cat === c)) });
      // After a reload the kept entries count, not the invite's again.
      if (filled.current) return;
      filled.current = true;
      if (pf.country && COUNTRIES.some((c) => c.code === pf.country)) setCountry(pf.country);
      setForm((f) => ({
        ...f,
        ...Object.fromEntries(['company_name', 'address', 'postal_code', 'city', 'phone', 'website']
          .filter((k) => pf[k]).map((k) => [k, pf[k]])),
      }));
      const cats = (h.categories || []).filter((c) => TRADES.some((x) => x.cat === c));
      if (cats.length) setTrades((xs) => [...new Set([...xs, ...cats])]);
    }).catch(() => { if (live) setPreFailed(true); });
    return () => { live = false; };
  }, [preTry]);
  const done = React.useRef(false);
  useEffect(() => {
    if (!done.current) writeDraft(user?.id, { step, form, trades, country, klein, tax, coords, okd, filled: filled.current });
  }, [user?.id, step, form, trades, country, klein, tax, coords, okd]);
  const preVal = (k) => pre?.prefill?.[k];
  const curVal = (k) => (k === 'country' ? country : form[k]);
  const handled = (k) => !preVal(k) || okd[k] || norm(curVal(k)) !== norm(preVal(k));
  const fromInvite = (cat) => !!pre?.categories?.includes(cat);
  /* The trades chosen that came with the invite: they wait for the admin. */
  const waitingTrades = TRADES.filter((x) => trades.includes(x.cat) && fromInvite(x.cat));
  /* Sent with the onboarding: the pre-filled fields confirmed one by one and
     still as offered (the server records the others as unconfirmed). */
  const confirmedFields = () => Object.keys(okd).filter((k) => okd[k] && preVal(k) && norm(curVal(k)) === norm(preVal(k)));
  const prefillNote = (k) => (preVal(k) ? (
    <PrefillNote t={t} k={k} edited={norm(curVal(k)) !== norm(preVal(k))} ok={!!okd[k]}
                 onOk={(v) => setOkd((o) => ({ ...o, [k]: v }))} />
  ) : null);

  const completion = STEPS[step].pct;
  const totalSteps = STEPS.length;
  const lastStep = STEPS.length - 1;

  /* The server's own rules, checked here, so a mistyped UID or IBAN is
     marked on its step and not refused only on Finish (review finding). */
  /* What to say on the step Finish sends the pro back to. */
  const arrive = React.useRef(null);
  useEffect(() => {
    const say = arrive.current;
    arrive.current = null;
    if (say) say(); else setError('');
  }, [step, form, tax, klein]);
  const problems = (i) => stepProblems(i, { form, country, trades, klein, tax, handled });
  const open = problems(step);
  const wrong = (k) => {
    if (refused[k]) return refused[k];
    return open[k] && (tried[step] || (left[k] && ['postal_code', 'vat_id', 'bank_iban', 'website'].includes(k) && open[k][0] !== 'sf_err_fill'))
      ? t(...open[k]) : null;
  };
  /* Weiter can always be pressed: what is missing is marked and named. */
  const check = (i) => {
    const p = problems(i);
    const names = Object.keys(p);
    if (!names.length) return true;
    setTried((x) => ({ ...x, [i]: true }));
    setError(i === 3 ? t('sf_missing', { fields: names.map((k) => t(BUSINESS_LABEL[k])).join(', ') }) : t(...p[names[0]]));
    focusFirstError();
    return false;
  };
  const next = () => { if (check(step)) goStep(step + 1); };
  /* Documents do NOT gate entry.
     Finish used to require a licence file, with no skip and no alternative
     path — and ProtectedRoute sends every other route back here. So a pro
     whose upload failed for any reason at all (storage misconfigured, a file
     type we reject, no signal on a building site) was locked out of the
     entire product permanently, on a step whose own copy promises "you can
     start working straight away". The badges are what the documents buy, and
     the profile is reviewed afterwards either way. They can be added in
     settings whenever the pro has them to hand. */

  // ──────────────────────────────────────────────
  // File upload (Gewerbeschein, Versicherung, Meisterbrief)
  // ──────────────────────────────────────────────
  const uploadDoc = async (kind, file) => {
    if (!['application/pdf'].includes(file.type) && !file.type.startsWith('image/')) {
      setError(t('onboarding_doc_type_error')); return;
    }
    setUploading((u) => ({ ...u, [kind]: true }));
    setError('');
    try {
      // Photos are shrunk to fit the 4 MB request limit; see utils/upload.
      const data = await uploadFile(file, { kind: 'document' });
      set(`${kind}_file_id`, data.storage_ref);
      set(`${kind}_filename`, file.name);
    } catch (e) {
      /* Say what can be done about it. This is not a dead end any more:
         the document can wait, and finishing without it is allowed.
         Only our own sentences: the server's detail is English ("Pro
         profile not found" was shown here on every upload), so it is
         used for nothing but the size message, which is translated. */
      const status = e?.response?.status;
      const msg = e?.name === 'UploadTooLargeError' ? uploadErrorMessage(e, t)
        : status === 503 ? t('settings_docs_unavailable')
          : t('onboarding_upload_failed');
      setError(`${msg}${/[.!?]$/.test(msg) ? '' : '.'} ${t('onboarding_upload_later')}`);
    } finally {
      setUploading((u) => ({ ...u, [kind]: false }));
    }
  };

  /* Straight from the browser, so no address ever leaves the device to be
     looked up. The town below is enough for a forecast; this is for the
     service radius, where a pin beats a town centre. */
  const useMyLocation = () => {
    if (!navigator.geolocation) { setLocError(t('onboarding_loc_unsupported')); return; }
    setLocating(true);
    setLocError('');
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setCoords({ lat: +pos.coords.latitude.toFixed(5),
                    lng: +pos.coords.longitude.toFixed(5) });
        setLocating(false);
      },
      () => { setLocError(t('onboarding_loc_denied')); setLocating(false); },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 600000 },
    );
  };

  const submit = () => once(async () => {
    const bad = [1, 2, 3].find((i) => Object.keys(problems(i)).length);
    if (bad) { arrive.current = () => check(bad); goStep(bad); return; }
    setError('');
    try {
      await completeOnboarding({
        role: 'tradesperson', country, lang,
        address: form.address.trim(),
        postal_code: form.postal_code.trim(),
        city: form.city.trim(),
        contact_person: form.contact_person.trim(),
        company_name: form.company_name.trim(),
        phone: form.phone.trim() || undefined,
        website: form.website.trim() || undefined,
        prefill_confirmed: pre ? confirmedFields() : undefined,
        licence_file_id: form.licence_file_id || undefined,
        insurance_file_id: form.insurance_file_id || undefined,
        meister_file_id: form.meister_file_id || undefined,
        service_center_lat: coords?.lat,
        service_center_lng: coords?.lng,
        trades,
        is_kleinunternehmer: klein,
        vat_id: tax.vat_id.trim() || undefined,
        tax_number: tax.tax_number.trim() || undefined,
        bank_iban: normalizeIban(tax.bank_iban) || undefined,
      });
      done.current = true;
      writeDraft(user?.id, null);
      await refreshUser();
      navigate('/dashboard', { replace: true });
    } catch (e) {
      /* A refused field belongs to the business step: go back there, where
         the field is, instead of leaving the pro on the documents. */
      const named = Object.fromEntries(Object.entries(fieldErrors(e)).filter(([k]) => BUSINESS_LABEL[k]));
      const text = Object.keys(named).map((k) => `${t(BUSINESS_LABEL[k])}: ${named[k]}`).join(' ') || formatError(e) || t('error_generic');
      if (!Object.keys(named).length) { setError(text); return; }
      setRefused(named);
      arrive.current = () => { setError(text); focusFirstError(); };
      goStep(3);
    }
  });

  const de = country === 'DE';
  /* A field of the business step: its id, and whether it is wrong. */
  const fld = (k) => ({
    id: `ob-${k}`, 'aria-invalid': !!wrong(k), 'aria-describedby': wrong(k) ? `ob-${k}-err` : undefined,
    onBlur: () => setLeft((l) => ({ ...l, [k]: true })),
  });
  const err = (k) => (wrong(k) ? (
    <p id={`ob-${k}-err`} className="text-[12.5px] mt-1 text-red-warn" data-testid={`onboarding-err-${k}`}>{wrong(k)}</p>
  ) : null);

  const matches = searchCities(country, cityQuery);
  const canAddOwn = cityQuery.trim().length >= 2 && !isKnownCity(country, cityQuery);

  return (
    <div className="min-h-screen bg-cream py-6 px-4">
      <div className="max-w-2xl mx-auto">
        <div className="mb-6">
          <div className="flex items-center justify-between mb-2">
            <h1 className="font-headings font-bold text-ink text-2xl">{t('onboarding_title')}</h1>
            <span className="text-sm font-semibold text-teal" data-testid="onboarding-completion">
              {completion}%
            </span>
          </div>
          <div className="w-full h-2 bg-cream-soft rounded-full overflow-hidden">
            <div className="h-full bg-teal transition-all duration-500"
                 style={{ width: `${completion}%` }} data-testid="onboarding-progress-bar" />
          </div>
          <p className="text-xs text-ink-muted mt-2" data-testid="onboarding-step-label">
            {t('onboarding_step_label').replace('{i}', step + 1).replace('{n}', totalSteps)}
          </p>
        </div>

        <div className="card-lg space-y-5 animate-fade-in">
          {/* ── STEP 1 — language ─────────────────────────────────────
              First because everything after it is written in whatever is
              chosen here. Asking later would mean the pro reads three
              screens in a language they did not pick. */}
          {step === 0 && (
            <>
              <h2 className="font-headings font-bold text-ink text-lg">{t('onboarding_lang_title')}</h2>
              <p className="text-ink-muted text-sm">{t('onboarding_lang_subtitle')}</p>
              <div className="grid grid-cols-2 gap-2.5" data-testid="onboarding-langs">
                {LANGUAGES.map((l) => (
                  <button
                    key={l.code}
                    type="button"
                    onClick={() => changeLang(l.code)}
                    className={`min-h-[64px] rounded-[14px] border-[1.5px] px-3 py-2.5 text-left
                      ${lang === l.code ? 'border-teal bg-teal/[0.07]' : 'border-sm-border bg-paper'}`}
                    data-testid={`onboarding-lang-${l.code}`}
                    aria-pressed={lang === l.code}
                  >
                    <span className="flex items-center gap-1.5">
                      <span className="font-bold text-[14px] text-ink">{l.label}</span>
                      {lang === l.code && <Check size={14} className="text-teal" />}
                    </span>
                    <span className="block text-[12px] text-ink-muted mt-0.5">{l.note}</span>
                  </button>
                ))}
              </div>
            </>
          )}

          {/* ── STEP 2 — where the work is ──────────────────────────── */}
          {step === 1 && (
            <>
              <h2 className="font-headings font-bold text-ink text-lg">{t('onboarding_where_title')}</h2>
              <p className="text-ink-muted text-sm">{t('onboarding_where_subtitle')}</p>

              <div>
                <label className="block text-sm font-medium text-ink mb-1.5">{t('onboarding_country')}</label>
                <div className="grid grid-cols-2 gap-2.5" data-testid="onboarding-countries">
                  {COUNTRIES.map((c) => (
                    <button
                      key={c.code}
                      type="button"
                      onClick={() => { if (c.code === country) return; setCountry(c.code); set('city', ''); setCityQuery(''); }}
                      className={`min-h-[56px] rounded-[14px] border-[1.5px] px-3 flex items-center gap-2.5
                        ${country === c.code ? 'border-teal bg-teal/[0.07]' : 'border-sm-border bg-paper'}`}
                      data-testid={`onboarding-country-${c.code}`}
                      aria-pressed={country === c.code}
                    >
                      <span className="text-[22px] leading-none">{c.flag}</span>
                      <span className="flex-1 text-left">
                        <span className="block font-bold text-[14px] text-ink">{c.name}</span>
                        <span className="block text-[12px] font-semibold text-ink-muted">
                          {t('onboarding_country_vat', { pct: c.vat })}
                        </span>
                      </span>
                      {country === c.code && <Check size={15} className="text-teal" />}
                    </button>
                  ))}
                </div>
                <p className="mt-1.5 text-[12px] text-ink-muted leading-snug">
                  {t('onboarding_country_vat_help')}
                </p>
                {prefillNote('country')}
              </div>

              <div>
                <label className="block text-sm font-medium text-ink mb-1.5" htmlFor="ob-city-search">
                  {t('onboarding_city')} *
                </label>
                {form.city && prefillNote('city')}

                {form.city ? (
                  <div className="flex items-center gap-2 rounded-[12px] border-[1.5px] border-teal
                                  bg-teal/[0.07] px-3 min-h-[48px]" data-testid="onboarding-city-chosen">
                    <MapPin size={16} className="text-teal flex-none" />
                    <span className="font-bold text-[14px] text-ink flex-1">{form.city}</span>
                    <button type="button" className="tap-44 text-[13px] font-bold text-teal underline"
                            onClick={() => { set('city', ''); setCityQuery(''); }}
                            data-testid="onboarding-city-change">
                      {t('btn_change')}
                    </button>
                  </div>
                ) : (
                  <>
                    <div className="relative">
                      <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-ink-muted" />
                      <input
                        id="ob-city-search" autoComplete="off" aria-invalid={!!wrong('city')}
                        value={cityQuery}
                        onChange={(e) => setCityQuery(e.target.value)}
                        placeholder={t('onboarding_city_search')}
                        className="sm-input pl-9"
                        data-testid="onboarding-city-search"
                      />
                    </div>

                    <div className="mt-2 space-y-1.5" data-testid="onboarding-city-list">
                      {matches.map((c) => (
                        <button
                          key={c}
                          type="button"
                          onClick={() => { set('city', c); setCityQuery(''); }}
                          className="w-full min-h-[44px] rounded-[11px] border border-sm-border bg-paper
                                     px-3 text-left font-semibold text-[13.5px] text-ink
                                     flex items-center gap-2"
                          data-testid={`onboarding-city-opt-${c}`}
                        >
                          <MapPin size={14} className="text-ink-muted flex-none" /> {c}
                        </button>
                      ))}

                      {/* Not a fallback for a broken list — most of Austria and
                          Germany is small towns, and a pro in one must not have
                          to pick the nearest big city and live with it. */}
                      {canAddOwn && (
                        <button
                          type="button"
                          onClick={() => { set('city', cityQuery.trim()); setCityQuery(''); }}
                          className="w-full min-h-[44px] rounded-[11px] border-[1.5px] border-dashed
                                     border-teal bg-teal/[0.05] px-3 text-left font-bold text-[13px]
                                     text-teal-deep flex items-center gap-2"
                          data-testid="onboarding-city-add"
                        >
                          <Plus size={14} /> {t('onboarding_city_add').replace('{name}', cityQuery.trim())}
                        </button>
                      )}
                      {!matches.length && !canAddOwn && (
                        <p className="text-[12px] text-ink-muted py-2">{t('onboarding_city_type_more')}</p>
                      )}
                    </div>
                  </>
                )}
              </div>

              <div className="rounded-[12px] bg-cream-soft border border-sm-border p-3">
                <p className="flex items-start gap-2 text-[12px] text-ink-soft leading-relaxed">
                  <CloudSun size={14} className="text-sky flex-none mt-px" />
                  <span>{t('onboarding_why_city')}</span>
                </p>
              </div>

              <button
                type="button"
                onClick={useMyLocation}
                disabled={locating}
                className={`w-full min-h-[48px] rounded-[12px] font-bold text-sm flex items-center
                            justify-center gap-2 ${coords
                              ? 'bg-teal/10 border-[1.5px] border-teal text-teal-deep'
                              : 'bg-paper border border-sm-border text-ink'}`}
                data-testid="onboarding-loc-btn"
              >
                <MapPin size={16} />
                {locating ? t('onboarding_loc_locating')
                  : coords ? t('onboarding_loc_set') : t('onboarding_loc_use')}
              </button>
              {coords && (
                <p className="text-[12px] text-ink-muted text-center" data-testid="onboarding-loc-coords">
                  {coords.lat.toFixed(3)}, {coords.lng.toFixed(3)}{' · '}
                  <button type="button" className="tap-44 text-teal font-bold underline"
                          onClick={() => { setCoords(null); setLocError(''); }}
                          data-testid="onboarding-loc-clear">
                    {t('onboarding_loc_clear')}
                  </button>
                </p>
              )}
              {locError && (
                <p className="text-[12px] text-red-warn text-center" data-testid="onboarding-loc-error">
                  {locError}
                </p>
              )}
              <p className="text-[12px] text-ink-muted leading-relaxed">
                {t('onboarding_loc_optional_note')}
              </p>
            </>
          )}

          {/* ── STEP 3 — the registered business ───────────────────────
              Exactly what an invoice has to carry, and nothing else. The
              town is prefilled from step two but stays editable: a business
              registered in one place and working out of another is ordinary,
              and the invoice must show the registered one. */}
          {/* Which trades. Rows rather than tiles: seven of them and the
              Weiter button fit one screen this way, the count sits beside the
              name without shrinking it, and a checkbox is the one control
              everybody already reads as "more than one allowed". */}
          {step === 2 && (
            <>
              <h2 className="font-headings font-bold text-ink text-lg">
                {t('onboarding_trades_title')}
              </h2>
              <p className="text-ink-muted text-sm">{t('onboarding_trades_subtitle')}</p>

              <div className="flex flex-col gap-1.5" data-testid="onboarding-trades">
                {TRADES.map((tr) => {
                  const picked = trades.includes(tr.cat);
                  return (
                    <button
                      key={tr.cat} type="button" role="checkbox" aria-checked={picked}
                      data-testid={`onboarding-trade-${tr.key}`}
                      onClick={() => { setError(''); setTrades((xs) => (picked
                        ? xs.filter((x) => x !== tr.cat) : [...xs, tr.cat])); }}
                      className={`flex items-center gap-2.5 min-h-[52px] rounded-xl border-[1.5px]
                                  px-2.5 py-2 text-left transition-colors
                                  ${picked ? 'border-teal bg-teal/[.07]' : 'border-sm-border bg-paper'}`}
                    >
                      <span className={`w-[30px] h-[30px] rounded-[9px] shrink-0 grid place-items-center
                                        ${picked ? 'bg-teal/15' : 'bg-cream-deep'}`}>
                        <TradeMark trade={tr.key}
                                   className={picked ? 'text-teal' : 'text-ink-muted'} />
                      </span>
                      <span className="flex-1 min-w-0">
                        <b className="block text-[13px] font-extrabold text-ink truncate">
                          {t(`trade_${tr.key}`)}
                        </b>
                        <em className="block not-italic text-[12px] text-ink-muted">
                          {tr.n ? t('est_templates_n', { n: tr.n }) : t('pa_trade_manual')}
                        </em>
                        {fromInvite(tr.cat) && (
                          <em className="block not-italic text-[12px] font-bold text-[#8a5a10]"
                              data-testid={`onboarding-trade-pending-${tr.key}`}>{t('w2h_trade_pending')}</em>
                        )}
                      </span>
                      <span aria-hidden="true"
                            className={`w-6 h-6 rounded-[7px] border-[1.5px] shrink-0 grid place-items-center
                                        ${picked ? 'bg-teal border-teal text-paper' : 'border-sm-border'}`}>
                        {picked && <Check size={13} strokeWidth={3} />}
                      </span>
                    </button>
                  );
                })}
              </div>

              {pre?.categories?.length > 0 && (
                <p className="text-[12px] text-ink-soft" data-testid="onboarding-trades-invite">{t('w2h_trades_hint')}</p>
              )}
              <p className="text-[12px] text-ink-muted" data-testid="onboarding-trades-count">
                {t('onboarding_trades_count', {
                  n: trades.length,
                  v: TRADES.filter((x) => trades.includes(x.cat))
                    .reduce((a, x) => a + x.n, 0),
                })}
              </p>
            </>
          )}

          {step === 3 && (
            <>
              <h2 className="font-headings font-bold text-ink text-lg">
                {t('onboarding_pro_details_title')}
              </h2>
              <p className="text-ink-muted text-sm">{t('onboarding_business_subtitle')}</p>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="sm:col-span-2">
                  <label className="block text-sm font-medium text-ink mb-1.5" htmlFor="ob-company_name">{t('field_company_name')} *</label>
                  <input {...fld('company_name')} autoComplete="organization" value={form.company_name} onChange={(e) => set('company_name', e.target.value)}
                         placeholder="Weber Installations GmbH" className="sm-input"
                         data-testid="onboarding-company-name" />
                  {err('company_name')}
                  {prefillNote('company_name')}
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-sm font-medium text-ink mb-1.5" htmlFor="ob-address">{t('field_address')} *</label>
                  <input {...fld('address')} autoComplete="address-line1" value={form.address} onChange={(e) => set('address', e.target.value)}
                         placeholder={de ? 'Hauptstraße 12' : 'Mariahilfer Straße 12'} className="sm-input"
                         data-testid="onboarding-address" />
                  {err('address')}
                  {prefillNote('address')}
                </div>
                <div>
                  <label className="block text-sm font-medium text-ink mb-1.5" htmlFor="ob-postal_code">{t('field_postal_code')} *</label>
                  <input {...fld('postal_code')} autoComplete="postal-code" inputMode="numeric" value={form.postal_code} onChange={(e) => set('postal_code', e.target.value)}
                         placeholder={de ? '80331' : '1070'} className="sm-input" data-testid="onboarding-postal" />
                  {err('postal_code')}
                  {prefillNote('postal_code')}
                </div>
                <div>
                  <label className="block text-sm font-medium text-ink mb-1.5" htmlFor="ob-city">{t('field_city')} *</label>
                  <input {...fld('city')} autoComplete="address-level2" value={form.city} onChange={(e) => set('city', e.target.value)}
                         placeholder={de ? 'München' : 'Wien'} className="sm-input" data-testid="onboarding-city" />
                  {err('city')}
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-sm font-medium text-ink mb-1.5" htmlFor="ob-contact_person">{t('field_contact_person')} *</label>
                  <input {...fld('contact_person')} autoComplete="name" value={form.contact_person} onChange={(e) => set('contact_person', e.target.value)}
                         placeholder="Markus Weber" className="sm-input"
                         data-testid="onboarding-contact-person" />
                  {err('contact_person')}
                </div>
                {pre && (
                  <>
                    <div>
                      <label className="block text-sm font-medium text-ink mb-1.5" htmlFor="ob-phone">{t('w2h_phone')}</label>
                      <input {...fld('phone')} type="tel" autoComplete="tel" value={form.phone} onChange={(e) => set('phone', e.target.value)}
                             className="sm-input" inputMode="tel" maxLength={40} data-testid="onboarding-phone" />
                      {err('phone')}
                      {prefillNote('phone')}
                    </div>
                    <div>
                      <label className="block text-sm font-medium text-ink mb-1.5" htmlFor="ob-website">{t('w2h_website')}</label>
                      <input {...fld('website')} autoComplete="url" value={form.website} onChange={(e) => set('website', e.target.value)}
                             className="sm-input" inputMode="url" maxLength={500} data-testid="onboarding-website" />
                      {err('website')}
                      {prefillNote('website')}
                    </div>
                  </>
                )}
              </div>
              {pre && <p className="text-[12px] text-ink-soft" data-testid="onboarding-prefill-hint">{t('w2h_prefill_hint')}</p>}

              {/* ── tax status ── */}
              <fieldset className="rounded-[12px] border border-sm-border p-3 space-y-3" data-testid="onboarding-tax">
                <legend className="px-1 text-sm font-semibold text-ink">{t('w1s_tax_title')} *</legend>
                <p className="text-[13px] text-ink-soft leading-relaxed">{t('w1s_tax_question')}</p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2" role="radiogroup" aria-label={t('w1s_tax_title')}
                     data-error={wrong('is_kleinunternehmer') ? 'true' : undefined}>
                  {[[true, 'w1s_tax_yes'], [false, 'w1s_tax_no']].map(([v, k]) => (
                    <label key={k}
                           className={`flex items-center gap-2 rounded-[10px] border px-3 py-2.5 cursor-pointer text-sm ${
                             klein === v ? 'border-teal bg-teal/[0.06] text-ink font-semibold' : 'border-sm-border text-ink-soft'}`}>
                      <input type="radio" name="onboarding-klein" checked={klein === v} onChange={() => { forget('is_kleinunternehmer'); setKlein(v); }}
                             className="accent-teal" data-testid={`onboarding-klein-${v ? 'yes' : 'no'}`} />
                      {t(k)}
                    </label>
                  ))}
                </div>
                {err('is_kleinunternehmer')}
                <p className="text-[12px] text-ink-muted leading-relaxed">{t('w1s_tax_note')}</p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-sm font-medium text-ink mb-1.5" htmlFor="ob-vat_id">{t('w1s_vat_id')}</label>
                    <input {...fld('vat_id')} value={tax.vat_id} onChange={setTaxField('vat_id')} autoComplete="off"
                           placeholder={country === 'DE' ? 'DE123456789' : 'ATU12345678'}
                           className="sm-input font-mono text-sm" data-testid="onboarding-vat-id" />
                    {err('vat_id')}
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-ink mb-1.5" htmlFor="ob-tax_number">{t('w1s_tax_number')}</label>
                    <input {...fld('tax_number')} autoComplete="off" value={tax.tax_number} onChange={setTaxField('tax_number')}
                           placeholder={country === 'DE' ? '12/345/67890' : '12 345/6789'}
                           className="sm-input font-mono text-sm" data-testid="onboarding-tax-number" />
                  </div>
                  <div className="sm:col-span-2">
                    <label className="block text-sm font-medium text-ink mb-1.5" htmlFor="ob-bank_iban">{t('w1s_iban')}</label>
                    <input {...fld('bank_iban')} value={tax.bank_iban} onChange={setTaxField('bank_iban')}
                           placeholder={de ? 'DE89 3704 0044 0532 0130 00' : 'AT61 1904 3002 3457 3201'} autoComplete="off"
                           className="sm-input font-mono text-sm" data-testid="onboarding-iban" />
                    {err('bank_iban') || (
                      <p className="text-[12px] mt-1 text-ink-muted" data-testid="onboarding-iban-hint">{t('w1s_iban_hint')}</p>
                    )}
                  </div>
                </div>
              </fieldset>

              <div className="rounded-[12px] bg-cream-soft border border-sm-border p-3 space-y-2"
                   data-testid="onboarding-why">
                <p className="flex items-start gap-2 text-[12px] text-ink-soft leading-relaxed">
                  <FileText size={14} className="text-teal flex-none mt-px" />
                  <span>{t('onboarding_why_address_short')}</span>
                </p>
                {/* The IBAN above is optional: a wall it must not become, and
                    it is not needed until the first invoice. */}
                <p className="flex items-start gap-2 text-[12px] text-ink-soft leading-relaxed"
                   data-testid="onboarding-bank-note">
                  <Landmark size={14} className="text-teal flex-none mt-px" />
                  <span>{t('w1s_tax_later')}</span>
                </p>
              </div>
            </>
          )}

          {/* ── STEP 4 — documents ─────────────────────────────────── */}
          {step === 4 && (
            <>
              <h2 className="font-headings font-bold text-ink text-lg">{t('onboarding_docs_title')}</h2>
              <p className="text-ink-muted text-sm">{t('onboarding_docs_subtitle')}</p>
              {waitingTrades.length > 0 && (
                <div className="rounded-[12px] border border-[#f0d9a8] bg-[#fdf8ef] p-3 text-[13px] text-ink"
                     role="status" data-testid="onboarding-trade-waiting">
                  <b>{t('w2h_wait_title')}</b>
                  <p className="mt-1 text-ink-soft">{t('w2h_wait_text', { trades: waitingTrades.map((x) => t(`trade_${x.key}`)).join(', ') })}</p>
                </div>
              )}

              <DocUploader
                kind="licence"
                label={t('onboarding_licence_label')}
                help={t('onboarding_licence_help')}
                fileId={form.licence_file_id} filename={form.licence_filename}
                uploading={uploading.licence}
                onUpload={(f) => uploadDoc('licence', f)}
                onRemove={() => { set('licence_file_id', ''); set('licence_filename', ''); }}
                t={t}
              />

              {/* Separate from the licence on purpose: the Gewerbeschein says
                  the business may trade, the Meisterbrief says the person is
                  qualified to. For a regulated trade they are not
                  interchangeable, and one filed as the other is a claim
                  nobody checked. */}
              <DocUploader
                kind="meister"
                icon={Award}
                label={t('onboarding_meister_label') + ' (' + t('btn_optional') + ')'}
                help={t('onboarding_meister_help')}
                fileId={form.meister_file_id} filename={form.meister_filename}
                uploading={uploading.meister}
                onUpload={(f) => uploadDoc('meister', f)}
                onRemove={() => { set('meister_file_id', ''); set('meister_filename', ''); }}
                t={t}
              />

              <DocUploader
                kind="insurance"
                label={t('onboarding_insurance_label') + ' (' + t('btn_optional') + ')'}
                help={t('onboarding_insurance_help')}
                fileId={form.insurance_file_id} filename={form.insurance_filename}
                uploading={uploading.insurance}
                onUpload={(f) => uploadDoc('insurance', f)}
                onRemove={() => { set('insurance_file_id', ''); set('insurance_filename', ''); }}
                t={t}
              />

              {/* What happens next, said before the button rather than after
                  it. A pro who uploads a licence and lands on a dashboard with
                  no badge should already know why. */}
              <div className="rounded-[12px] border-[1.5px] border-teal/30 bg-teal/[0.06] p-3
                              flex items-start gap-2.5" data-testid="onboarding-review-note">
                <ShieldCheck size={17} className="text-teal flex-none mt-px" />
                <div>
                  <p className="font-bold text-[12.5px] text-ink">{t('onboarding_review_title')}</p>
                  <p className="text-[12px] text-ink-soft leading-relaxed mt-0.5">
                    {t('onboarding_review_body')}
                  </p>
                </div>
              </div>
            </>
          )}

          {preFailed && (
            <div className="flex flex-wrap items-center gap-2 text-red-warn bg-red-50 rounded-[14px] p-3 text-sm"
                 role="alert" data-testid="onboarding-prefill-failed">
              <AlertCircle size={16} /> {t('w2h_prefill_failed')}
              <button type="button" className="underline font-semibold" onClick={() => setPreTry((n) => n + 1)}>{t('ui_retry')}</button>
            </div>
          )}

          {error && (
            <div className="flex items-start gap-2 text-red-warn bg-red-50 rounded-[14px] p-3 text-sm" role="alert"
                 data-testid="onboarding-error">
              <AlertCircle size={16} className="shrink-0 mt-0.5" /> <span className="min-w-0">{error}</span>
            </div>
          )}

          {Object.values(open).some(([k]) => k === 'w2h_prefill_open') && (
            <p className="text-[12px] font-semibold text-[#8a5a10]" data-testid="onboarding-prefill-open">{t('w2h_prefill_open')}</p>
          )}

          <div className="flex items-center justify-between pt-2 border-t border-sm-border">
            <button
              type="button" onClick={back}
              disabled={step === 0}
              className="btn-ghost disabled:opacity-30 disabled:cursor-not-allowed"
              data-testid="onboarding-back"
            >
              <ChevronLeft size={14} /> {t('btn_back')}
            </button>

            {step < lastStep ? (
              <button
                type="button" onClick={next}
                className="btn-primary"
                data-testid="onboarding-next"
              >
                {t('btn_continue')} <ChevronRight size={14} />
              </button>
            ) : (
              <button
                onClick={submit}
                disabled={submitting || Object.values(uploading).some(Boolean)}
                className="btn-primary"
                data-testid="onboarding-finish"
              >
                {submitting ? <Loader2 size={14} className="animate-spin" /> : <CheckCircle2 size={14} />}
                {t('onboarding_finish_btn')}
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

/* Under a field the invite pre-filled: confirm it as it is, or change it. */
function PrefillNote({ t, k, edited, ok, onOk }) {
  if (edited) {
    return <p className="text-[12px] text-ink-muted mt-1" data-testid={`prefill-${k}-edited`}>{t('w2h_prefill_edited')}</p>;
  }
  return (
    <label className={`flex items-center gap-1.5 mt-1 min-h-[44px] text-[13px] font-semibold
                       ${ok ? 'text-teal' : 'text-[#8a5a10]'}`} data-testid={`prefill-${k}`}>
      <input type="checkbox" checked={ok} onChange={(e) => onOk(e.target.checked)}
             data-testid={`prefill-${k}-ok`} />
      {ok ? t('w2h_prefill_confirmed') : t('w2h_prefill_confirm')}
    </label>
  );
}

// ──────────────────────────────────────────────
// Document uploader sub-component
// ──────────────────────────────────────────────
function DocUploader({ kind, label, help, fileId, filename, uploading, onUpload,
                      onRemove, icon: Icon = FileText, t }) {
  return (
    <div data-testid={`onboarding-doc-${kind}`}>
      <label className="flex items-center gap-1.5 text-sm font-medium text-ink mb-1.5">
        <Icon size={14} className="text-teal" /> {label}
      </label>
      <p className="text-[12px] text-ink-muted mb-2 leading-relaxed">{help}</p>
      {fileId ? (
        <div className="flex items-center gap-2 p-3 bg-teal/5 border border-teal/30 rounded-[12px]">
          <Icon size={18} className="text-teal" />
          <span className="text-sm text-ink flex-1 truncate">{filename || t('onboarding_doc_uploaded')}</span>
          <span className="inline-flex items-center gap-1 text-[12px] font-semibold text-teal uppercase tracking-wide">
            <CheckCircle2 size={11} /> {t('onboarding_doc_uploaded')}
          </span>
          <button onClick={onRemove} type="button" className="tap-44 text-[13px] text-red-warn hover:opacity-70" data-testid={`onboarding-doc-${kind}-remove`}>
            {t('btn_remove')}
          </button>
        </div>
      ) : (
        <label className={`flex items-center justify-center gap-2 p-4 border-2 border-dashed border-sm-border rounded-[14px] cursor-pointer hover:bg-cream-soft transition-colors ${uploading ? 'opacity-50' : ''}`}>
          {uploading ? <Loader2 size={18} className="text-teal animate-spin" /> : <Upload size={18} className="text-teal" />}
          <span className="text-sm text-ink">{uploading ? t('onboarding_uploading') : t('ops_choose_file')}</span>
          <input
            type="file"
            accept="application/pdf,image/*"
            className="hidden"
            disabled={uploading}
            onChange={(e) => e.target.files?.[0] && onUpload(e.target.files[0])}
            data-testid={`onboarding-doc-${kind}-input`}
          />
        </label>
      )}
    </div>
  );
}
