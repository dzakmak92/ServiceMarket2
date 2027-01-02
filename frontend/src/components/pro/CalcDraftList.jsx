import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { MoreVertical, Loader2, Calculator, Search } from 'lucide-react';
import api from '../../api/client';
import TradeMark from '../TradeMark';
import CustomerPicker from './CustomerPicker';
import { fmtEur, fmtDate } from '../../utils/money';
import { listDrafts, removeDraft, restoreDraft, DRAFTS_EVENT, connectDraftServer,
         syncDrafts } from '../../utils/calcDrafts';
import { draftAddress, sendCalculation, sendError } from '../../utils/calcQuote';
import { calculate } from '../../folierung/pricing';
import { loadSettings } from '../../folierung/store';
import { createFolierungQuote } from '../../folierung/quote';
import { useLang } from '../../contexts/LangContext';
import useBusy from '../../hooks/useBusy';
import useOverlay from '../../hooks/useOverlay';
import { showError } from '../../utils/showError';
import { customerName, rowMatches } from '../../pages/pro/kalk/kalkLogic';
import { aiOpen } from './aiquote/aiQuoteLogic';

/**
 * Angebote › Entwürfe: angefangene Kalkulationen aller Gewerke.
 * "Weiter" öffnet die Kalkulation dort, wo sie stand; das Menü legt direkt ein
 * Angebot an oder löscht den Entwurf (mit Rückgängig). Das Angebot entsteht
 * aus derselben Anfrage wie im Rechner (utils/calcQuote).
 */
const ago = (iso, t) => {
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 60) return t('anf_age_now');
  if (s < 3600) return t('anf_age_min', { n: Math.round(s / 60) });
  if (s < 86400) return t('anf_age_h', { n: Math.round(s / 3600) });
  const d = Math.round(s / 86400);
  return d === 1 ? t('anf_age_yesterday') : d < 30 ? t('anf_age_d', { n: d }) : fmtDate(iso);
};

export function useCalcDrafts() {
  const [drafts, setDrafts] = useState(listDrafts);
  useEffect(() => {
    const on = () => setDrafts(listDrafts());
    window.addEventListener(DRAFTS_EVENT, on);
    window.addEventListener('storage', on);
    /* Wave E P01 (calc_tool-18): the drafts of the other devices too. */
    connectDraftServer(api);
    syncDrafts();
    return () => { window.removeEventListener(DRAFTS_EVENT, on); window.removeEventListener('storage', on); };
  }, []);
  return drafts;
}

/** The row menu: up when there is no room under the button (the tab bar and
 *  the end of the page hid "Löschen"). */
function RowMenu({ up, onClose, children }) {
  useOverlay(true, onClose, { lock: false });
  return (
    <div className={`absolute right-2 z-10 min-w-[190px] rounded-xl border border-sm-border bg-paper p-1 shadow-xl animate-dialog-in
                     ${up ? 'bottom-12' : 'top-[calc(100%-8px)]'}`} role="menu" data-testid="draft-menu">
      {children}
    </div>
  );
}

export default function CalcDraftList({ drafts, lang, onQuoted }) {
  const navigate = useNavigate();
  const { t } = useLang();
  const [menu, setMenu] = useState(null);            // { id, up }
  const [working, once] = useBusy();
  const [busyId, setBusyId] = useState(null);
  const [query, setQuery] = useState('');
  const [picker, setPicker] = useState(null);        // the draft waiting for its customer
  const list = useRef(null);

  const nameOf = (d) => d.payload?.name || d.title;
  const whoOf = (d) => d.payload?.who || customerName(d.payload?.customer);

  const resume = (d) => navigate(draftAddress(d));
  const del = (d) => {
    setMenu(null);
    removeDraft(d.id);
    toast(t('rsk_draft_deleted'), { action: { label: t('undo'), onClick: () => restoreDraft(d) }, duration: 5000 });
  };
  const openMenu = (e, d) => {
    e.stopPropagation();
    if (menu?.id === d.id) { setMenu(null); return; }
    const bar = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--tabbar-h')) || 0;
    const room = window.innerHeight - bar - e.currentTarget.getBoundingClientRect().bottom;
    setMenu({ id: d.id, up: room < 130 });
  };

  const toQuote = (d, who) => {
    setMenu(null);
    const target = d.payload?.target || {};
    if (d.kind !== 'folierung') {
      if (aiOpen(d.payload?.picked).length) { toast.error(t('b5ai_confirm_first_open')); return undefined; }
      /* A quantity is missing, or the draft is older than the request kept
         with it: only the calculator can finish it. */
      if (!d.payload?.request?.ready) { toast(t('cd_finish_first')); resume(d); return undefined; }
      if (who === undefined && !d.payload?.customer?.id && !d.jobId && !target.into) {
        setPicker(d);
        return undefined;
      }
    }
    return once(async () => {
      setBusyId(d.id);
      try {
        let out;
        if (d.kind === 'folierung') {
          const settings = loadSettings();
          const result = calculate(d.payload.input, settings);
          out = { kind: 'quote', quote: await createFolierungQuote(d.payload.input, result, settings, { jobId: d.jobId }) };
        } else {
          out = await sendCalculation(d.payload.request, { ...target, jobId: d.jobId,
            customerId: who?.id || d.payload?.customer?.id || null }, lang);
        }
        removeDraft(d.id);
        const q = out.quote;
        const go = out.kind === 'nachtrag' ? `/projects/${d.jobId}?tab=billing` : q?.id ? `/quotes/${q.id}` : null;
        toast.success(out.kind === 'quote'
          ? t('cd_created', { n: q?.quote_number || '', v: fmtEur(q?.net_total) })
          : t(out.kind === 'into' ? 'est_into_done' : 'est_nachtrag_done'),
        go ? { action: { label: t('cd_view'), onClick: () => navigate(go) } } : undefined);
        onQuoted?.();
      } catch (e) {
        showError(sendError(e, t));
      } finally {
        setBusyId(null);
      }
    });
  };

  if (!drafts.length) {
    return (
      <div className="card-lg text-center py-10" data-testid="draft-empty">
        <Calculator size={30} className="text-ink-muted mx-auto mb-2" />
        <p className="font-headings font-bold text-ink">{t('cd_empty')}</p>
        <p className="text-sm text-ink-muted mt-1">{t('cd_empty_sub')}</p>
      </div>
    );
  }
  const shown = drafts.filter((d) => rowMatches({ kind: 'draft', draft: d }, query, `${nameOf(d)} ${whoOf(d)}`));
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-2" data-testid="draft-list" ref={list} onClick={() => menu && setMenu(null)} role="presentation">
      <p className="text-[12px] text-ink-muted rounded-xl border border-sm-border bg-cream-soft px-3 py-2">
        {t('cd_intro')}
      </p>
      {drafts.length > 1 && (
        <label className="flex items-center gap-2 rounded-xl border border-sm-border bg-paper px-3 min-h-[44px]">
          <Search size={16} className="shrink-0 text-ink-muted" aria-hidden="true" />
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)}
                 placeholder={t('rsk_search_ph')} aria-label={t('rsk_search_ph')} data-testid="draft-search"
                 className="min-w-0 flex-1 bg-transparent text-[14px] text-ink outline-none" />
        </label>
      )}
      {shown.length === 0 && (
        <p className="text-[13px] text-ink-muted text-center py-6" data-testid="draft-none-found">{t('rsk_none_found')}</p>
      )}
      {shown.map((d) => (
        <div key={d.id} data-testid={`draft-${d.id}`}
             className={`relative grid grid-cols-[auto_minmax(0,1fr)] items-start gap-3 rounded-2xl border border-sm-border bg-paper p-3 animate-rise ${menu?.id === d.id ? 'z-20' : ''}`}>
          <span className="w-10 h-10 rounded-xl bg-navy-wedge text-navy flex items-center justify-center">
            <TradeMark trade={d.trade} size={22} />
          </span>
          <div className="min-w-0">
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <div className="font-bold text-ink text-[14px] leading-tight line-clamp-2 break-words" data-testid="draft-name">{nameOf(d)}</div>
                <div className="text-[12.5px] text-ink mt-0.5 truncate" data-testid="draft-customer">{whoOf(d) || t('rsk_no_customer')}</div>
              </div>
              <div className="font-headings font-bold text-ink text-[14.5px] tabular-nums whitespace-nowrap text-right" data-testid="draft-net">
                {d.net ? fmtEur(d.net) : '–'}
                <span className="block text-[12px] font-body font-semibold text-ink-muted">{t('cd_net')}</span>
              </div>
            </div>
            <div className="flex items-center gap-1 mt-1">
              <div className="min-w-0 flex-1 text-[12px] leading-4 text-ink-muted tabular-nums line-clamp-2">
                {[nameOf(d) !== d.title && d.title, d.sub, ago(d.updatedAt, t)].filter(Boolean).join(' · ')}
              </div>
              <button type="button" onClick={() => resume(d)} data-testid={`draft-go-${d.id}`} disabled={working}
                className="tap-44 rounded-xl bg-teal text-paper px-3.5 min-h-[36px] text-[13px] font-bold disabled:opacity-60">
                {busyId === d.id ? <Loader2 size={14} className="animate-spin" /> : t('cd_go')}
              </button>
              <button type="button" aria-label={t('cd_more')} aria-haspopup="menu" aria-expanded={menu?.id === d.id}
                onClick={(e) => openMenu(e, d)} data-testid={`draft-more-${d.id}`}
                className="w-11 h-11 -mr-2.5 grid place-items-center text-ink-muted hover:text-ink"><MoreVertical size={18} /></button>
            </div>
          </div>
          {menu?.id === d.id && (
            <RowMenu up={menu.up} onClose={() => setMenu(null)}>
              <button type="button" role="menuitem" disabled={working} onClick={() => toQuote(d)} data-testid="draft-to-quote"
                className="w-full min-h-[44px] text-left rounded-lg px-3 text-[14px] font-semibold text-ink hover:bg-cream-soft">
                {t(d.payload?.target?.nachtrag ? 'est_nachtrag_cta' : d.payload?.target?.into ? 'est_into_cta' : 'cd_to_quote')}
              </button>
              <button type="button" role="menuitem" onClick={() => del(d)} data-testid="draft-delete"
                className="w-full min-h-[44px] text-left rounded-lg px-3 text-[14px] font-semibold text-red-text hover:bg-cream-soft">{t('rsk_delete')}</button>
            </RowMenu>
          )}
        </div>
      ))}
      {picker && (
        <CustomerPicker t={t} lang={lang} title={t('cp_for_quote')} onClose={() => setPicker(null)}
                        onPick={(c) => { const d = picker; setPicker(null); toQuote(d, c); }}
                        onNone={() => { const d = picker; setPicker(null); toQuote(d, null); }} />
      )}
    </div>
  );
}
