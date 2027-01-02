import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  FolderOpen, Plus, Euro, Loader2, Search, GanttChart, Share2, ListChecks, Receipt, ChevronLeft, Pencil,
} from 'lucide-react';
import api from '../../../api/client';
import { fmtEur, fmtNum } from '../../../utils/money';
import { billedOn, jobPipeline } from '../../../utils/moneyFigures';
import { jobWorth } from '../../../utils/jobWorth';
import LoadError from '../../../components/LoadError';
import { statusLabel } from '../../../utils/jobStatus';
import {
  bucketOf, bauWindow, barOf, orderPhases, phaseProgress, phaseState, shortRange, spanOf,
  matches, parseDay,
} from './arbeitLogic';
import {
  FigGrid, Chips, GroupHead, Tag, Btn, Box, KV, StepRail, Bar, LINE,
} from './ui';
import { STATUS_TONE, customerOf } from './JobAkte';
import PhasenPlan, { TeamBox } from './phasen/PhasenPlan';
import { teamOf } from './phasen/phasenLogic';

/**
 * Projekte on the desktop (design 11/12): figures and the Bauzeiten of the
 * active projects on top, the list left, the selected project right — its
 * phases straight under the title and its numbers in a column of their own.
 *
 * Phases are the project's tasks (`job_tasks`), in due-date order; their
 * dates and states are the ones the Kanban and the Gantt on the project page
 * edit. Every figure comes from `/api/jobs/{id}/overview`, `/api/invoices` or
 * the job list; nothing is estimated here.
 *
 * "Phasen bearbeiten" (design 13) opens the project's Bauzeitplan in this
 * view (?p=<id>&phasen=1): phases added, renamed, dated, staffed, moved on
 * or deleted in place, through the same task endpoints the project page's
 * Kanban uses. Gantt, board templates, sharing and billing stay on the
 * project page, linked from there.
 */

const GROUPS = [['run', 'ar_g_run'], ['plan', 'ar_g_plan'], ['done', 'ar_g_done'], ['ask', 'ar_g_ask'], ['past', 'ar_g_closed']];
const CHIPS = { active: ['run', 'plan', 'done'], ask: ['ask'], past: ['past'], all: ['run', 'plan', 'done', 'ask', 'past'] };
const num = (v) => Number(v || 0);

export default function ProjekteDesktop({ t }) {
  const [params, setParams] = useSearchParams();
  const [jobs, setJobs] = useState([]);
  const [quotes, setQuotes] = useState([]);
  const [invoices, setInvoices] = useState([]);
  const [tasks, setTasks] = useState({});
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(null);
  const [chip, setChip] = useState('active');
  const [search, setSearch] = useState('');
  const selected = params.get('p');
  const phasen = params.get('phasen') === '1';

  const load = useCallback(async () => {
    try {
      const [j, q, inv] = await Promise.all([
        api.get('/api/jobs', { params: { mode: 'project', limit: 200 } }),
        api.get('/api/quotes', { params: { limit: 200 } }).catch(() => null),
        api.get('/api/invoices', { params: { limit: 200 } }).catch(() => null),
      ]);
      const list = j.data?.jobs || [];
      setJobs(list);
      setQuotes(q?.data?.quotes || []);
      setInvoices(inv?.data?.invoices || null);
      setFailed(null);
      /* Phases for the list's progress dots and chips. One small request per
         project, the open ones first; a business runs a handful at a time. */
      const order = [...list].sort((a, b) => (bucketOf(a) === 'past') - (bucketOf(b) === 'past')).slice(0, 40);
      const got = await Promise.all(order.map((p) => api.get(`/api/jobs/${p.id}/tasks`)
        .then((r) => [p.id, r.data?.tasks || []]).catch(() => [p.id, []])));
      setTasks(Object.fromEntries(got));
    } catch (e) {
      setFailed(e);
    } finally { setLoading(false); }
  }, []);
  useEffect(() => { load(); }, [load]);

  /* After a phase edit: that project's phases again, nothing else. */
  const reloadTasks = useCallback(async (id) => {
    try {
      const r = await api.get(`/api/jobs/${id}/tasks`);
      setTasks((cur) => ({ ...cur, [id]: r.data?.tasks || [] }));
    } catch { /* the plan keeps what it has */ }
  }, []);
  const setPhasen = (on) => setParams((p) => {
    const n = new URLSearchParams(p);
    if (on) n.set('phasen', '1'); else n.delete('phasen');
    return n;
  });

  const today = useMemo(() => new Date(), []);
  const pipe = useMemo(() => jobPipeline(jobs, quotes), [jobs, quotes]);
  const by = useMemo(() => {
    const b = { run: [], plan: [], done: [], ask: [], past: [] };
    jobs.forEach((j) => b[bucketOf(j)].push(j));
    const when = (j) => j.scheduled_start || '9999';
    Object.values(b).forEach((l) => l.sort((x, y) => when(x).localeCompare(when(y))));
    return b;
  }, [jobs]);
  const active = useMemo(() => [...by.run, ...by.plan, ...by.done], [by]);

  /* Money already billed on the active projects, gross, from the invoice
     list: issued documents only, a cancelled one and its Storno net to zero. */
  const billed = useMemo(() => billedOn(active, invoices), [invoices, active]);

  useEffect(() => {
    if (loading || selected) return;
    const first = by.run[0] || by.plan[0] || by.done[0] || by.ask[0];
    if (first) setParams((p) => { const n = new URLSearchParams(p); n.set('p', first.id); return n; }, { replace: true });
  }, [loading, selected, by, setParams]);
  const pick = (id) => setParams((p) => { const n = new URLSearchParams(p); n.set('p', id); return n; }, { replace: true });

  const figs = [
    { key: 'active', label: t('ar_pf_active'), value: String(active.length),
      sub: t('ar_pf_active_sub', { a: by.run.length, b: by.plan.length }) },
    { key: 'sum', label: t('ar_pf_sum'), value: fmtEur(active.reduce((s, j) => s + pipe.amountOf(j), 0)),
      sub: `${t('ov_gross')} · ${t(active.length === 1 ? 'ar_n_projects_one' : 'ar_n_projects', { n: active.length })}` },
    { key: 'billed', label: t('ar_pf_billed'), value: invoices ? fmtEur(billed.gross) : '—',
      sub: !invoices ? t('ar_not_loaded') : `${t('ov_gross')} · ${t(billed.n === 1 ? 'ar_n_invoices_one' : 'ar_n_invoices', { n: billed.n })}` },
    { key: 'open', label: t('ar_pf_open'), value: invoices ? fmtEur(billed.open) : '—', tone: billed.open > 0 ? 'warn' : undefined,
      sub: !invoices ? t('ar_not_loaded') : billed.open > 0 ? t('ar_pf_open_sub') : t('ar_all_paid') },
  ];

  const counts = Object.fromEntries(Object.entries(CHIPS).map(([k, bs]) => [k, bs.reduce((s, b) => s + by[b].length, 0)]));
  const groups = GROUPS.filter(([b]) => CHIPS[chip].includes(b))
    .map(([b, label]) => ({ key: b, label: t(label), rows: by[b].filter((j) => matches(j, search)) }))
    .filter((g) => g.rows.length);
  const sel = jobs.find((j) => j.id === selected) || null;

  if (phasen && loading) {
    return <div className="min-h-screen bg-cream flex justify-center pt-24"><Loader2 size={24} className="text-teal animate-spin" /></div>;
  }
  if (phasen && sel) {
    return (
      <PhasenView job={sel} tasks={tasks[sel.id]} allTasks={tasks} t={t}
                  onBack={() => setPhasen(false)} onReload={() => reloadTasks(sel.id)} />
    );
  }

  return (
    <div className="min-h-screen bg-cream pb-12">
      <div className="px-6 xl:px-8 py-6 max-w-[1500px] mx-auto">
        <div className="flex items-end gap-4 mb-4">
          <h1 className="font-headings font-bold text-[32px] leading-tight text-ink" data-testid="pm-list-title">{t('nav_projects')}</h1>
          <p className="text-[14px] text-ink-muted pb-1">{t('ar_intro_projects')}</p>
          <Btn as={Link} to="/leads/new?mode=project" primary className="ml-auto" data-testid="pj-new">
            <Plus size={17} aria-hidden="true" />{t('ar_new_project')}
          </Btn>
        </div>

        <div className="grid grid-cols-2 gap-3.5 mb-3.5">
          {failed && !jobs.length ? <span /> : <FigGrid items={figs} testid="pj-figs" />}
          <Bauzeiten projects={[...by.run, ...by.plan]} today={today} sel={selected} onPick={pick} t={t} />
        </div>

        <div className="grid grid-cols-[minmax(340px,400px)_minmax(0,1fr)] bg-paper rounded-xl overflow-hidden"
             style={{ border: `1px solid ${LINE}` }}>
          <section className="min-w-0 flex flex-col" style={{ borderRight: `1px solid ${LINE}` }} data-testid="pj-list">
            <div className="p-3.5 grid gap-2.5">
              <label className="flex items-center gap-2 h-10 px-3 rounded-[10px]" style={{ border: '1px solid #9c8866' }}>
                <Search size={16} className="text-ink-muted shrink-0" aria-hidden="true" />
                <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder={t('ar_search_projects')}
                       className="flex-1 min-w-0 bg-transparent outline-none text-[14px]" data-testid="pj-search" />
              </label>
              <Chips value={chip} onChange={setChip} testid="pj-chip" options={[
                { key: 'active', label: t('ar_chip_active'), count: counts.active },
                { key: 'ask', label: t('ar_chip_ask'), count: counts.ask },
                { key: 'past', label: t('ar_chip_closed'), count: counts.past },
                { key: 'all', label: t('ar_chip_all'), count: counts.all },
              ]} />
            </div>
            {loading ? (
              <div className="flex justify-center py-12"><Loader2 size={22} className="text-teal animate-spin" /></div>
            ) : failed && !jobs.length ? (
              <div className="px-3.5 pb-3.5"><LoadError error={failed} onRetry={load} /></div>
            ) : groups.length === 0 ? (
              <div className="px-4 py-10 text-center text-[13.5px] text-ink-muted" data-testid={`pj-empty-${chip}`}>
                {search ? t('ar_empty_search') : t('ar_empty_projects')}
              </div>
            ) : groups.map((g) => (
              <div key={g.key}>
                <GroupHead label={g.label} right={g.rows.length} />
                {g.rows.map((j) => (
                  <ProjectRow key={j.id} j={j} t={t} tasks={tasks[j.id]} amount={pipe.amountOf(j)}
                              sel={selected === j.id} onPick={() => pick(j.id)} />
                ))}
              </div>
            ))}
            {!loading && (
              <p className="mt-auto px-4 py-3 text-[12px] text-ink-muted" style={{ borderTop: `1px solid ${LINE}` }}>
                {t('ar_foot_projects')}
              </p>
            )}
          </section>
          <div className="min-w-0">
            {sel ? <ProjectAkte key={sel.id} job={sel} tasks={tasks[sel.id]} t={t} onEditPhases={() => setPhasen(true)} />
              : !loading && <p className="p-8 text-[13px] text-ink-muted">{t('ar_pick_project')}</p>}
          </div>
        </div>
      </div>
    </div>
  );
}

/* ── Bauzeiten: weeks across, one bar per active project ─────────── */

export function Bauzeiten({ projects, today, sel, onPick, t }) {
  const win = useMemo(() => bauWindow(today, 8), [today]);
  const rows = projects.map((p) => ({ p, bar: barOf(p, win, today), span: spanOf(p) })).slice(0, 5);
  const pct = (v) => `${(v * 100).toFixed(2)}%`;
  return (
    <section className="bg-paper rounded-xl px-3 pt-2.5 pb-3 min-w-0" style={{ border: `1px solid ${LINE}` }}
             data-testid="pj-bau" aria-label={t('ar_bau')}>
      <div className="flex items-center gap-2 h-[24px] whitespace-nowrap">
        <b className="font-headings font-semibold text-[15px] text-ink">{t('ar_bau')}</b>
        <span className="text-[12px] text-ink-muted">{t('ar_kw_range', { a: win.ticks[0].kw, b: win.ticks[win.ticks.length - 1].kw })}</span>
      </div>
      <div className="grid grid-cols-[92px_minmax(0,1fr)_68px] sm:grid-cols-[128px_minmax(0,1fr)_72px] gap-x-2 mt-1.5 text-[12px]">
        <span />
        <span className="relative h-[18px]" style={{ borderBottom: `1px solid ${LINE}` }}>
          {win.ticks.map((k) => (
            <span key={k.kw} className="absolute top-0 pl-1 text-ink-muted tabular-nums" style={{ left: pct(k.at), borderLeft: `1px solid ${LINE}` }}>
              {k.kw}
            </span>
          ))}
        </span>
        <span />
        {rows.length === 0 && (
          <p className="col-span-3 py-3 text-ink-muted" data-testid="pj-bau-empty">{t('ar_bau_empty')}</p>
        )}
        {rows.map(({ p, bar, span }) => (
          <button key={p.id} type="button" onClick={() => onPick(p.id)} data-testid="pj-bau-row"
                  className={`contents group`}>
            <span title={p.title}
                  className={`h-[22px] flex items-center font-semibold rounded-l-md pl-1 min-w-0 ${sel === p.id ? 'bg-[#d9e7eb] text-teal-deep' : 'text-ink'}`}>
              <span className="truncate">{p.title}</span>
            </span>
            <span className={`relative h-[22px] ${sel === p.id ? 'bg-[#d9e7eb]' : ''}`}>
              {win.ticks.map((k) => <i key={k.kw} className="absolute top-0 bottom-0 w-px" style={{ left: pct(k.at), background: '#f1e5cf' }} />)}
              {bar ? (
                <>
                  <i className="absolute top-[7px] h-2 rounded-[3px]" style={{ left: pct(bar.left), width: pct(bar.width), background: '#e9d7b4' }} />
                  <i className={`absolute top-[7px] h-2 rounded-[3px] ${p.status === 'in_progress' ? 'bg-green-pos' : 'bg-teal/60'}`}
                     style={{ left: pct(bar.left), width: pct(bar.done) }} />
                </>
              ) : (
                <span className="absolute inset-0 flex items-center pl-1 text-ink-muted">{span ? t('ar_bau_outside') : t('ov_no_date')}</span>
              )}
              <i className="absolute top-0 bottom-0 w-[2px] bg-teal-deep" style={{ left: pct(win.todayAt + 0.5 / win.days) }} />
            </span>
            <span className={`h-[22px] flex items-center justify-end pr-1 text-ink-muted tabular-nums rounded-r-md ${sel === p.id ? 'bg-[#d9e7eb]' : ''}`}>
              {span ? t('ar_until', { d: shortRange(span.end) }) : ''}
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}

/* ── one project row ──────────────────────────────────────────────── */

function ProjectRow({ j, t, tasks, amount, sel, onPick }) {
  const ph = orderPhases(tasks);
  const pr = phaseProgress(ph);
  const cur = ph.find((x) => x.column_key === 'doing');
  const s = spanOf(j);
  const chip = cur ? { tone: 'now', text: cur.title }
    : j.status === 'completed' ? { tone: 'warn', text: statusLabel(j.status, t) }
      : ['accepted', 'scheduled'].includes(j.status) && s ? { tone: 'info', text: t('ar_from', { d: shortRange(s.start) }) }
        : ['invoiced', 'closed'].includes(j.status) ? { tone: 'ok', text: statusLabel(j.status, t) }
          : { tone: STATUS_TONE[j.status], text: statusLabel(j.status, t, j) };
  return (
    <button type="button" onClick={onPick} data-testid="pj-row" data-id={j.id} aria-current={sel || undefined}
            className={`w-full text-left grid grid-cols-[minmax(0,1fr)_auto] gap-x-3 gap-y-1 px-4 py-3 ${sel ? 'bg-[#d9e7eb]' : 'hover:bg-[#fcf6ea]'}`}
            style={{ borderBottom: `1px solid ${LINE}`, boxShadow: sel ? 'inset 3px 0 0 #2d6a7f' : undefined }}>
      <span className="flex items-start gap-2 min-w-0">
        <b className="text-[15px] font-semibold text-ink leading-5 min-w-0 line-clamp-2">{j.title}</b>
        <Tag tone={chip.tone} className="shrink-0 max-w-[112px]">{chip.text}</Tag>
      </span>
      <span className="text-[15px] font-semibold tabular-nums text-ink whitespace-nowrap">{amount ? fmtEur(amount) : '—'}</span>
      <small className="text-[13px] text-ink-muted truncate">
        {[j.customer_name, j.customer_city || j.site_city, j.job_number].filter(Boolean).join(' · ')}
      </small>
      <small className="flex items-center justify-end gap-1.5 text-[12.5px] text-ink-muted tabular-nums">
        {pr.total > 0 && (
          <>
            <span className="flex gap-[2px]" aria-hidden="true">
              {ph.slice(0, 10).map((x) => (
                <i key={x.id} className={`w-[7px] h-[5px] rounded-[2px] ${x.column_key === 'done' ? 'bg-green-pos' : x.column_key === 'doing' ? 'bg-amber' : ''}`}
                   style={x.column_key === 'todo' ? { background: '#e9d7b4' } : undefined} />
              ))}
            </span>
            {`${pr.done}/${pr.total}`}
          </>
        )}
      </small>
    </button>
  );
}

/* A project's figures; `lost` when they could not be read, so that the box
   says so instead of turning for ever. */
function useNumbers(id) {
  const [got, setGot] = useState({ ov: null, detail: null, lost: null });
  const [tries, setTries] = useState(0);
  useEffect(() => {
    let live = true;
    setGot((g) => ({ ...g, lost: null }));
    Promise.all([api.get(`/api/jobs/${id}/overview`), api.get(`/api/jobs/${id}`)])
      .then(([a, b]) => { if (live) setGot({ ov: a.data, detail: b.data, lost: null }); })
      .catch((e) => { if (live) setGot((g) => ({ ...g, lost: e })); });
    return () => { live = false; };
  }, [id, tries]);
  const again = useCallback(() => setTries((n) => n + 1), []);
  return { ...got, again };
}

/* ── the selected project: phases under the title, numbers beside ── */

function ProjectAkte({ job, tasks, t, onEditPhases }) {
  const { ov, detail, lost, again } = useNumbers(job.id);

  const ph = orderPhases(tasks || detail?.tasks);
  const pr = phaseProgress(ph);
  const cur = ph.find((x) => x.column_key === 'doing');
  const cust = customerOf(detail?.customer);
  const where = [job.site_address || cust.address,
    [job.site_postal_code || cust.postal_code, job.site_city || cust.city].filter(Boolean).join(' ')].filter(Boolean).join(', ');
  const span = spanOf(job);
  const billType = job.status === 'completed' ? 'schluss'
    : ['accepted', 'scheduled', 'in_progress'].includes(job.status) ? 'abschlag' : null;

  const steps = ph.map((p) => {
    const st = phaseState(p);
    const due = parseDay(p.due_date);
    return {
      key: p.id, state: st, title: p.title,
      sub: [st === 'now' ? t('job_tasks_running') : null, p.assignee].filter(Boolean).join(' · ') || null,
      date: due ? t('ar_until', { d: shortRange(due) }) : '',
    };
  });

  return (
    <div className="grid gap-4 p-5 xl:p-6" data-testid="pj-akte">
      <header className="flex items-start gap-4">
        <div className="min-w-0 flex-1 grid gap-1.5">
          <span className="flex items-center gap-2 flex-wrap">
            <Tag tone={STATUS_TONE[job.status]} testid="pj-status">
              {cur ? `${statusLabel(job.status, t)} · ${cur.title}` : statusLabel(job.status, t)}
            </Tag>
            {span && <span className="text-[12.5px] text-ink-muted">{shortRange(span.start, span.end)}</span>}
          </span>
          <h2 className="font-headings font-bold text-[24px] leading-[30px] text-ink" data-testid="pj-title">{job.title}</h2>
          <p className="text-[13.5px] text-ink-muted">{[job.customer_name || cust.name, where, job.job_number].filter(Boolean).join(' · ')}</p>
        </div>
        <div className="flex flex-wrap justify-end gap-2 shrink-0 max-w-[50%]">
          <Btn as={Link} to={`/projects/${job.id}`} data-testid="pj-open"><FolderOpen size={17} aria-hidden="true" />{t('ar_open_file')}</Btn>
          {billType && (
            <Btn as={Link} primary to={`/jobs/${job.id}/invoice?type=${billType}`} data-testid={`pj-bill-${billType}`}>
              <Euro size={17} aria-hidden="true" />{t(billType === 'schluss' ? 'ar_final_invoice' : 'ar_request_abschlag')}
            </Btn>
          )}
        </div>
      </header>

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)] gap-4 items-start">
        <Box title={<>{t('ar_phases')} <Tag tone="muted">{pr.total}</Tag></>}
             right={pr.total ? (
               <span className="flex items-center gap-3">
                 <span className="flex items-center gap-1"><i className="w-2 h-2 rounded-full bg-green-pos" />{t('ar_ph_done', { n: pr.done })}</span>
                 <span className="flex items-center gap-1"><i className="w-2 h-2 rounded-full bg-amber" />{t('ar_ph_now', { n: pr.now })}</span>
                 <span className="flex items-center gap-1"><i className="w-2 h-2 rounded-full" style={{ border: '1.5px solid #9c8866' }} />{t('ar_ph_next', { n: pr.next })}</span>
               </span>) : null}
             testid="pj-phases">
          {tasks === undefined && !detail ? <Loader2 size={18} className="text-teal animate-spin" />
            : steps.length ? <StepRail steps={steps} testid="pj-phase-rail" />
              : <p className="text-[13px] text-ink-muted" data-testid="pj-phases-empty">{t('ar_phases_none')}</p>}
          <div className="flex flex-wrap gap-x-4 gap-y-1 mt-3 pt-3 text-[13px] font-semibold text-teal" style={{ borderTop: `1px solid ${LINE}` }}>
            <Link to={`/projects/${job.id}?tab=gantt`} className="inline-flex items-center gap-1.5"><GanttChart size={15} aria-hidden="true" />{t('ar_open_gantt')}</Link>
            <button type="button" onClick={onEditPhases} className="inline-flex items-center gap-1.5" data-testid="pj-edit-phases"><Pencil size={15} aria-hidden="true" />{t('ar_edit_phases')}</button>
            <Link to={`/projects/${job.id}?tab=share`} className="inline-flex items-center gap-1.5"><Share2 size={15} aria-hidden="true" />{t('ar_share')}</Link>
          </div>
        </Box>
        <Zahlen job={job} ov={ov} detail={detail} lost={lost} again={again} pr={pr} t={t} />
      </div>
    </div>
  );
}

function Zahlen({ job, ov, detail, lost, again, pr, t }) {
  if (lost) {
    return <Box title={t('ar_numbers')} testid="pj-numbers"><LoadError compact error={lost} onRetry={again} /></Box>;
  }
  if (!ov) {
    return <Box title={t('ar_numbers')} testid="pj-numbers"><Loader2 size={18} className="text-teal animate-spin" /></Box>;
  }
  const quote = ov.quote?.id ? ov.quote : null;
  const cos = detail?.change_orders || [];
  const approved = num(ov.change_orders?.approved_net) + num(ov.change_orders?.invoiced_net);
  const pending = cos.filter((c) => ['draft', 'sent'].includes(c.status));
  const pendingSum = pending.reduce((s, c) => s + num(c.net_amount), 0);
  const budget = num(quote?.net_total) + approved;
  const extraGross = num(detail?.changes_gross ?? job.changes_gross);
  const f = ov.financials || {};
  const hours = num(ov.time?.billable_hours);
  const diaryH = num(ov.diary_hours);
  const pl = ov.pl || {};
  const nowPct = pr.total ? Math.round((pr.now / pr.total) * 100) : 0;
  const cells = [
    { k: 'billed', l: t('ar_billed'), v: fmtEur(f.invoiced_net), s: t('ov_net') },
    { k: 'open', l: t('ar_open'), v: fmtEur(f.outstanding), s: t('ar_open_sub'), warn: num(f.outstanding) > 0 },
    { k: 'hours', l: t('ar_hours'), v: `${fmtNum(hours || diaryH, 1)} h`, s: hours ? t('ar_hours_timer') : t('ar_hours_diary') },
    num(pl.revenue_eur) > 0 && num(pl.labour_rate_eur) > 0
      ? { k: 'margin', l: t('ar_margin'), v: `${fmtNum(pl.margin_pct, 0)} %`, s: t('ar_margin_sub'), ok: num(pl.margin_pct) > 0 }
      : { k: 'material', l: t('ar_material'), v: fmtEur(pl.materials_actual_eur), s: t('ar_material_sub', { v: fmtEur(pl.materials_planned_eur) }) },
  ];
  return (
    <Box title={t('ar_numbers')}
         right={pr.total ? <span className="font-headings font-semibold text-[20px] text-ink">{pr.pct} %<small className="text-[12px] font-medium text-ink-muted ml-1">{t('ar_done_word')}</small></span> : null}
         testid="pj-numbers">
      {pr.total > 0 && (
        <>
          <Bar done={pr.pct} now={nowPct} />
          <p className="text-[12px] text-ink-muted mt-1.5 mb-2">
            {t('ar_ph_of', { a: pr.done, b: pr.total })}
            {spanOf(job) ? ` · ${t('ar_until', { d: shortRange(spanOf(job).end) })}` : ''}
          </p>
        </>
      )}
      {quote ? <KV k={`${t('quote')} ${quote.quote_number || ''} · ${t('ov_net')}`} v={fmtEur(quote.net_total)} />
        : num(job.contract_amount) > 0 && <KV k={t('ar_agreed_gross')} v={fmtEur(job.contract_amount)} />}
      {quote && approved > 0 && <KV k={t('ar_extras_ok')} v={`+ ${fmtEur(approved)}`} />}
      {/* Without a quote the agreed amount is gross, so the extras are too. */}
      {!quote && extraGross > 0 && <KV k={t('job_changes_gross')} v={`+ ${fmtEur(extraGross)}`} />}
      {pending.length > 0 && <KV muted k={t(pending.length === 1 ? 'ar_extras_open_one' : 'ar_extras_open', { n: pending.length })} v={`(${fmtEur(pendingSum)})`} testid="pj-extras-open" />}
      {quote && <KV sum k={`${t('ar_budget')} · ${t('ov_net')}`} v={fmtEur(budget)} testid="pj-budget" />}
      {!quote && extraGross > 0 && <KV sum k={`${t('ar_budget')} · ${t('ov_gross')}`} v={fmtEur(jobWorth(detail || job))} testid="pj-budget" />}
      <div className="grid grid-cols-2 gap-2 mt-3">
        {cells.map((c) => (
          <div key={c.k} className="rounded-[10px] px-3 py-2 min-w-0" style={{ border: `1px solid ${LINE}`, background: c.warn ? '#fff8ec' : undefined }}
               data-testid={`pj-num-${c.k}`}>
            <span className="block text-[12px] text-ink-muted">{c.l}</span>
            <b className={`block font-headings text-[18px] tabular-nums ${c.warn ? 'text-[#8a5a10]' : c.ok ? 'text-[#3b6f32]' : 'text-ink'}`}>{c.v}</b>
            <small className="block text-[11.5px] text-ink-muted truncate">{c.s}</small>
          </div>
        ))}
      </div>
      <Link to={`/projects/${job.id}?tab=billing`} className="mt-3 inline-flex items-center gap-1.5 text-[13px] font-semibold text-teal">
        <Receipt size={15} aria-hidden="true" />{t('ar_extras_and_bills')}
      </Link>
    </Box>
  );
}

/* ── Phasen bearbeiten (design 13): the plan left, the numbers right ─ */

function PhasenView({ job, tasks, allTasks, t, onBack, onReload }) {
  const { ov, detail, lost, again } = useNumbers(job.id);
  useEffect(() => { window.scrollTo?.(0, 0); }, []);

  const ph = orderPhases(tasks || detail?.tasks);
  const pr = phaseProgress(ph);
  const cur = ph.find((x) => x.column_key === 'doing');
  const cust = customerOf(detail?.customer);
  const where = [job.site_address || cust.address,
    [job.site_postal_code || cust.postal_code, job.site_city || cust.city].filter(Boolean).join(' ')].filter(Boolean).join(', ');
  /* Team names to pick from: this project's first, then everyone on the
     other projects' phases. */
  const names = useMemo(() => {
    const own = teamOf(tasks || []).map((m) => m.name);
    const other = teamOf(Object.values(allTasks || {}).flat()).map((m) => m.name);
    const seen = new Set(own.map((n) => n.toLowerCase()));
    return [...own, ...other.filter((n) => !seen.has(n.toLowerCase()))].slice(0, 12);
  }, [tasks, allTasks]);

  return (
    <div className="min-h-screen bg-cream pb-12" data-testid="ph-view">
      <div className="px-6 xl:px-8 py-6 max-w-[1500px] mx-auto">
        <button type="button" onClick={onBack} data-testid="ph-back"
                className="inline-flex items-center gap-1 text-[14px] font-semibold text-teal">
          <ChevronLeft size={16} aria-hidden="true" />{t('nav_projects')}
          <span className="font-normal text-ink-muted">· {t('rsw_ph_plan')}</span>
        </button>
        <div className="flex flex-wrap items-end gap-x-5 gap-y-3 mt-1.5 mb-4">
          <div className="min-w-0 flex-1 grid gap-1.5">
            <span className="flex items-center gap-2 flex-wrap">
              <Tag tone={STATUS_TONE[job.status]} testid="ph-status">
                {cur ? `${statusLabel(job.status, t)} · ${cur.title}` : statusLabel(job.status, t)}
              </Tag>
              {pr.total > 0 && <span className="text-[13px] text-ink-muted">{t('ar_ph_of', { a: pr.done, b: pr.total })}</span>}
            </span>
            <h1 className="font-headings font-bold text-[28px] leading-[34px] text-ink" data-testid="ph-title">{job.title}</h1>
            <p className="text-[14px] text-ink-muted">{[job.customer_name || cust.name, where, job.job_number].filter(Boolean).join(' · ')}</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Btn as={Link} to={`/projects/${job.id}`} data-testid="ph-open"><FolderOpen size={17} aria-hidden="true" />{t('ar_open_file')}</Btn>
            <Btn as={Link} to={`/projects/${job.id}?tab=gantt`} data-testid="ph-gantt"><GanttChart size={17} aria-hidden="true" />{t('rsw_ph_gantt')}</Btn>
          </div>
        </div>

        <div className="grid grid-cols-[minmax(0,1fr)_340px] gap-4 items-start">
          <div className="min-w-0 grid gap-4">
            {tasks === undefined
              ? <div className="bg-paper rounded-xl p-8 flex justify-center" style={{ border: `1px solid ${LINE}` }}><Loader2 size={20} className="text-teal animate-spin" /></div>
              : <PhasenPlan job={job} tasks={tasks} names={names} t={t} onReload={onReload} />}
            <div className="flex flex-wrap gap-x-5 gap-y-1 text-[13px] font-semibold text-teal">
              <Link to={`/projects/${job.id}?tab=kanban`} className="inline-flex items-center gap-1.5" data-testid="ph-kanban"><ListChecks size={15} aria-hidden="true" />{t('rsw_ph_board')}</Link>
              <Link to={`/projects/${job.id}?tab=share`} className="inline-flex items-center gap-1.5"><Share2 size={15} aria-hidden="true" />{t('ar_share')}</Link>
            </div>
          </div>
          <aside className="grid gap-4 min-w-0">
            <Zahlen job={job} ov={ov} detail={detail} lost={lost} again={again} pr={pr} t={t} />
            <TeamBox tasks={tasks} t={t} />
          </aside>
        </div>
      </div>
    </div>
  );
}
