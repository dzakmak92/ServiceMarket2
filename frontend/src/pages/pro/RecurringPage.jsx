import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import api, { formatError } from '../../api/client';
import { useLang } from '../../contexts/LangContext';
import PlanUsage from '../../components/plan/PlanUsage';
import { dateLocale, dayKey } from '../../utils/schedule';
import { fmtEur } from '../../utils/money';
import {
  Loader2, Plus, Repeat, Search, X,
} from 'lucide-react';
import LoadError from '../../components/LoadError';
import useBusy from '../../hooks/useBusy';
import useUnsavedGuard from '../../hooks/useUnsavedGuard';
import { showError } from '../../utils/showError';
import { Chips, GroupHead, Tag, Btn, LINE, useWide } from './arbeit/ui';
import {
  EVERY_N, NEEDS_WEEKDAY, NO_SCHEDULE, summarize, chipOf, groupContracts, chipCounts, figures,
  filterOf, yearValue, billingChanged, billingFromDefault, isPeriod,
} from './wartung/wartungLogic';
import { FigRow, dm, rhythmText, whenText } from './wartung/WartungUi';
import ContractForm from './wartung/ContractForm';
import { remindBody } from '../../components/pro/followupLogic';
import WartungDetail from './wartung/WartungDetail';
import WartungAkte, { aktTab } from './wartung/WartungAkte';

/**
 * Wartung — recurring maintenance contracts (design 14 and 15).
 *
 * Desktop (≥ 1024 px): four figures, the contracts on the left grouped by
 * what is due, the selected contract on the right. "Akte öffnen" turns the
 * page into the Wartung-Akte of that contract. Phone: the list; a row opens
 * the Akte in one column.
 *
 * The address carries the state: ?c=<contract> selects, &view=akte opens the
 * Akte (&tab=vertrag|besuche|rechnungen), ?f=paused|all picks the list tab,
 * and ?from_quote=<quote> (from an accepted quote) opens the new-contract
 * form pre-filled by GET /api/recurring/suggest.
 *
 * A contract's visits are ordinary jobs (GET /api/recurring/{id}/visits);
 * what is billed is read from the invoices of those jobs.
 */

/* Monday-first short weekday names in the interface language. Index 0 is
   Monday because that is the backend's convention (Python's `weekday()`),
   and 2026-01-05 is a Monday, so the offset arithmetic lands on the right
   day. */
const weekdayNames = (locale) => {
  const fmt = new Intl.DateTimeFormat(locale, { weekday: 'short' });
  return Array.from({ length: 7 }, (_, i) => fmt.format(new Date(2026, 0, 5 + i)));
};

const EMPTY = {
  customer_id: '', title: '', cadence: 'fortnightly', weekday: 2,
  price_per_visit: '', price_per_month: '', billing: 'per_visit', billing_from: '',
  starts_on: dayKey(new Date()), ends_on: '',
  visit_time: '08:00', visit_minutes: 60, interval_months: 6, notice_terms: '',
  remind_days: 14, remind_customer: false, remind_customer_days: 3,
};

/* The form's fields from a stored contract, for "Vertrag ändern". */
const formOf = (c) => ({
  ...EMPTY,
  customer_id: c.customer_id,
  title: c.title || '',
  cadence: c.cadence,
  weekday: c.weekday ?? EMPTY.weekday,
  interval_months: c.interval_months || EMPTY.interval_months,
  price_per_visit: c.price_per_visit ?? '',
  price_per_month: c.price_per_month ?? '',
  billing: c.billing || 'per_visit',
  starts_on: String(c.starts_on || '').slice(0, 10) || EMPTY.starts_on,
  ends_on: c.ends_on ? String(c.ends_on).slice(0, 10) : '',
  visit_time: c.visit_time ? String(c.visit_time).slice(0, 5) : EMPTY.visit_time,
  visit_minutes: c.visit_minutes || EMPTY.visit_minutes,
  notice_terms: c.notice_terms || '',
  remind_days: c.remind_days ?? EMPTY.remind_days,
  remind_customer: !!c.remind_customer,
  remind_customer_days: c.remind_customer_days ?? EMPTY.remind_customer_days,
});

export default function RecurringPage() {
  const { t, lang } = useLang();
  const locale = dateLocale(lang);
  const WEEKDAYS = useMemo(() => weekdayNames(locale), [locale]);
  const wide = useWide();
  const [contracts, setContracts] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [visits, setVisits] = useState({});          // contract id → all its visits
  const [invoices, setInvoices] = useState([]);      // invoices of the contracts' customers
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(null);      // the list could not be loaded
  const [error, setError] = useState('');          // why the form was not saved
  const had = useRef(false);
  const [formMode, setFormMode] = useState(null);    // null | 'new' | 'edit'
  const [form, setForm] = useState(EMPTY);
  const opened = useRef(EMPTY);                    // the form as it was opened
  const [saving, once] = useBusy();
  const [busyId, setBusyId] = useState(null);
  const [notice, setNotice] = useState('');
  const [search, setSearch] = useState('');
  /* "Wartungsvertrag anlegen" on an accepted quote (E25) opens this page with
     ?from_quote=…: the server suggests the contract, the pro checks it. */
  const [params, setParams] = useSearchParams();
  const fromQuote = params.get('from_quote');
  const selected = params.get('c');
  const akte = params.get('view') === 'akte' && !!selected;
  const tab = aktTab(params.get('tab'));
  const chip = filterOf(params.get('f'));
  const [suggestion, setSuggestion] = useState(null);
  const today = useMemo(() => new Date(), []);

  /* Visits of every contract and the invoices of their customers: what the
     rows, the figures and the Akte read. One request per contract and per
     customer; a business has a handful of contracts. */
  const loadExtras = useCallback(async (list) => {
    /* No right to see it is an answer; anything else is a failure, and a
       failure must not read as "no visits" or "nothing to bill". */
    const none = (e) => { if ([402, 403, 404].includes(e?.response?.status)) return []; throw e; };
    const [vs, inv] = await Promise.all([
      Promise.all(list.map((c) => api.get(`/api/recurring/${c.id}/visits`)
        .then((r) => r.data?.visits || []).catch(none).then((l) => [c.id, l]))),
      Promise.all([...new Set(list.map((c) => c.customer_id))].map((cid) => api.get('/api/invoices', { params: { customer_id: cid, limit: 200 } })
        .then((r) => r.data?.invoices || []).catch(none))),
    ]);
    setVisits(Object.fromEntries(vs));
    setInvoices(inv.flat());
  }, []);

  const load = useCallback(async () => {
    try {
      const [{ data: c }, { data: cu }] = await Promise.all([
        api.get('/api/recurring'),
        api.get('/api/customers', { params: { limit: 200 } }),
      ]);
      const list = c.contracts || [];
      setCustomers(cu.customers || []);
      await loadExtras(list);
      setContracts(list);
      had.current = true;
      setFailed(null);
    } catch (e) {
      if (had.current) showError(e); else setFailed(e);
    } finally {
      setLoading(false);
    }
  }, [loadExtras]);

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
        opened.current = {
          ...EMPTY,
          customer_id: s.customer_id || '',
          title: s.title || '',
          cadence: s.cadence,
          weekday: s.weekday ?? EMPTY.weekday,
          interval_months: s.interval_months || EMPTY.interval_months,
          price_per_visit: s.price_per_visit ?? '',
          // The suggestion is priced per visit; month or quarter is the pro's choice.
          billing: 'per_visit',
          starts_on: s.starts_on || EMPTY.starts_on,
          ends_on: s.ends_on || '',
        };
        setForm(opened.current);
        setFormMode('new');
      })
      .catch((e) => { if (live) showError(e); });
    return () => { live = false; };
  }, [fromQuote, t]);

  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  const setParam = useCallback((next, replace = false) => {
    setParams((p) => {
      const n = new URLSearchParams(p);
      Object.entries(next).forEach(([k, v]) => { if (v == null || v === '') n.delete(k); else n.set(k, v); });
      return n;
    }, { replace });
  }, [setParams]);

  const dirty = !!formMode && Object.keys(form).some((k) => String(form[k] ?? '') !== String(opened.current[k] ?? ''));
  const leave = useUnsavedGuard(dirty);
  const mayDrop = () => !dirty || window.confirm(t('sh_discard'));
  const openForm = (mode, f) => { opened.current = f; setForm(f); setSuggestion(null); setFormMode(mode); setNotice(''); setError(''); };
  const openNew = () => openForm('new', EMPTY);
  const closeForm = () => {
    if (!mayDrop()) return;
    setError('');
     setFormMode(null); setSuggestion(null); if (fromQuote) setParam({ from_quote: null }, true); };

  const editing = formMode === 'edit' ? contracts.find((c) => c.id === selected) : null;
  const startEdit = (c) => openForm('edit', formOf(c));

  const submit = (e) => {
    e.preventDefault();
    if (!form.customer_id || !form.title.trim()) return;
    once(save);
  };
  const save = async () => {
    setError('');
    let created = null;
    try {
      const body = {
        title: form.title.trim(),
        cadence: form.cadence,
        billing: form.billing,
        starts_on: form.starts_on,
        visit_time: form.visit_time || '08:00',
        visit_minutes: Number(form.visit_minutes) || 60,
      };
      /* The monthly price goes with the day it counts from; unchanged, it
         is not sent, so saving the form never rewrites the history. */
      const held = formMode === 'edit' ? editing : null;
      if (held) Object.assign(body, remindBody(form, 'remind_days' in held));
      if (billingChanged(form, held)) {
        if (isPeriod(form.billing)) body.price_per_month = Number(form.price_per_month);
        body.billing_from = form.billing_from || billingFromDefault(form, held, new Date());
      }
      if (NEEDS_WEEKDAY.has(form.cadence)) body.weekday = Number(form.weekday);
      if (form.cadence === EVERY_N) body.interval_months = Number(form.interval_months) || 1;
      if (form.price_per_visit !== '') body.price_per_visit = Number(form.price_per_visit);
      if (form.ends_on) body.ends_on = form.ends_on;
      if (form.notice_terms.trim()) body.notice_terms = form.notice_terms.trim();
      /* Emptied while editing: send null so the server clears it (an
         open-ended contract again, no fixed price per visit). */
      if (formMode === 'edit' && editing) {
        if (!form.ends_on && editing.ends_on) body.ends_on = null;
        if (form.price_per_visit === '' && editing.price_per_visit != null) body.price_per_visit = null;
        if (!form.notice_terms.trim() && editing.notice_terms) body.notice_terms = null;
      }
      if (formMode === 'edit' && editing) {
        const { data } = await api.patch(`/api/recurring/${editing.id}`, body);
        const sc = data?.schedule;
        setNotice(sc && (sc.created || sc.removed || sc.retimed)
          ? t('rsw_saved_sync', { a: sc.created || 0, b: sc.removed || 0, c: sc.retimed || 0 })
          : t('rsw_saved'));
      } else {
        const { data } = await api.post('/api/recurring', { ...body, customer_id: form.customer_id });
        /* The server lays out the next 90 days of visits as soon as the
           contract exists; say how many, so the pro knows where to look. */
        if (data?.schedule?.created) setNotice(t('visits_created', { n: data.schedule.created }));
        created = data?.id || null;
      }
      leave();
      opened.current = EMPTY;
      setForm(EMPTY);
      setSuggestion(null);
      setFormMode(null);
      if (fromQuote) setParam({ from_quote: null }, true);
      await load();
      /* The new contract opens once it is in the list. */
      if (created) setParam({ c: created, f: null }, true);
    } catch (e2) {
      setError(formatError(e2));
      showError(e2);
    }
  };

  const [, step] = useBusy();
  const generate = (id) => step(async () => {
    setBusyId(id);
    setNotice('');
    try {
      const { data } = await api.post(`/api/recurring/${id}/generate`, null, { params: { days: 90 } });
      // created and skipped are reported separately so a repeat press reads
      // as "already done" rather than as a failure.
      setNotice(data.created
        ? t('visits_created', { n: data.created })
        : t('visits_already_current'));
      await load();
    } catch (e) {
      showError(e);
    } finally {
      setBusyId(null);
    }
  });

  /* Pause and resume: the API removes untouched future visits when a
     contract is paused and lays them out again when it resumes. */
  const setActive = (id, active) => step(async () => {
    setBusyId(id);
    setNotice('');
    try {
      await api.patch(`/api/recurring/${id}`, { active });
      setNotice(t(active ? 'rsw_resumed' : 'rsw_paused'));
      await load();
    } catch (e) {
      showError(e);
    } finally {
      setBusyId(null);
    }
  });

  const sums = useMemo(() => Object.fromEntries(contracts.map((c) => [c.id, summarize(c, visits[c.id], invoices, today)])),
    [contracts, visits, invoices, today]);
  const groups = useMemo(() => groupContracts(contracts, sums, today, chip, search), [contracts, sums, today, chip, search]);
  const counts = useMemo(() => chipCounts(contracts, sums, today), [contracts, sums, today]);
  const figs = useMemo(() => figures(contracts, sums, today), [contracts, sums, today]);
  const custOf = (id) => customers.find((x) => x.id === id) || null;
  const sel = contracts.find((c) => c.id === selected) || null;

  /* Desk: the right half is never empty — open the first row, as Anfragen
     and Aufträge do. */
  useEffect(() => {
    if (!wide || loading || akte || formMode) return;
    const rows = groups.flatMap((g) => g.rows);
    if (!rows.length || (selected && rows.some((r) => r.id === selected))) return;
    setParam({ c: rows[0].id }, true);
  }, [wide, loading, akte, formMode, groups, selected, setParam]);

  const hrefOf = (id, extra = '') => {
    const n = new URLSearchParams(params);
    n.set('c', id);
    n.delete('view'); n.delete('tab'); n.delete('from_quote');
    return `/recurring?${n}${extra}`;
  };
  const aktHref = (id) => hrefOf(id, '&view=akte');
  const listHref = (() => {
    const n = new URLSearchParams(params);
    n.delete('view'); n.delete('tab');
    if (!wide) n.delete('c');
    const s = n.toString();
    return `/recurring${s ? `?${s}` : ''}`;
  })();

  const monthName = today.toLocaleDateString(locale, { month: 'long' });
  const figItems = [
    { key: 'active', label: t('rsw_fig_active'), value: String(figs.active),
      sub: [figs.paused ? t('rsw_fig_paused', { n: figs.paused }) : null,
        figs.ending ? t('rsw_fig_ending', { n: figs.ending, d: dm(figs.endingFirst) }) : null].filter(Boolean).join(' · ') || null },
    { key: 'month', label: t('rsw_fig_month', { m: monthName }), value: String(figs.month.n),
      sub: t('rsw_fig_month_sub', { a: figs.month.billed, b: figs.month.open, c: figs.month.today }) },
    { key: 'worth', label: t('rsw_fig_worth'), value: fmtEur(figs.worth),
      sub: t('rsw_fig_worth_sub', { n: figs.worthVisits }) },
    { key: 'tobill', label: t('rsw_fig_tobill'), value: fmtEur(figs.toBillNet), tone: figs.toBillNet > 0 ? 'warn' : undefined,
      sub: figs.toBill.length === 1
        ? `${t('rsw_net_word')} · ${figs.toBill[0].c.title} · ${t('rsw_visit_n', { n: figs.toBill[0].v.n })}`
        : figs.toBill.length ? t('rsw_fig_tobill_n', { n: figs.toBill.length }) : t('rsw_fig_tobill_none') },
  ];

  const banners = (
    <>
      {notice && (
        <div className="mb-3 flex items-start gap-2 rounded-xl bg-paper px-4 py-3 text-[13.5px] text-ink"
             style={{ border: `1px solid ${LINE}` }} data-testid="contract-notice">
          <span className="flex-1">{notice}</span>
          <button type="button" onClick={() => setNotice('')} aria-label={t('close')} className="tap-44 text-ink-muted"><X size={16} /></button>
        </div>
      )}
    </>
  );

  const formEl = formMode && (
    <ContractForm t={t} mode={formMode} form={form} set={set} customers={customers} suggestion={suggestion}
                  saving={saving} onSubmit={submit} onCancel={closeForm} weekdays={WEEKDAYS}
                  contract={editing} error={error} />
  );

  const shell = (children) => (
    <div className="min-h-screen bg-cream pb-28 md:pb-12">
      <div className="px-4 md:px-6 xl:px-8 py-5 lg:py-6 max-w-[1500px] mx-auto">{children}</div>
    </div>
  );

  if (loading) {
    return shell(<div className="flex justify-center py-16"><Loader2 size={26} className="text-teal animate-spin" /></div>);
  }

  /* ── the Akte of one contract (desk and phone) ── */
  if (akte && sel) {
    return shell(
      <>
        {banners}
        <WartungAkte c={sel} s={sums[sel.id]} cust={custOf(sel.customer_id)} t={t} today={today} locale={locale}
                     weekdays={WEEKDAYS} backHref={listHref} tab={tab}
                     onTab={(k) => setParam({ tab: k === 'besuche' ? null : k }, true)}
                     busy={busyId === sel.id} onGenerate={() => generate(sel.id)}
                     onEdit={() => startEdit(sel)} onActive={(v) => setActive(sel.id, v)} onChanged={load}
                     form={formMode === 'edit' ? formEl : null} />
      </>,
    );
  }

  const list = (
    <section className={`bg-paper overflow-hidden min-w-0 flex flex-col ${wide ? 'h-full' : 'rounded-xl'}`}
             style={wide ? undefined : { border: `1px solid ${LINE}` }} data-testid="contract-list">
      <div className="p-3.5 grid gap-2.5">
        <label className="flex items-center gap-2 h-11 px-3 rounded-[10px]" style={{ border: '1px solid #9c8866' }}>
          <Search size={16} className="text-ink-muted shrink-0" aria-hidden="true" />
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder={t('rsw_search')}
                 className="flex-1 min-w-0 bg-transparent outline-none text-[14px]" data-testid="contract-search" />
        </label>
        <Chips value={chip} onChange={(k) => setParam({ f: k === 'active' ? null : k, c: wide ? null : selected }, true)} testid="contract-chip" options={[
          { key: 'active', label: t('ar_chip_active'), count: counts.active },
          { key: 'paused', label: t('rsw_chip_paused_tab'), count: counts.paused },
          { key: 'all', label: t('ar_chip_all'), count: counts.all },
        ]} />
      </div>
      {failed ? (
        <div className="px-3.5 pb-3.5" data-testid="contract-failed">
          <LoadError error={failed} onRetry={() => { setLoading(true); load(); }} />
        </div>
      ) : contracts.length === 0 ? (
        <div className="px-5 py-10 text-center" data-testid="contract-empty">
          <Repeat size={28} className="text-ink-muted mx-auto mb-2" aria-hidden="true" />
          <p className="font-headings font-bold text-ink">{t('no_contracts_yet') || 'Noch keine Verträge'}</p>
          <p className="text-[13px] text-ink-muted mt-1">{t('recurring_pitch')}</p>
        </div>
      ) : groups.length === 0 ? (
        <p className="px-5 py-10 text-center text-[13.5px] text-ink-muted" data-testid={`contract-empty-${chip}`}>
          {search ? t('ar_empty_search') : t(chip === 'paused' ? 'rsw_empty_paused' : 'rsw_empty_active')}
        </p>
      ) : groups.map((g) => (
        <div key={g.key} data-testid={`contract-group-${g.key}`}>
          <GroupHead label={t(`rsw_g_${g.key}`)} right={g.rows.length} />
          {g.rows.map((c) => (
            <Row key={c.id} c={c} s={sums[c.id]} t={t} today={today} locale={locale} weekdays={WEEKDAYS}
                 sel={wide && selected === c.id && !formMode} to={wide ? hrefOf(c.id) : aktHref(c.id)}
                 onClick={(e) => {
                   if (!formMode) return;
                   if (!mayDrop()) { e.preventDefault(); return; }
                   setFormMode(null);
                 }} />
          ))}
        </div>
      ))}
      {contracts.length > 0 && (
        <p className="mt-auto px-4 py-3 text-[12px] text-ink-muted" style={{ borderTop: `1px solid ${LINE}` }}>{t('rsw_foot')}</p>
      )}
    </section>
  );

  return shell(
    <>
      <div className="flex items-end gap-x-4 gap-y-2 mb-4 flex-wrap">
        <h1 className="font-headings font-bold text-[28px] lg:text-[32px] leading-tight text-ink" data-testid="contract-page-title">
          {t('side_maintenance')}
        </h1>
        <p className="text-[14px] text-ink-muted pb-1 hidden md:block">{t('rsw_intro')}</p>
        <div className="ml-auto flex items-center gap-2.5 flex-wrap">
          <PlanUsage section="wartung" />
          <Btn primary type="button" onClick={() => (formMode === 'new' ? closeForm() : openNew())}
               data-testid="contract-new-btn">
            {formMode === 'new' ? <X size={17} aria-hidden="true" /> : <Plus size={17} aria-hidden="true" />}
            {formMode === 'new' ? t('cancel') : t('rsw_new')}
          </Btn>
        </div>
      </div>
      {banners}
      {contracts.length > 0 && (
        wide ? <div className="mb-3.5"><FigRow items={figItems} testid="contract-figs" /></div> : (
          <p className="mb-3 text-[13px] text-ink-muted" data-testid="contract-count">
            {t('rsw_phone_count', { n: figs.active, v: fmtEur(figs.toBillNet) })}
            <br />
            {`${t('rsw_fig_month', { m: monthName })}: ${figs.month.n}`}
            <br />
            {`${t('rsw_fig_worth')}: ${fmtEur(figs.worth)} ${t('rsw_fig_worth_sub', { n: figs.worthVisits })}`}
          </p>
        )
      )}
      {wide ? (
        <div className="grid grid-cols-[minmax(340px,400px)_minmax(0,1fr)] bg-paper rounded-xl overflow-hidden items-stretch min-h-[560px]"
             style={{ border: `1px solid ${LINE}` }}>
          <div className="min-w-0 flex" style={{ borderRight: `1px solid ${LINE}` }}>
            <div className="flex-1 min-w-0">{list}</div>
          </div>
          <div className="min-w-0">
            {formMode ? <div className="p-5 xl:p-6">{formEl}</div>
              : sel ? (
                <WartungDetail key={sel.id} c={sel} s={sums[sel.id]} cust={custOf(sel.customer_id)} t={t} today={today}
                               locale={locale} weekdays={WEEKDAYS} aktHref={aktHref(sel.id)} busy={busyId === sel.id}
                               onGenerate={() => generate(sel.id)} onEdit={() => startEdit(sel)}
                               onActive={(v) => setActive(sel.id, v)} />
              ) : (
                <div className="p-10 text-center text-ink-muted" data-testid="contract-none">
                  <Repeat size={28} className="mx-auto mb-2 opacity-60" aria-hidden="true" />
                  <p className="text-[13.5px]">{t(contracts.length ? 'rsw_pick' : 'rsw_pick_empty')}</p>
                </div>
              )}
          </div>
        </div>
      ) : (
        <div className="grid gap-4">
          {formEl}
          {list}
        </div>
      )}
    </>,
  );
}

/* ── one contract row ──────────────────────────────────────────────── */

function Row({ c, s, t, today, locale, weekdays, sel, to, onClick }) {
  const chip = chipOf(c, s);
  const yv = yearValue(c);
  const amount = yv != null ? fmtEur(yv)
    : c.price_per_visit != null && !isPeriod(c.billing) ? t('rsw_per_call', { v: fmtEur(c.price_per_visit) }) : '—';
  const v = s.next;
  const right = !c.active ? t('rsw_state_paused')
    : NO_SCHEDULE.has(c.cadence) ? t(`cadence_${c.cadence}`)
      : v ? whenText(v, c, t, today, locale) : s.ended ? t('rsw_chip_ended') : t('rsw_no_next');
  const hot = !!(s.current || s.toBill.length);
  return (
    <Link to={to} onClick={onClick} data-testid="contract-row" data-id={c.id} aria-current={sel || undefined}
          className={`grid grid-cols-[minmax(0,1fr)_auto] gap-x-3 gap-y-1 px-4 py-3 transition-colors duration-ui ${
            sel ? 'bg-[#d9e7eb]' : 'hover:bg-[#fcf6ea]'}`}
          style={{ borderBottom: `1px solid ${LINE}`, boxShadow: sel ? 'inset 3px 0 0 #2d6a7f' : undefined }}>
      <span className="flex items-start gap-2 min-w-0">
        <b className="text-[15px] font-semibold text-ink leading-5 min-w-0 line-clamp-2">{c.title}</b>
        <Tag tone={chip.tone} className="shrink-0 max-w-[120px]" testid="contract-row-chip">
          {t(chip.key, chip.d ? { d: dm(chip.d) } : undefined)}
        </Tag>
      </span>
      <span className="text-[15px] font-semibold tabular-nums text-ink whitespace-nowrap text-right">{amount}</span>
      <small className="text-[13px] text-ink-muted truncate min-w-0">
        {[c.customer_name, rhythmText(c, t, weekdays, { time: false })].filter(Boolean).join(' · ')}
      </small>
      <small className={`text-[12.5px] text-right whitespace-nowrap ${hot ? 'text-[#8a5a10] font-semibold' : s.endsSoon || s.ended ? 'text-[#ab3c4a]' : 'text-ink-muted'}`}
             data-testid="contract-row-next">
        {right}
      </small>
    </Link>
  );
}
