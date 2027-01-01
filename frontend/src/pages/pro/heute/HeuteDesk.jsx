import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle, BookOpen, CalendarClock, Camera, Check, ChevronRight, Clock, FileText, Folder, Inbox,
  ListChecks, MapPin, Navigation, Package, Phone, Play, Receipt, Send, Users,
} from 'lucide-react';
import { toast } from 'sonner';
import api, { formatError } from '../../../api/client';
import useWeather from '../../../hooks/useWeather';
import { fmtEur, moneyLocale } from '../../../utils/money';
import { stepStates } from '../../../utils/jobSteps';
import { jobAddress, routeHref } from '../../../utils/maps';
import { telHref } from '../../../utils/sms';
import { kindOf, keyOf, workDays } from '../../../utils/board';
import ReadyToInvoiceCard from './ReadyToInvoiceCard';
import FollowupsCard from '../../../components/pro/FollowupsCard';

/**
 * Heute on a desk (design 01-heute).
 *
 *   left   the job in front of you now — its steps, today's tasks, the
 *          buttons for it — and under it the day's ONE timeline;
 *   right  the week to pick another day, the job's Akte (what is in its
 *          file), and what is waiting for the pro.
 *
 * The owner asked for the timeline once, not twice: the old home drew the
 * day as a ruler and then again as cards. Here the list is the timeline and
 * picking a row swaps the card and the Akte.
 *
 * Every figure comes from an existing endpoint — the jobs list, the job's
 * overview, tasks and documents, the dashboard counts, the quotes list and
 * the overdue invoices. Crew, a weather sentence and the design's six-step
 * chain are not invented: the chain is the app's own five steps
 * (utils/jobSteps), the same dots the job page draws.
 */

const LIVE = ['accepted', 'scheduled', 'in_progress'];
const OPENQ = ['sent', 'viewed', 'negotiating'];
/* An offer past its validity date is no longer waiting for an answer
   ("abgelaufen"), even before the server has marked it so. */
const todayIso = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};
const waitingQuote = (q, today) => OPENQ.includes(q.status) && !(q.valid_until && String(q.valid_until).slice(0, 10) < today);
const STEP_LABELS = ['ov_step_quote', 'ov_step_sched', 'ov_step_work', 'ov_step_finish', 'ov_step_bill'];
const DAY = 86400000;

const hm = (d) => `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
const ddmm = (d) => `${String(d.getDate()).padStart(2, '0')}.${String(d.getMonth() + 1).padStart(2, '0')}.`;
const startOf = (j) => new Date(j.scheduled_start);
const endOf = (j) => {
  const s = startOf(j);
  const e = j.scheduled_end ? new Date(j.scheduled_end) : null;
  return e && +e > +s ? e : new Date(+s + 3600000);
};
const span = (j) => ({ start: startOf(j), end: endOf(j) });
const durLabel = (ms) => {
  const m = Math.round(ms / 60000);
  if (m < 60) return `${m} min`;
  const h = m / 60;
  return `${String(Math.round(h * 2) / 2).replace('.', ',')} h`;
};

const KIND_STYLE = {
  job: { bar: '#2D6A7F', bg: '#DCE9EE', fg: '#1F4D5E' },
  proj: { bar: '#4A8B3F', bg: '#E3EEDD', fg: '#2F5A28' },
  war: { bar: '#8A9BAA', bg: '#E8ECF0', fg: '#3B4E5E' },
  bes: { bar: '#E0A030', bg: '#FBEBCB', fg: '#6A4409' },
};

function Tag({ children, tone = 'muted', icon: Icon }) {
  const tones = {
    muted: { background: '#F2EBDD', color: '#4F6478' },
    now: { background: '#F5A623', color: '#3a2a08' },
    info: { background: '#D9E7EB', color: '#1F4D5E' },
    warn: { background: '#FBEBCB', color: '#8A5A10' },
    bad: { background: '#F8E1E4', color: '#AB3C4A' },
  };
  return (
    <span className="inline-flex items-center gap-1 rounded-[6px] px-2 h-[22px] text-[12px] font-semibold whitespace-nowrap"
          style={tones[tone]}>
      {Icon && <Icon size={13} aria-hidden="true" />}{children}
    </span>
  );
}

/* ── the five steps, drawn as the design's chain ─────────────────────── */
function Chain({ job, quote, t }) {
  const states = stepStates(job, quote);
  const sub = [
    quote?.quote_number || (job.contract_amount ? fmtEur(job.contract_amount) : ''),
    job.scheduled_start ? ddmm(startOf(job)) : '',
    job.started_at ? t('h2_since', { d: ddmm(new Date(job.started_at)) }) : '',
    job.completed_at ? ddmm(new Date(job.completed_at)) : '',
    '',
  ];
  return (
    <ol className="grid grid-cols-5 relative m-0 p-0 list-none my-4" data-testid="heute-chain">
      <i className="absolute left-[10%] right-[10%] top-[11px] h-[2px] bg-[#E6D6B8]" aria-hidden="true" />
      {states.map((s, i) => {
        const done = s === 'done';
        const run = s === 'run';
        const now = s === 'now';
        return (
          <li key={STEP_LABELS[i]} className="relative grid justify-items-center gap-1 text-center min-w-0">
            <span className="relative z-[1] w-6 h-6 rounded-full grid place-items-center"
                  style={done ? { background: '#4A8B3F', color: '#fff' }
                    : run ? { background: '#F5A623', boxShadow: '0 0 0 4px rgba(245,166,35,.2)' }
                      : now ? { background: '#fff', boxShadow: 'inset 0 0 0 2.5px #2D6A7F' }
                        : { background: '#fff', boxShadow: 'inset 0 0 0 2px #C9B791' }}>
              {done && <Check size={14} strokeWidth={3} aria-hidden="true" />}
            </span>
            <span className={`text-[13px] leading-4 ${run || now ? 'font-bold text-ink' : 'text-ink-soft'}`}>
              {t(STEP_LABELS[i])}
            </span>
            <span className="text-[11.5px] leading-4 text-ink-muted truncate max-w-full tabular-nums">{sub[i] || '\u00a0'}</span>
          </li>
        );
      })}
    </ol>
  );
}

/* ── the card for the job in front of you ─────────────────────────────── */
function NowCard({ job, dayIsToday, isDefault, onBack, t, act, detail, setTasks }) {
  const kind = kindOf(job);
  const run = job.status === 'in_progress';
  const s = job.scheduled_start ? startOf(job) : null;
  const tasks = detail?.tasks || [];
  const quote = detail?.overview?.quote && Object.keys(detail.overview.quote).length ? detail.overview.quote : null;
  const route = routeHref(job);
  const tel = telHref(job.customer_phone);
  const where = jobAddress(job);
  const id = job.id;

  const toggle = async (task) => {
    const next = task.column_key === 'done' ? 'todo' : 'done';
    setTasks(tasks.map((x) => (x.id === task.id ? { ...x, column_key: next } : x)));
    try {
      await api.patch(`/api/jobs/${id}/tasks/${task.id}`, { column_key: next });
    } catch (err) {
      setTasks(tasks);
      toast.error(formatError(err));
    }
  };

  let primary = null;
  if (run) primary = { label: t('h2_done'), icon: Check, onClick: () => act({ id, status: job.status }, 'complete') };
  else if (job.status === 'completed') primary = { label: t('h2_bill'), icon: Receipt, to: `/jobs/${id}/invoice` };
  else if (kind === 'bes') primary = { label: t('h2_calc'), icon: FileText, to: `/projects/${id}` };
  else if (LIVE.includes(job.status)) primary = { label: t('h2_start'), icon: Play, onClick: () => act({ id, status: job.status }, 'start') };

  const label = run ? t('h2_now_running')
    : s ? `${dayIsToday ? '' : `${s.toLocaleDateString(moneyLocale(), { weekday: 'short' })} `}${hm(s)} · ${t(`k3_one_${kind}`)}`
      : t(`k3_one_${kind}`);
  const open = tasks.filter((x) => x.column_key !== 'done');
  const shown = [...tasks.filter((x) => x.column_key === 'done').slice(-2), ...open].slice(0, 6);

  return (
    <section className="bg-paper border border-[#E6D6B8] rounded-[16px] px-5 pt-4 pb-5" data-testid="heute-now"
             aria-live="polite">
      <div className="flex items-center gap-2 flex-wrap">
        <Tag tone={run ? 'info' : kind === 'bes' ? 'warn' : 'muted'} icon={run ? MapPin : CalendarClock}>{label}</Tag>
        {!isDefault && onBack && (
          <button type="button" onClick={onBack} className="text-[12.5px] font-semibold text-teal">{t('h2_back')}</button>
        )}
        <span className="ml-auto text-[13px] text-ink-muted tabular-nums">
          {[job.job_number, job.started_at ? t('h2_since', { d: ddmm(new Date(job.started_at)) }) : null]
            .filter(Boolean).join(' · ')}
        </span>
      </div>
      <h2 className="font-headings font-bold text-[24px] leading-[30px] text-ink mt-2.5" data-testid="heute-now-title">
        {job.title || job.job_number}
      </h2>
      {(job.customer_name || where) && (
        <p className="flex items-center gap-1.5 text-[14px] text-ink-soft mt-1 min-w-0">
          <MapPin size={15} className="shrink-0 text-ink-muted" aria-hidden="true" />
          <span className="truncate">{[job.customer_name, where].filter(Boolean).join(' · ')}</span>
        </p>
      )}

      <Chain job={job} quote={quote} t={t} />

      <div className="flex items-center justify-between gap-3 mt-1">
        <span className="text-[13px] font-semibold text-ink-soft">{run ? t('h2_tasks_here') : t('h2_tasks')}</span>
        {tasks.length > 0 && (
          <Link to={`/projects/${id}?tab=kanban`} className="text-[12.5px] font-semibold text-teal">
            {t('h2_m_tasks', { a: tasks.length - open.length, b: tasks.length })}
          </Link>
        )}
      </div>
      {detail && !tasks.length && (
        <p className="text-[13.5px] text-ink-muted mt-2">
          {t('h2_tasks_none')}{' '}
          <Link to={`/projects/${id}?tab=kanban`} className="font-semibold text-teal">{t('h2_tasks_add')}</Link>
        </p>
      )}
      {shown.length > 0 && (
        <ul className="m-0 mt-1.5 p-0 list-none grid" data-testid="heute-tasks">
          {shown.map((x) => (
            <li key={x.id}>
              <label className="flex items-center gap-3 min-h-[38px] text-[14.5px] text-ink cursor-pointer">
                <input type="checkbox" checked={x.column_key === 'done'} onChange={() => toggle(x)}
                       className="w-5 h-5 accent-[#2D6A7F] shrink-0" />
                <span className={x.column_key === 'done' ? 'text-ink-muted line-through decoration-[#C9B791]' : ''}>{x.title}</span>
              </label>
            </li>
          ))}
        </ul>
      )}
      {tasks.length > shown.length && (
        <Link to={`/projects/${id}?tab=kanban`} className="text-[12.5px] font-semibold text-teal">
          {t('h2_tasks_more', { n: tasks.length - shown.length })}
        </Link>
      )}

      <div className="flex items-center gap-2.5 flex-wrap mt-4 pt-4 border-t border-[#EFE3CC]">
        {route && (
          <a href={route} target="_blank" rel="noreferrer" data-testid="heute-route"
             className="inline-flex items-center gap-2 h-11 px-4 rounded-[10px] border border-[#C9B791] bg-paper text-[14.5px] font-semibold text-ink hover:bg-cream-soft">
            <Navigation size={17} aria-hidden="true" />{t('h2_nav')}
          </a>
        )}
        {tel && (
          <a href={tel} data-testid="heute-call"
             className="inline-flex items-center gap-2 h-11 px-4 rounded-[10px] border border-[#C9B791] bg-paper text-[14.5px] font-semibold text-ink hover:bg-cream-soft max-w-[260px]">
            <Phone size={17} aria-hidden="true" /><span className="truncate">{job.customer_name || t('h2_call')}</span>
          </a>
        )}
        {primary && (primary.to ? (
          <Link to={primary.to} data-testid="heute-primary"
                className="ml-auto inline-flex items-center gap-2 h-12 px-6 rounded-[10px] bg-teal-deep text-paper text-[15px] font-semibold hover:bg-teal">
            <primary.icon size={18} aria-hidden="true" />{primary.label}
          </Link>
        ) : (
          <button type="button" onClick={primary.onClick} data-testid="heute-primary"
                  className="ml-auto inline-flex items-center gap-2 h-12 px-6 rounded-[10px] bg-teal-deep text-paper text-[15px] font-semibold hover:bg-teal">
            <primary.icon size={18} aria-hidden="true" />{primary.label}
          </button>
        ))}
      </div>
    </section>
  );
}

/* ── the Akte: what is in the job's file ──────────────────────────────── */
function Akte({ job, detail, t }) {
  const ov = detail?.overview;
  const id = job.id;
  const kind = kindOf(job);
  const quote = ov?.quote && Object.keys(ov.quote).length ? ov.quote : null;
  const photos = (detail?.docs || []).filter((d) => String(d.kind || '').startsWith('photo')).length;
  const hours = (ov?.time?.billable_hours || 0) + (ov?.diary_hours || 0);
  const tel = telHref(job.customer_phone);
  const net = Number(job.contract_amount || quote?.net_total || 0);
  const run = job.status === 'in_progress';

  const rows = [
    { icon: Inbox, k: 'h2_r_enquiry', m: job.created_at ? ddmm(new Date(job.created_at)) : '', a: 'h2_a_view', to: `/projects/${id}` },
    { icon: FileText, k: 'h2_r_quote',
      m: quote ? `${quote.quote_number || ''} · ${t('h2_m_quote_acc')}` : t('h2_none_yet'),
      a: quote ? 'h2_a_view' : null, to: quote ? `/quotes/${quote.id}` : null },
    { icon: ListChecks, k: 'h2_r_tasks', m: ov ? (ov.tasks_total ? t('h2_m_tasks', { a: ov.tasks_done, b: ov.tasks_total }) : t('h2_none_yet_pl')) : '',
      a: 'h2_a_open', to: `/projects/${id}?tab=kanban` },
    { icon: Camera, k: 'h2_r_photos', m: detail ? (photos ? '' : t('h2_none_yet_pl')) : '', n: photos || null, a: 'h2_a_view', to: `/projects/${id}?tab=photos` },
    { icon: BookOpen, k: 'h2_r_notes', m: ov ? (ov.diary_entries ? '' : t('h2_none_yet_pl')) : '', n: ov?.diary_entries || null, a: 'h2_a_read', to: `/projects/${id}?tab=diary` },
    { icon: Package, k: 'h2_r_material', m: ov?.materials_count ? t('h2_m_bought', { a: ov.materials_bought, b: ov.materials_count }) : (ov ? t('h2_none_yet_pl') : ''),
      a: 'h2_a_view', to: `/projects/${id}?tab=materials` },
    { icon: Clock, k: 'h2_r_time', m: ov ? t('h2_m_hours', { h: String(Math.round(hours * 10) / 10).replace('.', ',') }) : '', a: 'h2_a_open', to: `/projects/${id}?tab=diary` },
    { icon: Users, k: 'h2_r_contact', m: job.customer_name || '', a: tel ? 'h2_a_call' : null, href: tel },
  ];

  return (
    <div className="bg-paper border border-[#E6D6B8] rounded-[16px] overflow-hidden" data-testid="heute-akte">
      <div className="px-4 pt-3 pb-2.5 border-b border-[#EFE3CC]">
        <div className="flex items-center gap-2">
          <span className="inline-flex items-center gap-1.5 text-[13px] text-ink-muted min-w-0">
            <Folder size={15} aria-hidden="true" />
            <span className="truncate">{t('h2_akte')} · {t(`k3_one_${kind}`)} {job.job_number || ''}</span>
          </span>
          <span className="ml-auto">
            <Tag tone={run ? 'now' : 'muted'}>{run ? t('k3_running') : t(`pm_status_${job.status}`)}</Tag>
          </span>
        </div>
        <b className="block font-headings text-[16px] leading-[21px] text-ink mt-1.5 truncate">{job.title || job.job_number}</b>
      </div>
      <ul className="m-0 p-0 list-none">
        {rows.map((r) => {
          const Icon = r.icon;
          const action = r.a && (r.href
            ? <a href={r.href} className="text-[13px] font-semibold text-teal">{t(r.a)}</a>
            : <Link to={r.to} className="text-[13px] font-semibold text-teal">{t(r.a)}</Link>);
          return (
            <li key={r.k} className="grid grid-cols-[22px_86px_minmax(0,1fr)_auto_auto] items-center gap-2 px-4 min-h-[31px] border-b border-[#F4EBDA] last:border-b-0">
              <Icon size={15} className="text-ink-muted" aria-hidden="true" />
              <b className="text-[13.5px] font-semibold text-ink">{t(r.k)}</b>
              <span className="text-[12.5px] text-ink-muted truncate tabular-nums">{r.m}</span>
              {r.n ? <span className="text-[11.5px] font-semibold bg-[#F2EBDD] rounded-full px-1.5 tabular-nums">{r.n}</span> : <span />}
              {action || <span className="text-ink-faint text-[13px]">–</span>}
            </li>
          );
        })}
      </ul>
      <div className="flex items-center gap-2 px-4 py-3 border-t border-[#EFE3CC] bg-[#FFFCF6]">
        <span className="text-[13px] text-ink-soft">
          {net ? <>{t('h2_net')} <b className="text-ink">{fmtEur(net)}</b></> : t('h2_no_value')}
        </span>
        <Link to={`/projects/${id}`} className="ml-auto inline-flex items-center gap-1 text-[13px] font-semibold text-teal"
              data-testid="heute-akte-open">
          <Folder size={14} aria-hidden="true" />{t('h2_akte_open')}<ChevronRight size={14} aria-hidden="true" />
        </Link>
      </div>
    </div>
  );
}

/* ── the page ─────────────────────────────────────────────────────────── */
export default function HeuteDesk({ jobs, t, act }) {
  const todayKey = keyOf(new Date());
  const [selDay, setSelDay] = useState(todayKey);
  const [focusId, setFocusId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [side, setSide] = useState({ counts: null, quotes: [], overdue: [] });
  const { weather, status: wx } = useWeather(7);

  useEffect(() => {
    let alive = true;
    Promise.all([
      api.get('/api/jobs/counts').then((r) => r.data).catch(() => null),
      api.get('/api/quotes', { params: { limit: 200 } }).then((r) => r.data?.quotes || []).catch(() => []),
      api.get('/api/invoices/overdue').then((r) => r.data?.invoices || []).catch(() => []),
    ]).then(([counts, quotes, overdue]) => { if (alive) setSide({ counts, quotes, overdue }); });
    return () => { alive = false; };
  }, [jobs]);

  /* Mon–Sun of this week. */
  const week = useMemo(() => {
    const now = new Date();
    const mon = new Date(now.getFullYear(), now.getMonth(), now.getDate() - ((now.getDay() + 6) % 7));
    return Array.from({ length: 7 }, (_, i) => {
      const d = new Date(mon); d.setDate(mon.getDate() + i);
      return { d, key: keyOf(d) };
    });
  }, []);

  /* Which days each dated job covers. A Baustelle from Monday to Friday is
     on Wednesday's list too — that is where the pro is on Wednesday. */
  const dated = useMemo(() => jobs
    .filter((j) => j.scheduled_start && j.status !== 'cancelled' && !Number.isNaN(+startOf(j)))
    .map((j) => ({ j, days: new Set(workDays(span(j))) })), [jobs]);

  const listFor = useCallback((key) => {
    const list = dated.filter((x) => x.days.has(key)).map((x) => x.j);
    /* A job that is running belongs on today's list even when it was booked
       for another day: it is what the pro is doing now. */
    if (key === todayKey) {
      jobs.filter((j) => j.status === 'in_progress' && !list.some((x) => x.id === j.id))
        .forEach((j) => list.unshift(j));
    }
    const at = (j) => {
      if (!j.scheduled_start) return 0;
      const s = startOf(j);
      return keyOf(s) === key ? hm(s) : `00:${hm(s)}`;   // multi-day work sorts first
    };
    return list.sort((a, b) => (at(a) < at(b) ? -1 : at(a) > at(b) ? 1 : 0));
  }, [dated, jobs, todayKey]);

  const list = useMemo(() => listFor(selDay), [listFor, selDay]);
  const isToday = selDay === todayKey;

  /* The card shows the running job, else the next one still to come today,
     else the first of the day. A click on the list overrides it. */
  const defaultFocus = useMemo(() => {
    if (!list.length) return null;
    const runJ = list.find((j) => j.status === 'in_progress');
    if (runJ && isToday) return runJ;
    const now = Date.now();
    return (isToday && list.find((j) => j.scheduled_start && +endOf(j) > now)) || list[0];
  }, [list, isToday]);
  const focus = list.find((j) => j.id === focusId) || defaultFocus;

  useEffect(() => {
    if (!focus) { setDetail(null); return undefined; }
    let alive = true;
    setDetail(null);
    const id = focus.id;
    Promise.all([
      api.get(`/api/jobs/${id}/overview`).then((r) => r.data).catch(() => null),
      api.get(`/api/jobs/${id}/tasks`).then((r) => r.data?.tasks || []).catch(() => []),
      api.get(`/api/jobs/${id}/documents`).then((r) => r.data?.documents || r.data || []).catch(() => []),
    ]).then(([overview, tasks, docs]) => {
      if (alive) setDetail({ id, overview, tasks, docs: Array.isArray(docs) ? docs : [] });
    });
    return () => { alive = false; };
  }, [focus?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const late = useMemo(() => jobs.filter((j) => LIVE.includes(j.status) && j.status !== 'in_progress'
    && j.scheduled_start && +endOf(j) < Date.now() - 3600000
    && keyOf(startOf(j)) !== todayKey), [jobs, todayKey]);
  const unplanned = jobs.filter((j) => LIVE.includes(j.status) && !j.scheduled_start).length;

  /* What is waiting — only what the APIs can actually count. */
  const waits = useMemo(() => {
    const out = [];
    const c = side.counts || {};
    /* To the inbox, where each enquiry has its Kalkulieren (it pointed at an
       empty calculator, with no enquiry attached). */
    if (c.leads) out.push({ key: 'leads', icon: Inbox, title: t('h2_w_leads'), meta: t('h2_w_leads_m', { n: c.leads }), b: t('anf_h2_open'), to: '/anfragen' });
    const today = todayIso();
    const openQ = side.quotes.filter((q) => waitingQuote(q, today));
    if (openQ.length) {
      const oldest = openQ.reduce((m, q) => Math.min(m, +new Date(q.sent_at || q.created_at)), Date.now());
      out.push({ key: 'quotes', icon: Send, title: t('h2_w_quotes'),
        meta: t('h2_w_quotes_m', { n: openQ.length, d: Math.max(0, Math.floor((Date.now() - oldest) / DAY)) }),
        b: t('h2_w_quotes_b'), to: '/quotes' });
    }
    if (side.overdue.length) {
      const sum = side.overdue.reduce((s, i) => s + Number(i.outstanding || 0), 0);
      out.push({ key: 'overdue', icon: AlertTriangle, bad: true, title: t('h2_w_overdue'),
        meta: t('h2_w_overdue_m', { n: side.overdue.length, v: fmtEur(sum) }), b: t('h2_w_overdue_b'), to: '/overdue' });
    }
    if (unplanned) out.push({ key: 'unplanned', icon: CalendarClock, title: t('h2_w_unplanned'), meta: t('h2_w_unplanned_m', { n: unplanned }), b: t('h2_w_unplanned_b'), to: '/schedule?view=3w' });
    if (c.awaiting_invoice) out.push({ key: 'bill', icon: Receipt, title: t('h2_w_bill'), meta: t('h2_w_bill_m', { n: c.awaiting_invoice }), b: t('h2_w_bill_b'), to: '/projects?mode=simple' });
    return out;
  }, [side, unplanned, t]);

  const loc = moneyLocale();
  const selDate = week.find((w) => w.key === selDay)?.d || new Date();
  const wxNow = wx === 'ok' && weather?.current ? weather : null;

  const dayCounts = useMemo(() => Object.fromEntries(week.map((w) => [w.key, listFor(w.key).length])), [week, listFor]);

  return (
    <div className="min-h-screen bg-cream pb-12" data-testid="heute-desk">
      <div className="page-container !max-w-[1320px] py-6">
        <header className="mb-4">
          <p className="text-[13.5px] text-ink-muted" data-testid="home-date">
            {new Date().toLocaleDateString(loc, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })}
            {wxNow && (
              <span className="text-sky-deep font-semibold">
                {' · '}{[wxNow.place, wxNow.current.temp != null ? `${Math.round(wxNow.current.temp)} °C` : null].filter(Boolean).join(' ')}
              </span>
            )}
          </p>
          <h1 className="font-headings font-bold text-[28px] leading-tight text-ink">{t('h2_title')}</h1>
        </header>

        <div className="grid gap-5 items-start lg:grid-cols-[minmax(0,1fr)_340px] xl:grid-cols-[minmax(0,1fr)_400px]">
          <div className="min-w-0 grid gap-5">
            {focus ? (
              <NowCard key={focus.id} job={focus} dayIsToday={isToday} isDefault={!focusId || focusId === defaultFocus?.id}
                       onBack={() => setFocusId(null)} t={t} act={act}
                       detail={detail && detail.id === focus.id ? detail : null}
                       setTasks={(tasks) => setDetail((d) => (d ? { ...d, tasks } : d))} />
            ) : (
              <section className="bg-paper border border-[#E6D6B8] rounded-[16px] px-5 py-6" data-testid="heute-free">
                <b className="block font-headings text-[20px] text-ink">
                  {isToday ? t('h2_free_title') : t('h2_free_day', { d: selDate.toLocaleDateString(loc, { weekday: 'long' }) })}
                </b>
                <p className="text-[14px] text-ink-muted mt-1">
                  {unplanned ? t(unplanned === 1 ? 'home_empty_unplanned_one' : 'home_empty_unplanned', { n: unplanned }) : t('h2_free_sub')}
                </p>
                <div className="flex gap-2 mt-3">
                  <Link to="/schedule?view=3w" className="btn-secondary text-sm min-h-[40px] px-4 inline-flex items-center">{t('home_plan_date')}</Link>
                  <Link to="/estimate" className="btn-ghost text-sm min-h-[40px] px-4 inline-flex items-center">{t('h2_calc')}</Link>
                </div>
              </section>
            )}

            {/* the day's one timeline */}
            <section data-testid="heute-timeline">
              <div className="flex items-center justify-between gap-3 mb-2">
                <h2 className="flex items-center gap-2 text-[14px] font-semibold text-ink-soft">
                  {isToday ? t('home_day_list_today') : t('home_day_list', { d: selDate.toLocaleDateString(loc, { weekday: 'long' }) })}
                  {list.length > 0 && <span className="text-[12px] bg-[#F2EBDD] rounded-md px-1.5 tabular-nums">{list.length}</span>}
                </h2>
                <div className="flex items-center gap-3">
                  {late.length > 0 && (
                    <Link to="/projects?mode=simple" data-testid="home-late"
                          className="text-[12px] font-bold rounded-full px-2.5 py-0.5"
                          style={{ background: '#F8E1E4', color: '#AB3C4A' }}>
                      {t('h2_late', { n: late.length })}
                    </Link>
                  )}
                  <span className="hidden xl:inline text-[12.5px] text-ink-muted">{list.length > 1 ? t('h2_list_hint') : ''}</span>
                  <Link to="/schedule" className="text-[13px] font-semibold text-teal">{t('h2_to_calendar')}</Link>
                </div>
              </div>
              {list.length > 0 && (
                <div className="bg-paper border border-[#E6D6B8] rounded-[14px] overflow-hidden">
                  {list.map((j) => {
                    const kind = kindOf(j);
                    const ks = KIND_STYLE[kind];
                    const s = j.scheduled_start ? startOf(j) : null;
                    const e = j.scheduled_start ? endOf(j) : null;
                    const days = s ? workDays(span(j)) : [];
                    const multi = days.length > 1;
                    const idx = days.indexOf(selDay);
                    const sel = focus && focus.id === j.id;
                    const run = j.status === 'in_progress';
                    return (
                      <button key={j.id} type="button" onClick={() => setFocusId(j.id)} aria-pressed={sel}
                              data-testid={`heute-row-${j.id}`}
                              className={`w-full text-left grid grid-cols-[64px_4px_minmax(0,1fr)_auto] gap-3 items-center px-4 py-3 border-b border-[#F4EBDA] last:border-b-0 transition-colors ${sel ? 'bg-[#EEF4F5]' : 'hover:bg-[#FFFCF6]'}`}>
                        <span className="tabular-nums">
                          <b className="block font-headings text-[16px] leading-5 text-ink">{s ? hm(s) : '—'}</b>
                          <small className="block text-[12px] text-ink-muted">
                            {multi
                              ? (idx >= 0 ? `${t('k3_day_one', { a: idx + 1 })} / ${days.length}` : t('k3_until', { d: ddmm(e) }))
                              : (s ? durLabel(+e - +s) : '')}
                          </small>
                        </span>
                        <i className="self-stretch rounded-full" style={{ background: ks.bar }} aria-hidden="true" />
                        <span className="min-w-0">
                          <b className="block text-[15px] font-semibold text-ink truncate">{j.title || j.job_number}</b>
                          <span className="block text-[13px] text-ink-muted truncate">
                            {[j.customer_name, j.site_city || j.customer_city, j.job_number].filter(Boolean).join(' · ')}
                          </span>
                        </span>
                        <span className="flex items-center gap-2">
                          {run ? <Tag tone="now">{t('k3_running')}</Tag>
                            : <span className="inline-flex items-center rounded-[6px] px-2 h-[22px] text-[12px] font-semibold" style={{ background: ks.bg, color: ks.fg }}>{t(`k3_one_${kind}`)}</span>}
                          {sel && list.length > 1 && <span className="hidden xl:inline text-[12px] text-teal font-semibold">{t('h2_showing')}</span>}
                        </span>
                      </button>
                    );
                  })}
                </div>
              )}
            </section>
          </div>

          <aside className="grid gap-4 min-w-0">
            {/* What is missing before the first invoice; gone once nothing
                required is (backend/services/invoice_readiness.py). */}
            <ReadyToInvoiceCard t={t} />
            <FollowupsCard t={t} />
            <div className="grid grid-cols-7 gap-1.5" role="tablist" aria-label={t('home_week_aria')} data-testid="home-week">
              {week.map((w, i) => {
                const on = w.key === selDay;
                const today = w.key === todayKey;
                const n = dayCounts[w.key];
                return (
                  <button key={w.key} type="button" role="tab" aria-selected={on} data-testid={`home-day-${i}`}
                          onClick={() => { setSelDay(w.key); setFocusId(null); }}
                          className={`grid justify-items-center gap-0.5 py-2 rounded-[11px] border transition-colors ${on ? 'bg-teal-deep border-teal-deep text-paper' : 'bg-paper border-[#E6D6B8] text-ink hover:bg-[#FFFCF6]'}`}>
                    <span className={`text-[12px] ${on ? 'text-teal-tint' : today ? 'text-teal font-semibold' : 'text-ink-muted'}`}>
                      {w.d.toLocaleDateString(loc, { weekday: 'short' }).replace('.', '')}
                    </span>
                    <b className="font-headings text-[19px] leading-6 tabular-nums">{w.d.getDate()}</b>
                    <span className="flex gap-[2px] h-1" aria-hidden="true">
                      {Array.from({ length: Math.min(n, 4) }, (_, k) => (
                        <i key={k} className="w-1 h-1 rounded-full" style={{ background: on ? '#F5A623' : '#2D6A7F' }} />
                      ))}
                    </span>
                  </button>
                );
              })}
            </div>

            {focus && <Akte job={focus} detail={detail && detail.id === focus.id ? detail : null} t={t} />}

            <section data-testid="heute-wait">
              <h2 className="flex items-center gap-2 text-[14px] font-semibold text-ink-soft mb-2">
                {t('h2_wait')}
                {waits.length > 0 && <span className="text-[12px] bg-[#F2EBDD] rounded-md px-1.5 tabular-nums">{waits.length}</span>}
              </h2>
              {waits.length ? (
                <div className="bg-paper border border-[#E6D6B8] rounded-[14px] overflow-hidden">
                  {waits.map((w) => {
                    const Icon = w.icon;
                    return (
                      <div key={w.key} className="grid grid-cols-[36px_minmax(0,1fr)_auto] gap-3 items-center px-3.5 py-3 border-b border-[#F4EBDA] last:border-b-0"
                           data-testid={`heute-wait-${w.key}`}>
                        <span className="w-9 h-9 rounded-[10px] grid place-items-center"
                              style={w.bad ? { background: '#F8E1E4', color: '#AB3C4A' } : { background: '#F7EAD2', color: '#8A5A10' }}>
                          <Icon size={17} aria-hidden="true" />
                        </span>
                        <span className="min-w-0">
                          <b className="block text-[14.5px] font-semibold text-ink truncate">{w.title}</b>
                          <span className="block text-[12.5px] text-ink-muted truncate">{w.meta}</span>
                        </span>
                        <Link to={w.to} className="inline-flex items-center h-9 px-3 rounded-[9px] border border-[#C9B791] text-[13.5px] font-semibold text-ink hover:bg-cream-soft whitespace-nowrap">
                          {w.b}
                        </Link>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <p className="text-[13.5px] text-ink-muted bg-paper border border-[#E6D6B8] rounded-[14px] px-4 py-3">{t('h2_wait_none')}</p>
              )}
            </section>
          </aside>
        </div>
      </div>
    </div>
  );
}
