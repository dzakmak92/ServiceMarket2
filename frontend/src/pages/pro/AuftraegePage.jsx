import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { CalendarDays, ChevronLeft, ChevronRight, Loader2, Search, X } from 'lucide-react';
import api from '../../api/client';
import { useLang } from '../../contexts/LangContext';
import PlanUsage from '../../components/plan/PlanUsage';
import { fmtEur, moneyLocale } from '../../utils/money';
import { jobPipeline } from '../../utils/moneyFigures';
import LoadError from '../../components/LoadError';
import { statusLabel } from '../../utils/jobStatus';
import {
  workWeek, onDay, bucketOf, shortRange, spanOf, matches, sameDay, dayKeyOf, ON_SITE,
} from './arbeit/arbeitLogic';
import { FigGrid, Chips, GroupHead, Tag, Btn, LINE, useWide } from './arbeit/ui';
import JobAkte, { STATUS_TONE } from './arbeit/JobAkte';

/**
 * Aufträge — the accepted work: what is running, what is finished and
 * waiting for its invoice, what is booked.
 *
 * Desktop (design 09/10, "Baustelle mit Akte"): four figures and the working
 * week on top, the list on the left, the selected job's Akte on the right.
 * Below 1024 px the same page stacks — figures, week, list — and a row opens
 * the full job page instead of a side panel.
 *
 * Everything is read from `/api/jobs` (all modes except the maintenance
 * visits, which live under Wartung) and `/api/quotes` for the worth of jobs
 * whose contract sum is not filled yet; the figures use the shared
 * definitions in utils/moneyFigures, so this page and Werkzeuge agree.
 */

const GROUPS = {
  now: [['run', 'ar_g_run'], ['done', 'ar_g_done'], ['plan', 'ar_g_plan']],
  ask: [['ask', 'ar_g_ask']],
  past: [['past', 'ar_g_past']],
};

export default function AuftraegePage() {
  const { t } = useLang();
  const navigate = useNavigate();
  const wide = useWide();
  const [params, setParams] = useSearchParams();
  const [jobs, setJobs] = useState([]);
  const [quotes, setQuotes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(null);
  /* In the address, so that back from a job finds the same list. */
  const chip = GROUPS[params.get('f')] ? params.get('f') : 'now';
  const setChip = (k) => setParams((p) => {
    const n = new URLSearchParams(p);
    if (k === 'now') n.delete('f'); else n.set('f', k);
    return n;
  }, { replace: true });
  const [search, setSearch] = useState('');
  const [weekOff, setWeekOff] = useState(0);
  const [day, setDay] = useState(null);
  const selected = params.get('job');

  const load = useCallback(async () => {
    try {
      const [j, q] = await Promise.all([
        api.get('/api/jobs', { params: { limit: 200 } }),
        api.get('/api/quotes', { params: { limit: 200 } }).catch(() => null),
      ]);
      setJobs((j.data?.jobs || []).filter((x) => x.mode !== 'recurring'));
      setQuotes(q?.data?.quotes || []);
      setFailed(null);
    } catch (e) {
      setFailed(e);
    } finally { setLoading(false); }
  }, []);
  useEffect(() => { load(); }, [load]);

  const pipe = useMemo(() => jobPipeline(jobs, quotes), [jobs, quotes]);
  const today = useMemo(() => new Date(), []);
  const week = useMemo(() => workWeek(today, weekOff), [today, weekOff]);

  const byBucket = useMemo(() => {
    const b = { run: [], done: [], plan: [], ask: [], past: [] };
    jobs.forEach((j) => b[bucketOf(j)].push(j));
    const when = (j) => j.scheduled_start || '9999';
    b.run.sort((x, y) => when(x).localeCompare(when(y)));
    b.plan.sort((x, y) => when(x).localeCompare(when(y)));
    b.done.sort((x, y) => (x.completed_at || '').localeCompare(y.completed_at || ''));
    b.ask.sort((x, y) => (y.created_at || '').localeCompare(x.created_at || ''));
    b.past.sort((x, y) => (y.updated_at || y.created_at || '').localeCompare(x.updated_at || x.created_at || ''));
    return b;
  }, [jobs]);

  const counts = {
    now: byBucket.run.length + byBucket.done.length + byBucket.plan.length,
    ask: byBucket.ask.length,
    past: byBucket.past.length,
  };

  /* The week tiles count every job on site that day, whatever list chip is
     picked — the week is the week. */
  const weekJobs = useMemo(() => week.days.map((d) => jobs.filter((j) => ON_SITE(j) && onDay(j, d))), [jobs, week]);
  const dayJobs = day ? new Set((weekJobs[week.days.findIndex((d) => dayKeyOf(d) === day)] || []).map((j) => j.id)) : null;

  /* First visit on desktop: open the first running job, so the Akte is never
     an empty half of the screen. Kept in the URL so a reload or a shared
     link lands on the same job. */
  useEffect(() => {
    if (!wide || loading || selected) return;
    const first = byBucket.run[0] || byBucket.done[0] || byBucket.plan[0];
    if (first) setParams((p) => { const n = new URLSearchParams(p); n.set('job', first.id); return n; }, { replace: true });
  }, [wide, loading, selected, byBucket, setParams]);

  const pick = (j) => {
    if (!wide) { navigate(`/projects/${j.id}`); return; }
    setParams((p) => { const n = new URLSearchParams(p); n.set('job', j.id); return n; }, { replace: true });
  };

  const sum = (list) => list.reduce((s, j) => s + pipe.amountOf(j), 0);
  const nextPlan = byBucket.plan.find((j) => j.scheduled_start);
  const thisWeek = new Set(weekJobs.flat().map((j) => j.id)).size;
  const figs = [
    { key: 'run', label: t('ar_f_run'), value: String(byBucket.run.length),
      sub: byBucket.run.slice(0, 2).map((j) => j.customer_name || j.title).join(' · ') || t('ar_none') },
    { key: 'week', label: weekOff === 0 && week.monday > today ? t('ar_f_week_next') : t('ar_f_week'), value: String(thisWeek),
      sub: t('ar_f_week_sub', { kw: week.kw }) },
    { key: 'done', label: t('ar_f_done'), value: String(byBucket.done.length), tone: byBucket.done.length ? 'warn' : undefined,
      sub: byBucket.done.length ? `${fmtEur(sum(byBucket.done))} ${t('ov_gross')}` : t('ar_f_done_none') },
    { key: 'worth', label: t('ar_f_worth'), value: fmtEur(sum([...byBucket.run, ...byBucket.done, ...byBucket.plan])),
      sub: t(counts.now === 1 ? 'ar_n_jobs_one' : 'ar_n_jobs', { n: counts.now }) },
  ];
  if (nextPlan && !byBucket.done.length) {
    figs[2] = { key: 'plan', label: t('ar_f_plan'), value: String(byBucket.plan.length),
      sub: t('ar_from', { d: shortRange(new Date(nextPlan.scheduled_start)) }) };
  }

  const groups = GROUPS[chip].map(([b, label]) => ({
    key: b, label: t(label),
    rows: byBucket[b].filter((j) => matches(j, search)),
  })).filter((g) => g.rows.length);

  const top = (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-3.5 mb-3.5">
      <FigGrid items={figs} testid="ar-figs" />
      <WeekTiles week={week} weekJobs={weekJobs} today={today} day={day} t={t}
                 onDay={(k) => setDay((cur) => (cur === k ? null : k))}
                 onWeek={(d) => { setDay(null); setWeekOff((w) => w + d); }} weekOff={weekOff} />
    </div>
  );

  const list = (
    <section className={`bg-paper overflow-hidden min-w-0 flex flex-col ${wide ? 'h-full' : 'rounded-xl'}`}
             style={wide ? undefined : { border: `1px solid ${LINE}` }} data-testid="ar-list">
      <div className="p-3.5 grid gap-2.5">
        <label className="flex items-center gap-2 h-11 px-3 rounded-[10px] bg-paper" style={{ border: '1px solid #9c8866' }}>
          <Search size={16} className="text-ink-muted shrink-0" aria-hidden="true" />
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder={t('ar_search_jobs')}
                 className="flex-1 min-w-0 bg-transparent outline-none text-[14px]" data-testid="ar-search" />
        </label>
        <Chips value={chip} onChange={setChip} testid="ar-chip" options={[
          { key: 'now', label: t('ar_chip_now'), count: counts.now },
          { key: 'ask', label: t('ar_chip_ask'), count: counts.ask },
          { key: 'past', label: t('ar_chip_past'), count: counts.past },
        ]} />
      </div>
      {loading ? (
        <div className="flex justify-center py-12"><Loader2 size={22} className="text-teal animate-spin" /></div>
      ) : failed && !jobs.length ? (
        <div className="px-3.5 pb-3.5" data-testid="ar-failed"><LoadError error={failed} onRetry={load} /></div>
      ) : groups.length === 0 ? (
        <Empty chip={chip} t={t} search={search} />
      ) : groups.map((g) => (
        <div key={g.key} data-testid={`ar-group-${g.key}`}>
          <GroupHead label={g.label} right={g.rows.length} />
          {g.rows.map((j) => (
            <Row key={j.id} j={j} t={t} amount={pipe.amountOf(j)} sel={wide && selected === j.id}
                 dim={dayJobs ? !dayJobs.has(j.id) : false} today={today} onPick={() => pick(j)} />
          ))}
        </div>
      ))}
      {!loading && !failed && (
        <p className="mt-auto px-4 py-3 text-[12px] text-ink-muted" style={{ borderTop: `1px solid ${LINE}` }}>
          {t('ar_foot_jobs')}
        </p>
      )}
    </section>
  );

  return (
    <div className="min-h-screen bg-cream pb-28 md:pb-12">
      <div className="px-4 md:px-6 xl:px-8 py-5 lg:py-6 max-w-[1500px] mx-auto">
        <div className="flex items-end gap-4 mb-4 flex-wrap">
          <h1 className="font-headings font-bold text-[28px] lg:text-[32px] leading-tight text-ink" data-testid="ar-title">
            {t('nav_jobs')}
          </h1>
          <p className="text-[14px] text-ink-muted pb-1 hidden md:block">{t('ar_intro_jobs')}</p>
          <div className="ml-auto flex items-center gap-2.5 flex-wrap">
            <PlanUsage section="auftraege" />
            <Btn as={Link} to="/schedule" primary data-testid="ar-plan">
              <CalendarDays size={17} aria-hidden="true" />{t('ar_plan_in_calendar')}
            </Btn>
          </div>
        </div>
        {!(failed && !jobs.length) && top}
        {wide ? (
          <div className="grid grid-cols-[minmax(340px,400px)_minmax(0,1fr)] gap-0 bg-paper rounded-xl overflow-hidden items-stretch"
               style={{ border: `1px solid ${LINE}` }}>
            <div className="min-w-0 flex" style={{ borderRight: `1px solid ${LINE}` }}>
              <div className="flex-1 min-w-0">{list}</div>
            </div>
            <div className="min-w-0">
              {selected
                ? <JobAkte key={selected} jobId={selected} t={t} onChanged={load} />
                : !loading && <p className="p-8 text-[13px] text-ink-muted" data-testid="akte-none">{t('ar_pick_job')}</p>}
            </div>
          </div>
        ) : list}
      </div>
    </div>
  );
}

/* ── the working week, Mo–Fr ──────────────────────────────────────── */

function WeekTiles({ week, weekJobs, today, day, onDay: pickDay, onWeek, weekOff, t }) {
  const loc = moneyLocale();
  const wd = (d) => d.toLocaleDateString(loc, { weekday: 'short' }).replace('.', '');
  const picked = day ? week.days.find((d) => dayKeyOf(d) === day) : null;
  return (
    <section className="bg-paper rounded-xl px-3 pt-2.5 pb-3 min-w-0 flex flex-col" style={{ border: `1px solid ${LINE}` }}
             data-testid="ar-week" aria-label={t('ar_week_aria', { kw: week.kw })}>
      <div className="flex items-center gap-2 h-[24px] min-w-0 whitespace-nowrap">
        <b className="font-headings font-semibold text-[15px] text-ink">{t('ar_kw', { kw: week.kw })}</b>
        <span className="text-[12px] text-ink-muted truncate">
          {`${wd(week.days[0])} ${shortRange(week.days[0])} – ${wd(week.friday)} ${shortRange(week.friday)}`}
        </span>
        {picked && (
          <button type="button" onClick={() => pickDay(day)} data-testid="ar-day-clear"
                  className="ml-auto inline-flex items-center gap-1 h-[22px] pl-2.5 pr-1.5 rounded-full text-[11.5px] font-semibold text-teal-deep bg-[#d9e7eb]"
                  style={{ border: '1px solid #2d6a7f' }} title={t('ar_day_clear')}>
            {t('ar_only_day', { d: `${wd(picked)} ${picked.getDate()}.` })}<X size={12} aria-hidden="true" />
          </button>
        )}
        <span className={`${picked ? '' : 'ml-auto'} flex items-center gap-0.5`}>
          <button type="button" onClick={() => onWeek(-1)} aria-label={t('ar_week_prev')} data-testid="ar-week-prev"
                  className="tap-44 w-6 h-6 grid place-items-center rounded-md text-ink-muted hover:bg-[#f7ead2]"><ChevronLeft size={15} /></button>
          {weekOff !== 0 && (
            <button type="button" onClick={() => onWeek(-weekOff)} className="text-[11.5px] font-semibold text-teal px-1">{t('ar_week_now')}</button>
          )}
          <button type="button" onClick={() => onWeek(1)} aria-label={t('ar_week_next')} data-testid="ar-week-next"
                  className="tap-44 w-6 h-6 grid place-items-center rounded-md text-ink-muted hover:bg-[#f7ead2]"><ChevronRight size={15} /></button>
        </span>
      </div>
      <div className="grid grid-cols-5 gap-1.5 mt-2 flex-1">
        {week.days.map((d, i) => {
          const js = weekJobs[i];
          const k = dayKeyOf(d);
          const isToday = sameDay(d, today);
          const on = day === k;
          return (
            <button key={k} type="button" aria-pressed={on} onClick={() => pickDay(k)} data-testid={`ar-day-${i}`}
                    title={js.map((j) => j.title).join(', ')}
                    className={`relative flex flex-col justify-center gap-0.5 min-w-0 px-1.5 sm:px-2.5 py-1.5 rounded-[10px] text-left transition-colors duration-ui ${
                      on ? 'bg-[#d9e7eb]' : 'bg-paper hover:bg-[#fcf6ea]'}`}
                    style={{ border: on || isToday ? '1.5px solid #2d6a7f' : `1px solid ${LINE}` }}>
              <span className="flex items-baseline gap-1.5 whitespace-nowrap min-w-0">
                <span className="text-[12px] font-semibold text-ink-muted">{wd(d)}</span>
                <b className="text-[15px] font-semibold tabular-nums text-ink">{d.getDate()}.</b>
                {isToday && <span className="ml-auto self-center h-[17px] px-1.5 rounded-full bg-teal text-paper text-[10.5px] font-semibold leading-[17px]">{t('ar_today')}</span>}
              </span>
              <span className="text-[12px] text-ink-muted whitespace-nowrap truncate">
                <span className="sm:hidden tabular-nums">{js.length || '–'}</span>
                <span className="hidden sm:inline">
                  {js.length ? t(js.length === 1 ? 'ar_day_n_one' : 'ar_day_n', { n: js.length }) : t('ar_day_free')}
                </span>
              </span>
              <span className="flex gap-[3px] mt-0.5 h-[5px]">
                {js.slice(0, 6).map((j) => (
                  <i key={j.id} className={`w-3.5 h-[5px] rounded-[3px] ${j.status === 'in_progress' ? 'bg-amber' : j.status === 'completed' ? 'bg-green-pos' : 'bg-teal'}`} />
                ))}
              </span>
            </button>
          );
        })}
      </div>
    </section>
  );
}

/* ── one calm row ─────────────────────────────────────────────────── */

function Row({ j, t, amount, sel, dim, today, onPick }) {
  const s = spanOf(j);
  let when = '';
  let hot = false;
  if (j.status === 'in_progress') {
    when = j.started_at ? t('ar_since', { d: shortRange(new Date(j.started_at)) }) : statusLabel(j.status, t);
  } else if (j.status === 'completed') {
    when = j.completed_at ? t('ar_done_on', { d: shortRange(new Date(j.completed_at)) }) : statusLabel(j.status, t);
  } else if (s) {
    hot = sameDay(s.start, today);
    when = hot ? t('ar_today_at', { t: s.start.toLocaleTimeString(moneyLocale(), { hour: '2-digit', minute: '2-digit' }) })
      : shortRange(s.start, s.end);
  } else if (j.status === 'accepted') {
    when = t('ov_waits_date');
  } else {
    when = statusLabel(j.status, t, j);
  }
  const place = j.customer_city || j.site_city;
  return (
    <button type="button" onClick={onPick} data-testid="ar-row" data-id={j.id} aria-current={sel || undefined}
            className={`w-full text-left grid grid-cols-[minmax(0,1fr)_auto] gap-x-3 gap-y-0.5 px-4 py-3 transition-[background,opacity] duration-ui ${
              sel ? 'bg-[#d9e7eb]' : 'hover:bg-[#fcf6ea]'} ${dim ? 'opacity-40 hover:opacity-70' : ''}`}
            style={{ borderBottom: `1px solid ${LINE}`, boxShadow: sel ? 'inset 3px 0 0 #2d6a7f' : undefined }}>
      <b className="text-[15px] font-semibold text-ink truncate flex items-center gap-2 min-w-0">
        <span className="truncate">{j.title}</span>
        {j.mode === 'project' && <Tag tone="info" className="shrink-0">{t('nav_projects_one')}</Tag>}
      </b>
      <span className="text-[15px] font-semibold tabular-nums text-ink text-right whitespace-nowrap">
        {amount ? fmtEur(amount) : '—'}
      </span>
      <small className="text-[13px] text-ink-muted truncate">
        {[j.customer_name, place, j.job_number].filter(Boolean).join(' · ')}
      </small>
      <small className={`text-[12.5px] text-right whitespace-nowrap ${hot ? 'text-amber-text font-semibold' : 'text-ink-muted'}`}>
        <span className="inline-flex items-center gap-1.5">
          {!['in_progress', 'completed'].includes(j.status) && j.status !== 'scheduled' && j.status !== 'accepted'
            ? <i className={`w-1.5 h-1.5 rounded-full ${STATUS_TONE[j.status] === 'ok' ? 'bg-green-pos' : 'bg-ink-muted'}`} /> : null}
          {when}
        </span>
      </small>
    </button>
  );
}

function Empty({ chip, t, search }) {
  return (
    <div className="px-4 py-10 text-center" data-testid={`ar-empty-${chip}`}>
      <p className="text-[13.5px] text-ink-muted">{search ? t('ar_empty_search') : t(`ar_empty_${chip}`)}</p>
      {!search && chip !== 'past' && (
        <Link to="/leads/new" className="inline-flex mt-3 h-9 px-3.5 items-center rounded-[10px] text-[13px] font-semibold text-teal bg-paper"
              style={{ border: '1px solid #9c8866' }}>{t('ar_new_job')}</Link>
      )}
    </div>
  );
}

