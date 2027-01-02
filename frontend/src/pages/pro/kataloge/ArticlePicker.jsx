import React, { useEffect, useRef, useState } from 'react';
import { AlertCircle, BookOpen, Check, ChevronLeft, Loader2, Search, X } from 'lucide-react';
import useSheetModal from '../../../hooks/useSheetModal';
import api, { formatError } from '../../../api/client';
import NumberField from '../../../components/NumberField';
import OwnerLink from '../../../components/OwnerLink';
import { fmtDate, fmtEur, fmtNum } from '../../../utils/money';
import { Tag } from '../arbeit/ui';
import { costOf, ekPer, jobMaterial, quoteLine, sameUnit } from '../../../datanorm/pick.js';
import { sellFromEk } from '../estimateCardLogic';

/**
 * Pick an article from the business's catalogues.
 *
 *   mode 'line'  a position of a quote: quantity and Aufschlag; onPick gets the line
 *   mode 'cost'  material of a job: quantity; onPick gets the body for the API
 *   mode 'ek'    the Einkaufspreis of a position in the calculation, for ONE
 *                `unit` of it; onPick gets `{ek, pct}` (pct null: leave as it is)
 *
 * `find` and `startQty` start the search and the quantity from a line that is
 * already on a list.
 *
 * The figures are copied (src/datanorm/pick.js): a later price list changes
 * nothing that was picked before.
 */

/* "3 × 100 Stk" in a document, "€ 3,40 / 100 Stk" for a price. */
const per = (unit) => unit.replace(/^× /, '');

const BASIS = { net: 'b5da_b_net', article: 'b5da_b_discount', own: 'b5da_b_own', group: 'b5da_b_discount' };

function Detail({ a, mode, unit, startQty, t, onPick, onBack }) {
  const cost = costOf(a);
  const [qty, setQty] = useState(startQty);
  const [pct, setPct] = useState(a.markup_pct);
  const [long, setLong] = useState(false);
  const other = mode === 'ek' && !sameUnit(unit, a.unit);
  const [reach, setReach] = useState(other ? null : 1);
  const ek = mode === 'ek' ? ekPer(a, reach) : cost.ek;
  const ready = mode === 'ek' ? ek != null : qty > 0 && (mode !== 'line' || a.ek == null || pct != null);
  const take = () => {
    if (!ready) return;
    if (mode === 'line') onPick(quoteLine(a, { qty, pct: pct ?? 0, long }));
    else if (mode === 'cost') onPick(jobMaterial(a, qty));
    else onPick({ ek, pct: a.markup_pct });
  };
  const lab = 'grid gap-1 text-[12.5px] font-semibold text-ink-muted';
  return (
    <form className="grid gap-3" data-testid="ap-detail" onSubmit={(e) => { e.preventDefault(); take(); }}>
      <button type="button" onClick={onBack} className="tap-44 justify-self-start inline-flex items-center gap-1 min-h-[36px] text-[13px] font-semibold text-teal" data-testid="ap-back">
        <ChevronLeft size={16} />{t('b5da_back_list')}
      </button>
      <div className="rounded-2xl border border-sm-border bg-paper p-3.5">
        <p className="text-[15px] font-semibold text-ink break-words">{a.name}</p>
        <p className="text-[12.5px] text-ink-muted break-words">
          {[a.article_no, a.supplier, a.price_date && t('b5da_price_date', { d: fmtDate(a.price_date) })].filter(Boolean).join(' · ')}
        </p>
        {a.long_text && <p className="mt-2 text-[12.5px] leading-[17px] text-ink-muted whitespace-pre-line max-h-[90px] overflow-y-auto">{a.long_text}</p>}
        <p className="mt-2 text-[13.5px] text-ink">
          {cost.ek == null ? t(a.basis === 'request' ? 'b5da_on_request' : 'b5da_no_price') : (
            <>{t('b5da_ek')} <b className="tabular-nums" data-testid="ap-ek">{fmtEur(cost.ek)}</b> / {per(cost.unit)}
              {BASIS[a.basis] && <span className="text-ink-muted"> · {t(BASIS[a.basis], { p: fmtNum(a.discount_pct ?? 0, 2) })}</span>}</>
          )}
        </p>
        {a.basis === 'list' && <p className="mt-1 text-[12.5px] leading-[17px] text-amber-text" data-testid="ap-list-note">{t('b5da_list_note')}</p>}
        {cost.packed && mode !== 'ek' && <p className="mt-1 text-[12.5px] leading-[17px] text-amber-text" data-testid="ap-packed">{t('b5da_packed', { u: per(cost.unit) })}</p>}
      </div>
      {mode !== 'ek' && (
        <div className={`grid gap-3 ${mode === 'line' ? 'grid-cols-2' : ''}`}>
          <label className={lab}>{t('b5da_qty', { u: cost.unit })}
            <NumberField className="input" min={0} value={qty} onChange={setQty} data-testid="ap-qty" />
          </label>
          {mode === 'line' && (
            <label className={lab}>{t('b5da_markup')}
              <NumberField className="input" min={0} max={500} value={pct} onChange={setPct} data-testid="ap-markup" />
            </label>
          )}
        </div>
      )}
      {other && a.ek != null && (
        <label className={lab}>{t('b5da_reach', { a: a.unit, u: unit })}
          <NumberField className="input" min={0} value={reach} onChange={setReach} data-testid="ap-reach" />
        </label>
      )}
      {mode === 'line' && a.long_text && (
        <label className="flex items-center gap-2 text-[13px] text-ink min-h-[36px]">
          <input type="checkbox" className="w-4 h-4" checked={long} onChange={(e) => setLong(e.target.checked)} data-testid="ap-long" />{t('b5da_take_long')}
        </label>
      )}
      {mode === 'line' && cost.ek != null && (
        <p className="text-[13.5px] text-ink">{pct == null ? <span className="text-amber-text">{t('b5da_need_markup')}</span>
          : <>{t('b5da_sell')} <b className="tabular-nums" data-testid="ap-sell">{fmtEur(sellFromEk(cost.ek, pct))}</b> / {per(cost.unit)}</>}</p>
      )}
      {mode === 'ek' && ek != null && other && <p className="text-[13.5px] text-ink">{t('b5da_ek')} <b className="tabular-nums">{fmtNum(ek, 4)} €</b> / {unit}</p>}
      <p className="text-[12px] leading-4 text-ink-muted">{t(mode === 'cost' ? 'b5da_copied' : 'b5da_private')}</p>
      <button type="submit" className="btn-primary w-full" disabled={!ready} data-testid="ap-take"><Check size={16} />{t('b5da_take')}</button>
    </form>
  );
}

export default function ArticlePicker({ t, mode, unit, find = '', startQty = 1, onPick, onClose }) {
  const { panel, dialogProps, close } = useSheetModal(true, onClose, { label: t('b5da_pick_title'), typed: true });
  const [q, setQ] = useState(find);
  const [cats, setCats] = useState(null);
  const [items, setItems] = useState([]);
  const [state, setState] = useState('idle');         // idle | loading | done
  const [error, setError] = useState('');
  const [article, setArticle] = useState(null);
  const [again, setAgain] = useState(0);
  const field = useRef(null);

  useEffect(() => {
    let live = true;
    setError('');
    api.get('/api/catalogs').then(({ data }) => { if (live) setCats(data.catalogs.filter((c) => c.article_count > 0)); })
      .catch((e) => { if (live) setError(formatError(e)); });
    return () => { live = false; };
  }, [again]);
  useEffect(() => { if (cats?.length && !article) field.current?.focus(); }, [cats, article]);

  const term = q.trim();
  useEffect(() => {
    if (term.length < 2) { setItems([]); setState('idle'); return undefined; }
    let live = true;
    setState('loading');
    const id = setTimeout(() => {
      api.get('/api/catalogs/search', { params: { q: term } })
        .then(({ data }) => { if (live) { setItems(data.articles); setError(''); setState('done'); } })
        .catch((e) => { if (live) { setItems([]); setError(formatError(e)); setState('idle'); } });
    }, 250);
    return () => { live = false; clearTimeout(id); };
  }, [term, again]);

  return (
    <div className="fixed inset-0 z-[95] bg-ink/40 flex items-end md:items-center justify-center"
         {...dialogProps} onClick={close} data-testid="article-picker">
      <div ref={panel} onClick={(e) => e.stopPropagation()}
           className="w-full max-w-lg bg-cream rounded-t-[22px] md:rounded-[22px] p-4 pb-[calc(16px+env(safe-area-inset-bottom))]
                      grid grid-cols-[minmax(0,1fr)] gap-3 max-h-[88vh] overflow-y-auto text-left">
        <div className="flex items-start justify-between gap-3">
          <p className="font-headings font-bold text-[17px] text-ink">{t('b5da_pick_title')}</p>
          <button type="button" onClick={close} aria-label={t('cookie_close')} className="tap-44 w-9 h-9 rounded-xl grid place-items-center text-ink-muted" data-testid="ap-close"><X size={18} /></button>
        </div>
        {error && (
          <p role="alert" className="flex items-start gap-2 text-[13px] text-red-warn" data-testid="ap-error">
            <AlertCircle size={15} className="mt-0.5 shrink-0" /><span className="min-w-0">{error}</span>
            <button type="button" className="underline font-semibold shrink-0" onClick={() => setAgain((n) => n + 1)}>{t('ui_retry')}</button>
          </p>
        )}
        {!cats && !error && <Loader2 size={18} className="animate-spin text-ink-muted mx-auto my-4" />}
        {cats && !cats.length && (
          <div className="text-center py-3" data-testid="ap-none">
            <BookOpen size={22} className="mx-auto text-teal" aria-hidden="true" />
            <p className="mt-2 text-[13.5px] leading-5 text-ink-muted">{t('b5da_none_yet')}</p>
            <OwnerLink to="/settings/artikelkataloge" className="btn-primary mt-3">{t('b5da_to_catalogs')}</OwnerLink>
          </div>
        )}
        {cats?.length > 0 && article && (
          <Detail key={article.id} a={article} mode={mode} unit={unit} startQty={startQty} t={t} onPick={onPick} onBack={() => setArticle(null)} />
        )}
        {cats?.length > 0 && !article && (
          <>
            <div className="flex items-center gap-2 rounded-[10px] border border-rule bg-row pl-3 pr-2 h-[44px]">
              {state === 'loading' ? <Loader2 size={15} className="shrink-0 animate-spin text-ink-muted" /> : <Search size={15} className="shrink-0 text-ink-muted" />}
              <input ref={field} type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t('b5da_find_ph')} aria-label={t('b5da_find_ph')}
                     className="min-w-0 flex-1 bg-transparent text-[14px] text-ink outline-none" data-testid="ap-search" />
            </div>
            {state === 'idle' && !error && <p className="text-[13px] text-ink-muted text-center py-3">{t('b5da_find_hint')}</p>}
            {state === 'done' && !items.length && <p className="text-[13px] text-ink-muted text-center py-3" data-testid="ap-empty">{t('b5da_find_none')}</p>}
            <div className="grid gap-2" data-testid="ap-list">
              {items.map((a) => {
                const cost = costOf(a);
                return (
                  <button key={a.id} type="button" onClick={() => setArticle(a)} data-testid="ap-row"
                          className="grid grid-cols-[minmax(0,1fr)_auto] gap-3 items-center w-full min-h-[56px] px-3 py-2 rounded-2xl border border-sm-border bg-paper text-left">
                    <span className="min-w-0">
                      <b className="block text-[13.5px] leading-[18px] text-ink break-words">{a.name}</b>
                      <small className="block text-[12px] text-ink-muted truncate">{a.article_no} · {a.supplier}</small>
                    </span>
                    <span className="text-right whitespace-nowrap">
                      <b className="block text-[13.5px] text-ink tabular-nums">{cost.ek == null ? '–' : fmtEur(cost.ek)}</b>
                      <small className="block text-[12px] text-ink-muted">{per(cost.unit)}</small>
                      {a.basis === 'list' && <Tag tone="warn" className="!h-[18px] !text-[12px]">{t('b5da_list')}</Tag>}
                    </span>
                  </button>
                );
              })}
            </div>
            {items.length >= 30 && <p className="text-[12px] text-ink-muted text-center">{t('b5da_find_more')}</p>}
          </>
        )}
      </div>
    </div>
  );
}
