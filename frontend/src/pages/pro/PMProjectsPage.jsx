import React, { useEffect, useRef, useState, useMemo, useCallback } from 'react';
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom';
import api from '../../api/client';
import { useLang } from '../../contexts/LangContext';
import PlanUsage from '../../components/plan/PlanUsage';
import {
  Briefcase, Loader2, Search, CalendarClock, LayoutDashboard, List,
} from 'lucide-react';
import { moneyLocale, fmtEur } from '../../utils/money';
import { billedOn, jobPipeline, JOB_LIVE as LIVE, JOB_PIPE as PIPE, JOB_DONE as DONE } from '../../utils/moneyFigures';
import useJobAction from '../../hooks/useJobAction';
import JobListView from '../../components/pro/JobListView';
import {
  OverviewHero, WeekCalendar, StatusPills, JobTile, SKINS,
} from '../../components/pro/JobOverview';
import { useWide } from './arbeit/ui';
import ProjekteDesktop, { Bauzeiten } from './arbeit/ProjekteDesktop';
import LoadError from '../../components/LoadError';
import { showError } from '../../utils/showError';
import OwnerLink from '../../components/OwnerLink';

/**
 * Every job, in the two states a business cares about: what is running and
 * what is still coming.
 *
 * What this replaces, measured at 390 px: 597 of the first 820 pixels — 73 %
 * of the screen — went on a title, a subtitle listing project tools, four KPI
 * tiles of which two read € 0,00, a search box and ten filter chips, four of
 * them off the right edge. The first job row began below all of it and said
 * "— · A-2026-0077": no customer, no date, no amount.
 *
 * Now: one ring that says how much work is in flight and where it is stuck,
 * three tabs, and cards that carry the customer, the place, the money and the
 * same five step dots the job page draws as five cards. The ring's slices map
 * exactly onto the tabs — two overlapping classifications of the same pile is
 * the fastest way to make an overview untrustworthy.
 *
 * There is no floating "+ Auftrag" button. `MobileNav` already carries `Neu`
 * as its one accented entry, pointing at the same `/leads/new`: the same verb
 * twice on one screen, and the floating copy sat on top of the last row of the
 * list — which on the Läuft tab is a job with a live timer.
 */


const TABS = [
  { key: 'live', statuses: LIVE, labelKey: 'ov_tab_live' },
  { key: 'pipeline', statuses: PIPE, labelKey: 'ov_tab_pipeline' },
  { key: 'done', statuses: DONE, labelKey: 'ov_tab_done' },
];

/* Above this many rows in one tab, the search box earns its 56 px. Below it,
   scrolling is faster than typing and the field is just chrome. */
const SEARCH_FROM = 8;

/* The page reads on white, not on the brand cream: the ice-blue family the
   cards are drawn in measured 1.17x against cream and 1.29x against white —
   on the warm ground the accent was barely a shape. The two sibling lists keep
   their own accent so a screenshot says which one you are on: Auftraege navy,
   Projekte the brand teal-deep. Everything else about them is identical. */
const SKIN = {
  jobs: { accent: '#1e5490', tint: '#f2f6fa' },
  projects: { accent: '#1f4d5e', tint: '#eef4f5' },
};

/* From 1024 px up, Projekte is the "Baustelle mit Akte" layout (list and
   project side by side, phases and numbers), and the plain-job list has
   moved to /auftraege. Phones keep the screen below unchanged. */
export default function PMProjectsPage() {
  const { t } = useLang();
  const wide = useWide();
  const [params] = useSearchParams();
  if (wide && params.get('mode') === 'simple') return <Navigate to="/auftraege" replace />;
  if (wide) return <ProjekteDesktop t={t} />;
  /* The desktop's address of "Phasen bearbeiten": here phases are edited on
     the project's board. */
  const p = params.get('p');
  if (p && params.get('phasen') === '1') return <Navigate to={`/projects/${encodeURIComponent(p)}?tab=kanban`} replace />;
  return <PMProjectsMobile />;
}

function PMProjectsMobile() {
  const { t } = useLang();
  const navigate = useNavigate();
  // `?mode=project` narrows this to jobs carrying the full PM toolkit,
  // `?mode=simple` to plain jobs. Without it the Projekt tile and the Auftrag
  // tile on the home screen landed on the identical screen.
  const [params, setParams] = useSearchParams();
  const mode = params.get('mode');
  const isProject = mode === 'project';

  const [jobs, setJobs] = useState([]);
  const [quotes, setQuotes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [needsToolkit, setNeedsToolkit] = useState(false);
  const [invoices, setInvoices] = useState([]);   // null: not loaded, no figure
  const [failed, setFailed] = useState(null);
  /* In the address, so that back from a job finds the same tab. */
  const tab = TABS.some((x) => x.key === params.get('f')) ? params.get('f') : 'live';
  const setTab = (k) => setParams((p) => {
    const n = new URLSearchParams(p);
    if (k === 'live') n.delete('f'); else n.set('f', k);
    return n;
  }, { replace: true });
  const [search, setSearch] = useState('');
  /* Two ways to read the same buckets: the ring-and-spine overview, and a
     list drawn like the Angebote. Remembered per page, so Aufträge can stay
     on the list while Projekte stays on the overview. */
  const viewKey = `sm_jobs_view_${isProject ? 'project' : 'simple'}`;
  const [view, setViewState] = useState(() => {
    try { return localStorage.getItem(viewKey) === 'list' ? 'list' : 'overview'; } catch { return 'overview'; }
  });
  const setView = (v) => {
    setViewState(v);
    try { localStorage.setItem(viewKey, v); } catch { /* private mode */ }
  };
  useEffect(() => {
    try { setViewState(localStorage.getItem(viewKey) === 'list' ? 'list' : 'overview'); } catch { /* ignore */ }
  }, [viewKey]);

  const shown = useRef(null);
  const load = useCallback(async () => {
    if (shown.current !== (mode || 'all')) setLoading(true);
    try {
      /* Two requests, no new endpoint. The quotes are here because a job that
         has been quoted carries no `contract_amount` yet — the column is only
         filled on acceptance — so without them the offered slice of the ring
         would always be zero. */
      const [j, q, inv] = await Promise.all([
        api.get('/api/jobs', { params: { limit: 200, ...(mode ? { mode } : {}) } }),
        api.get('/api/quotes', { params: { limit: 200 } }).catch(() => null),
        mode === 'project' ? api.get('/api/invoices', { params: { limit: 200 } }).catch(() => null) : null,
      ]);
      setJobs(j.data.jobs || []);
      setQuotes(q?.data?.quotes || []);
      setInvoices(inv?.data?.invoices || null);
      setFailed(null);
      shown.current = mode || 'all';
    } catch (e) {
      if (e?.response?.status === 402) setNeedsToolkit(true);
      else if (shown.current === (mode || 'all')) showError(e);
      else setFailed(e);
    } finally { setLoading(false); }
  }, [mode]);

  useEffect(() => { load(); }, [load]);

  const act = useJobAction({ t, onChanged: () => load() });

  /* The ring, the line under the pills and every card's amount, from one
     place (utils/moneyFigures), all gross. The ring added the *net* total of
     sent quotes to the *gross* contract sum of accepted jobs, counted every
     tier of an offer, and the cards labelled the gross contract sum "netto".
     Werkzeuge reads the same function, so its Aufträge and Projekte cards
     say what this page says.

     Quotes are matched to the jobs on this screen only: counting a quote
     whose job is not here made the ring claim money above an empty tab. */
  const pipe = useMemo(() => jobPipeline(jobs, quotes), [jobs, quotes]);
  const { amounts, total, counts, sentFor, wonFor } = pipe;
  /* A card's amount, whatever tab it is on. */
  const worth = pipe.amountOf;

  const buckets = useMemo(() => {
    const b = { live: [], pipeline: [], done: [] };
    for (const j of jobs) {
      if (LIVE.includes(j.status)) b.live.push(j);
      else if (PIPE.includes(j.status)) b.pipeline.push(j);
      else if (DONE.includes(j.status)) b.done.push(j);
    }
    /* Live sorted by when it happens — a job with no date sinks. Pipeline
       sorted by how long it has been waiting, oldest first, because that is
       the one to chase. Done by how long the money has been sitting. */
    b.live.sort((x, y) => (x.scheduled_start || '9999').localeCompare(y.scheduled_start || '9999'));
    b.pipeline.sort((x, y) => (x.created_at || '').localeCompare(y.created_at || ''));
    b.done.sort((x, y) => (x.completed_at || '').localeCompare(y.completed_at || ''));
    return b;
  }, [jobs]);

  const tabCounts = useMemo(() => ({
    live: buckets.live.length, pipeline: buckets.pipeline.length, done: buckets.done.length,
  }), [buckets]);

  const billed = useMemo(() => (isProject
    ? { ...billedOn([...buckets.live, ...buckets.done], invoices), failed: !invoices } : null), [isProject, buckets, invoices]);

  const rows = useMemo(() => {
    const list = buckets[tab] || [];
    const q = search.trim().toLowerCase();
    if (!q) return list;
    return list.filter((j) => [j.title, j.customer_name, j.job_number, j.category]
      .some((v) => (v || '').toLowerCase().includes(q)));
  }, [buckets, tab, search]);

  if (needsToolkit) {
    return (
      <div className="min-h-screen bg-cream pb-24 md:pb-12">
        <div className="page-container py-10 max-w-2xl text-center">
          <Briefcase size={48} className="mx-auto text-teal mb-3" />
          <h1 className="text-3xl font-headings font-bold text-ink">{t('pm_needs_toolkit_title')}</h1>
          <p className="text-ink-muted mt-2 mb-6">{t('pm_needs_toolkit_body')}</p>
          <OwnerLink to="/billing" className="btn-primary inline-flex" data-testid="pm-get-toolkit-btn">{t('pm_get_toolkit_btn')}</OwnerLink>
        </div>
      </div>
    );
  }

  /* The app's locale, not the machine's: `undefined` printed
     "Wednesday, August 12" on a German page. */
  const today = new Date().toLocaleDateString(moneyLocale(),
    { weekday: 'long', day: 'numeric', month: 'long' });

  const skin = isProject ? SKIN.projects : SKIN.jobs;
  const tileSkin = isProject ? SKINS.projects : SKINS.jobs;
  /* What the selected status is worth, for the line under the pills. */
  const leadSum = rows.reduce((sum, j) => sum + pipe.amountOf(j), 0);

  return (
    <div className="min-h-screen bg-paper pb-28 md:pb-12">
      <div className="page-container py-4 max-w-3xl">
        <div className="flex items-center gap-2.5 mb-3">
          <span className="w-10 h-10 rounded-[14px] text-paper grid place-items-center shrink-0"
                style={{ background: skin.accent }}
                aria-hidden="true"><Briefcase size={19} /></span>
          <span className="min-w-0">
            <p className="text-[12px] text-ink-muted">{today}</p>
            <h1 className="text-[17px] font-headings font-bold text-ink truncate"
                data-testid="pm-list-title">
              {isProject ? t('nav_projects') : t('nav_jobs')}
            </h1>
          </span>
          {isProject && <PlanUsage section="projekte" className="shrink-0" />}
          <Link to="/schedule" className="ml-auto tap-44 shrink-0 w-10 h-10 rounded-[13px] bg-paper
                     border grid place-items-center text-ink-muted"
                style={{ borderColor: '#dbe4ec' }}
                aria-label={t('pm_schedule_title')} data-testid="pm-open-schedule">
            <CalendarClock size={17} />
          </Link>
        </div>

        <div className="relative grid grid-cols-2 rounded-xl border bg-paper p-1 mb-3"
             style={{ borderColor: '#dbe4ec' }} role="tablist" data-testid="pm-view-tabs">
          <span aria-hidden="true"
                className="absolute top-1 bottom-1 left-1 w-[calc(50%-4px)] rounded-lg
                           transition-transform duration-ui ease-out"
                style={{ background: skin.tint, boxShadow: `inset 0 0 0 1px ${skin.accent}33`,
                         transform: view === 'list' ? 'translateX(100%)' : 'none' }} />
          {[['overview', LayoutDashboard, t('ov_view_overview')], ['list', List, t('ov_view_list')]]
            .map(([v, Icon, label]) => (
              <button key={v} type="button" role="tab" aria-selected={view === v}
                      onClick={() => setView(v)} data-testid={`pm-view-${v}`}
                      className="relative min-h-[40px] flex items-center justify-center gap-1.5
                                 text-[13px] font-bold transition-colors duration-ui"
                      style={{ color: view === v ? skin.accent : undefined }}>
                <Icon size={15} aria-hidden="true"
                      className={view === v ? '' : 'text-ink-muted'} />
                <span className={view === v ? '' : 'text-ink-muted'}>{label}</span>
              </button>
            ))}
        </div>

        {loading ? (
          <div className="flex justify-center py-14" data-testid="ov-loading">
            <Loader2 size={24} className="text-teal animate-spin" />
          </div>
        ) : failed ? (
          <LoadError error={failed} onRetry={load} />
        ) : view === 'list' ? (
          <JobListView tabs={TABS} tab={tab} onTab={setTab} buckets={buckets} counts={tabCounts}
                       sentFor={sentFor} worth={worth} t={t} act={act} navigate={navigate}
                       locale={moneyLocale()} />
        ) : (
          <div className="grid gap-4">
            <OverviewHero amounts={amounts} total={total} counts={counts} tab={tab}
                          onPick={setTab} skin={tileSkin} t={t} billed={billed} />

            <WeekCalendar jobs={jobs} skin={tileSkin} t={t} />

            {isProject && buckets.live.length > 0 && (
              <Bauzeiten projects={buckets.live} today={new Date(new Date().toDateString())}
                         onPick={(id) => navigate(`/projects/${id}`)} t={t} />
            )}

            <StatusPills tabs={TABS} tab={tab} counts={tabCounts} onPick={setTab} skin={tileSkin} t={t}
                         lead={rows.length ? {
                           text: `${t(TABS.find((x) => x.key === tab).labelKey)} · ${t(`ov_lead_${tab}`)}`,
                           amount: fmtEur(leadSum),
                         } : null} />

            {buckets[tab].length >= SEARCH_FROM && (
              <label className="flex items-center gap-2 rounded-xl border bg-paper
                                px-3 min-h-[44px]" style={{ borderColor: '#dbe4ec' }}>
                <Search size={15} className="text-ink-muted shrink-0" aria-hidden="true" />
                <input value={search} onChange={(e) => setSearch(e.target.value)}
                       placeholder={t('pm_search_ph')} data-testid="ov-search"
                       className="flex-1 bg-transparent text-[13px] outline-none min-w-0" />
              </label>
            )}

            {rows.length ? (
              <div className="grid gap-3" data-testid={`ov-list-${tab}`}>
                {rows.map((j) => (
                  <JobTile key={j.id} j={j} tab={tab} q={sentFor[j.id] || wonFor[j.id]}
                           worth={worth} t={t} act={act} navigate={navigate} skin={tileSkin} />
                ))}
              </div>
            ) : (
              <Empty text={t(`ov_empty_${tab}`)} testid={`ov-empty-${tab}`}
                     action={tab === 'pipeline'
                       ? { label: t('ov_calculate'), onClick: () => navigate('/estimate') }
                       : tab === 'live' && tabCounts.pipeline > 0
                         ? { label: t('ov_show_pipeline', { n: tabCounts.pipeline }), onClick: () => setTab('pipeline') }
                         : null} />
            )}
          </div>
        )}
      </div>
    </div>
  );
}


/* ── empty state ───────────────────────────────────────────────────── */

function Empty({ text, testid, action }) {
  return (
    <div className="rounded-2xl border border-dashed border-sm-border bg-cream-soft px-4 py-6
                    text-center" data-testid={testid}>
      <p className="text-[13px] text-ink-soft">{text}</p>
      {/* An empty list points at the next step rather than ending the page. */}
      {action && (
        <button type="button" onClick={action.onClick} data-testid={`${testid}-go`}
                className="mt-3 min-h-[40px] px-4 rounded-xl border border-sm-border bg-paper
                           text-[13px] font-bold text-teal">{action.label}</button>
      )}
    </div>
  );
}
