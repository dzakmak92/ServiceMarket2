import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import useIsBoss from '../../../hooks/useIsBoss';
import { toast } from 'sonner';
import { Calculator, FileText, Loader2, Pencil, Plus, RefreshCw, Search, Trash2 } from 'lucide-react';
import api from '../../../api/client';
import { useLang } from '../../../contexts/LangContext';
import AiQuoteButton from '../../../components/pro/aiquote/AiQuoteButton';
import { useCalcDrafts } from '../../../components/pro/CalcDraftList';
import { removeDraft, restoreDraft, clearCurrentDraft } from '../../../utils/calcDrafts';
import { fmtEur } from '../../../utils/money';
import { positionLines } from '../estimateCardLogic';
import { discountOf } from '../EstimateCards';
import { Box, Btn, Chips, GroupHead, KV, NextStep, Tag, LINE } from '../arbeit/ui';
import { Chain, FigRow, SegBar } from './ui';
import {
  chainOf, customerName, draftCounts, draftPositions, draftTag, draftTitle, figures,
  overviewRows, quoteTag, rowMatches, segsOf, startTrade,
} from './kalkLogic';

/**
 * Kalkulation, desktop (design screen 05): the open calculations and the
 * ones that became a quote, list left and Akte right, as on Anfragen.
 *
 * Open calculations are the calc drafts (utils/calcDrafts, synced with
 * /api/calc/drafts); "als Angebot übernommen" are the quotes the estimator
 * wrote (isCalcQuote). Nothing here prices anything: "Weiter kalkulieren"
 * opens the calculator (/estimate/{trade}?draft=…) and "Neue Kalkulation"
 * opens it empty. Only on wide screens and only at a bare /estimate — any
 * query (?job=, ?customer=, ?into=, ?draft= …) still goes straight to the
 * calculator, and phones keep the doorway.
 */

const UNIT = { m2: 'm²', m3: 'm³' };
const unit = (u) => UNIT[u] || u || '';
const fmtQty = (v) => new Intl.NumberFormat('de-AT', { maximumFractionDigits: 2 }).format(Number(v) || 0);

function when(iso, lang, t) {
  if (!iso) return '';
  const d = new Date(iso);
  const now = new Date();
  const day = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
  const diff = Math.round((day(now) - day(d)) / 86400000);
  const hm = d.toLocaleTimeString(lang, { hour: '2-digit', minute: '2-digit' });
  if (diff === 0) return t('rsk_today_at', { t: hm });
  if (diff === 1) return t('rsk_yesterday_at', { t: hm });
  return d.toLocaleDateString(lang, { day: '2-digit', month: '2-digit' });
}

export default function KalkOverview() {
  const { t, lang } = useLang();
  const boss = useIsBoss();
  const navigate = useNavigate();
  const drafts = useCalcDrafts();
  const [quotes, setQuotes] = useState(null);
  const [meta, setMeta] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [failed, setFailed] = useState(false);
  const [filter, setFilter] = useState('all');
  const [query, setQuery] = useState('');
  const [sel, setSel] = useState(null);

  const load = () => {
    setFailed(false);
    api.get('/api/quotes').then(({ data }) => setQuotes(data?.quotes || []))
      .catch(() => { setQuotes([]); setFailed(true); });
  };
  useEffect(() => {
    load();
    let live = true;
    Promise.all([
      api.get('/api/estimate/catalogue', { params: { lang } }),
      api.get('/api/estimate/jobs', { params: { lang } }),
    ]).then(([{ data: m }, { data: j }]) => {
      if (!live) return;
      setMeta(m); setJobs(j?.jobs || []);
    }).catch(() => { if (live) setMeta({ trades: [] }); });
    return () => { live = false; };
  }, [lang]);

  const jobsByKey = useMemo(() => new Map(jobs.map((j) => [j.key, j])), [jobs]);
  const tradeLabel = (k) => (k === 'folierung' ? t('nav_folierung')
    : meta?.trades?.find((x) => x.key === k)?.label || k);
  const folAllowed = !!meta?.enabled_trades?.includes('folierung');

  const { open, quoted } = useMemo(() => overviewRows(drafts, quotes || []), [drafts, quotes]);
  const titleOf = (row) => (row.kind === 'draft'
    ? (draftTitle(row.draft, jobsByKey) || tradeLabel(row.draft.trade)) : (row.quote.title || ''));
  const shownOpen = open.filter((r) => rowMatches(r, query, titleOf(r)));
  const shownQuoted = quoted.filter((r) => rowMatches(r, query, titleOf(r)));
  const groups = [
    filter !== 'quoted' && { key: 'open', rows: shownOpen, right: shownOpen.length },
    filter !== 'open' && { key: 'quoted', rows: shownQuoted, right: shownQuoted.length },
  ].filter(Boolean);
  const visible = groups.flatMap((g) => g.rows);
  const current = visible.find((r) => r.id === sel) || visible[0] || null;

  const fig = useMemo(() => figures(drafts, quotes || []), [drafts, quotes]);
  const monthName = new Date().toLocaleDateString(lang, { month: 'long' });
  const ownTrades = (meta?.trades || []).map((x) => x.label);

  const startNew = () => {
    const tr = startTrade(meta, localStorage.getItem('est_trade'), folAllowed);
    if (!tr) {
      // Only the business itself can choose its trade.
      if (boss) navigate('/settings?tab=services_areas'); else toast.info(t('est_no_trade'));
      return;
    }
    /* The open calculation stays in the list; the calculator opens empty. */
    clearCurrentDraft();
    navigate(`/estimate/${tr}`);
  };
  const resume = (d) => navigate(`/estimate/${d.trade}?draft=${d.id}${d.jobId ? `&job=${d.jobId}` : ''}`);
  const del = (d) => {
    removeDraft(d.id);
    toast(t('rsk_draft_deleted'), { action: { label: t('undo'), onClick: () => restoreDraft(d) }, duration: 5000 });
  };

  const loading = quotes === null;

  return (
    <div className="min-h-screen bg-cream pb-12" data-testid="rsk-overview">
      <div className="px-6 xl:px-8 py-5 lg:py-6 max-w-[1500px] mx-auto">
        <div className="flex items-end gap-4 mb-4 flex-wrap">
          <h1 className="font-headings font-bold text-[28px] lg:text-[32px] leading-tight text-ink">
            {t('side_calc')}
          </h1>
          <p className="text-[14px] text-ink-muted pb-1">
            {t('rsk_intro', { trade: ownTrades.join(', ') || t('side_calc') })}
          </p>
          <div className="ml-auto flex gap-2">
            <AiQuoteButton />
            <Btn primary onClick={startNew} data-testid="rsk-new">
              <Plus size={17} aria-hidden="true" />{t('rsk_new')}
            </Btn>
          </div>
        </div>

        <FigRow testid="rsk-figs" items={[
          { key: 'open', label: t('rsk_f_open'), value: fig.open,
            sub: t('rsk_f_open_sub', { a: fig.withPrice, b: fig.waiting }) },
          { key: 'value', label: t('rsk_f_value'), value: fmtEur(fig.value), sub: t('rsk_net') },
          { key: 'month', label: t('rsk_f_month', { m: monthName }), value: fig.monthCount,
            sub: t('rsk_f_month_sub', { v: fmtEur(fig.monthNet) }) },
          { key: 'cat', lock: true, label: t('rsk_f_cat'), value: ownTrades.join(' + ') || '–',
            sub: t('rsk_f_cat_sub', { n: jobs.length }) },
        ]} />

        <div className="mt-4 grid grid-cols-[minmax(290px,340px)_minmax(0,1fr)] xl:grid-cols-[minmax(340px,420px)_minmax(0,1fr)] bg-paper rounded-xl overflow-hidden items-stretch min-h-[560px]"
             style={{ border: `1px solid ${LINE}` }}>
          <section className="min-w-0 flex flex-col" style={{ borderRight: `1px solid ${LINE}` }} data-testid="rsk-list">
            <div className="p-3.5 grid gap-2.5">
              <label className="flex items-center gap-2 h-10 px-3 rounded-[10px] bg-paper focus-within:outline focus-within:outline-2 focus-within:outline-teal"
                     style={{ border: '1px solid #9c8866' }}>
                <Search size={16} className="text-ink-muted shrink-0" aria-hidden="true" />
                <input type="search" value={query} onChange={(e) => setQuery(e.target.value)}
                       placeholder={t('rsk_search_ph')} aria-label={t('rsk_search_ph')}
                       data-testid="rsk-search"
                       className="flex-1 min-w-0 bg-transparent outline-none text-[14px] text-ink placeholder:text-ink-muted" />
              </label>
              <Chips value={filter} onChange={setFilter} testid="rsk-filter" options={[
                { key: 'all', label: t('rsk_all'), count: open.length + quoted.length },
                { key: 'open', label: t('rsk_open'), count: open.length },
                { key: 'quoted', label: t('rsk_quoted'), count: quoted.length },
              ]} />
            </div>
            {loading ? (
              <div className="flex justify-center py-12"><Loader2 size={22} className="text-teal animate-spin" /></div>
            ) : (
              groups.map((g) => (
                <div key={g.key} data-testid={`rsk-group-${g.key}`}>
                  <GroupHead label={t(g.key === 'open' ? 'rsk_g_open' : 'rsk_g_quoted')} right={g.right} />
                  {g.rows.length === 0 && (
                    <p className="px-4 py-4 text-[13px] text-ink-muted" data-testid={`rsk-empty-${g.key}`}>
                      {query ? t('rsk_none_found') : t(g.key === 'open' ? 'rsk_empty_open' : 'rsk_empty_quoted')}
                    </p>
                  )}
                  {g.rows.map((r) => (
                    <Row key={r.id} row={r} sel={current?.id === r.id} onPick={() => setSel(r.id)}
                         title={titleOf(r)} t={t} lang={lang} tradeLabel={tradeLabel} />
                  ))}
                </div>
              ))
            )}
            {failed && (
              <button type="button" onClick={load} data-testid="rsk-retry"
                      className="m-4 inline-flex items-center gap-1.5 self-start h-9 px-3.5 rounded-[10px] text-[13px] font-semibold text-teal bg-paper"
                      style={{ border: '1px solid #9c8866' }}>
                <RefreshCw size={14} aria-hidden="true" />{t('rsk_quotes_failed')}
              </button>
            )}
            <p className="mt-auto px-4 py-3 text-[12px] text-ink-muted" style={{ borderTop: `1px solid ${LINE}` }}>
              {t('rsk_foot', { trade: ownTrades.join(', ') || '–' })}
            </p>
          </section>
          <div className="min-w-0">
            {current ? (
              <Akte key={current.id} row={current} title={titleOf(current)} t={t} lang={lang}
                    jobsByKey={jobsByKey} tradeLabel={tradeLabel}
                    onResume={resume} onDelete={del} />
            ) : !loading && (
              <div className="p-10 text-center text-ink-muted" data-testid="rsk-akte-none">
                <Calculator size={28} className="mx-auto mb-2 opacity-60" aria-hidden="true" />
                <p className="text-[13.5px]">{t('rsk_none_yet')}</p>
                <Btn primary className="mt-4" onClick={startNew}>
                  <Plus size={16} aria-hidden="true" />{t('rsk_new')}
                </Btn>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

function Row({ row, sel, onPick, title, t, lang, tradeLabel }) {
  let tag; let sub; let amount;
  if (row.kind === 'draft') {
    const d = row.draft;
    tag = draftTag(d);
    const c = draftCounts(d);
    sub = [customerName(d.payload?.customer) || t('rsk_no_customer'), tradeLabel(d.trade)].join(' · ');
    amount = c.n === null || c.priced ? fmtEur(d.net || 0) : '–';
  } else {
    const q = row.quote;
    tag = quoteTag(q);
    sub = [q.customer_name || t('rsk_no_customer'), q.quote_number ? `→ ${q.quote_number}` : null]
      .filter(Boolean).join(' ');
    amount = fmtEur(q.net_total || 0);
  }
  return (
    <button type="button" onClick={onPick} data-testid="rsk-row" data-id={row.id}
            aria-current={sel || undefined}
            className={`w-full text-left grid grid-cols-[minmax(0,1fr)_auto] gap-x-3 gap-y-1 px-4 py-3 transition-colors duration-ui ${
              sel ? 'bg-[#d9e7eb]' : 'hover:bg-[#fcf6ea]'}`}
            style={{ borderBottom: `1px solid ${LINE}`, boxShadow: sel ? 'inset 3px 0 0 #2d6a7f' : undefined }}>
      <span className="flex items-center gap-2 min-w-0">
        <b className="text-[15px] font-semibold text-ink truncate">{title}</b>
        <Tag tone={tag.tone} className="shrink-0">{t(tag.key)}</Tag>
      </span>
      <span className="text-[14px] font-semibold tabular-nums text-ink text-right whitespace-nowrap">{amount}</span>
      <small className="flex items-center gap-2 text-[13px] text-ink-muted min-w-0">
        <SegBar states={segsOf(row)} />
        <span className="truncate">{sub}</span>
      </small>
      <small className="text-[12.5px] text-ink-muted text-right whitespace-nowrap">{when(row.at, lang, t)}</small>
    </button>
  );
}

const CHAIN_LABEL = { anfrage: 'rsk_s_anfrage', kalkulation: 'rsk_s_kalk', angebot: 'rsk_s_angebot',
                      auftrag: 'rsk_s_auftrag', rechnung: 'rsk_s_rechnung' };

function Akte({ row, title, t, lang, jobsByKey, tradeLabel, onResume, onDelete }) {
  const steps = chainOf(row).map((s) => ({
    key: s.key, state: s.state === 'todo' ? 'todo' : s.state, label: t(CHAIN_LABEL[s.key]),
    sub: s.sub ? t(s.sub[0], s.sub[1]) : '',
  }));
  return (
    <div className="p-5 xl:p-6 grid grid-cols-[minmax(0,1fr)] gap-4 min-w-0" data-testid="rsk-akte">
      {row.kind === 'draft'
        ? <DraftAkte d={row.draft} title={title} t={t} lang={lang} jobsByKey={jobsByKey}
                     tradeLabel={tradeLabel} onResume={onResume} onDelete={onDelete} steps={steps} />
        : <QuoteAkte q={row.quote} t={t} lang={lang} steps={steps} />}
    </div>
  );
}

function Head({ tag, title, meta, action }) {
  return (
    <div className="flex items-start gap-x-4 gap-y-2 flex-wrap">
      <div className="min-w-0 flex-1 basis-[260px]">
        {tag}
        <h2 className="mt-2 font-headings font-bold text-[24px] leading-tight text-ink" data-testid="rsk-akte-title">{title}</h2>
        {meta && <p className="mt-1 text-[13.5px] text-ink-muted">{meta}</p>}
      </div>
      {action}
    </div>
  );
}

function ChainBox({ steps }) {
  return (
    <div className="bg-paper rounded-xl px-4 pt-3.5 pb-2.5" style={{ border: `1px solid ${LINE}` }}>
      <Chain steps={steps} testid="rsk-chain" />
    </div>
  );
}

function DraftAkte({ d, title, t, lang, jobsByKey, tradeLabel, onResume, onDelete, steps }) {
  const c = draftCounts(d);
  const tag = draftTag(d);
  const cust = d.payload?.customer;
  const pos = draftPositions(d, jobsByKey);
  const rates = new Set(pos.filter((p) => p.state.est).map((p) => Number(p.state.est?.vat?.rate)));
  const rate = rates.size === 1 ? [...rates][0] : null;
  const net = Number(d.net) || 0;
  const ready = c.n === null ? true : c.n > 0 && !c.unpriced;
  return (
    <>
      <Head tag={<Tag tone={tag.tone} testid="rsk-akte-tag">{t('rsk_tag_calc', { s: t(tag.key) })}</Tag>}
            title={title}
            meta={[customerName(cust) || t('rsk_no_customer'),
              [cust?.postal_code, cust?.city].filter(Boolean).join(' '),
              tradeLabel(d.trade), t('rsk_saved_at', { w: when(d.updatedAt, lang, t) })].filter(Boolean).join(' · ')}
            action={(
              <Btn onClick={() => onResume(d)} data-testid="rsk-resume">
                <Pencil size={16} aria-hidden="true" />{t('rsk_resume')}
              </Btn>
            )} />
      <ChainBox steps={steps} />
      <div className="grid grid-cols-[minmax(0,1fr)] xl:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)] gap-4 items-start">
        <Box title={<>{t('rsk_positions')}<span className="text-[12px] font-medium text-ink-muted">{c.n ?? ''}</span></>}
             testid="rsk-akte-positions">
          {c.n === null ? (
            <p className="text-[13px] text-ink-muted">{d.sub || t('rsk_open_to_see')}</p>
          ) : !pos.length ? (
            <p className="text-[13px] text-ink-muted">{t('rsk_no_positions')}</p>
          ) : (
            <div>
              {pos.map((p) => {
                const est = p.state.est;
                const amount = est ? discountOf(p.state, positionLines(est, p.state.excluded).net).net : null;
                return (
                  <div key={p.key} className="flex justify-between gap-3 py-2 text-[13.5px] leading-[19px]"
                       style={{ borderBottom: `1px solid ${LINE}` }}>
                    <div className="min-w-0">
                      <span className="block text-ink">{p.label}</span>
                      <small className={`block text-[12px] ${est ? 'text-ink-muted' : 'text-amber-text font-semibold'}`}>
                        {est ? `${fmtQty(est.qty)} ${unit(p.job?.unit)}` : t('rsk_qty_missing')}
                      </small>
                    </div>
                    <span className="tabular-nums whitespace-nowrap font-semibold">{amount != null ? fmtEur(amount) : '–'}</span>
                  </div>
                );
              })}
            </div>
          )}
        </Box>
        <div className="grid grid-cols-[minmax(0,1fr)] gap-4">
          <Box title={t('rsk_price')} testid="rsk-akte-price">
            <KV k={t('rsk_net_est')} v={fmtEur(net)} />
            {rate != null && rate > 0 && (
              <>
                <KV k={t('rsk_vat', { p: String(rate).replace('.', ',') })} v={fmtEur(net * rate / 100)} muted />
                <KV k={t('rsk_gross')} v={fmtEur(net * (1 + rate / 100))} sum />
              </>
            )}
            {c.unpriced > 0 && (
              <p className="mt-2 text-[12px] text-amber-text font-semibold">{t('rsk_qty_missing_n', { n: c.unpriced })}</p>
            )}
          </Box>
          <NextStep kicker={t('rsk_next')} testid="rsk-akte-next"
                    title={ready ? t('rsk_next_take') : t('rsk_next_qty')}
                    body={ready ? t('rsk_next_take_b') : t('rsk_next_qty_b', { n: c.unpriced || 0 })}>
            <button type="button" onClick={() => onResume(d)}
                    className="inline-flex items-center gap-2 h-10 px-4 rounded-[10px] text-[14px] font-semibold bg-cream text-ink">
              {t('rsk_resume')}
            </button>
            <button type="button" onClick={() => onDelete(d)} data-testid="rsk-delete"
                    className="inline-flex items-center gap-1.5 h-10 px-3 rounded-[10px] text-[13px] font-semibold text-cream/90 hover:text-cream">
              <Trash2 size={15} aria-hidden="true" />{t('rsk_delete')}
            </button>
          </NextStep>
        </div>
      </div>
    </>
  );
}

function QuoteAkte({ q, t, lang, steps }) {
  const [full, setFull] = useState(null);
  useEffect(() => {
    let live = true;
    api.get(`/api/quotes/${q.id}`).then(({ data }) => { if (live) setFull(data); })
      .catch(() => { if (live) setFull({ lines: null }); });
    return () => { live = false; };
  }, [q.id]);
  const tag = quoteTag(q);
  const lines = full?.lines || [];
  const shown = lines.slice(0, 12);
  const rate = new Set(lines.map((l) => Number(l.vat_rate)));
  const accepted = q.status === 'accepted';
  return (
    <>
      <Head tag={<Tag tone={tag.tone} testid="rsk-akte-tag">{t('rsk_tag_calc', { s: t('rsk_tag_quoted') })}</Tag>}
            title={q.title || q.quote_number || ''}
            meta={[q.customer_name || t('rsk_no_customer'), q.quote_number, q.job_number,
              when(q.created_at, lang, t)].filter(Boolean).join(' · ')}
            action={(
              <Btn as={Link} to={`/quotes/${q.id}`} primary data-testid="rsk-open-quote">
                <FileText size={16} aria-hidden="true" />{t('rsk_view_quote')}
              </Btn>
            )} />
      <ChainBox steps={steps} />
      <div className="grid grid-cols-[minmax(0,1fr)] xl:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)] gap-4 items-start">
        <Box title={<>{t('rsk_positions')}<span className="text-[12px] font-medium text-ink-muted">{full ? lines.length : ''}</span></>}
             testid="rsk-akte-positions">
          {!full ? <Loader2 size={18} className="animate-spin text-teal" /> : full.lines === null ? (
            <p className="text-[13px] text-ink-muted">{t('rsk_lines_failed')}</p>
          ) : (
            <div>
              {shown.map((l) => (
                <div key={l.id} className={`flex justify-between gap-3 py-2 text-[13.5px] leading-[19px] ${l.is_optional ? 'text-ink-muted' : ''}`}
                     style={{ borderBottom: `1px solid ${LINE}` }}>
                  <div className="min-w-0">
                    <span className="block text-ink">{l.description}</span>
                    <small className="block text-[12px] text-ink-muted">
                      {`${fmtQty(l.qty)} ${unit(l.unit)} × ${fmtEur(l.unit_price)}`}
                      {l.is_optional ? ` · ${t('rsk_optional')}` : ''}
                    </small>
                  </div>
                  <span className="tabular-nums whitespace-nowrap font-semibold">
                    {l.is_optional ? `(${fmtEur(l.net_amount)})` : fmtEur(l.net_amount)}
                  </span>
                </div>
              ))}
              {lines.length > shown.length && (
                <p className="pt-2 text-[12.5px] text-ink-muted">{t('rsk_more_lines', { n: lines.length - shown.length })}</p>
              )}
            </div>
          )}
        </Box>
        <div className="grid grid-cols-[minmax(0,1fr)] gap-4">
          <Box title={t('rsk_price')} testid="rsk-akte-price">
            <KV k={t('rsk_net')} v={fmtEur(q.net_total || 0)} />
            <KV k={rate.size === 1 ? t('rsk_vat', { p: String([...rate][0]).replace('.', ',') }) : t('rsk_vat_mixed')}
                v={fmtEur(q.vat_total || 0)} muted />
            <KV k={t('rsk_gross')} v={fmtEur(q.gross_total || 0)} sum />
          </Box>
          <NextStep kicker={t('rsk_next')} testid="rsk-akte-next"
                    title={t(accepted ? 'rsk_qn_accepted' : q.status === 'draft' ? 'rsk_qn_draft' : 'rsk_qn_sent')}
                    body={t(accepted ? 'rsk_qn_accepted_b' : q.status === 'draft' ? 'rsk_qn_draft_b' : 'rsk_qn_sent_b')}>
            <Link to={`/quotes/${q.id}`}
                  className="inline-flex items-center gap-2 h-10 px-4 rounded-[10px] text-[14px] font-semibold bg-cream text-ink">
              {t('rsk_view_quote')}
            </Link>
            {accepted && q.job_id && (
              <Link to={`/projects/${q.job_id}`} data-testid="rsk-open-job"
                    className="inline-flex items-center h-10 px-3 rounded-[10px] text-[13px] font-semibold text-cream/90 hover:text-cream">
                {t('rsk_to_job')}
              </Link>
            )}
          </NextStep>
        </div>
      </div>
    </>
  );
}
