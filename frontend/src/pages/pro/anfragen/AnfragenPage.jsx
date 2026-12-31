import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { ArrowLeft, ChevronDown, Inbox, Loader2, Plus, RefreshCw } from 'lucide-react';
import api from '../../../api/client';
import { useLang } from '../../../contexts/LangContext';
import { Chips, GroupHead, Tag, Btn, LINE, useWide } from '../arbeit/ui';
import AnfrageAkte from './AnfrageAkte';
import PlanUsage from '../../../components/plan/PlanUsage';
import {
  LEADS_EVENT, filterOf, groupLeads, sourceBadge, receivedAt,
  PAGE, appendPage, hasMore, reloadSize, marksSeen, AUTO_OPENED,
} from './anfragenLogic';
import { ageText, rangeText } from './format';
import OwnerLink from '../../../components/OwnerLink';

/**
 * Anfragen — every lead of the business in one inbox: what came in over
 * the website calculator and everything typed in by hand (Telefon, E-Mail,
 * MyHammer, WhatsApp, …), newest first, with a "neu" dot until opened.
 *
 * Desktop (≥ 1024 px): the list on the left, the selected enquiry's Akte
 * on the right, as on Aufträge. Phone: the list; a row opens the Akte as a
 * page of its own (/anfragen/:id) with a way back.
 *
 * Read from GET /api/jobs/leads (routes/lead_routes.py), PAGE rows at a
 * time with "Weitere laden" (limit/offset) until `total`. The tab lives in
 * the address (?filter=new|open|declined|spam), so back and reload keep it.
 *
 * "Neu" goes only when the Betrieb opens an enquiry on purpose (a row, a
 * deep link, the notification): the row a desk opens by itself carries
 * AUTO_OPENED in the navigation state and stays new.
 */
export default function AnfragenPage() {
  const { t } = useLang();
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const wide = useWide();
  const [params, setParams] = useSearchParams();
  const filter = filterOf(params.get('filter'));
  const [leads, setLeads] = useState([]);
  const [total, setTotal] = useState(0);
  const [counts, setCounts] = useState({ new: 0, open: 0, declined: 0, spam: 0 });
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [more, setMore] = useState('idle');          // idle | loading | failed
  const onHand = useRef(0);
  /* Which tab the rows on hand belong to: right after a tab change the old
     tab's rows are still there for one render, and the first row of those
     must not be opened beside the new tab. */
  const [listFor, setListFor] = useState(null);

  /* `keep`: a reload after a change asks for as many rows as were on hand,
     so the enquiry that was open does not drop off the list. */
  const load = useCallback(async (keep = false) => {
    try {
      const limit = keep ? reloadSize(onHand.current) : PAGE;
      const { data } = await api.get('/api/jobs/leads', { params: { filter, limit, offset: 0 } });
      const rows = data?.leads || [];
      onHand.current = rows.length;
      setLeads(rows);
      setTotal(data?.total ?? rows.length);
      setCounts(data?.counts || { new: 0, open: 0, declined: 0, spam: 0 });
      setListFor(filter);
      setFailed(false);
      setMore('idle');
    } catch {
      setFailed(true);
    } finally {
      setLoading(false);
    }
  }, [filter]);
  useEffect(() => { setLoading(true); onHand.current = 0; load(); }, [load]);

  const loadMore = async () => {
    if (more === 'loading') return;
    setMore('loading');
    try {
      const { data } = await api.get('/api/jobs/leads', { params: { filter, limit: PAGE, offset: leads.length } });
      setLeads((cur) => {
        const next = appendPage(cur, data?.leads || []);
        onHand.current = next.length;
        return next;
      });
      setTotal(data?.total ?? total);
      if (data?.counts) setCounts(data.counts);
      setMore('idle');
    } catch {
      setMore('failed');
    }
  };

  const qs = filter === 'open' ? '' : `?filter=${filter}`;
  const hrefOf = (leadId) => `/anfragen/${leadId}${qs}`;

  /* First visit on a desk: open the newest enquiry of the tab, so the right
     half is never empty. Kept in the address, as on Aufträge — but marked as
     opened by the page, not by the Betrieb, so it stays "neu". */
  useEffect(() => {
    if (!wide || loading || id || !leads.length || listFor !== filter) return;
    navigate(hrefOf(leads[0].id), { replace: true, state: { [AUTO_OPENED]: true } });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [wide, loading, id, leads, listFor, filter]);

  const setFilter = (f) => {
    const next = new URLSearchParams(params);
    if (f === 'open') next.delete('filter'); else next.set('filter', f);
    /* A new tab starts from its own first row rather than keeping an
       enquiry from the old tab open beside a list it is not in. */
    if (id) navigate({ pathname: '/anfragen', search: next.toString() ? `?${next}` : '' }, { replace: true });
    else setParams(next, { replace: true });
  };

  /* Opened: the row loses its dot in place (it stays in the list, so the
     selection does not jump), the counts come fresh. */
  const onSeen = useCallback((leadId) => {
    setLeads((ls) => ls.map((l) => (l.id === leadId ? { ...l, is_new: false, seen_at: l.seen_at || new Date().toISOString() } : l)));
    setCounts((c) => ({ ...c, new: Math.max(0, (c.new || 0) - 1) }));
    window.dispatchEvent(new Event(LEADS_EVENT));
  }, []);

  /* Declined or merged: the list is read again; a declined enquiry leaves
     the open tabs. */
  const onChanged = useCallback(() => {
    load(true);
    window.dispatchEvent(new Event(LEADS_EVENT));
  }, [load]);

  /* Clicking the row that is already open (auto-opened) clears the state:
     that counts as opening it. */
  const marks = (lead) => marksSeen(lead, location.state);

  const groups = useMemo(() => groupLeads(leads), [leads]);

  /* Phone with an enquiry open: the Akte is the page. */
  if (!wide && id) {
    return (
      <div className="min-h-screen bg-cream pb-28 md:pb-12">
        <div className="px-4 md:px-6 py-4 max-w-3xl mx-auto">
          <Link to={`/anfragen${qs}`} data-testid="anf-back"
                className="inline-flex items-center gap-1.5 h-10 -ml-1 px-1 text-[14px] font-semibold text-teal">
            <ArrowLeft size={17} aria-hidden="true" />{t('anf_back')}
          </Link>
          <div className="bg-paper rounded-xl mt-1" style={{ border: `1px solid ${LINE}` }}>
            <AnfrageAkte key={id} jobId={id} t={t} onSeen={onSeen} onChanged={onChanged} backTo={`/anfragen${qs}`}
                         marksSeen={marks} />
          </div>
        </div>
      </div>
    );
  }

  const list = (
    <section className={`bg-paper overflow-hidden min-w-0 flex flex-col ${wide ? 'h-full' : 'rounded-xl'}`}
             style={wide ? undefined : { border: `1px solid ${LINE}` }} data-testid="anf-list">
      <div className="p-3.5">
        <Chips value={filter} onChange={setFilter} testid="anf-tab" options={[
          { key: 'new', label: t('anf_tab_new'), count: counts.new },
          { key: 'open', label: t('anf_tab_open'), count: counts.open },
          { key: 'declined', label: t('anf_tab_declined'), count: counts.declined },
          { key: 'spam', label: t('w2c_tab_spam'), count: counts.spam || 0 },
        ]} />
      </div>
      {failed && !loading ? (
        <div className="px-4 py-8 text-center" data-testid="anf-failed">
          <p className="text-[13.5px] text-ink-muted">{t('anf_load_failed')}</p>
          <button type="button" onClick={() => { setLoading(true); load(); }}
                  className="inline-flex items-center gap-1.5 mt-3 h-9 px-3.5 rounded-[10px] text-[13px] font-semibold text-teal bg-paper"
                  style={{ border: '1px solid #9c8866' }}>
            <RefreshCw size={14} aria-hidden="true" />{t('anf_retry')}
          </button>
        </div>
      ) : loading || listFor !== filter ? (
        <div className="flex justify-center py-12"><Loader2 size={22} className="text-teal animate-spin" /></div>
      ) : groups.length === 0 ? (
        <Empty filter={filter} t={t} />
      ) : groups.map((g) => (
        <div key={g.key} data-testid={`anf-group-${g.key}`}>
          <GroupHead label={t(`anf_g_${g.key}`)} right={g.rows.length} />
          {g.rows.map((l) => (
            <Row key={l.id} l={l} t={t} sel={wide && id === l.id} to={hrefOf(l.id)} />
          ))}
        </div>
      ))}
      {!loading && !failed && listFor === filter && hasMore(leads, total) && (
        <div className="px-4 py-3 grid justify-items-center gap-1.5" style={{ borderTop: `1px solid ${LINE}` }}
             data-testid="anf-more-box">
          <button type="button" onClick={loadMore} disabled={more === 'loading'} data-testid="anf-more"
                  className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded-[10px] text-[13px] font-semibold text-teal bg-paper disabled:opacity-60"
                  style={{ border: '1px solid #9c8866' }}>
            {more === 'loading'
              ? <Loader2 size={14} className="animate-spin" aria-hidden="true" />
              : <ChevronDown size={14} aria-hidden="true" />}
            {t('anf_more')}
          </button>
          <p className="text-[12px] text-ink-muted" aria-live="polite">
            {more === 'failed' ? t('anf_more_failed') : t('anf_more_count', { n: leads.length, m: total })}
          </p>
        </div>
      )}
      {!loading && !failed && (
        <p className="mt-auto px-4 py-3 text-[12px] text-ink-muted" style={{ borderTop: `1px solid ${LINE}` }}>
          {t(filter === 'declined' ? 'anf_foot_declined' : filter === 'spam' ? 'w2c_foot_spam' : 'anf_foot')}
        </p>
      )}
    </section>
  );

  return (
    <div className="min-h-screen bg-cream pb-28 md:pb-12">
      <div className="px-4 md:px-6 xl:px-8 py-5 lg:py-6 max-w-[1500px] mx-auto">
        <div className="flex items-end gap-4 mb-4 flex-wrap">
          <h1 className="font-headings font-bold text-[28px] lg:text-[32px] leading-tight text-ink" data-testid="anf-title">
            {t('side_requests')}
          </h1>
          <p className="text-[14px] text-ink-muted pb-1 hidden md:block">{t('anf_intro')}</p>
          <div className="ml-auto flex items-center gap-2.5 flex-wrap">
            <PlanUsage section="anfragen" />
            <Btn as={Link} to="/leads/new" primary data-testid="anf-capture">
              <Plus size={17} aria-hidden="true" />{t('capture_lead')}
            </Btn>
          </div>
        </div>
        {/* Website enquiries the plan holds back (P5): only their number;
            who wrote stays hidden until a plan releases them. */}
        {counts.held > 0 && (
          <OwnerLink keep to="/billing" data-testid="anf-held"
                className="mb-4 flex items-center gap-2 rounded-xl px-4 py-3 text-[14px] font-semibold text-[#7a4a10] bg-[#fbeee0]"
                style={{ border: '1px solid #ecd2ad' }}>
            <Inbox size={17} aria-hidden="true" />
            {t(counts.held === 1 ? 'w1t_held_one' : 'w1t_held', { n: counts.held })}
          </OwnerLink>
        )}
        {wide ? (
          <div className="grid grid-cols-[minmax(340px,420px)_minmax(0,1fr)] bg-paper rounded-xl overflow-hidden items-stretch min-h-[560px]"
               style={{ border: `1px solid ${LINE}` }}>
            <div className="min-w-0 flex" style={{ borderRight: `1px solid ${LINE}` }}>
              <div className="flex-1 min-w-0">{list}</div>
            </div>
            <div className="min-w-0">
              {id
                ? <AnfrageAkte key={id} jobId={id} t={t} onSeen={onSeen} onChanged={onChanged} backTo={`/anfragen${qs}`}
                               marksSeen={marks} />
                : !loading && (
                  <div className="p-10 text-center text-ink-muted" data-testid="anf-akte-none">
                    <Inbox size={28} className="mx-auto mb-2 opacity-60" aria-hidden="true" />
                    <p className="text-[13.5px]">{t(leads.length ? 'anf_pick' : 'anf_none_here')}</p>
                  </div>
                )}
            </div>
          </div>
        ) : list}
      </div>
    </div>
  );
}

/* ── one row ──────────────────────────────────────────────────────── */

function Row({ l, t, sel, to }) {
  const badge = sourceBadge(l);
  const name = l.customer?.name || t('anf_no_name');
  const what = l.leistung?.label || l.title;
  const spam = !!l.spam_at;
  const declined = l.status === 'cancelled' && !spam;
  return (
    <Link to={to} data-testid="anf-row" data-id={l.id} data-new={l.is_new ? '1' : '0'}
          aria-current={sel || undefined}
          className={`grid grid-cols-[minmax(0,1fr)_auto] gap-x-3 gap-y-1 px-4 py-3 transition-colors duration-ui ${
            sel ? 'bg-[#d9e7eb]' : 'hover:bg-[#fcf6ea]'}`}
          style={{ borderBottom: `1px solid ${LINE}`, boxShadow: sel ? 'inset 3px 0 0 #2d6a7f' : undefined }}>
      <span className="flex items-center gap-2 min-w-0">
        {l.is_new && (
          <i className="w-2 h-2 rounded-full bg-amber shrink-0" data-testid="anf-row-new"
             title={t('anf_new')} aria-label={t('anf_new')} />
        )}
        <b className={`text-[15px] text-ink truncate ${l.is_new ? 'font-bold' : 'font-semibold'}`}>{name}</b>
      </span>
      <span className="text-[14px] font-semibold tabular-nums text-ink text-right whitespace-nowrap" data-testid="anf-row-range">
        {l.range ? rangeText(l.range.low_gross, l.range.high_gross) : ''}
      </span>
      <small className="text-[13px] text-ink-muted truncate min-w-0">
        {[what, l.city].filter(Boolean).join(' · ')}
      </small>
      <small className="text-[12.5px] text-ink-muted text-right whitespace-nowrap">
        {ageText(receivedAt(l), t)}
      </small>
      <span className="col-span-2 flex items-center gap-1.5 min-w-0">
        <Tag tone={badge.tone} testid="anf-row-source">{t(badge.key)}</Tag>
        {declined && <Tag tone="muted">{t('anf_declined')}</Tag>}
        {spam && <Tag tone="muted" testid="anf-row-spam">{t(l.spam_auto ? 'w2c_spam_auto' : 'w2c_spam')}</Tag>}
        {l.merge_suggestion && !declined && !spam && <Tag tone="warn">{t('anf_maybe_known')}</Tag>}
        {l.range && !l.range.shown_price_known && (
          <span className="text-[11.5px] text-ink-muted truncate">{t('anf_range_recomputed_short')}</span>
        )}
      </span>
    </Link>
  );
}

function Empty({ filter, t }) {
  return (
    <div className="px-5 py-10 text-center" data-testid={`anf-empty-${filter}`}>
      <p className="text-[13.5px] text-ink-muted">{t(filter === 'spam' ? 'w2c_empty_spam' : `anf_empty_${filter}`)}</p>
      {filter !== 'declined' && filter !== 'spam' && (
        <Link to="/leads/new" className="inline-flex mt-3 h-9 px-3.5 items-center gap-1.5 rounded-[10px] text-[13px] font-semibold text-teal bg-paper"
              style={{ border: '1px solid #9c8866' }}>
          <Plus size={15} aria-hidden="true" />{t('capture_lead')}
        </Link>
      )}
      {filter === 'new' && (
        <p className="mt-3 text-[12.5px] text-ink-muted">
          <OwnerLink to="/settings/anfragen-rechner" className="underline text-teal" data-testid="anf-empty-rechner">
            {t('anf_empty_rechner')}
          </OwnerLink>
        </p>
      )}
    </div>
  );
}
