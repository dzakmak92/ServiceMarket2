import React, { useEffect, useMemo } from 'react';
import {
  Search, Download, Plus, FileSpreadsheet, CheckCircle2, Loader2, ArrowDown, ArrowUp,
} from 'lucide-react';
import LoadError from '../../../components/LoadError';
import AdminPagination from '../../../components/admin/AdminPagination';
import { apiBase } from '../../../api/client';
import useIsBoss from '../../../hooks/useIsBoss';
import { fmtEur } from '../../../utils/money';
import { Tag, LINE, SUNK, useWide } from '../arbeit/ui';
import { ValueStrip, Seg, LevelDots, SBtn, STRONG } from './ui';
import DetailPanel from './DetailPanel';
import {
  MAIN_TABS, MORE_TABS, rowState, dunningDots, pageSums, overdueSummary, draftSummary,
} from './rechnungenLogic';
import { bare2, ddmm, monthName } from './format';
import OwnerLink from '../../../components/OwnerLink';

/* Tag words per row state. */
export const STATE_LABEL = {
  draft: 'myinv_status_draft', sent: 'rsr_st_sent', partial: 'rsr_st_partial', paid: 'rsr_st_paid',
  overdue: 'rsr_st_overdue', storno: 'rsr_st_storno', cancelled: 'myinv_status_cancelled',
};

export const TYPE_LABEL = {
  abschlag: 'rsr_type_abschlag', schluss: 'rsr_type_schluss', storno: 'rsr_type_storno',
};

/** "1 Rechnung" / "3 Rechnungen". */
export const nInv = (t, n) => t(n === 1 ? 'rsr_one_invoice' : 'myinv_count', { n });

/**
 * Rechnungen on the desktop (≥ 1024 px), as the design draws it: the
 * figures strip, the table with its filter bar and footer sums, and beside
 * it the panel of the selected invoice. Below 1200 px the panel goes and a
 * row opens the Rechnung-Akte directly; below 1361 px the table drops the
 * Auftrag and Datum columns into the Kunde cell.
 *
 * Presentational: the page (MyInvoicesPage) owns loading, the filters, the
 * dialogs and every action; this file only lays them out.
 */
export default function RechnungenDesk(p) {
  const boss = useIsBoss();
  const {
    t, rows, loading, error, failed, total, page, perPage, setPage, setPerPage,
    statusFilter, setStatusFilter, sourceFilter, setSourceFilter, search, setSearch,
    year, setYear, month, setMonth, MONTHS, sortBy, sortOrder, sortOn,
    stats, counts, overdueList, drafts, busy, exporting, justCreated,
    selId, setSelId, act, stamp, pro,
  } = p;
  const full = useWide('(min-width: 1361px)');
  const panel = useWide('(min-width: 1200px)');

  const ovById = useMemo(() => Object.fromEntries((overdueList || []).map((r) => [r.id, r])), [overdueList]);
  const ov = overdueSummary(overdueList);
  const dr = draftSummary(drafts);
  const sums = pageSums(rows);
  const yr = year || new Date().getFullYear();

  /* The panel always shows a row of the list on screen: the chosen one if
     it is still there, else the first. */
  const sel = (!failed && rows.find((r) => r.id === selId)) || null;
  useEffect(() => {
    if (!loading && rows.length && !rows.some((r) => r.id === selId)) setSelId(rows[0].id);
  }, [loading, rows, selId, setSelId]);

  /* A figure that is not known is a dash, never € 0,00. */
  const eur = (v) => (v == null ? '–' : fmtEur(v));
  const strip = [
    { key: 'open', label: t('rsr_v_open'), value: eur(stats?.pending_brutto), sub: stats ? nInv(t, stats.pending_count || 0) : '–' },
    { key: 'overdue', label: t('rsr_v_overdue'), value: eur(overdueList && ov.sum), tone: ov.count ? 'bad' : '',
      sub: !overdueList ? '–' : ov.count ? `${nInv(t, ov.count)} · ${t('rsr_days', { n: ov.maxDays })}` : t('rsr_v_none') },
    { key: 'issued', label: t('rsr_v_issued', { y: yr }), value: eur(stats?.issued_brutto),
      sub: !stats ? '–' : `${nInv(t, stats.issued_count || 0)} · ${monthName(new Date(), 'short')} ${fmtEur(stats.this_month_brutto)}` },
    { key: 'paid', label: t('rsr_v_paid', { y: yr }), value: eur(stats?.paid_brutto), tone: 'ok',
      sub: !stats ? '–' : t('rsr_v_paid_sub', { n: stats.paid_count || 0 }) },
    { key: 'drafts', label: t('rsr_v_drafts'), value: eur(drafts && dr.sum),
      sub: !drafts ? '–' : t(dr.count === 1 ? 'rsr_v_draft_one' : 'rsr_v_drafts_sub', { n: dr.count }) },
  ];

  const tabOpts = MAIN_TABS.map((k) => ({ key: k, label: t(`rsr_tab_${k}`), count: counts?.[k] }));
  const moreValue = MORE_TABS.includes(statusFilter) ? statusFilter : '';

  const colsFull = ['128px', '', '', '58px', '66px', '108px', '116px', '100px'];
  const colsCompact = ['120px', '', '66px', '104px', '112px', '96px'];
  const cols = full ? colsFull : colsCompact;

  const openRow = (r) => (r.status === 'draft' ? act.editDraft(r) : act.openAkte(r));
  const pick = (r) => (panel ? setSelId(r.id) : openRow(r));

  const SortTh = ({ k, children, right }) => {
    const on = sortBy === k;
    return (
      <th className={`${right ? 'text-right' : 'text-left'} p-0`} aria-sort={on ? (sortOrder === 'asc' ? 'ascending' : 'descending') : undefined}>
        <button type="button" onClick={() => sortOn(k)} data-testid={`myinv-sort-${k}`}
                className={`w-full h-full inline-flex items-center gap-1 px-2 py-[9px] font-semibold hover:text-ink ${right ? 'justify-end' : ''} ${on ? 'text-ink' : ''}`}>
          {children}
          {on && (sortOrder === 'asc' ? <ArrowUp size={12} aria-hidden="true" /> : <ArrowDown size={12} aria-hidden="true" />)}
        </button>
      </th>
    );
  };

  return (
    <div className="min-h-screen bg-cream pb-12" data-testid="rsr-desk">
      <div className="px-6 xl:px-8 py-6 max-w-[1500px] mx-auto">
        {/* ── head ───────────────────────────────────────────────── */}
        <div className="flex items-end justify-between gap-4 mb-3.5 flex-wrap">
          <div className="min-w-0">
            <p className="text-[13px] leading-[18px] text-ink-muted mb-1">{t('rsr_intro')}</p>
            <h1 className="font-headings font-bold text-[28px] leading-[34px] text-ink" data-testid="rsr-title">{t('side_invoices')}</h1>
          </div>
          <div className="flex items-center gap-2 flex-wrap">
            {boss && <SBtn onClick={act.exportZip} disabled={exporting} data-testid="myinv-export-all-pdf" title={t('myinv_export_all_pdf')}>
              {exporting ? <Loader2 size={17} className="animate-spin" aria-hidden="true" /> : <Download size={17} aria-hidden="true" />}
              {t('rsr_export_zip')}
            </SBtn>}
            {boss && <SBtn as="a" href={`${apiBase}/api/tax/exports/revenue.csv?year=${yr}`} data-testid="rsr-revenue-csv"
                  title={t('rsr_revenue_csv_hint')}>
              <FileSpreadsheet size={17} aria-hidden="true" />{t('rsr_revenue_csv', { y: yr })}
            </SBtn>}
            <SBtn onClick={act.newExternal} data-testid="myinv-new-external-btn" title={t('myinv_new_external')}>
              <Plus size={17} aria-hidden="true" />{t('rsr_new')}
            </SBtn>
          </div>
        </div>

        {justCreated && (
          <div className="rounded-xl border border-green-pos/40 bg-green-pos/10 p-3 mb-3.5 flex items-center gap-2 text-sm text-green-text" data-testid="myinv-created-banner">
            <CheckCircle2 size={14} /> {t('myinv_created')}
          </div>
        )}

        {error && !failed && <LoadError compact error={error} onRetry={act.reload} className="mb-2" />}
        <ValueStrip items={strip} testid="myinv-stats-grid" />

        {/* ── table + panel ─────────────────────────────────────── */}
        <div className={`grid gap-4 items-start ${panel ? (full ? 'grid-cols-[minmax(0,1fr)_340px]' : 'grid-cols-[minmax(0,1fr)_300px]') : 'grid-cols-1'}`}>
          <section className="bg-paper rounded-2xl overflow-hidden min-w-0" style={{ border: `1px solid ${LINE}` }} data-testid="rsr-table-card">
            <div className="flex items-center gap-2.5 px-3 py-2.5 flex-wrap" style={{ borderBottom: `1px solid ${LINE}` }}>
              <label className="relative flex-1 min-w-[150px] max-w-[260px]">
                <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-ink-muted pointer-events-none" aria-hidden="true" />
                <input value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }}
                       placeholder={t('rsr_search_ph')} aria-label={t('rsr_search_ph')}
                       className="w-full h-9 pl-9 pr-3 rounded-[10px] bg-paper text-[14px] text-ink placeholder:text-ink-muted outline-none focus:ring-2 focus:ring-teal/30"
                       style={{ border: `1px solid ${STRONG}` }} data-testid="myinv-search" />
              </label>
              <Seg small options={tabOpts} value={statusFilter} testid="myinv-filter"
                   onChange={(k) => { setStatusFilter(k); setPage(1); }} />
            </div>
            <div className="flex items-center gap-2 px-3 py-2 flex-wrap text-[12.5px] text-ink-muted" data-testid="myinv-period-filter"
                 style={{ borderBottom: `1px solid ${LINE}`, background: '#fffcf6' }}>
              <select value={moreValue} onChange={(e) => { setStatusFilter(e.target.value || 'all'); setPage(1); }}
                      className="h-8 rounded-lg px-2 bg-paper text-[12.5px] text-ink" style={{ border: `1px solid ${LINE}` }}
                      aria-label={t('rsr_more_filters')} data-testid="myinv-filter-more">
                <option value="">{t('rsr_more_filters')}</option>
                {MORE_TABS.map((k) => <option key={k} value={k}>{t(`rsr_tab_${k}`)}</option>)}
              </select>
              <span className="ml-1 font-semibold">{t('period')}</span>
              <select value={year || ''} aria-label={t('period')}
                      onChange={(e) => { setYear(e.target.value ? parseInt(e.target.value, 10) : null); setMonth(null); setPage(1); }}
                      className="h-8 rounded-lg px-2 bg-paper text-[12.5px] text-ink" style={{ border: `1px solid ${LINE}` }}
                      data-testid="myinv-filter-year">
                <option value="">{t('all_years')}</option>
                {Array.from({ length: 5 }, (_, i) => new Date().getFullYear() - i).map((y) => <option key={y} value={y}>{y}</option>)}
              </select>
              {year && (
                <select value={month || ''} aria-label={t('inv_all_months')}
                        onChange={(e) => { setMonth(e.target.value ? parseInt(e.target.value, 10) : null); setPage(1); }}
                        className="h-8 rounded-lg px-2 bg-paper text-[12.5px] text-ink" style={{ border: `1px solid ${LINE}` }}
                        data-testid="myinv-filter-month">
                  <option value="">{t('inv_all_months')}</option>
                  {MONTHS.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}
                </select>
              )}
              <span className="ml-1 font-semibold">{t('myinv_source_label')}</span>
              <span data-testid="myinv-source-filter">
                <Seg small value={sourceFilter} testid="myinv-source"
                     onChange={(k) => { setSourceFilter(k); setPage(1); }}
                     options={[
                       { key: 'all', label: t('myinv_source_all') },
                       { key: 'servicemarket', label: t('rsr_source_jobs') },
                       { key: 'external', label: t('myinv_source_external') },
                     ]} />
              </span>
              <span className="ml-auto whitespace-nowrap" data-testid="myinv-total-count">{t('myinv_count', { n: failed || total == null ? '–' : total })}</span>
            </div>

            <table className="w-full table-fixed border-separate border-spacing-0" data-testid="rsr-table">
              <colgroup>{cols.map((w, i) => <col key={i} style={w ? { width: w } : undefined} />)}</colgroup>
              <thead>
                <tr className="text-[12px] leading-4 text-ink-muted [&>th]:whitespace-nowrap" style={{ background: SUNK }}>
                  <SortTh k="invoice_number"><span className="pl-1.5">{t('rsr_col_nr')}</span></SortTh>
                  <SortTh k="customer">{t('rsr_col_customer')}</SortTh>
                  {full && <th className="text-left font-semibold px-2 py-[9px]">{t('rsr_col_job')}</th>}
                  {full && <SortTh k="invoice_date">{t('rsr_col_date')}</SortTh>}
                  <SortTh k="due_date">{t('rsr_col_due')}</SortTh>
                  <SortTh k="total_brutto" right>{t('rsr_col_amount')}</SortTh>
                  <th className="text-left font-semibold px-2 py-[9px]">{t('rsr_col_status')}</th>
                  <th className="text-left font-semibold px-2 pr-3.5 py-[9px]">{t('rsr_col_level')}</th>
                </tr>
              </thead>
              <tbody>
                {loading ? (
                  <tr><td colSpan={cols.length} className="py-14 text-center" style={{ borderTop: `1px solid ${STRONG}` }}>
                    <Loader2 size={22} className="text-teal animate-spin inline" />
                  </td></tr>
                ) : failed ? (
                  <tr><td colSpan={cols.length} style={{ borderTop: `1px solid ${STRONG}` }}>
                    <LoadError error={error} onRetry={act.reload} className="!border-0 !shadow-none" />
                  </td></tr>
                ) : rows.length === 0 ? (
                  <tr><td colSpan={cols.length} className="px-4 py-10 text-center" style={{ borderTop: `1px solid ${STRONG}` }} data-testid="myinv-empty">
                    <p className="text-[14px] font-semibold text-ink">{t('myinv_empty_title')}</p>
                    <p className="text-[13px] text-ink-muted mt-1">{t('myinv_empty_help')}</p>
                  </td></tr>
                ) : rows.map((r, i) => (
                  <Row key={r.id} r={r} t={t} full={full} first={i === 0} sel={panel && sel?.id === r.id}
                       ovRow={ovById[r.id]} busy={busy === r.id}
                       onPick={() => pick(r)} onOpen={() => openRow(r)} />
                ))}
              </tbody>
              {!loading && !failed && rows.length > 0 && (
                <tfoot>
                  <tr className="text-[13.5px] font-semibold text-ink" style={{ background: SUNK }} data-testid="rsr-sums">
                    <td colSpan={full ? 5 : 3} className="pl-3.5 pr-2 h-[46px] truncate">
                      {t(total > rows.length ? 'rsr_sum_page' : 'rsr_sum_all', { n: sums.count })}
                      {' '}<span className="font-medium text-ink-muted">{t('rsr_sum_no_drafts')}</span>
                    </td>
                    <td className="px-2 text-right tabular-nums whitespace-nowrap">{bare2(sums.gross)}</td>
                    <td colSpan={2} className="pr-3.5 pl-2 text-right font-medium whitespace-nowrap">
                      {t('rsr_sum_open')} <b className="font-semibold tabular-nums">{bare2(sums.open)}</b>
                    </td>
                  </tr>
                </tfoot>
              )}
            </table>
            <div className="px-3.5" style={{ borderTop: `1px solid ${LINE}` }}>
              <AdminPagination page={page} perPage={perPage} total={total}
                               onPageChange={setPage} onPerPageChange={setPerPage} sizes={[20, 50, 100]} />
            </div>
          </section>

          {panel && (
            <aside className="min-w-0 sticky top-20" data-testid="rsr-panel">
              {sel ? (
                <DetailPanel key={sel.id} inv={sel} t={t} act={act} busy={busy === sel.id}
                             ovRow={ovById[sel.id] || null} stamp={stamp} pro={pro} />
              ) : (
                <div className="bg-paper rounded-2xl p-8 text-center text-[13.5px] text-ink-muted" style={{ border: `1px solid ${LINE}` }}>
                  {loading ? <Loader2 size={20} className="text-teal animate-spin inline" /> : failed ? '–' : t('rsr_pick')}
                </div>
              )}
            </aside>
          )}
        </div>

        <OwnerLink to="/billing" className="block text-center text-xs text-ink-muted hover:text-teal mt-6 underline">
          {t('myinv_manage_toolkit')}
        </OwnerLink>
      </div>
    </div>
  );
}

/* ── one row ──────────────────────────────────────────────────────────── */

function Row({ r, t, full, first, sel, ovRow, busy, onPick, onOpen }) {
  const s = rowState(r);
  const dots = dunningDots(r, { overdue: s.key === 'overdue', waiting: !!ovRow?.next_reminder_from });
  const isDraft = s.key === 'draft';
  const ext = !r.job_id;
  const kindLine = [TYPE_LABEL[r.type] ? t(TYPE_LABEL[r.type]) : null, r.job_number || (ext ? t('myinv_external_badge') : null)]
    .filter(Boolean).join(' · ');
  const cell = 'px-2 align-middle';
  const bt = { borderTop: `1px solid ${first ? STRONG : LINE}` };
  const small = 'block text-[12px] leading-4 font-medium text-ink-muted truncate';
  const tagText = s.key === 'overdue' ? t('rsr_st_overdue') : t(STATE_LABEL[s.key]);
  return (
    <tr tabIndex={0} data-testid={`myinv-row-${r.id}`} data-state={s.key} aria-selected={sel || undefined}
        onClick={onPick} onDoubleClick={onOpen}
        onKeyDown={(e) => { if (e.key === 'Enter') onOpen(); if (e.key === ' ') { e.preventDefault(); onPick(); } }}
        className={`cursor-pointer text-[13.5px] leading-[18px] h-[52px] outline-none focus-visible:[&>td]:bg-[#fbf3e4] ${
          sel ? '[&>td]:bg-[#d9e7eb]' : 'hover:[&>td]:bg-[#fbf3e4]'} ${isDraft || s.key === 'cancelled' ? 'text-ink-muted' : 'text-ink'}`}>
      <td className="pl-3.5 pr-2 align-middle whitespace-nowrap overflow-hidden" style={{ ...bt, boxShadow: sel ? 'inset 3px 0 0 #2d6a7f' : undefined }}>
        <span className={`font-semibold tabular-nums tracking-[0.01em] ${s.key === 'cancelled' ? 'line-through' : ''}`}>
          {r.invoice_number || t('myinv_status_draft')}
        </span>
        {!full && r.invoice_date && <small className={small}>{ddmm(r.invoice_date)}</small>}
        {busy && <Loader2 size={12} className="inline ml-1 animate-spin text-teal" />}
      </td>
      <td className={cell} style={bt}>
        <span className="block line-clamp-2 leading-[17px]" title={r.customer_snapshot?.name || ''}>{r.customer_snapshot?.name || '—'}</span>
        {!full && <small className={small} title={r.job_title || ''}>{r.job_title || kindLine}</small>}
        {ext && !full && <span className="sr-only" data-testid={`myinv-external-badge-${r.id}`}>{t('myinv_external_badge')}</span>}
      </td>
      {full && (
        <td className={cell} style={bt} title={r.job_title || ''}>
          <span className="block truncate">{r.job_title || (ext ? t('rsr_external_invoice') : '—')}</span>
          <small className={small} data-testid={ext ? `myinv-external-badge-${r.id}` : undefined}>{kindLine}</small>
        </td>
      )}
      {full && <td className={`${cell} whitespace-nowrap tabular-nums`} style={bt}>{r.invoice_date ? ddmm(r.invoice_date) : '–'}</td>}
      <td className={`${cell} whitespace-nowrap tabular-nums ${s.key === 'overdue' ? 'text-[#ab3c4a] font-semibold' : ''}`} style={bt}>
        {isDraft || !r.due_date ? '–' : ddmm(r.due_date)}
        {s.key === 'overdue' && <small className="block text-[12px] leading-4 font-medium text-[#ab3c4a]">{t('rsr_days', { n: s.late })}</small>}
      </td>
      <td className={`${cell} text-right whitespace-nowrap tabular-nums`} style={bt}>
        <b className={`font-semibold ${s.key === 'storno' ? 'text-[#ab3c4a]' : ''}`}>{bare2(r.brutto_total)}</b>
        <small className={small}>{t('rsr_net')} {bare2(r.netto_total)}</small>
      </td>
      <td className={`${cell} overflow-hidden`} style={bt}>
        {isDraft
          ? <span className="inline-flex items-center h-[22px] px-2 rounded-md text-[12px] font-semibold text-ink-muted" style={{ boxShadow: `inset 0 0 0 1px ${STRONG}` }}>{tagText}</span>
          : <Tag tone={s.tone} testid={`rsr-tag-${r.id}`}>{tagText}</Tag>}
        {(s.key === 'partial' || (s.key === 'overdue' && s.paid > 0.005)) && (
          <small className={small}>{t('rsr_open_amount', { v: bare2(s.open) })}</small>
        )}
      </td>
      <td className="pl-2 pr-3.5 align-middle whitespace-nowrap overflow-hidden" style={bt}
          title={r.last_reminder_level ? t('overdue_last_sent', { level: t(`overdue_stage_${r.last_reminder_level}`), date: ddmm(r.last_reminder_on) }) : undefined}>
        {dots.sent || dots.due
          ? <LevelDots sent={dots.sent} due={dots.due} label={t('rsr_level_n', { n: dots.stage })} testid={`myinv-reminder-${r.id}`} />
          : <span className="text-ink-muted">–</span>}
      </td>
    </tr>
  );
}
