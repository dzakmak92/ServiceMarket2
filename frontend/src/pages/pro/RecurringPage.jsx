import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import api, { formatError } from '../../api/client';
import { useLang } from '../../contexts/LangContext';
import { dateLocale, dayKey } from '../../utils/schedule';
import { fmtEur } from '../../utils/money';
import NumberField from '../../components/NumberField';
import {
  Loader2, Plus, X, Repeat, CalendarPlus, AlertCircle, ChevronDown, ChevronUp,
} from 'lucide-react';

/* yearly and every_n_months: migration 084 (E25) — a Thermenwartung or a
   Kaminkehrung comes back once a year. */
const CADENCES = ['weekly', 'fortnightly', 'monthly', 'quarterly', 'every_n_months', 'yearly',
  'seasonal', 'on_demand'];
const EVERY_N = 'every_n_months';
const NEEDS_WEEKDAY = new Set(['weekly', 'fortnightly']);
// The API generates nothing for these: they are triggered by conditions, not
// by a calendar, so the UI says so instead of offering a dead button.
const NO_SCHEDULE = new Set(['seasonal', 'on_demand']);

/* Monday-first short weekday names in the interface language. These were
   hardcoded German — 'Mo', 'Di', 'Mi' … — and read the same to an English,
   Turkish or Spanish pro. Index 0 is Monday because that is the backend's
   convention (Python's `weekday()`), and 2026-01-05 is a Monday, so the
   offset arithmetic below lands on the right day. */
const weekdayNames = (locale) => {
  const fmt = new Intl.DateTimeFormat(locale, { weekday: 'short' });
  return Array.from({ length: 7 }, (_, i) => fmt.format(new Date(2026, 0, 5 + i)));
};

const EMPTY = {
  customer_id: '', title: '', cadence: 'fortnightly', weekday: 2,
  price_per_visit: '', billing: 'per_visit',
  starts_on: dayKey(new Date()), ends_on: '',
  visit_time: '08:00', visit_minutes: 60, interval_months: 6,
};

// Visit lengths offered in the form; the calendar snaps to quarter hours.
const DURATIONS = [30, 45, 60, 90, 120, 180, 240];

export default function RecurringPage() {
  const { t, lang } = useLang();
  const locale = dateLocale(lang);
  const WEEKDAYS = useMemo(() => weekdayNames(locale), [locale]);
  const [contracts, setContracts] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState(EMPTY);
  const [saving, setSaving] = useState(false);
  const [busyId, setBusyId] = useState(null);
  const [expanded, setExpanded] = useState(null);
  const [visits, setVisits] = useState({});
  const [notice, setNotice] = useState('');
  /* "Wartungsvertrag anlegen" on an accepted quote (E25) opens this page with
     ?from_quote=…: the server suggests the contract, the pro checks it. */
  const [params] = useSearchParams();
  const fromQuote = params.get('from_quote');
  const [suggestion, setSuggestion] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [{ data: c }, { data: cu }] = await Promise.all([
        api.get('/api/recurring'),
        api.get('/api/customers', { params: { limit: 200 } }).catch(() => ({ data: { customers: [] } })),
      ]);
      setContracts(c.contracts || []);
      setCustomers(cu.customers || []);
    } catch (e) {
      setError(formatError(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  useEffect(() => {
    if (!fromQuote) return undefined;
    let live = true;
    api.get('/api/recurring/suggest', { params: { quote_id: fromQuote } })
      .then(({ data }) => {
        if (!live) return;
        const s = (data.suggestions || [])[0];
        if (!s) { setNotice(t('recurring_no_suggestion')); return; }
        setSuggestion(s);
        setForm({
          ...EMPTY,
          customer_id: s.customer_id || '',
          title: s.title || '',
          cadence: s.cadence,
          weekday: s.weekday ?? EMPTY.weekday,
          interval_months: s.interval_months || EMPTY.interval_months,
          price_per_visit: s.price_per_visit ?? '',
          billing: s.billing || 'per_visit',
          starts_on: s.starts_on || EMPTY.starts_on,
          ends_on: s.ends_on || '',
        });
        setShowForm(true);
      })
      .catch((e) => { if (live) setError(formatError(e)); });
    return () => { live = false; };
  }, [fromQuote, t]);

  const cadenceLabel = (c) => (c.cadence === EVERY_N && c.interval_months
    ? t('cadence_every_n', { n: c.interval_months }) : (t(`cadence_${c.cadence}`) || c.cadence));

  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  const submit = async (e) => {
    e.preventDefault();
    if (!form.customer_id || !form.title.trim()) return;
    setSaving(true);
    setError('');
    try {
      const body = {
        customer_id: form.customer_id,
        title: form.title.trim(),
        cadence: form.cadence,
        billing: form.billing,
        starts_on: form.starts_on,
        visit_time: form.visit_time || '08:00',
        visit_minutes: Number(form.visit_minutes) || 60,
      };
      if (NEEDS_WEEKDAY.has(form.cadence)) body.weekday = Number(form.weekday);
      if (form.cadence === EVERY_N) body.interval_months = Number(form.interval_months) || 1;
      if (form.price_per_visit !== '') body.price_per_visit = Number(form.price_per_visit);
      if (form.ends_on) body.ends_on = form.ends_on;
      const { data } = await api.post('/api/recurring', body);
      /* The server lays out the next 90 days of visits as soon as the
         contract exists; say how many, so the pro knows where to look. */
      if (data?.schedule?.created) setNotice(t('visits_created', { n: data.schedule.created }));
      setForm(EMPTY);
      setSuggestion(null);
      setShowForm(false);
      await load();
    } catch (e2) {
      setError(formatError(e2));
    } finally {
      setSaving(false);
    }
  };

  const generate = async (id) => {
    setBusyId(id);
    setNotice('');
    setError('');
    try {
      const { data } = await api.post(`/api/recurring/${id}/generate`, null, { params: { days: 90 } });
      // created and skipped are reported separately so a repeat press reads
      // as "already done" rather than as a failure.
      /* The key is '{n} visits created'. Concatenating the count in front of
         it left the placeholder in the sentence, so the banner read
         "7 {n} Termine angelegt". `t` substitutes — let it. */
      setNotice(data.created
        ? t('visits_created', { n: data.created })
        : t('visits_already_current'));
      await load();
      if (expanded === id) await openVisits(id, true);
    } catch (e) {
      setError(formatError(e));
    } finally {
      setBusyId(null);
    }
  };

  const openVisits = async (id, force = false) => {
    if (expanded === id && !force) { setExpanded(null); return; }
    setExpanded(id);
    try {
      const { data } = await api.get(`/api/recurring/${id}/visits`, { params: { upcoming: true } });
      setVisits((v) => ({ ...v, [id]: data.visits || [] }));
    } catch {
      setVisits((v) => ({ ...v, [id]: [] }));
    }
  };

  return (
    <div className="min-h-screen bg-cream pb-24">
      <div className="max-w-4xl mx-auto px-4 pt-6">
        <div className="flex items-center justify-between gap-3 mb-4">
          <div>
            <h1 className="font-headings font-bold text-ink text-2xl">
              {t('recurring') || 'Wartungsverträge'}
            </h1>
            <p className="text-sm text-ink-muted">
              {contracts.length} {t('contracts') || 'Verträge'}
            </p>
          </div>
          <button type="button" onClick={() => setShowForm((s) => !s)}
                  className="btn-primary flex items-center gap-2" data-testid="contract-new-btn">
            {showForm ? <X size={16} /> : <Plus size={16} />}
            {showForm ? (t('cancel') || 'Abbrechen') : (t('new_contract') || 'Neuer Vertrag')}
          </button>
        </div>

        {notice && <div className="card mb-3 text-sm text-ink" data-testid="contract-notice">{notice}</div>}
        {error && (
          <div className="card mb-3 flex items-start gap-2 text-sm text-red-warn" data-testid="contract-error">
            <AlertCircle size={16} className="mt-0.5 shrink-0" /><span>{error}</span>
          </div>
        )}

        {showForm && (
          <form onSubmit={submit} className="card-lg mb-4 space-y-3" data-testid="contract-form">
            {suggestion && (
              <div className="rounded-xl bg-teal/[.06] border border-teal/30 p-3 text-xs text-ink space-y-1"
                   data-testid="contract-suggestion">
                <p className="font-bold">{t('recurring_from_quote')}</p>
                {suggestion.basis_de && <p>{t('recurring_basis', { v: suggestion.basis_de })}</p>}
                {suggestion.price_contract != null && suggestion.price_single != null && (
                  <p data-testid="contract-discount">
                    {t('recurring_contract_price', {
                      contract: fmtEur(suggestion.price_contract),
                      single: fmtEur(suggestion.price_single),
                    })}
                  </p>
                )}
                {suggestion.season?.total != null && (
                  <p data-testid="contract-season">
                    {t('recurring_season', {
                      visits: suggestion.season.visits,
                      price: fmtEur(suggestion.price_per_visit),
                      total: fmtEur(suggestion.season.total),
                      months: suggestion.season.months,
                      monthly: fmtEur(suggestion.season.monthly),
                    })}
                  </p>
                )}
                {suggestion.season?.example_de && (
                  <p className="text-ink-muted">{suggestion.season.example_de}</p>
                )}
                {(suggestion.follow_ups || []).length > 0 && (
                  <p>{t('recurring_follow_ups', {
                    v: suggestion.follow_ups.map((f) => f.label_de).join(', ') })}</p>
                )}
              </div>
            )}
            <select className="input w-full" required value={form.customer_id}
                    onChange={(e) => set('customer_id', e.target.value)} data-testid="contract-customer">
              <option value="">{t('select_customer') || 'Kunde wählen…'} *</option>
              {customers.map((c) => (
                <option key={c.id} value={c.id}>{c.company_name || c.name}</option>
              ))}
            </select>

            <input className="input w-full" required value={form.title}
                   onChange={(e) => set('title', e.target.value)}
                   placeholder={`${t('contract_title') || 'Bezeichnung'} *`} />

            <div className="grid grid-cols-2 gap-3">
              <select className="input" value={form.cadence}
                      onChange={(e) => set('cadence', e.target.value)} data-testid="contract-cadence">
                {CADENCES.map((c) => <option key={c} value={c}>{t(`cadence_${c}`) || c}</option>)}
              </select>
              {NEEDS_WEEKDAY.has(form.cadence) ? (
                <select className="input" value={form.weekday}
                        onChange={(e) => set('weekday', e.target.value)}>
                  {WEEKDAYS.map((d, i) => <option key={d} value={i}>{d}</option>)}
                </select>
              ) : form.cadence === EVERY_N ? (
                <label className="text-xs text-ink-muted">
                  {t('recurring_interval_months')}
                  <input className="input w-full" type="number" min={1} max={60} step={1}
                         value={form.interval_months}
                         onChange={(e) => set('interval_months', e.target.value)}
                         data-testid="contract-interval" />
                </label>
              ) : <div />}
            </div>

            {NO_SCHEDULE.has(form.cadence) && (
              <p className="text-xs text-ink-muted">
                {t('cadence_no_schedule')
                  || 'Saisonal und auf Abruf erzeugen keine Termine automatisch — z. B. Winterdienst, der von Schnee abhängt und nicht vom Kalender.'}
              </p>
            )}

            <div className="grid grid-cols-2 gap-3">
              {/* A text field, not type="number": Chromium refuses the comma
                  keystroke, so a pro typing "82,50" produced 8250. */}
              <NumberField className="input" min={0} value={form.price_per_visit === '' ? null : Number(form.price_per_visit)}
                           onChange={(n) => set('price_per_visit', n == null ? '' : n)}
                           placeholder={t('price_per_visit_net')} />
              <select className="input" value={form.billing} onChange={(e) => set('billing', e.target.value)}>
                <option value="per_visit">{t('billing_per_visit') || 'pro Termin'}</option>
                <option value="monthly">{t('billing_monthly') || 'monatlich'}</option>
                <option value="quarterly">{t('billing_quarterly') || 'quartalsweise'}</option>
              </select>
            </div>

            {!NO_SCHEDULE.has(form.cadence) && (
              <div className="grid grid-cols-2 gap-3">
                <label className="text-xs text-ink-muted">
                  {t('recurring_visit_time')}
                  <input className="input w-full" type="time" step={900} value={form.visit_time}
                         onChange={(e) => set('visit_time', e.target.value)}
                         data-testid="contract-visit-time" />
                </label>
                <label className="text-xs text-ink-muted">
                  {t('recurring_visit_minutes')}
                  <select className="input w-full" value={form.visit_minutes}
                          onChange={(e) => set('visit_minutes', Number(e.target.value))}
                          data-testid="contract-visit-minutes">
                    {DURATIONS.map((m) => (
                      <option key={m} value={m}>{t('recurring_minutes_n', { n: m })}</option>
                    ))}
                  </select>
                </label>
              </div>
            )}

            <div className="grid grid-cols-2 gap-3">
              <label className="text-xs text-ink-muted">
                {t('starts_on') || 'Beginn'}
                <input className="input w-full" type="date" required value={form.starts_on}
                       onChange={(e) => set('starts_on', e.target.value)} />
              </label>
              <label className="text-xs text-ink-muted">
                {t('ends_on') || 'Ende (optional)'}
                <input className="input w-full" type="date" value={form.ends_on}
                       onChange={(e) => set('ends_on', e.target.value)} />
              </label>
            </div>

            {!NO_SCHEDULE.has(form.cadence) && (
              <p className="text-xs text-ink-muted">{t('recurring_auto_hint')}</p>
            )}

            <button type="submit" className="btn-primary w-full"
                    disabled={saving || !form.customer_id || !form.title.trim()}
                    data-testid="contract-save">
              {saving ? <Loader2 size={16} className="animate-spin mx-auto" />
                      : (t('create_contract') || 'Vertrag anlegen')}
            </button>
          </form>
        )}

        {loading ? (
          <div className="flex justify-center py-10"><Loader2 size={26} className="text-teal animate-spin" /></div>
        ) : contracts.length === 0 ? (
          <div className="card-lg text-center py-10" data-testid="contract-empty">
            <Repeat size={30} className="text-ink-muted mx-auto mb-2" />
            <p className="font-headings font-bold text-ink">{t('no_contracts_yet') || 'Noch keine Verträge'}</p>
            <p className="text-sm text-ink-muted mt-1">
              {t('recurring_pitch')
                || 'Wiederkehrende Wartung ist der wertvollste Auftragstyp — hier anlegen und Termine automatisch erzeugen.'}
            </p>
          </div>
        ) : (
          <div className="space-y-2" data-testid="contract-list">
            {contracts.map((c) => (
              <div key={c.id} className="card" data-testid="contract-row">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="font-headings font-bold text-ink truncate">{c.title}</div>
                    <div className="text-sm text-ink-muted truncate">
                      {[c.customer_name,
                        cadenceLabel(c),
                        NEEDS_WEEKDAY.has(c.cadence) && c.weekday != null ? WEEKDAYS[c.weekday] : null,
                        !NO_SCHEDULE.has(c.cadence) ? (c.visit_time || '08:00').slice(0, 5) : null,
                      ].filter(Boolean).join(' · ')}
                    </div>
                    <div className="text-xs text-ink-muted mt-1">
                      {c.visits_upcoming} {t('visits_upcoming') || 'anstehend'} · {c.visits_total} {t('visits_total') || 'gesamt'}
                      {!c.active && ` · ${t('inactive') || 'inaktiv'}`}
                    </div>
                  </div>
                  {c.price_per_visit != null && (
                    <div className="text-right shrink-0">
                      <div className="font-headings font-bold text-ink">{fmtEur(c.price_per_visit)}</div>
                      <div className="text-[11px] text-ink-muted">{t('per_visit') || 'pro Termin'}</div>
                    </div>
                  )}
                </div>

                <div className="flex flex-wrap gap-2 mt-3">
                  {!NO_SCHEDULE.has(c.cadence) && c.active && (
                    <button className="btn-secondary text-sm flex items-center gap-1"
                            disabled={busyId === c.id} onClick={() => generate(c.id)}
                            data-testid="contract-generate">
                      <CalendarPlus size={14} />{t('generate_visits') || 'Termine erzeugen (90 Tage)'}
                    </button>
                  )}
                  <button className="btn-secondary text-sm flex items-center gap-1"
                          onClick={() => openVisits(c.id)} data-testid="contract-visits">
                    {expanded === c.id ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                    {t('show_visits') || 'Termine'}
                  </button>
                  {busyId === c.id && <Loader2 size={16} className="animate-spin text-teal self-center" />}
                </div>

                {expanded === c.id && (
                  <ul className="mt-3 border-t border-cream-dark pt-2 space-y-1" data-testid="contract-visit-list">
                    {(visits[c.id] || []).length === 0 ? (
                      <li className="text-sm text-ink-muted">
                        {NO_SCHEDULE.has(c.cadence)
                          ? (t('cadence_no_schedule_short') || 'Keine automatischen Termine.')
                          : (t('no_visits_yet') || 'Noch keine Termine erzeugt.')}
                      </li>
                    ) : visits[c.id].map((v) => (
                      <li key={v.id} className="flex justify-between text-sm">
                        <Link to={`/projects/${v.id}`} className="text-teal hover:underline">
                          {v.job_number || t('visit') || 'Termin'}
                        </Link>
                        <span className="text-ink-muted">
                          {new Date(v.visit_date).toLocaleDateString(locale, {
                            weekday: 'short', day: 'numeric', month: 'short' })}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
