import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import SkeletonList from '../../components/motion/SkeletonList';
import api from '../../api/client';
import { useLang } from '../../contexts/LangContext';
import { useProCountry } from '../../components/pro/CustomerTaxFields';
import { Plus, Search, X, AlertCircle, User, Download, Upload } from 'lucide-react';
import { useWide, Btn } from './arbeit/ui';
import { downloadFile } from '../../utils/downloadFile';
import CustomerImport from './kunden/CustomerImport';
import useIsBoss from '../../hooks/useIsBoss';
import { Dialog } from './kunden/ui';
import CustomerForm from './kunden/CustomerForm';
import PhoneList from './kunden/PhoneList';
import KundenDesk from './kunden/KundenDesk';
import {
  firstLetter, byName, plzOptions, tabOf, inTab, tabCounts, figOf, headline,
} from './kunden/kundenLogic';

const EMPTY = {
  type: 'private', name: '', company_name: '', contact_person: '',
  email: '', phone: '', address: '', postal_code: '', city: '',
  vat_id: '', notes: '', country: '', is_bauleister: false,
};

/* The API answers 200 rows at most; a business with more customers gets
   them in pages. The old screen asked for 100 and showed only those. */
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
  /* `?q=` lets the search field on the home screen land here already filtered;
     `?tab=` keeps the desk's tab across reloads. */
  const [urlParams, setUrlParams] = useSearchParams();
  const [q, setQ] = useState(() => urlParams.get('q') || '');
  const tab = tabOf(urlParams.get('tab'));
  const [typeFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [error, setError] = useState('');
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState(EMPTY);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState('');
  const [figs, setFigs] = useState({ customers: {}, counts: null, year: new Date().getFullYear() });
  const [selected, setSelected] = useState(null);
  const [importing, setImporting] = useState(false);
  /* Always A–Z. `search` returns `last_job_at desc nulls last, name asc`, so
     recency is what arrives and this re-sorts it — which is what makes the
     rail on the right honest: an alphabet index over a recency list points at
     letters that are not where it says. */
  const [plz, setPlz] = useState('');
  const navigate = useNavigate();

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    setFailed(false);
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
      setItems(rows);
      setTotal(all);
    } catch (e) {
      setFailed(true);
      setError(e?.response?.data?.detail || t('generic_error') || 'Could not load customers');
    } finally {
      setLoading(false);
    }
  }, [q, typeFilter, t]);

  // Debounced so typing a search does not fire a request per keystroke.
  useEffect(() => {
    const id = setTimeout(load, 250);
    return () => clearTimeout(id);
  }, [load]);

  /* The money columns, for every customer at once. A failure leaves the
     columns empty ("–"); the list itself still works. */
  const loadFigures = useCallback(async () => {
    try {
      const { data } = await api.get('/api/customers/figures');
      setFigs({ customers: data.customers || {}, counts: data.counts || null, year: data.year });
    } catch { /* columns stay empty */ }
  }, []);
  useEffect(() => { loadFigures(); }, [loadFigures]);

  const plzOpts = useMemo(() => plzOptions(items), [items]);

  const byPlz = useMemo(() => {
    const list = plz ? items.filter((c) => (c.postal_code || '').trim() === plz) : items;
    return [...list].sort(byName);
  }, [items, plz]);

  const counts = useMemo(() => tabCounts(byPlz, figs.customers, figs.year), [byPlz, figs]);
  const shown = useMemo(() => (wide
    ? byPlz.filter((c) => inTab(tab, c, figOf(figs.customers, c.id), figs.year))
    : byPlz), [wide, byPlz, tab, figs]);
  const head = useMemo(() => headline(figs.customers, figs.counts), [figs]);

  /* Which letters the rail can actually land on. */
  const letters = useMemo(() => new Set(shown.map(firstLetter)), [shown]);

  /* On the desk the preview is never empty: the first row is picked, and a
     pick that dropped out of the list (search, tab) moves to the first. */
  useEffect(() => {
    if (!wide || loading) return;
    if (!shown.length) { if (selected) setSelected(null); return; }
    if (!selected || !shown.some((c) => c.id === selected)) setSelected(shown[0].id);
  }, [wide, loading, shown, selected]);

  const setTab = (k) => {
    const next = new URLSearchParams(urlParams);
    if (k === 'all') next.delete('tab'); else next.set('tab', k);
    /* The address carries the search as it stands, not the one the page was
       opened with, so a reload does not bring back an old `?q=`. */
    if (q) next.set('q', q); else next.delete('q');
    setUrlParams(next, { replace: true });
  };

  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  const submit = async (e, force = false) => {
    e?.preventDefault?.();
    if (!form.name.trim()) return;
    setSaving(true);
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
        setError(e2?.response?.data?.detail || t('cust_err_save'));
      }
    } finally {
      setSaving(false);
    }
  };

  /* CSV out and in (W3-DATA). The export is a download through the session;
     the import is its own dialog, which reloads the list when it wrote. */
  const exportCsv = async () => {
    setError('');
    const err = await downloadFile('/api/customers/export.csv', 'kunden.csv');
    if (err) setError(err);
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
  const closeForm = () => { setShowForm(false); setDupes(null); };

  const formEl = (
    <CustomerForm form={form} set={set} onSubmit={submit} onForce={() => submit(null, true)}
                  saving={saving} dupes={dupes} proCountry={proCountry} t={t} lang={lang} bare={wide} />
  );

  if (wide) {
    return (
      <div className="min-h-screen bg-cream pb-12">
        <KundenDesk
          t={t} year={figs.year} rows={shown} figs={figs.customers} head={head} counts={counts}
          tab={tab} setTab={setTab} q={q} setQ={setQ} plz={plz} setPlz={setPlz} plzOpts={plzOpts}
          letters={letters} selected={selected} setSelected={setSelected} loading={loading}
          failed={failed} onRetry={load} total={total}
          onNew={() => { setShowForm(true); setNotice(''); }} onEstimate={toEstimate}
          notice={notice} error={showForm ? '' : error} actions={ioButtons}
        />
        {importEl}
        {showForm && (
          <Dialog title={t('new_customer') || 'Neuer Kunde'} sub={t('rsc_new_sub')} onClose={closeForm}
                  testid="customer-new-dialog" t={t} wide>
            {error && (
              <div className="mb-3 flex items-start gap-2 text-[13px] text-red-warn" data-testid="customer-error">
                <AlertCircle size={16} className="mt-0.5 shrink-0" /><span>{error}</span>
              </div>
            )}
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
            <p className="text-sm text-ink-muted">
              {total} {total === 1 ? (t('customer') || 'Kunde') : (t('customers') || 'Kunden')}
            </p>
          </div>
          <div className="flex items-center gap-2 flex-wrap justify-end">
          {boss && <>
          <button type="button" onClick={exportCsv} className="btn-ghost text-sm" data-testid="customer-export-btn"
                  aria-label={t('w3d_exp_btn')}>
            <Download size={16} aria-hidden="true" />
          </button>
          <button type="button" onClick={() => { setImporting(true); setNotice(''); }} className="btn-ghost text-sm"
                  data-testid="customer-import-btn" aria-label={t('w3d_imp_btn')}>
            <Upload size={16} aria-hidden="true" />
          </button>
          </>}
          <button
            type="button"
            onClick={() => { setShowForm((s) => !s); setNotice(''); }}
            className="btn-primary flex items-center gap-2"
            data-testid="customer-new-btn"
          >
            {showForm ? <X size={16} /> : <Plus size={16} />}
            {showForm ? (t('cancel') || 'Abbrechen') : (t('new_customer') || 'Neuer Kunde')}
          </button>
          </div>
        </div>
        {importEl}

        <div className="mb-3 flex items-center gap-2 rounded-[10px] border border-rule
                        bg-row pl-3 pr-2 h-[42px]">
          <Search size={15} className="shrink-0 text-ink-muted" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder={t('search_customers') || 'Name, Firma, E-Mail, Telefon, Ort…'}
            className="min-w-0 flex-1 bg-transparent text-[12.5px] text-ink outline-none"
            data-testid="customer-search"
          />
          <select
            value={plz}
            onChange={(e) => setPlz(e.target.value)}
            className="h-[30px] rounded-[8px] border border-navy-edge bg-paper px-1.5
                       text-[10.5px] font-extrabold text-ink"
            data-testid="customer-plz-filter"
          >
            <option value="">{t('contacts_plz_all')}</option>
            {plzOpts.map(([p, n]) => (
              <option key={p} value={p}>{p} · {n}</option>
            ))}
          </select>
        </div>

        {notice && (
          <div className="card mb-3 text-sm text-ink" data-testid="customer-notice">{notice}</div>
        )}
        {error && (
          <div className="card mb-3 flex items-start gap-2 text-sm text-red-warn" data-testid="customer-error">
            <AlertCircle size={16} className="mt-0.5 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {showForm && formEl}

        {loading ? (
          <SkeletonList rows={4} />
        ) : items.length === 0 ? (
          <div className="card-lg text-center py-10" data-testid="customer-empty">
            <User size={30} className="text-ink-muted mx-auto mb-2" />
            <p className="font-headings font-bold text-ink">
              {q ? (t('no_results') || 'Keine Treffer') : (t('no_customers_yet') || 'Noch keine Kunden')}
            </p>
            <p className="text-sm text-ink-muted mt-1">
              {q ? (t('try_another_search') || 'Andere Suche versuchen')
                 : (t('add_first_customer') || 'Legen Sie Ihren ersten Kunden an.')}
            </p>
          </div>
        ) : (
          <PhoneList shown={shown} letters={letters} t={t} onEstimate={toEstimate} />
        )}
      </div>
    </div>
  );
}
