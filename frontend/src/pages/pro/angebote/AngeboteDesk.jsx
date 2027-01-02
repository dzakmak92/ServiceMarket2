import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Plus, Search, FileText, ChevronRight, AlertCircle, Loader2 } from 'lucide-react';
import { fmtEur } from '../../../utils/money';
import { GroupHead, Tag, Btn, LINE, SUNK, TINT } from '../arbeit/ui';
import {
  chipOf, groupQuotes, chipCounts, quoteFigures, tagOf, whenOf,
} from './angeboteLogic';
import { FigRow, dayText } from './AkteParts';
import QuoteAkte from './QuoteAkte';
import LoadError from '../../../components/LoadError';

/**
 * Angebote on a desk (design 07, ≥ 1024 px): four figures, the list on the
 * left with search, chips and groups, the selected Angebot's Akte on the
 * right. Purely the layout: QuotesPage loads, acts and owns every dialog,
 * and hands its state and handlers down. The selection lives in the
 * address (?q=…), so a reload or a shared link opens the same quote.
 */
export default function AngeboteDesk({
  t, lang, quotes, loading, error, failed, retry, search, setSearch, drafts, draftList, tab, setTab, selected, select,
  moved, onMovedShow, onMovedUndo, on, busyId, shared, reloadKey, weekStrip,
}) {
  const now = useMemo(() => new Date(), []);
  const [chip, setChipState] = useState(() => chipOf(tab === 'drafts' ? 'open' : tab));
  const showDrafts = tab === 'drafts';
  const setChip = (c) => { setChipState(c); setTab(c); };
  /* The page sets the tab too ("Anzeigen" on the moved note): follow it. */
  useEffect(() => {
    if (tab !== 'drafts') setChipState(chipOf(tab));
  }, [tab]);

  const groups = useMemo(() => groupQuotes(quotes, chip, search, now), [quotes, chip, search, now]);
  const cnt = useMemo(() => chipCounts(quotes), [quotes]);
  const fig = useMemo(() => quoteFigures(quotes, now), [quotes, now]);
  const current = quotes.find((q) => q.id === selected) || null;

  /* First visit, or the selected quote is gone: open the first row, so the
     right half is never empty. */
  useEffect(() => {
    if (loading || showDrafts) return;
    if (selected && quotes.some((q) => q.id === selected)) return;
    const first = groups[0]?.rows[0];
    if (first) select(first.id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loading, showDrafts, selected, quotes, groups]);

  const monthName = now.toLocaleDateString(({ de: 'de-AT', en: 'en-GB' })[lang] || lang || 'de-AT', { month: 'long' });
  const figs = [
    { key: 'open', label: t('rsq_f_open'), value: String(fig.open),
      sub: t('rsq_f_open_sub', { a: fig.drafts, b: fig.out }) },
    { key: 'worth', label: t('rsq_f_worth'), value: fmtEur(fig.openWorth),
      sub: t(fig.openOffers === 1 ? 'rsq_f_worth_sub_one' : 'rsq_f_worth_sub', { n: fig.openOffers }) },
    { key: 'month', label: t('rsq_f_month', { m: monthName }), value: String(fig.monthWon),
      sub: t('rsq_f_month_sub', { v: fmtEur(fig.monthNet) }) },
    { key: 'rate', label: t('rsq_f_rate'), value: fig.rate == null ? '–' : `${fig.rate} %`, tone: fig.rate != null && fig.rate >= 50 ? 'ok' : undefined,
      sub: fig.decided ? t('rsq_f_rate_sub', { a: fig.won, b: fig.decided }) : t('rsq_f_rate_none') },
  ];

  const list = (
    <section className="bg-paper min-w-0 flex flex-col h-full" data-testid="rsq-list">
      <div className="p-3.5 grid gap-2.5">
        <label className="flex items-center gap-2 h-10 px-3 rounded-[10px] bg-paper" style={{ border: '1px solid #9c8866' }}>
          <Search size={16} className="text-ink-muted shrink-0" aria-hidden="true" />
          <input type="search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder={t('rsq_search')}
                 aria-label={t('rsq_search')}
                 className="flex-1 min-w-0 bg-transparent outline-none text-[14px]" data-testid="rsq-search" />
        </label>
        <ChipRow value={showDrafts ? null : chip} onChange={setChip} testid="rsq-chip" options={[
          { key: 'open', label: t('rsq_v_open'), count: cnt.open },
          { key: 'won', label: t('rsq_v_won'), count: cnt.won },
          { key: 'lost', label: t('rsq_v_lost'), count: cnt.lost },
          { key: 'all', label: t('rsq_v_all'), count: cnt.all },
        ]} />
        {/* Calculations started but never turned into a quote: a row, not
            a fifth chip — they are not quotes yet. */}
        {drafts.length > 0 && (
          <button type="button" onClick={() => setTab(showDrafts ? chip : 'drafts')}
                  aria-expanded={showDrafts} data-testid="quote-tab-drafts"
                  className="flex items-center gap-2.5 h-10 px-3 rounded-[10px] text-left text-[13px] font-semibold"
                  style={{ background: showDrafts ? '#fbebcb' : '#fdf8ef', border: `1px solid ${LINE}` }}>
            <FileText size={15} className="text-amber-text shrink-0" aria-hidden="true" />
            <span className="flex-1 min-w-0 truncate text-ink">{t(drafts.length === 1 ? 'rsq_drafts_one' : 'rsq_drafts', { n: drafts.length })}</span>
            <ChevronRight size={16} className="text-ink-muted shrink-0" aria-hidden="true"
                          style={{ transform: showDrafts ? 'rotate(90deg)' : 'none' }} />
          </button>
        )}
      </div>

      {moved && !showDrafts && (
        <div className="mx-3.5 mb-2.5 flex items-center gap-2 rounded-[10px] px-3 py-2" role="status" data-testid="quote-moved"
             style={{ background: TINT }}>
          <p className="flex-1 text-[13px] font-semibold text-ink">{t('quote_moved', { v: t(`quote_verdict_${moved.to}`) })}</p>
          <button type="button" onClick={onMovedShow} data-testid="quote-moved-go"
                  className="h-8 px-2.5 rounded-lg bg-paper text-[12.5px] font-semibold text-teal" style={{ border: '1px solid #9c8866' }}>
            {t('show')}
          </button>
          <button type="button" onClick={onMovedUndo} data-testid="quote-moved-undo"
                  className="h-8 px-2.5 rounded-lg bg-paper text-[12.5px] font-semibold text-ink" style={{ border: '1px solid #9c8866' }}>
            {t('undo')}
          </button>
        </div>
      )}

      {showDrafts ? (
        <div className="px-3.5 pb-3.5" data-testid="rsq-drafts">{draftList}</div>
      ) : loading ? (
        <div className="flex justify-center py-12"><Loader2 size={22} className="text-teal animate-spin" /></div>
      ) : groups.length === 0 ? (
        <div className="px-5 py-10 text-center" data-testid="quote-empty">
          <p className="text-[13.5px] text-ink-muted">
            {search ? t('rsq_empty_search') : quotes.length ? t(chip === 'all' ? 'rsq_empty_all' : `quote_empty_${chip}`) : t('no_quotes_yet')}
          </p>
          {!search && chip !== 'lost' && (
            <Link to="/estimate" className="inline-flex mt-3 h-9 px-3.5 items-center gap-1.5 rounded-[10px] text-[13px] font-semibold text-teal bg-paper"
                  style={{ border: '1px solid #9c8866' }}>
              <Plus size={15} aria-hidden="true" />{quotes.length ? t('ov_calculate') : t('create_first_quote')}
            </Link>
          )}
        </div>
      ) : (
        <div data-testid="quote-list">
          {chip === 'open' && !search && weekStrip && <div className="px-3.5 pb-1">{weekStrip}</div>}
          {groups.map((g) => (
            <div key={g.key} data-testid={`rsq-group-${g.key}`}>
              <GroupHead label={t(`rsq_v_${g.key}`)} right={g.rows.length} />
              {g.rows.map((q) => (
                <Row key={q.id} q={q} t={t} now={now} sel={q.id === selected} busy={busyId === q.id}
                     onPick={() => select(q.id)} />
              ))}
            </div>
          ))}
        </div>
      )}
      {!loading && (
        <p className="mt-auto px-4 py-3 text-[12px] text-ink-muted" style={{ borderTop: `1px solid ${LINE}` }}>
          {t('rsq_foot')}
        </p>
      )}
    </section>
  );

  return (
    <div className="min-h-screen bg-cream pb-12">
      <div className="px-6 xl:px-8 py-6 max-w-[1500px] mx-auto">
        <div className="flex items-end gap-4 mb-4 flex-wrap">
          <h1 className="font-headings font-bold text-[32px] leading-tight text-ink" data-testid="rsq-title">{t('quotes')}</h1>
          <p className="text-[14px] text-ink-muted pb-1 hidden xl:block">{t('rsq_intro')}</p>
          <Btn as={Link} to="/estimate" primary className="ml-auto" data-testid="quote-new-btn">
            <Plus size={17} aria-hidden="true" />{t('new_quote')}
          </Btn>
        </div>
        {!failed && <div className="mb-3.5"><FigRow items={loading ? figs.map((f) => ({ ...f, value: '–', sub: '', tone: undefined })) : figs} testid="rsq-figs" /></div>}
        {error && (
          <div className="mb-3.5 flex items-start gap-2 rounded-xl bg-paper px-4 py-3 text-[13.5px] text-red-text" role="alert"
               style={{ border: '1px solid #efc3c9' }} data-testid="quote-error">
            <AlertCircle size={16} className="mt-0.5 shrink-0" aria-hidden="true" /><span>{error}</span>
          </div>
        )}
        {failed ? <LoadError error={failed} onRetry={retry} title={t('quotes_err_load')} /> : (
        <div className="grid grid-cols-[minmax(340px,400px)_minmax(0,1fr)] bg-paper rounded-xl overflow-hidden items-stretch min-h-[560px]"
             style={{ border: `1px solid ${LINE}` }}>
          <div className="min-w-0 flex" style={{ borderRight: `1px solid ${LINE}` }}>
            <div className="flex-1 min-w-0">{list}</div>
          </div>
          <div className="min-w-0">
            {current ? (
              <QuoteAkte key={current.id} q={current} t={t} on={on} now={now} busy={busyId === current.id}
                         shared={shared === current.id} reloadKey={reloadKey} />
            ) : !loading && (
              <div className="p-10 text-center text-ink-muted" data-testid="rsq-akte-none">
                <FileText size={28} className="mx-auto mb-2 opacity-60" aria-hidden="true" />
                <p className="text-[13.5px]">{t(quotes.length ? 'rsq_pick' : 'no_quotes_yet')}</p>
              </div>
            )}
          </div>
        </div>
        )}
      </div>
    </div>
  );
}

/* The chip row over the list: arbeit/ui Chips, but each chip as wide as
   its words — "Angenommen 4" next to "Alle 8" does not fit a quarter. */
function ChipRow({ options, value, onChange, testid }) {
  return (
    <div className="flex rounded-[10px] p-[3px] gap-[3px]" role="tablist" data-testid={testid} style={{ background: SUNK }}>
      {options.map((o) => (
        <button key={o.key} type="button" role="tab" aria-selected={value === o.key}
                onClick={() => onChange(o.key)} data-testid={`${testid}-${o.key}`}
                className={`flex-auto h-8 px-2 rounded-lg text-[13px] font-semibold flex items-center justify-center gap-1.5 whitespace-nowrap transition-colors duration-ui ${
                  value === o.key ? 'bg-paper text-ink shadow-sm' : 'text-ink-muted hover:text-ink'}`}>
          {o.label}
          <span className="text-[12px] font-medium text-ink-muted tabular-nums">{o.count}</span>
        </button>
      ))}
    </div>
  );
}

/* ── one row ──────────────────────────────────────────────────────── */

function Row({ q, t, now, sel, busy, onPick }) {
  const tag = tagOf(q, now);
  const when = whenOf(q, now);
  return (
    <button type="button" onClick={onPick} data-testid="quote-row" data-id={q.id} aria-current={sel || undefined}
            className={`w-full text-left grid grid-cols-[minmax(0,1fr)_auto] gap-x-3 gap-y-0.5 px-4 py-3 transition-colors duration-ui ${
              sel ? 'bg-[#d9e7eb]' : 'hover:bg-[#fcf6ea]'}`}
            style={{ borderBottom: `1px solid ${LINE}`, boxShadow: sel ? 'inset 3px 0 0 #2d6a7f' : undefined }}>
      <span className="flex items-start gap-2 min-w-0">
        <b className="text-[15px] leading-5 font-semibold text-ink line-clamp-2 min-w-0">{q.title || q.job_title || t('quote')}</b>
        <Tag tone={tag.tone} className="shrink-0 mt-[-1px]" testid="quote-row-tag">{t(tag.key)}</Tag>
      </span>
      <span className="text-[15px] font-semibold tabular-nums text-ink text-right whitespace-nowrap">
        {busy ? <Loader2 size={15} className="animate-spin text-teal inline" /> : fmtEur(q.gross_total)}
      </span>
      <small className="text-[13px] text-ink-muted truncate">
        {[q.tier_name, q.customer_name, q.quote_number || q.job_number].filter(Boolean).join(' · ')}
      </small>
      <small className={`text-[12.5px] text-right whitespace-nowrap ${when.hot ? 'text-amber-text font-semibold' : 'text-ink-muted'}`}>
        {when.key ? t(when.key, when.vars) : dayText(when.date, t, now)}
      </small>
    </button>
  );
}
