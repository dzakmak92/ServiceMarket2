import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useLocation, useNavigate, useNavigationType } from 'react-router-dom';
import LoadError from '../../components/LoadError';
import SkeletonList from '../../components/motion/SkeletonList';
import api, { apiBase } from '../../api/client';
import { toast } from 'sonner';
import { showError } from '../../utils/showError';
import { useLang } from '../../contexts/LangContext';
import useIsBoss from '../../hooks/useIsBoss';
import PlanUsage from '../../components/plan/PlanUsage';
import ScrollSnapTabStrip, { SwipeableTabPanel } from '../../components/ScrollSnapTabStrip';
import AdminPagination from '../../components/admin/AdminPagination';
import { fmtEur, fmtDateLong as fmtDate, moneyLocale } from '../../utils/money';
import { useWide } from './arbeit/ui';
import { draftHref } from './rechnungen/DetailPanel';
import RechnungenDesk, { TYPE_LABEL, nInv } from './rechnungen/RechnungenDesk';
import RechnungAkte from './rechnungen/RechnungAkte';
import {
  ExternalInvoiceModal, PreviewModal, ShareModal, PaymentsModal, RefundModal, StornoModal,
  MarkPaidModal,
} from './rechnungen/dialogs';
import {
  PHONE_TABS, MAIN_TABS, listFilter, exportFilter, normalizeRow, readList, writeList,
  overdueSummary, draftSummary,
} from './rechnungen/rechnungenLogic';
import {
  Receipt, Loader2, Download, Share2, CheckCircle2, FileText, Eye,
  TrendingUp, Banknote, Hourglass, Search,
  Plus, Ban, Trash2, CreditCard, ArrowUpDown, Globe, FolderOpen, AlertTriangle, PencilLine, FileSpreadsheet,
} from 'lucide-react';
import OwnerLink from '../../components/OwnerLink';

/* Short month names in the interface language. They were an English array
   literal, so the month filter read Jan/Mar/May/Oct in all four. 2026 is
   arbitrary — only the month index matters.

   A function rather than a module constant: this file is imported before
   LangProvider has registered the locale, so a constant would freeze the
   names at the de-AT default. */
const monthNames = () => Array.from({ length: 12 }, (_, i) =>
  new Date(2026, i, 1).toLocaleDateString(moneyLocale(), { month: 'short' }));

// "fällig in 14 Tagen" was printed from the payment terms, so an invoice a
// week past its due date still read as due in two weeks. Count from the
// due date instead, and say overdue when it is.
function dueLabel(inv, t) {
  // Nothing is owed on a credit note or a cancelled invoice.
  if (inv.is_storno || inv.cancelled_by_storno_id || inv.status === 'cancelled') return '';
  if (inv.payment_status === 'paid') return t('myinv_paid');
  if (!inv.due_date) return t('myinv_due_in').replace('{n}', inv.payment_due_days);
  const today = new Date(); today.setHours(0, 0, 0, 0);
  const due = new Date(inv.due_date); due.setHours(0, 0, 0, 0);
  const n = Math.round((due - today) / 864e5);
  if (n < 0) return t('myinv_overdue_by').replace('{n}', -n);
  if (n === 0) return t('myinv_due_today');
  return t('myinv_due_in').replace('{n}', n);
}

export default function MyInvoicesPage() {
  const boss = useIsBoss();
  const { t, lang } = useLang();
  const MONTHS = useMemo(monthNames, [lang]);
  const location = useLocation();
  const navigate = useNavigate();
  const navType = useNavigationType();
  const first = useRef(null);
  if (!first.current) first.current = readList(location.search);
  const [rows, setRows] = useState([]);
  const [total, setTotal] = useState(null);  // null: not known (yet)
  const [page, setPage] = useState(1);
  const [perPage, setPerPage] = useState(20);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(null);
  const [stamp, setStamp] = useState(0);  // one more with every list that arrived
  const [busy, setBusy] = useState(null);
  const [preview, setPreview] = useState(null);
  const [share, setShare] = useState(null);
  const [statusFilter, setStatusFilter] = useState(first.current.status);
  const [sourceFilter, setSourceFilter] = useState('all');
  const [showExternal, setShowExternal] = useState(false);
  /* All of these live in the address too, so reload, back and a link show
     the same list ("Rechnung ansehen" elsewhere lands here with ?q=). */
  const [search, setSearch] = useState(first.current.q);
  const [query, setQuery] = useState(first.current.q);  // the search once typing pauses
  const [year, setYear] = useState(first.current.year);
  const [month, setMonth] = useState(first.current.month);
  const [sortBy, setSortBy] = useState(first.current.sort);
  const [sortOrder, setSortOrder] = useState(first.current.order);
  const [stats, setStats] = useState(null);  // null: not known (yet)
  const [extraError, setExtraError] = useState(null);

  useEffect(() => {
    if (query === search) return undefined;
    const id = setTimeout(() => { setQuery(search); setPage(1); }, 300);
    return () => clearTimeout(id);
  }, [search, query]);

  const inList = !new URLSearchParams(location.search).get('rg');
  useEffect(() => {
    if (!inList) return;
    const next = writeList(location.search,
      { status: statusFilter, sort: sortBy, order: sortOrder, year, month, q: query });
    if (next !== writeList(location.search, readList(location.search))) {
      navigate({ pathname: location.pathname, search: next }, { replace: true, state: location.state });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusFilter, sortBy, sortOrder, year, month, query]);
  /* Somebody else changed the address: back, a link, the bottom bar. The
     page's own writing above is a REPLACE. */
  useEffect(() => {
    if (!inList || navType === 'REPLACE') return;
    const l = readList(location.search);
    setStatusFilter(l.status); setSortBy(l.sort); setSortOrder(l.order);
    setYear(l.year); setMonth(l.month); setSearch(l.q); setQuery(l.q);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [location.key]);

  const run = useRef(0);
  const load = async () => {
    run.current += 1;
    const mine = run.current;
    setLoading(true);
    try {
      // The tab strip mixes three different columns — document status,
      // payment state and document type — so each tab is sent as the filter
      // it actually is (rechnungenLogic.listFilter).
      const params = new URLSearchParams(listFilter(statusFilter));
      if (query) params.set('q', query);
      if (year) params.set('year', year);
      if (month) params.set('month', month);
      params.set('sort_by', sortBy);
      params.set('order', sortOrder);
      params.set('page', page);
      params.set('per_page', perPage);
      const { data } = await api.get(`/api/invoices?${params.toString()}`);
      if (run.current !== mine) return;  // a newer request is on its way
      setLoadError(null);
      // Normalised once here rather than at thirty call sites: the
      // Postgres names (gross_total, issue_date, payment_state …) as the
      // screen reads them (rechnungenLogic.normalizeRow).
      setRows((data.invoices || []).map(normalizeRow));
      setTotal(data.total ?? (data.invoices || []).length);
      setStamp((n) => n + 1);
      if (!(data.invoices || []).length && data.total > 0 && page > 1) setPage(1);
    } catch (e) {
      if (run.current === mine) setLoadError(e);
    } finally { if (run.current === mine) setLoading(false); }
  };
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusFilter, query, year, month, page, perPage, sortBy, sortOrder]);

  /* The figures around the list: the totals, who is overdue (GET /api/invoices/overdue,
     also the dunning state of each row), what the drafts come to, and the
     count behind each tab (the same list query with per_page=1, read for
     its total). Read again with every list that arrived, so a payment shows
     in the tiles at once. null is "not known" and is drawn as a dash: a
     failed request must not read as € 0,00. */
  const wide = useWide();
  const [overdueList, setOverdueList] = useState(null);
  const [drafts, setDrafts] = useState(null);
  const [counts, setCounts] = useState({});
  const [pro, setPro] = useState(null);
  useEffect(() => {
    if (!stamp) return undefined;
    let live = true;
    setExtraError(null);
    const read = (url, params, set) => api.get(url, { params })
      .then((r) => { if (live) set(r.data); })
      .catch((e) => { if (live) { set(null); setExtraError(e); } });
    read('/api/invoices/stats', year ? { year } : {}, setStats);
    read('/api/invoices/overdue', {}, (d) => setOverdueList(d && (d.invoices || [])));
    read('/api/invoices', { status: 'draft', per_page: 200 }, (d) => setDrafts(d && (d.invoices || [])));
    const base = { ...(query ? { q: query } : {}), ...(year ? { year } : {}), ...(month ? { month } : {}), per_page: 1 };
    Promise.all(MAIN_TABS.map((k) => api.get('/api/invoices', { params: { ...base, ...listFilter(k) } })
      .then((r) => [k, r.data?.total ?? 0]).catch(() => [k, undefined])))
      .then((pairs) => { if (live) setCounts(Object.fromEntries(pairs)); });
    return () => { live = false; };
    // The filters are those of the list that just arrived.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stamp]);
  useEffect(() => {
    if (!wide || pro) return;
    api.get('/api/profile/pro').then((r) => setPro(r.data)).catch(() => {});
  }, [wide, pro]);

  /* Server-side filtering — `rows` already contains the page after filters.
     Except the source tabs: `sourceFilter` drove a re-fetch but was never put
     in the query string, and the API has no `source` column to filter on
     anyway, so the three tabs all showed the same list. An invoice with no
     job behind it is what "external" means here, and that is decided on the
     rows we already have rather than by a request that would be ignored. */
  const filtered = useMemo(() => (
    sourceFilter === 'external' ? rows.filter((r) => !r.job_id)
      : sourceFilter === 'servicemarket' ? rows.filter((r) => !!r.job_id)
        : rows
  ), [rows, sourceFilter]);

  // ── Actions ──────────────────────────────────────────────
  const pdfUrl = (inv) =>
    `${apiBase}/api/invoices/${inv.id}/pdf`;

  const openPreview = (inv) => {
    // On mobile browsers, iframes can't render PDFs — open in a new tab instead
    if (window.innerWidth < 768 || /Mobi|Android/i.test(navigator.userAgent)) {
      window.open(pdfUrl(inv), '_blank', 'noopener');
      return;
    }
    setPreview({ invoice: inv, url: pdfUrl(inv) });
  };
  const closePreview = () => setPreview(null);
  const downloadPdf = async (inv) => {
    setBusy(inv.id);
    try {
      const r = await api.get(`/api/invoices/${inv.id}/pdf`, { responseType: 'blob' });
      const blob = new Blob([r.data], { type: 'application/pdf' });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url; a.download = `${inv.invoice_number}.pdf`;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => window.URL.revokeObjectURL(url), 60_000);
    } catch (e) { showError(e); }
    finally { setBusy(null); }
  };

  /* A draft is finished in the invoice editor — a jobless one at
     /invoices/:id/edit. The list used to issue it in place by posting an
     empty body, and issue() refuses an invoice with no Leistungsdatum, so an
     external invoice answered every click with a 422 and could only be
     deleted. */
  const deleteDraft = async (inv) => {
    if (!window.confirm(t('proinv_delete_confirm'))) return;
    setBusy(inv.id);
    try {
      await api.delete(`/api/invoices/${inv.id}`);
      toast.success(t('proinv_deleted'));
      await load();
    } catch (e) { showError(e); }
    finally { setBusy(null); }
  };

  const [exporting, setExporting] = useState(false);

  /* Every invoice in the current filter, as PDFs in one archive.

     The old inline handler sent `statusFilter` as `payment_status` whatever
     it was, so the three tabs that are not payment states — issued, cancelled,
     storno — filtered on a value the API does not know, and it caught its own
     failure into `console.error`. A pro pressing this saw nothing happen and
     had no way to tell a broken export from an empty one. */
  const exportZip = async () => {
    setExporting(true);
    try {
      const params = new URLSearchParams();
      if (year) params.set('year', year);
      if (month) params.set('month', month);
      Object.entries(exportFilter(statusFilter)).forEach(([k, v]) => params.set(k, v));
      const r = await api.get(`/api/invoices/export.zip?${params.toString()}`, { responseType: 'blob' });
      const blob = new Blob([r.data], { type: 'application/zip' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `invoices-${year || 'all'}${month ? `-${String(month).padStart(2, '0')}` : ''}.zip`;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (e) {
      /* responseType 'blob' means the error body is a Blob too, so the usual
         `detail` read comes back undefined. 404 here means the filter matched
         no issued invoice, which is a sentence, not an error. */
      showError(e?.response?.status === 404 ? t('myinv_export_empty') : e);
    } finally { setExporting(false); }
  };

  // ── Payments + Storno state ──────────────────────────────
  const [payDialog, setPayDialog] = useState(null);    // invoice obj
  const [paidDialog, setPaidDialog] = useState(null);  // invoice obj
  const [stornoDialog, setStornoDialog] = useState(null); // invoice obj
  const [refundDialog, setRefundDialog] = useState(null); // cancelled invoice obj

  const justCreatedId = new URLSearchParams(location.search).get('new');
  /* ?rg=<id> opens the Rechnung-Akte of one invoice (&at=mahnung scrolls
     to the reminder). The list's filters stay as they were behind it. */
  const openId = new URLSearchParams(location.search).get('rg');
  const focus = new URLSearchParams(location.search).get('at');
  const [selId, setSelId] = useState(null);

  const sortOn = useCallback((k) => {
    setPage(1);
    if (k === sortBy) setSortOrder((o) => (o === 'desc' ? 'asc' : 'desc'));
    else { setSortBy(k); setSortOrder('desc'); }
  }, [sortBy]);

  /* Every action the list, the side panel and the Akte offer — the same
     handlers the invoice card has always called. */
  const act = {
    preview: openPreview,
    download: downloadPdf,
    share: (inv) => setShare(inv),
    markPaid: (inv) => setPaidDialog(inv),
    addPayment: (inv) => setPayDialog(inv),
    storno: (inv) => setStornoDialog(inv),
    refund: (inv) => setRefundDialog(inv),
    deleteDraft,
    exportZip,
    newExternal: () => setShowExternal(true),
    openAkte: (inv, at) => navigate(`/my-invoices?rg=${inv.id}${at ? `&at=${at}` : ''}`,
      { state: { from: `${location.pathname}${location.search}` } }),
    editDraft: (inv) => navigate(draftHref(inv)),
    reload: load,
  };

  const dialogs = (
    <>
      {preview && (
        <PreviewModal preview={preview} onClose={closePreview} onDownload={() => downloadPdf(preview.invoice)} onShare={() => setShare(preview.invoice)} t={t} />
      )}

      {share && (
        <ShareModal invoice={share} onClose={() => setShare(null)} onDownload={downloadPdf} t={t} />
      )}

      {payDialog && (
        <PaymentsModal
          invoice={payDialog}
          onClose={() => setPayDialog(null)}
          reload={load}
          t={t}
        />
      )}

      {paidDialog && (
        <MarkPaidModal invoice={paidDialog} onClose={() => setPaidDialog(null)} reload={load} t={t} />
      )}

      {refundDialog && (
        <RefundModal
          invoice={refundDialog}
          onClose={() => setRefundDialog(null)}
          reload={load}
          t={t}
        />
      )}

      {stornoDialog && (
        <StornoModal
          invoice={stornoDialog}
          onClose={() => setStornoDialog(null)}
          reload={load}
          t={t}
        />
      )}

      {showExternal && (
        <ExternalInvoiceModal
          onClose={() => setShowExternal(false)}
          /* Straight into the editor: that is where the VAT per line, the
             readiness check and the confirmation before issuing are. */
          onCreated={(id) => { setShowExternal(false); navigate(`/invoices/${id}/edit`); }}
          t={t}
        />
      )}
    </>
  );

  if (openId) {
    return (
      <>
        <RechnungAkte key={openId} id={openId} t={t} act={act} stamp={rows} focus={focus}
                      backTo={location.state?.from || '/my-invoices'} />
        {dialogs}
      </>
    );
  }

  /* Desktop (≥ 1024 px): the design's table with the panel beside it. */
  if (wide) {
    return (
      <>
        <RechnungenDesk
          t={t} rows={filtered} loading={loading} error={loadError || extraError} failed={!!loadError} total={total}
          page={page} perPage={perPage} setPage={setPage} setPerPage={setPerPage}
          statusFilter={statusFilter} setStatusFilter={setStatusFilter}
          sourceFilter={sourceFilter} setSourceFilter={setSourceFilter}
          search={search} setSearch={setSearch}
          year={year} setYear={setYear} month={month} setMonth={setMonth} MONTHS={MONTHS}
          sortBy={sortBy} sortOrder={sortOrder} sortOn={sortOn}
          stats={stats} counts={counts} overdueList={overdueList} drafts={drafts}
          busy={busy} exporting={exporting} justCreated={!!justCreatedId}
          selId={selId} setSelId={setSelId} act={act} stamp={rows} pro={pro}
        />
        {dialogs}
      </>
    );
  }

  const ov = overdueSummary(overdueList);
  const dr = draftSummary(drafts);
  const eur = (v) => (v == null ? '–' : fmtEur(v));
  const short = (n) => (n == null ? '–' : `${n} ${t('myinv_invoices_short')}`);
  const pick = (k) => { setStatusFilter(k); setPage(1); };
  const TAB_LABEL = { all: 'myinv_filter_all', unpaid: 'myinv_status_unpaid' };

  /* Phone and tablet: the card list. */
  return (
    <div className="min-h-screen bg-cream pb-24 md:pb-12">
      <div className="page-container py-8 max-w-5xl">
        {/* ── Header ─────────────────────────────────────── */}
        <div className="flex items-center justify-between gap-3 mb-6 flex-wrap">
          <div className="flex items-center gap-3">
            <Receipt size={26} className="text-teal" />
            <div>
              <h1 className="text-3xl font-headings font-bold text-ink">{t('myinv_title')}</h1>
              <p className="text-ink-muted text-sm">{t('myinv_subtitle')}</p>
            </div>
          </div>
          <div className="flex items-center gap-2.5 flex-wrap justify-end">
            <PlanUsage section="rechnungen" />
            <button
              onClick={() => setShowExternal(true)}
              className="btn-primary text-sm px-4 py-2 min-h-[44px] rounded-full flex items-center gap-2"
              data-testid="myinv-new-external-btn"
            >
              <Plus size={16} /> {t('myinv_new_external')}
            </button>
          </div>
        </div>

        {justCreatedId && (
          <div className="rounded-[14px] border border-green-pos/40 bg-green-pos/10 p-3 mb-4 flex items-center gap-2 text-sm text-green-text" data-testid="myinv-created-banner">
            <CheckCircle2 size={14} /> {t('myinv_created')}
          </div>
        )}

        {/* ── Overview stats ────────────────────────────── */}
        {extraError && !loadError && <LoadError compact error={extraError} onRetry={load} className="mb-2" />}
        <div className="grid grid-cols-2 md:grid-cols-3 gap-3 mb-6" data-testid="myinv-stats-grid">
          <StatCard icon={TrendingUp} colour="text-teal" label={t('myinv_stat_issued_ytd')} value={eur(stats?.issued_brutto)} sub={short(stats?.issued_count)} />
          <StatCard icon={Banknote}   colour="text-green-text" label={t('myinv_stat_paid_ytd')} value={eur(stats?.paid_brutto)} sub={short(stats?.paid_count)} />
          <StatCard icon={Hourglass}  colour="text-amber" label={t('myinv_stat_pending')} value={eur(stats?.pending_brutto)} sub={short(stats?.pending_count)} />
          <StatCard icon={Receipt}    colour="text-ink"   label={t('myinv_stat_this_month')} value={eur(stats?.this_month_brutto)} sub={t('myinv_stat_this_month_sub')} />
          <StatCard icon={AlertTriangle} colour={ov.count ? 'text-red-warn' : 'text-ink-muted'} label={t('rsr_v_overdue')} value={eur(overdueList && ov.sum)}
                    bad={ov.count > 0} onClick={() => pick('overdue')} testid="myinv-tile-overdue"
                    sub={!overdueList ? '–' : ov.count ? `${nInv(t, ov.count)} · ${t('rsr_days', { n: ov.maxDays })}` : t('rsr_v_none')} />
          <StatCard icon={PencilLine} colour="text-ink-muted" label={t('rsr_v_drafts')} value={eur(drafts && dr.sum)}
                    onClick={() => pick('draft')} testid="myinv-tile-draft"
                    sub={drafts ? t(dr.count === 1 ? 'rsr_v_draft_one' : 'rsr_v_drafts_sub', { n: dr.count }) : '–'} />
        </div>

        {/* ── Filter + search row ────────────────────────
            Stack on mobile (search below tabs), side-by-side on md+. */}
        <div className="flex flex-col md:flex-row items-stretch md:items-center gap-2 mb-4">
          <div className="min-w-0 md:flex-1">
            <ScrollSnapTabStrip
              tabs={PHONE_TABS.map((k) => ({
                key: k, label: t(TAB_LABEL[k] || `myinv_status_${k}`), count: counts[k],
              }))}
              activeKey={statusFilter}
              onChange={pick}
              testidPrefix="myinv-filter"
              variant="pills"
            />
          </div>
          <div className="relative md:w-72 w-full">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-ink-muted pointer-events-none" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={t('myinv_search_ph')}
              aria-label={t('myinv_search_ph')}
              className="sm-input pl-9 text-sm w-full"
              data-testid="myinv-search"
            />
          </div>
        </div>

        {/* ── Source filter: ServiceMarket vs external (off-platform) ── */}
        <div className="flex items-center gap-2 mb-4 flex-wrap" data-testid="myinv-source-filter">
          <span className="text-xs font-bold uppercase tracking-wider text-ink-muted">{t('myinv_source_label')}:</span>
          {[
            { key: 'all', label: t('myinv_source_all') },
            { key: 'servicemarket', label: t('myinv_source_sm') },
            { key: 'external', label: t('myinv_source_external') },
          ].map((s) => (
            <button
              key={s.key}
              onClick={() => { setSourceFilter(s.key); setPage(1); }}
              className={`tap-44 text-xs px-3 py-1.5 rounded-full border transition-colors ${sourceFilter === s.key ? 'bg-teal text-paper border-teal' : 'border-sm-border text-ink-soft hover:bg-cream-soft'}`}
              data-testid={`myinv-source-${s.key}`}
            >
              {s.label}
            </button>
          ))}
        </div>

        {/* Year + Month filter row */}
        <div className="flex items-center flex-wrap gap-2 mb-4" data-testid="myinv-period-filter">
          <span className="text-xs font-bold uppercase tracking-wider text-ink-muted">{t('period')}</span>
          <select
            value={year || ''}
            onChange={(e) => { setYear(e.target.value ? parseInt(e.target.value, 10) : null); setMonth(null); setPage(1); }}
            className="sm-input text-xs h-11 md:h-8 py-0 max-w-[120px]"
            aria-label={t('period')}
            data-testid="myinv-filter-year"
          >
            <option value="">{t('all_years')}</option>
            {Array.from({ length: 5 }, (_, i) => new Date().getFullYear() - i).map((y) => (
              <option key={y} value={y}>{y}</option>
            ))}
          </select>
          {year && (
            <select
              value={month || ''}
              onChange={(e) => { setMonth(e.target.value ? parseInt(e.target.value, 10) : null); setPage(1); }}
              className="sm-input text-xs h-11 md:h-8 py-0 max-w-[160px]"
              aria-label={t('inv_all_months')}
              data-testid="myinv-filter-month"
            >
              <option value="">{t('inv_all_months')}</option>
              {MONTHS.map((m, i) => (
                <option key={i + 1} value={i + 1}>{m}</option>
              ))}
            </select>
          )}
          {boss && <button
            onClick={exportZip}
            disabled={exporting}
            className="btn-ghost text-xs disabled:opacity-40"
            data-testid="myinv-export-all-pdf"
          >
            <Download size={12} /> {t('myinv_export_all_pdf') || 'Export all as PDF'}
          </button>}
          {boss && <a href={`${apiBase}/api/tax/exports/revenue.csv?year=${year || new Date().getFullYear()}`}
                      className="btn-ghost text-xs" title={t('rsr_revenue_csv_hint')} data-testid="rsr-revenue-csv">
            <FileSpreadsheet size={12} /> {t('rsr_revenue_csv', { y: year || new Date().getFullYear() })}
          </a>}
          <span className="ml-auto text-xs text-ink-muted" data-testid="myinv-total-count">{t('myinv_count', { n: loadError || total == null ? '–' : total })}</span>
        </div>

        {/* Sort row */}
        <div className="flex items-center gap-2 mb-4 flex-wrap">
          <ArrowUpDown size={13} className="text-ink-muted flex-shrink-0" />
          <span className="text-xs font-bold uppercase tracking-wider text-ink-muted">{t('sort')}</span>
          <select
            value={sortBy}
            onChange={(e) => { setSortBy(e.target.value); setPage(1); }}
            className="sm-input text-xs h-11 md:h-8 py-0 !w-auto"
            aria-label={t('sort')}
            data-testid="myinv-sort-by"
          >
            <option value="invoice_date">{t('sort_date')}</option>
            <option value="total_brutto">{t('sort_amount')}</option>
            <option value="invoice_number">{t('sort_number')}</option>
            <option value="customer">{t('rsr_col_customer')}</option>
            <option value="due_date">{t('myinv_due_sort')}</option>
          </select>
          <button
            onClick={() => { setSortOrder((o) => o === 'desc' ? 'asc' : 'desc'); setPage(1); }}
            className="sm-input text-xs h-11 md:h-8 px-3 !w-auto flex items-center gap-1"
            data-testid="myinv-sort-order"
          >
            {sortOrder === 'desc' ? `↓ ${t('sort_desc')}` : `↑ ${t('sort_asc')}`}
          </button>
        </div>

        {/* ── List ─────────────────────────────────────── */}
        <SwipeableTabPanel tabKeys={PHONE_TABS} activeKey={statusFilter} onChange={pick}>
          {loading ? (
            <SkeletonList rows={4} />
          ) : loadError ? (
            <LoadError error={loadError} onRetry={load} />
          ) : filtered.length === 0 ? (
            <div className="card-lg text-center py-10" data-testid="myinv-empty">
              <FileText size={36} className="mx-auto text-ink-muted mb-2" />
              <p className="text-ink font-medium">{t('myinv_empty_title')}</p>
              <p className="text-ink-muted text-sm mt-1">{t('myinv_empty_help')}</p>
            </div>
          ) : (
            <div className="space-y-3">
              {filtered.map((inv) => (
                <InvoiceCard
                  key={inv.id}
                  inv={inv}
                  busy={busy === inv.id}
                  t={t}
                  onPreview={() => openPreview(inv)}
                  onDownload={() => downloadPdf(inv)}
                  onShare={() => setShare(inv)}
                  onMarkPaid={() => setPaidDialog(inv)}
                  onAddPayment={() => setPayDialog(inv)}
                  onStorno={() => setStornoDialog(inv)}
                  onRefund={() => setRefundDialog(inv)}
                  onDeleteDraft={() => deleteDraft(inv)}
                  onOpen={() => act.openAkte(inv)}
                />
              ))}
              <AdminPagination
                page={page}
                perPage={perPage}
                total={total}
                onPageChange={setPage}
                onPerPageChange={setPerPage}
                sizes={[20, 50, 100]}
              />
            </div>
          )}
        </SwipeableTabPanel>

        <OwnerLink to="/billing" className="tap-44 block text-center text-xs text-ink-muted hover:text-teal mt-6 underline">
          {t('myinv_manage_toolkit')}
        </OwnerLink>
      </div>

      {dialogs}
    </div>
  );
}




function StatCard({ icon: Icon, colour, label, value, sub, onClick, bad, testid }) {
  const Box = onClick ? 'button' : 'div';
  return (
    <Box type={onClick ? 'button' : undefined} onClick={onClick} className="card-lg !p-4 text-left min-w-0" data-testid={testid || `myinv-stat-${label}`}>
      <div className="flex items-center gap-2 mb-1">
        <Icon size={14} className={colour} />
        <p className="text-xs uppercase tracking-wide font-bold text-ink-muted min-w-0 break-words">{label}</p>
      </div>
      <p className={`text-xl font-headings font-bold ${bad ? 'text-red-text' : 'text-ink'}`}>{value}</p>
      <p className="text-xs text-ink-muted">{sub}</p>
    </Box>
  );
}


function InvoiceCard({ inv, busy, t, onPreview, onDownload, onShare, onMarkPaid, onAddPayment, onStorno,
  onRefund, onDeleteDraft, onOpen }) {
  const isStorno = !!inv.is_storno;
  const isCancelled = !!inv.cancelled_by_storno_id;
  /* "External" is an invoice with no job behind it — a paper invoice typed
     in by hand. There is no `source` column in the backend, so this read
     undefined on every row and the badge never appeared. */
  const isExternal = !inv.job_id;
  /* A draft has no invoice number, no issue date and no totals — those are
     computed when it is issued. It was rendered with the full action row
     anyway: "Mark paid" settled an outstanding balance of zero and returned
     quietly, Share offered a link to a document that does not exist yet, and
     Storno cancelled an invoice that was never issued. The only thing there
     is to do with a draft is finish it. */
  const isDraft = inv.status === 'draft';
  const brutto = Number(inv.brutto_total || 0);
  const paid = Number(inv.paid_total || 0);
  const outstanding = Number(inv.outstanding ?? Math.max(0, brutto - paid));
  const isPartial = !isStorno && !isCancelled && paid > 0 && outstanding > 0.01;
  const isFullyPaid = !isStorno && !isCancelled && outstanding < 0.01 && brutto > 0;
  const paidPct = brutto > 0 ? Math.min(100, Math.round((paid / brutto) * 100)) : 0;
  /* Money the customer paid on an invoice that has since been cancelled.
     The Storno took the VAT out of the return; the money stays income until
     the repayment is booked, so it is shown here with the step that does it. */
  const creditHeld = isCancelled && paid > 0.005;
  /* Legacy rows only: a payment booked on the credit note itself. */
  /* Which kind of invoice and which job; on a final invoice the sum above is
     the whole job, and what is still to pay is less by the earlier parts. */
  const kindLine = [!isStorno && TYPE_LABEL[inv.type] ? t(TYPE_LABEL[inv.type]) : null, inv.job_number, inv.job_title]
    .filter(Boolean).join(' · ');
  const isRest = !isDraft && !isStorno && !isCancelled && Number(inv.prior_payments_gross || 0) > 0.005;
  const due = isDraft ? '' : dueLabel(inv, t);
  const stornoPaid = isStorno && Math.abs(paid) > 0.005;

  const status = isDraft ? 'draft'
    : isCancelled ? 'cancelled' : isStorno ? 'storno' : (inv.payment_status || inv.status || 'issued');
  const pillCls = {
    paid: 'status-done',
    issued: 'status-pending',
    partial: 'bg-amber/15 text-amber-text border border-amber/40',
    overdue: 'bg-red-warn/10 text-red-text border border-red-warn/30',
    storno: 'bg-red-warn/10 text-red-text border border-red-warn/30',
    cancelled: 'bg-ink-muted/15 text-ink-muted border border-ink-muted/30 line-through',
    draft: 'bg-ink-muted/15 text-ink-muted border border-ink-muted/30',
  }[status] || 'status-pending';

  return (
    <div
      className={`card-lg ${isCancelled ? 'opacity-60' : ''} ${isStorno ? 'border-l-4 border-red-warn' : isExternal ? 'border-l-4 border-[#6366f1]' : ''}`}
      data-testid={`myinv-row-${inv.id}`}
    >
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1 flex-wrap">
            <p className={`font-mono text-sm ${isCancelled ? 'line-through text-ink-muted' : 'text-ink'}`}>
              {inv.invoice_number || t('myinv_no_number_yet')}
            </p>
            <span className={`status-pill text-xs ${pillCls}`}>
              {t(`myinv_status_${status}`) || status}
            </span>
            {isExternal && (
              <span className="inline-flex items-center gap-1 text-xs font-bold px-2 py-0.5 rounded-full bg-[#6366f1]/12 text-[#4f46e5] border border-[#6366f1]/30" data-testid={`myinv-external-badge-${inv.id}`}>
                <Globe size={10} /> {t('myinv_external_badge')}
              </span>
            )}
            {isStorno && (
              <span className="text-xs text-ink-muted">↺ {inv.storno_of_invoice_number}</span>
            )}
            {isCancelled && (
              <span className="text-xs text-ink-muted">→ {inv.cancelled_by_storno_number}</span>
            )}
          </div>
          <p className="text-sm text-ink-soft">{inv.customer_snapshot?.name || '—'}</p>
          {kindLine && <p className="text-xs text-ink-muted break-words" data-testid={`myinv-kind-${inv.id}`}>{kindLine}</p>}
          <p className="text-xs text-ink-muted">
            {isDraft ? t('myinv_draft_hint')
              : <>{fmtDate(inv.invoice_date)}{due && ` · ${due}`}</>}
          </p>
          {/* The reminders sent, recorded by the dunning screen. */}
          {!isDraft && inv.last_reminder_level && (
            <p className="text-xs text-ink-muted" data-testid={`myinv-reminder-${inv.id}`}>
              {t('overdue_last_sent', {
                level: t(`overdue_stage_${inv.last_reminder_level}`),
                date: fmtDate(inv.last_reminder_on),
              })}
            </p>
          )}
        </div>
        <div className="text-right">
          <p className={`text-xl font-headings font-bold ${isStorno ? 'text-red-warn' : 'text-ink'}`}>{fmtEur(brutto)}</p>
          {isRest && (
            <p className="text-xs text-ink mt-0.5" data-testid={`myinv-rest-${inv.id}`}>
              {t('myinv_rest')} <b>{fmtEur(outstanding)}</b>
            </p>
          )}
          {isPartial && (
            <p className="text-xs text-ink-muted mt-0.5">
              {t('myinv_paid_of').replace('{p}', fmtEur(paid)).replace('{t}', fmtEur(brutto))}
            </p>
          )}
        </div>
      </div>

      {/* Payment progress bar (only when partial) */}
      {isPartial && (
        <div className="mt-2" data-testid={`myinv-progress-${inv.id}`}>
          <div className="h-1.5 bg-cream-deep rounded-full overflow-hidden">
            <div className="h-full bg-amber transition-all" style={{ width: `${paidPct}%` }} />
          </div>
          <p className="text-xs text-ink-muted mt-1">{t('myinv_outstanding')}: <span className="font-bold text-red-warn">{fmtEur(outstanding)}</span></p>
        </div>
      )}

      {creditHeld && (
        <div className="mt-2 rounded-[10px] bg-amber/10 border border-amber/30 p-2.5 flex items-center justify-between gap-2 flex-wrap"
             data-testid={`myinv-credit-${inv.id}`}>
          <p className="text-xs text-ink flex-1 min-w-[12rem]">{t('myinv_credit_open', { v: fmtEur(paid) })}</p>
          <button type="button" onClick={onRefund} disabled={busy}
                  className="inline-flex items-center gap-1 px-3 h-11 rounded-md text-xs font-bold border border-amber/40 bg-paper text-amber-text hover:bg-amber/15"
                  data-testid={`myinv-refund-${inv.id}`}>
            <Banknote size={12} /> {t('myinv_refund_add')}
          </button>
        </div>
      )}
      {stornoPaid && (
        <div className="mt-2 rounded-[10px] bg-amber/10 border border-amber/30 p-2.5 flex items-center justify-between gap-2 flex-wrap"
             data-testid={`myinv-storno-paid-${inv.id}`}>
          <p className="text-xs text-ink flex-1 min-w-[12rem]">{t('myinv_storno_payment_check', { v: fmtEur(paid) })}</p>
          <button type="button" onClick={onAddPayment} disabled={busy}
                  className="inline-flex items-center gap-1 px-3 h-11 rounded-md text-xs font-bold border border-amber/40 bg-paper text-amber-text hover:bg-amber/15">
            <CreditCard size={12} /> {t('myinv_payments_view')}
          </button>
        </div>
      )}

      {/* Action row — compact icon-only primary actions + dropdown for destructive */}
      <div className="flex items-center justify-between flex-wrap gap-x-2 gap-y-2 mt-3 pt-2 border-t border-sm-border" data-testid={`myinv-actions-${inv.id}`}>
        {/* LEFT: read-only icons (Preview, Download, Share) */}
        <div className="flex items-center flex-wrap gap-x-1 gap-y-2">
          {/* Opens this draft, not a new one. The link went to the job's
              editor, which drew up a fresh draft every time it was pressed. */}
          {isDraft && inv.job_id && (
            <Link to={`/jobs/${inv.job_id}/invoice?invoice=${inv.id}`} className="btn-secondary text-xs"
                  data-testid={`myinv-continue-${inv.id}`}>
              <FileText size={12} className="inline mr-1" />{t('myinv_continue_draft')}
            </Link>
          )}
          {isDraft && !inv.job_id && (
            <Link to={`/invoices/${inv.id}/edit`} className="btn-secondary text-xs"
                  data-testid={`myinv-continue-${inv.id}`}>
              <FileText size={12} className="inline mr-1" />{t('myinv_finish_draft')}
            </Link>
          )}
          {isDraft && (
            <button type="button" onClick={onDeleteDraft} disabled={busy}
                    className="inline-flex items-center gap-1 px-3 h-11 rounded-md text-xs font-semibold text-red-text hover:bg-red-warn/10"
                    data-testid={`myinv-delete-${inv.id}`}>
              <Trash2 size={12} /> {t('myinv_delete_draft')}
            </button>
          )}
          {!isDraft && (<>
          <button
            onClick={onPreview}
            disabled={busy}
            className="inline-flex items-center justify-center shrink-0 w-11 h-11 rounded-md text-ink-soft hover:bg-cream-deep hover:text-ink transition-colors disabled:opacity-50"
            title={t('myinv_btn_preview')}
            aria-label={t('myinv_btn_preview')}
            data-testid={`myinv-preview-${inv.id}`}
          >
            {busy ? <Loader2 size={17} className="animate-spin" /> : <Eye size={17} />}
          </button>
          <button
            onClick={onDownload}
            disabled={busy}
            className="inline-flex items-center justify-center shrink-0 w-11 h-11 rounded-md text-ink-soft hover:bg-cream-deep hover:text-ink transition-colors disabled:opacity-50"
            title={t('myinv_btn_download')}
            aria-label={t('myinv_btn_download')}
            data-testid={`myinv-download-${inv.id}`}
          >
            <Download size={17} />
          </button>
          <button
            onClick={onShare}
            disabled={busy}
            className="inline-flex items-center justify-center shrink-0 w-11 h-11 rounded-md text-ink-soft hover:bg-cream-deep hover:text-ink transition-colors disabled:opacity-50"
            title={t('myinv_btn_share')}
            aria-label={t('myinv_btn_share')}
            data-testid={`myinv-share-${inv.id}`}
          >
            <Share2 size={17} />
          </button>
          {/* The Rechnung-Akte: history, reminders and the document. */}
          <button
            onClick={onOpen}
            className="inline-flex items-center justify-center shrink-0 w-11 h-11 rounded-md text-ink-soft hover:bg-cream-deep hover:text-ink transition-colors"
            title={t('rsr_open')}
            aria-label={t('rsr_open')}
            data-testid={`myinv-open-${inv.id}`}
          >
            <FolderOpen size={17} />
          </button>
          </>)}
        </div>

        {/* RIGHT: payment-state actions */}
        <div className="flex items-center gap-1.5 ml-auto">
          {!isDraft && !isStorno && !isCancelled && !isFullyPaid && (
            <>
              <button
                onClick={onAddPayment}
                disabled={busy}
                className="inline-flex items-center gap-1 px-2.5 min-w-[44px] justify-center h-11 rounded-md text-xs font-bold border border-amber/40 bg-amber/5 text-amber-text hover:bg-amber/15 transition-colors"
                data-testid={`myinv-online-payment-${inv.id}`}
                title={t('myinv_payment_add')}
                aria-label={t('myinv_payment_add')}
              >
                {/* "Online-Zahlung" was the label, on the one button that
                    opens the dialog for recording a payment received. */}
                <CreditCard size={12} />
                <span className="hidden xs:inline sm:inline">{t('myinv_payment_add')}</span>
              </button>
              <button
                onClick={onMarkPaid}
                disabled={busy}
                className="inline-flex items-center gap-1 px-2.5 h-11 rounded-md text-xs font-bold border border-green-pos/40 bg-green-pos/5 text-green-text hover:bg-green-pos/15 transition-colors"
                data-testid={`myinv-paid-${inv.id}`}
              >
                <CheckCircle2 size={12} /> {t('myinv_btn_paid')}
              </button>
            </>
          )}
          {!isDraft && isFullyPaid && (
            <span className="inline-flex items-center gap-1 px-2.5 h-11 text-xs font-bold text-green-text">
              <CheckCircle2 size={12} /> {t('myinv_status_paid')}
            </span>
          )}
          {!isDraft && !isStorno && !isCancelled && (
            <button
              onClick={onStorno}
              disabled={busy}
              className="inline-flex items-center justify-center shrink-0 w-11 h-11 rounded-md text-red-text hover:bg-red-warn/10 transition-colors"
              title={t('myinv_btn_storno')}
              aria-label={t('myinv_btn_storno')}
              data-testid={`myinv-storno-${inv.id}`}
            >
              <Ban size={17} />
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
