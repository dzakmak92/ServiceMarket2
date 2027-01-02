import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate, useNavigationType, useSearchParams } from 'react-router-dom';
import SkeletonList from '../../components/motion/SkeletonList';
import api from '../../api/client';
import { useLang } from '../../contexts/LangContext';
import { useProCountry } from '../../components/pro/CustomerTaxFields';
import { Plus, Search, X, AlertCircle, User, Download, Upload } from 'lucide-react';
import LoadError from '../../components/LoadError';
import useBusy from '../../hooks/useBusy';
import useScrollBack from '../../hooks/useScrollBack';
import useUnsavedGuard from '../../hooks/useUnsavedGuard';
import { showError, focusFirstError } from '../../utils/showError';
import { fmtEur } from '../../utils/money';
import { useWide, Btn, FigGrid } from './arbeit/ui';
import { downloadFile } from '../../utils/downloadFile';
import CustomerImport from './kunden/CustomerImport';
import useIsBoss from '../../hooks/useIsBoss';
import { Dialog } from './kunden/ui';
import CustomerForm from './kunden/CustomerForm';
import PhoneList from './kunden/PhoneList';
import KundenDesk from './kunden/KundenDesk';
import {
  firstLetter, byName, plzOptions, tabOf, inTab, tabCounts, figOf, headline, TABS,
} from './kunden/kundenLogic';

const EMPTY = {
  type: 'private', name: '', company_name: '', contact_person: '',
  email: '', phone: '', address: '', postal_code: '', city: '',
  vat_id: '', notes: '', country: '', is_bauleister: false,
};

/* The API answers 200 rows at most; a business with more customers gets
   them in pages. The old screen asked for 100 and showed only those. */
const SEL = 'sm:kunden:sel';
const PAGE = 200;
const MAX_PAGES = 25;

/**
 * Customer CRM.
 *
 * The backend has owned customers since the re-spine; this is the first screen
 * for them. Search is server-side because a tradesperson with a few hundred
 * customers searches by half-remembered fragments, and the repository already
 * matches across name, company, email, phone and city.
 *
 * Desk (≥ 1024 px): the figures, a table with money and the next step per
 * customer, and the selected customer's preview (kunden/KundenDesk). Phone:
 * the card list with the A–Z rail as before (kunden/PhoneList). Money per
 * customer comes from GET /api/customers/figures.
 */
export default function CustomersPage() {
  const boss = useIsBoss();
  const { t, lang } = useLang();
  const proCountry = useProCountry();
  const wide = useWide();
  // Possible duplicates the server found for the form just sent.
  const [dupes, setDupes] = useState(null);
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  /* `?q=` lets the search field on the home screen land here already filtered,
     and search, postcode and tab are in the address, so back and reload keep
     them. */
  const [urlParams, setUrlParams] = useSearchParams();
  const [q, setQ] = useState(() => urlParams.get('q') || '');
  const tab = tabOf(urlParams.get('tab'));
  const [typeFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(null);        // the error of the last load
  const [figsFailed, setFigsFailed] = useState(null);
  const [error, setError] = useState('');
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState(EMPTY);
  const [saving, once] = useBusy();
  const [notice, setNotice] = useState('');
  const [figs, setFigs] = useState({ customers: {}, counts: null, year: new Date().getFullYear() });
  const nav = useNavigationType();
  const [selected, pick] = useState(() => (nav === 'POP' ? sessionStorage.getItem(SEL) : null));
  const setSelected = useCallback((id) => {
    pick(id);
    if (id) sessionStorage.setItem(SEL, id);
  }, []);
  const [importing, setImporting] = useState(false);
  /* Always A–Z. `search` returns `last_job_at desc nulls last, name asc`, so
     recency is what arrives and this re-sorts it — which is what makes the
     rail on the right honest: an alphabet index over a recency list points at
     letters that are not where it says. */
  const [plz, setPlz] = useState(() => urlParams.get('plz') || '');
  const navigate = useNavigate();

  const seq = useRef(0);
  const load = useCallback(async () => {
    const mine = ++seq.current;                       // a slow older search must not win
    setLoading(true);
    setError('');
    setFailed(null);
    try {
      const params = { q, limit: PAGE, offset: 0 };
      if (typeFilter) params.type = typeFilter;
      const { data } = await api.get('/api/customers', { params });
      let rows = data.customers || data.items || [];
      const all = data.total ?? rows.length;
      for (let p = 1; rows.length < all && p < MAX_PAGES; p += 1) {
        // eslint-disable-next-line no-await-in-loop
        const next = await api.get('/api/customers', { params: { ...params, offset: rows.length } });
        const got = next.data.customers || [];
        if (!got.length) break;
        rows = rows.concat(got);
      }
      if (mine !== seq.current) return;
      setItems(rows);
      setTotal(all);
    } catch (e) {
      if (mine === seq.current) setFailed(e);
    } finally {
      if (mine === seq.current) setLoading(false);
    }
  }, [q, typeFilter]);

  // Debounced so typing a search does not fire a request per keystroke.
  useEffect(() => {
    const id = setTimeout(load, 250);
    return () => clearTimeout(id);
  }, [load]);

  /* The money columns, for every customer at once. A failure is said above
     the list; the list itself still works. */
  const loadFigures = useCallback(async () => {
    try {
      const { data } = await api.get('/api/customers/figures');
      setFigs({ customers: data.customers || {}, counts: data.counts || null, year: data.year });
      setFigsFailed(null);
    } catch (e) { setFigsFailed(e); }
  }, []);
  useEffect(() => { loadFigures(); }, [loadFigures]);

  const plzOpts = useMemo(() => plzOptions(items), [items]);

  const byPlz = useMemo(() => {
    const list = plz ? items.filter((c) => (c.postal_code || '').trim() === plz) : items;
    return [...list].sort(byName);
  }, [items, plz]);

  const counts = useMemo(() => tabCounts(byPlz, figs.customers, figs.year), [byPlz, figs]);
  const shown = useMemo(
    () => byPlz.filter((c) => inTab(tab, c, figOf(figs.customers, c.id), figs.year)),
    [byPlz, tab, figs]);
  /* The tabs need the figures; until they are here "no customers" is not known. */
  const figsKnown = !!figs.counts || !!figsFailed;
  const waiting = loading || !figsKnown;
  const blind = !!figsFailed && !figs.counts && tab !== 'all';     // a tab without its figures
  useScrollBack(!waiting);
  const head = useMemo(() => headline(figs.customers, figs.counts), [figs]);

  /* Which letters the rail can actually land on. */
  const letters = useMemo(() => new Set(shown.map(firstLetter)), [shown]);

  /* On the desk the preview is never empty: the first row is picked, and a
     pick that dropped out of the list (search, tab) moves to the first. */
  useEffect(() => {
    if (!wide || waiting) return;
    if (!shown.length) { if (selected) setSelected(null); return; }
    if (!selected || !shown.some((c) => c.id === selected)) setSelected(shown[0].id);
  }, [wide, waiting, shown, selected, setSelected]);

  const setTab = (k) => {
    const next = new URLSearchParams(window.location.search);
    if (k === 'all') next.delete('tab'); else next.set('tab', k);
    setUrlParams(next, { replace: true });
  };

  const written = useRef(`${q}|${plz}`);
  useEffect(() => {
    if (written.current === `${q}|${plz}`) return;
    written.current = `${q}|${plz}`;
    const next = new URLSearchParams(window.location.search);
    if (q) next.set('q', q); else next.delete('q');
    if (plz) next.set('plz', plz); else next.delete('plz');
    setUrlParams(next, { replace: true });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q, plz]);
  /* "Kunden" tapped again in the menu: the address is empty, so is the search. */
  const urlQ = urlParams.get('q') || '';
  const urlPlz = urlParams.get('plz') || '';
  useEffect(() => {
    if (written.current === `${urlQ}|${urlPlz}`) return;
    written.current = `${urlQ}|${urlPlz}`;
    setQ(urlQ);
    setPlz(urlPlz);
  }, [urlQ, urlPlz]);

  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  const typedForm = showForm && JSON.stringify(form) !== JSON.stringify(EMPTY);
  useUnsavedGuard(typedForm);

  const submit = (e, force = false) => {
    e?.preventDefault?.();
    if (!form.name.trim()) return;
    once(() => send(force));
  };
  const send = async (force) => {
    setNotice('');
    setError('');
    setDupes(null);
    try {
      const payload = Object.fromEntries(
        Object.entries({ ...form, country: form.country || proCountry || 'AT' })
          .filter(([, v]) => v !== '' && v !== null && v !== false)
      );
      if (form.type !== 'business') { delete payload.vat_id; delete payload.is_bauleister; }
      if (force) payload.force = true;
      const { data } = await api.post('/api/customers', payload);
      setNotice(t('customer_created') || 'Customer created');
      setForm(EMPTY);
      setShowForm(false);
      await load();
      loadFigures();
      if (data?.customer?.id) setSelected(data.customer.id);
    } catch (e2) {
      /* A possible duplicate is a question, not an error: nothing was merged
         and nothing was created until the pro says which it is. */
      if (e2?.response?.status === 409 && e2.response.data?.candidates) {
        setDupes(e2.response.data.candidates);
      } else {
        setError(showError(e2, t('cust_err_save')));
        focusFirstError();
      }
    }
  };

  /* CSV out and in (W3-DATA). The export is a download through the session;
     the import is its own dialog, which reloads the list when it wrote. */
  const exportCsv = async () => {
    setError('');
    const err = await downloadFile('/api/customers/export.csv', 'kunden.csv');
    if (err) setError(showError(err));
  };
  /* The whole customer list as a file is the owner's to take along. */
  const ioButtons = boss && (
    <>
      <Btn type="button" onClick={exportCsv} data-testid="customer-export-btn">
        <Download size={16} aria-hidden="true" />{t('w3d_exp_btn')}
      </Btn>
      <Btn type="button" onClick={() => { setImporting(true); setNotice(''); }} data-testid="customer-import-btn">
        <Upload size={16} aria-hidden="true" />{t('w3d_imp_btn')}
      </Btn>
    </>
  );
  const importEl = importing && (
    <CustomerImport t={t} onClose={() => setImporting(false)}
                    onDone={() => { load(); loadFigures(); }} />
  );

  const toEstimate = (c) => navigate(`/estimate?customer=${c.id}`);
  const closeForm = () => { setShowForm(false); setDupes(null); setError(''); setForm(EMPTY); };

  const formEl = (
    <CustomerForm form={form} set={set} onSubmit={submit} onForce={() => submit(null, true)}
                  saving={saving} error={showForm ? error : ''} dupes={dupes} proCountry={proCountry} t={t} lang={lang} bare={wide} />
  );

  if (wide) {
    return (
      <div className="min-h-screen bg-cream pb-12">
        <KundenDesk
          t={t} year={figs.year} rows={shown} figs={figs.customers} head={head} counts={counts}
          tab={tab} setTab={setTab} q={q} setQ={setQ} plz={plz} setPlz={setPlz} plzOpts={plzOpts}
          letters={letters} selected={selected} setSelected={setSelected} loading={loading || (tab !== 'all' && !figsKnown)}
          failed={failed} blind={blind} onRetry={load} figsFailed={figsFailed} onRetryFigs={loadFigures} total={total}
          onNew={() => { setShowForm(true); setNotice(''); }} onEstimate={toEstimate}
          notice={notice} error={showForm ? '' : error} actions={ioButtons}
        />
        {importEl}
        {showForm && (
          <Dialog title={t('new_customer') || 'Neuer Kunde'} sub={t('rsc_new_sub')} onClose={closeForm}
                  testid="customer-new-dialog" t={t} wide dirty={typedForm}>
            {formEl}
          </Dialog>
        )}
      </div>
    );
  }

  return (
    /* bg-paper, not bg-cream. Walking the paint chain on the running app:
       /estimate and /projects paint rgb(255,255,255) and this page painted
       rgb(253,243,227), so a pro arriving here from a calculation crossed into
       a different-coloured room for no reason. */
    <div className="min-h-screen bg-paper pb-24">
      <div className="max-w-4xl mx-auto px-4 pt-6">
        <div className="flex items-center justify-between gap-3 mb-4">
          <div>
            <h1 className="font-headings font-bold text-ink text-2xl">
              {t('customers') || 'Kunden'}
            </h1>
            {!failed && !blind && (
              <p className="text-sm text-ink-muted" data-testid="kunden-count">
                {shown.length !== total && !waiting
                  ? t('rsc_shown', { n: shown.length, m: total })
                  : `${total} ${total === 1 ? (t('customer') || 'Kunde') : (t('customers') || 'Kunden')}`}
              </p>
            )}
          </div>
          <div className="flex items-center gap-2 flex-wrap justify-end">
          {boss && <>
          <button type="button" onClick={exportCsv} className="btn-ghost text-sm !px-4" data-testid="customer-export-btn"
                  aria-label={t('w3d_exp_btn')}>
            <Download size={16} aria-hidden="true" />
          </button>
          <button type="button" onClick={() => { setImporting(true); setNotice(''); }} className="btn-ghost text-sm !px-4"
                  data-testid="customer-import-btn" aria-label={t('w3d_imp_btn')}>
            <Upload size={16} aria-hidden="true" />
          </button>
          </>}
          <button
            type="button"
            onClick={() => { setShowForm((s) => !s); setNotice(''); setError(''); }}
            className="btn-primary flex items-center gap-2"
            data-testid="customer-new-btn"
          >
            {showForm ? <X size={16} /> : <Plus size={16} />}
            {showForm ? (t('cancel') || 'Abbrechen') : (t('new_customer') || 'Neuer Kunde')}
          </button>
          </div>
        </div>
        {importEl}

        {figs.counts && (
          <div className="mb-3">
            <FigGrid testid="kunden-strip" items={[
              { key: 'open', label: t('rsc_col_open'), value: fmtEur(head.open) },
              { key: 'late', label: t('rsc_overdue'), value: String(head.overdueN), tone: head.overdueN ? 'warn' : undefined,
                sub: t(head.overdueN === 1 ? 'customer' : 'customers') },
              { key: 'run', label: t('rsc_k_running'), value: String(head.runningN), sub: head.runningN ? fmtEur(head.running) : '' },
              { key: 'paid', label: t('rsc_k_paid', { y: figs.year }), value: fmtEur(head.paid) },
            ]} />
          </div>
        )}

        <div className="mb-3 flex items-center gap-2 rounded-[10px] border border-rule
                        bg-row pl-3 pr-1 h-[46px]">
          <Search size={15} className="shrink-0 text-ink-muted" aria-hidden="true" />
          <input
            type="search"
            aria-label={t('search_customers')}
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder={t('search_customers') || 'Name, Firma, E-Mail, Telefon, Ort…'}
            className="min-w-0 flex-1 h-11 bg-transparent text-[12.5px] text-ink outline-none"
            data-testid="customer-search"
          />
          <select
            value={plz}
            onChange={(e) => setPlz(e.target.value)}
            aria-label={t('rsc_plz')}
            className="h-[38px] max-w-[44%] rounded-[8px] border border-navy-edge bg-paper px-1.5
                       text-[12px] font-extrabold text-ink"
            data-testid="customer-plz-filter"
          >
            <option value="">{t('contacts_plz_all')}</option>
            {plzOpts.map(([p, n]) => (
              <option key={p} value={p}>{p} · {n}</option>
            ))}
          </select>
        </div>

        <div className="-mx-4 mb-2 flex gap-2 overflow-x-auto px-4 py-2" style={{ scrollbarWidth: 'none' }}
             role="tablist" data-testid="kunden-tab">
          {TABS.map((k) => (
            <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
                    data-testid={`kunden-tab-${k}`}
                    className={`${tab === k ? 'chip-active' : 'chip'} shrink-0 whitespace-nowrap`}>
              {t(`rsc_tab_${k}`, { y: figs.year })}
              {!waiting && !failed && !(figsFailed && !figs.counts) && <span className="ml-1.5 tabular-nums opacity-80">{counts[k]}</span>}
            </button>
          ))}
        </div>

        {figsFailed && !failed && (
          <LoadError compact error={figsFailed} title={t('kd_figs_failed')} onRetry={loadFigures} className="mb-2" />
        )}
        {notice && (
          <div className="card mb-3 text-sm text-ink" data-testid="customer-notice">{notice}</div>
        )}
        {error && !showForm && (
          <div className="card mb-3 flex items-start gap-2 text-sm text-red-warn" data-testid="customer-error">
            <AlertCircle size={16} className="mt-0.5 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {showForm && formEl}

        {waiting ? (
          <SkeletonList rows={4} />
        ) : failed ? (
          <LoadError error={failed} title={t('rsc_load_failed')} onRetry={load} />
        ) : blind ? null : shown.length === 0 ? (
          <div className="card-lg text-center py-10" data-testid="customer-empty">
            <User size={30} className="text-ink-muted mx-auto mb-2" />
            <p className="font-headings font-bold text-ink">
              {q || plz || tab !== 'all' ? (t('no_results') || 'Keine Treffer') : (t('no_customers_yet') || 'Noch keine Kunden')}
            </p>
            <p className="text-sm text-ink-muted mt-1">
              {q || plz || tab !== 'all' ? (t('try_another_search') || 'Andere Suche versuchen')
                 : (t('add_first_customer') || 'Legen Sie Ihren ersten Kunden an.')}
            </p>
          </div>
        ) : (
          <PhoneList shown={shown} figs={figs.customers} year={figs.year} letters={letters} t={t} onEstimate={toEstimate} />
        )}
      </div>
    </div>
  );
}
