import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle, BookOpen, Briefcase, Building2, Calculator, CalendarDays, ChevronRight, CreditCard, Euro, FileText,
  Landmark, Receipt, Settings as SettingsIcon, Tag, Users, Wrench,
} from 'lucide-react';
import { useLang } from '../../contexts/LangContext';
import api from '../../api/client';
import LoadError from '../../components/LoadError';
import useScrollMemory from '../../hooks/useScrollMemory';
import { fmtEur, fmtEur0 } from '../../utils/money';
import { planLabel } from '../../utils/tier';
import { usePlan } from '../../contexts/PlanContext';
import { useCalcDrafts } from '../../components/pro/CalcDraftList';
import SkeletonList from '../../components/motion/SkeletonList';
import { daysOf } from '../../utils/dayPlan';
import { keyOf } from '../../utils/board';
import { openQuoteFigures, jobPipeline, JOB_LIVE, JOB_DONE } from '../../utils/moneyFigures';

/**
 * Werkzeuge, design E2.
 *
 *   where the money sits (the blue card) → the six steps of the work in three
 *   pairs (before, during, after the job) → the office.
 *
 * Every step card is the same shape: a coloured column naming the step and
 * the money in it, two figures, and one "Öffnen". The two cards of a pair
 * share a colour family; the first is lighter so the pair reads as a pair
 * without the two looking alike.
 */

const DAY = 86400000;
const UNBILLED = [...JOB_LIVE, ...JOB_DONE];
const WAIT_DAYS = 7;
const NAVY_CARD = 'radial-gradient(120% 140% at 100% 0%, #2f74b8 0%, #1e5490 45%, #173a5e 100%)';

const hexRgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const toHex = (rgb) => `#${rgb.map((x) => Math.round(x).toString(16).padStart(2, '0')).join('')}`;
const lighten = (h, f) => toHex(hexRgb(h).map((x) => x + (255 - x) * f));
const darken = (h, f) => toHex(hexRgb(h).map((x) => x * f));
/* `p` of the colour over white: the tints the cards use on their light side. */
const tint = (h, p) => toHex(hexRgb(h).map((x) => 255 + (x - 255) * p));

const isToday = (iso) => !!iso && new Date(iso).toDateString() === new Date().toDateString();
const todayKey = () => keyOf(new Date());
const daysSince = (iso) => (iso ? (Date.now() - new Date(iso).getTime()) / DAY : 0);
/* null is "could not be loaded": a dash, never a zero. */
const eur0 = (v) => (v == null ? '–' : fmtEur0(v));
const num = (v) => (v == null ? '–' : v);
const sum = (arr, f) => arr.reduce((s, x) => s + Number(f(x) || 0), 0);


/* The page's measurements in one place. Thinner than the first version: the
   coloured column carries icon and name side by side, the money card shows
   its bars two by two, and the office tiles are flat. */
const D = {
  gap: 14, hero: '12px 13px 11px', heroGap: 6, total: 22, barH: 7, barGrid: 2, hintPad: 7, hintIcon: 24,
  groupGap: 16, cardGap: 9, leftW: 124, leftPad: '8px 8px 9px 11px', icon: 18, iconRow: true,
  rightPad: '7px 9px 8px 11px', num: 19, secondW: 58, btnW: 66, btnH: 32, base: 2, offH: 50, offRow: true,
};

function StepCard({ step, first, t }) {
  const base = step.color;
  const top = first ? lighten(base, 0.28) : base;
  const dk = darken(top, 0.8);
  const Icon = step.icon;
  return (
    <Link to={step.to} data-testid={`tools-step-${step.key}`}
          className="grid rounded-[16px] overflow-hidden bg-paper"
          style={{ gridTemplateColumns: `${D.leftW}px minmax(0,1fr)`, boxShadow: `0 0 0 1px ${base}, 0 4px 12px rgba(26,58,82,.06)` }}>
      <span className={`grid content-center text-paper min-w-0 ${D.iconRow ? 'grid-cols-[auto_minmax(0,1fr)] gap-x-2 items-center' : 'justify-items-start gap-px'}`}
            style={{ background: `linear-gradient(150deg, ${top}, ${dk})`, padding: D.leftPad,
                     boxShadow: `inset 0 -${D.base}px 0 ${dk}` }}>
        <Icon size={D.icon} strokeWidth={1.9} className={D.iconRow ? 'row-span-2' : 'mb-1.5'} aria-hidden="true" />
        <b className={`font-bold leading-tight truncate ${D.iconRow ? "text-[12.5px]" : "text-[13px]"}`}>{step.label}</b>
        <small className="text-[12px] opacity-90 tabular-nums whitespace-nowrap">{eur0(step.amount)}</small>
      </span>
      <span className="grid grid-cols-[minmax(0,1fr)_auto] gap-2.5 items-center min-w-0"
            style={{ background: tint(base, 0.05), padding: D.rightPad,
                     boxShadow: `inset 0 -${D.base}px 0 ${tint(base, 0.45)}` }}>
        {/* A fixed second column, so the divider and the second number sit at
            the same place on every card instead of moving with the digits. */}
        <span className="grid items-center min-w-0" style={{ gridTemplateColumns: `minmax(0,1fr) ${D.secondW}px` }}>
          {step.values.map((v, i) => (
            <span key={v.label} className="grid min-w-0"
                  style={i ? { paddingLeft: 9, boxShadow: `inset 1.5px 0 0 ${tint(base, 0.25)}` } : { paddingRight: 3 }}
                  data-testid={`tools-step-${step.key}-v${i}`}>
              <b className="font-headings font-bold leading-[1.05] tabular-nums tracking-[-.01em]"
                 style={{ fontSize: D.num, color: v.hot ? '#a8620c' : '#1a3a52' }}>{num(v.n)}</b>
              <small className="text-[12px] font-medium text-ink-muted whitespace-nowrap overflow-hidden text-ellipsis">
                {v.label}
              </small>
            </span>
          ))}
        </span>
        <span className="rounded-[10px] grid place-items-center bg-paper text-ink text-[12.5px] font-bold"
              style={{ width: D.btnW, height: D.btnH, boxShadow: '0 0 0 1px rgba(26,58,82,.12), 0 2px 5px rgba(26,58,82,.07)' }}>
          {t('tools_open')}
        </span>
      </span>
    </Link>
  );
}

function OfficeTile({ tile }) {
  const Icon = tile.icon;
  return (
    <Link to={tile.to} data-testid={`tools-office-${tile.key}`}
          className={`rounded-2xl bg-paper min-w-0 ${D.offRow ? 'grid grid-cols-[26px_minmax(0,1fr)] gap-x-1.5 items-center content-center py-2 px-1.5' : 'grid justify-items-start content-start gap-px p-2 min-[380px]:p-2.5'}`}
          style={{ minHeight: D.offH, boxShadow: '0 0 0 1px rgba(26,58,82,.06), 0 1px 2px rgba(26,58,82,.06), 0 4px 12px rgba(26,58,82,.05)' }}>
      <span className={`rounded-[10px] grid place-items-center text-paper ${D.offRow ? 'w-[26px] h-[26px] row-span-2' : 'w-[30px] h-[30px] mb-1'}`}
            style={{ background: tile.color }}>
        <Icon size={16} aria-hidden="true" />
      </span>
      <b className="text-[12px] min-[380px]:text-[12.5px] font-bold text-ink hyphens-auto break-words min-w-0 max-w-full leading-tight tracking-[-.01em]">{tile.label}</b>
      <small className="text-[12px] text-ink-muted break-words line-clamp-2 min-w-0 max-w-full leading-tight tracking-[-.03em]">{tile.sub}</small>
    </Link>
  );
}

export default function ToolsPage() {
  const { t } = useLang();
  const { plan } = usePlan();
  const drafts = useCalcDrafts();
  const [data, setData] = useState(null);
  const [tries, setTries] = useState(0);
  const retry = useCallback(() => setTries((n) => n + 1), []);

  useEffect(() => {
    let live = true;
    let failed = null;
    const ask = (path, params) => api.get(path, params && { params }).then((r) => r.data)
      .catch((e) => { failed = failed || e; return null; });
    /* The same requests the pages behind the cards make — jobs per mode,
       as Aufträge and Projekte load them, and the contracts Wartung lists —
       so each card can show the figure its page opens on. One mixed list of
       200 jobs cut differently from either page's. */
    Promise.all([
      ask('/api/profile/pro'),
      ask('/api/jobs/counts'),
      ask('/api/jobs', { limit: 200, mode: 'simple' }),
      ask('/api/jobs', { limit: 200, mode: 'project' }),
      ask('/api/jobs', { limit: 200, mode: 'recurring' }),
      ask('/api/quotes', { limit: 200 }),
      ask('/api/invoices/stats'),
      ask('/api/invoices/overdue'),
      ask('/api/customers', { limit: 1 }),
      ask('/api/recurring'),
    ]).then(([p, c, js, jp, jr, q, s, o, cu, rc]) => {
      if (!live) return;
      setData({
        failed,
        profile: p || {},
        counts: c,
        simple: js && (js.jobs || []),
        project: jp && (jp.jobs || []),
        recurring: jr && (jr.jobs || []),
        quotes: q && (q.quotes || []),
        stats: s,
        overdue: o && (o.invoices || []),
        overdueSum: o?.outstanding,
        customers: cu && (cu.total ?? (cu.customers || []).length),
        contracts: rc && (rc.contracts || []),
      });
    });
    return () => { live = false; };
  }, [tries]);
  useScrollMemory(!!data);

  /* Every figure here is defined in utils/moneyFigures and is the one the
     page behind its card opens on. They were not: Angebote summed every tier
     and left drafts out, Aufträge and Projekte counted a different set of
     jobs from their pages, and Rechnungen counted unpaid invoices from one
     endpoint and summed them from another.

     Gross throughout, except Kalkulation (no VAT decided yet) and Wartung
     (a contract's price per visit is net). Those two are named as net under
     the cards and are not added into the gross total above. */
  const m = useMemo(() => {
    if (!data) return null;
    const { counts, stats, contracts } = data;
    /* What a figure is made of; one part missing and the figure is unknown. */
    const all = (...xs) => xs.every((x) => x != null);
    const [simple, project, recurring, quotes] = [data.simple || [], data.project || [], data.recurring || [], data.quotes || []];
    const live = (j) => j.status !== 'cancelled';
    const jobsP = jobPipeline(simple.filter(live), quotes);
    const projP = jobPipeline(project.filter(live), quotes);
    const simpleLive = simple.filter((j) => JOB_LIVE.includes(j.status));
    const projects = project.filter((j) => !['closed', 'invoiced', 'cancelled'].includes(j.status));
    const unbilled = [...simple, ...project].filter((j) => UNBILLED.includes(j.status));
    const done = [...simple, ...project].filter((j) => j.status === 'completed');
    const worthOf = (j) => (j.mode === 'project' ? projP : jobsP).worth(j);
    const today0 = new Date(); today0.setHours(0, 0, 0, 0);
    const visits = recurring.filter((j) => !['closed', 'cancelled'].includes(j.status)
      && (j.visit_date || j.scheduled_start) && +new Date(j.visit_date || j.scheduled_start) >= +today0);
    const soon = visits.filter((j) => +new Date(j.visit_date || j.scheduled_start) < +today0 + 7 * DAY);
    const open = openQuoteFigures(quotes);
    const waiting = open.list.filter((q) => q.status !== 'draft' && daysSince(q.sent_at || q.created_at) > WAIT_DAYS);
    const freshDrafts = drafts.filter((d) => daysSince(d.updatedAt) <= 7);
    /* What the planned visits are worth: the contract's price per visit, net,
       times the visits still to come — what /recurring lists per contract.
       The visits themselves carry no amount, so this read € 0 beside
       contracts priced at € 120 a visit. A contract billed by month or
       quarter has no price per visit to count. */
    const visitsNet = (contracts || []).reduce((a, c) => a + (c.active === false || (c.billing && c.billing !== 'per_visit') ? 0
      : Number(c.price_per_visit || 0) * Number(c.visits_upcoming || 0)), 0);
    const work = all(data.simple, data.project, data.quotes);
    const today = todayKey();
    return {
      calc: sum(drafts, (d) => d.net),
      offered: all(data.quotes) ? open.gross : null,
      openQuotes: all(data.quotes) ? open.count : null,
      waiting: all(data.quotes) ? waiting.length : null,
      booked: work ? sum(unbilled, worthOf) : null,
      billed: all(stats) ? Number(stats.pending_brutto || 0) : null,
      doneSum: work ? sum(done, worthOf) : null,
      freshDrafts: freshDrafts.length,
      jobsSum: all(data.simple, data.quotes) ? jobsP.total : null,
      jobsN: all(data.simple) ? jobsP.counts.jobs : null,
      simpleToday: all(data.simple) ? simpleLive.filter((j) => daysOf(j).includes(today)).length : null,
      projSum: all(data.project, data.quotes) ? projP.total : null,
      projN: all(data.project) ? projP.counts.projects : null,
      projRunning: all(data.project) ? projects.filter((j) => j.status === 'in_progress').length : null,
      unpaid: stats?.pending_count ?? counts?.rechnung ?? null,
      ready: counts?.awaiting_invoice ?? (all(data.simple, data.project) ? done.length : null),
      visitsNet: all(contracts) ? visitsNet : null,
      planned: counts?.wartung ?? (all(data.recurring) ? visits.length : null),
      soon: all(data.recurring) ? soon.length : null,
      apptToday: all(data.simple, data.project, data.recurring) ? [...simple, ...project, ...recurring]
        .filter((j) => j.status !== 'cancelled' && (j.scheduled_start ? daysOf(j).includes(today) : isToday(j.visit_date))).length : null,
    };
  }, [data, drafts]);

  if (!m) {
    return (
      <div className="min-h-screen bg-paper pb-28">
        <div className="page-container max-w-3xl py-6"><SkeletonList rows={6} /></div>
      </div>
    );
  }

  /* The calculations are net and stay out of the gross total; their bar
     says so. */
  const bars = [
    { key: 'calc', label: t('tools_bar_calc_net'), v: m.calc, color: '#a68af0', net: true },
    { key: 'offered', label: t('tools_bar_offered'), v: m.offered, color: '#f5b452' },
    { key: 'booked', label: t('tools_bar_booked'), v: m.booked, color: '#8cc0f0' },
    { key: 'billed', label: t('tools_bar_billed'), v: m.billed, color: '#7fd08f' },
  ];
  const gross = bars.filter((b) => !b.net);
  const total = gross.some((b) => b.v == null) ? null : sum(gross, (b) => b.v);
  const peak = Math.max(...bars.map((b) => b.v || 0), 1);

  /* One sentence on where the money is stuck, and only when it is. */
  let hint = null;
  if (m.doneSum > 0) hint = { b: t('tools_hint_done', { v: fmtEur0(m.doneSum) }), s: t('tools_hint_done_sub') };
  else if (data.overdue?.length) hint = { b: t('tools_hint_overdue', { n: data.overdue.length }), s: t('tools_hint_overdue_sub') };
  else if (m.waiting) hint = { b: t('tools_hint_waiting', { n: m.waiting }), s: t('tools_hint_waiting_sub') };
  else if (total === 0 && !m.calc) hint = { b: t('tools_hint_empty'), s: t('tools_hint_start_sub') };

  const steps = [
    { key: 'kalkulation', to: '/estimate', icon: Calculator, color: '#7d68c9', label: t('stage_kalkulation'),
      amount: m.calc, values: [{ n: drafts.length, label: t('tools_v_active') }, { n: m.freshDrafts, label: t('tools_v_new') }] },
    /* "€ x offen · n Angebote", as the Angebote page opens. */
    { key: 'angebote', to: '/quotes', icon: FileText, color: '#5b48a6', label: t('home_step_quotes'),
      amount: m.offered, values: [{ n: m.openQuotes, label: t('tools_v_open') }, { n: m.waiting, label: t('tools_v_waiting'), hot: m.waiting > 0 }] },
    /* "€ x unterwegs · n Aufträge" / "· n Projekte", as their pages open. */
    { key: 'auftraege', to: '/projects?mode=simple', icon: Briefcase, color: '#3d7fc0', label: t('home_step_jobs'),
      amount: m.jobsSum, values: [{ n: m.jobsN, label: t('tools_v_total') }, { n: m.simpleToday, label: t('tools_v_today') }] },
    { key: 'projekte', to: '/projects?mode=project', icon: Building2, color: '#2b5f99', label: t('home_step_projects'),
      amount: m.projSum, values: [{ n: m.projN, label: t('tools_v_active') }, { n: m.projRunning, label: t('tools_v_running') }] },
    /* "Offen" on Meine Rechnungen: the same endpoint, sum and count. */
    { key: 'rechnungen', to: '/my-invoices', icon: Receipt, color: '#4f9a6c', label: t('stage_rechnung'),
      amount: m.billed, values: [{ n: m.unpaid, label: t('tools_v_open') }, { n: m.ready, label: t('tools_v_ready'), hot: m.ready > 0 }] },
    { key: 'wartung', to: '/recurring', icon: Wrench, color: '#367a52', label: t('stage_wartung'),
      amount: m.visitsNet, values: [{ n: m.planned, label: t('tools_v_planned') }, { n: m.soon, label: t('tools_v_soon') }] },
  ];
  const groups = [
    { title: t('tools_group_before'), steps: steps.slice(0, 2) },
    { title: t('tools_group_during'), steps: steps.slice(2, 4) },
    { title: t('tools_group_after'), steps: steps.slice(4, 6) },
  ];

  const office = [
    { key: 'customers', to: '/customers', icon: Users, color: '#4d6477', label: t('nav_customers'), sub: t('home_contacts', { n: num(data.customers) }) },
    { key: 'schedule', to: '/schedule', icon: CalendarDays, color: '#c14655', label: t('nav_schedule'), sub: t('home_today', { n: num(m.apptToday) }) },
    { key: 'tax', to: '/tax', icon: Landmark, color: '#1f5f70', label: t('nav_tax'), sub: t('tools_tax_sub') },
    { key: 'prices', to: '/estimate/folierung?preise=1', icon: Tag, color: '#6d4bc2', label: t('tools_prices'), sub: t('tools_prices_sub') },
    { key: 'catalogs', to: '/settings/artikelkataloge', icon: BookOpen, color: '#8a5a2b', label: t('b5da_tile'), sub: t('b5da_tile_sub') },
    { key: 'settings', to: '/settings', icon: SettingsIcon, color: '#2a8a7e', label: t('nav_settings'), sub: t('tools_settings_sub') },
    { key: 'billing', to: '/billing', icon: CreditCard, color: '#c97a10', label: t('tools_plan'), sub: planLabel(data.profile.plan_tier, t, plan?.plan_name) },
  ];

  return (
    <div className="min-h-screen bg-paper pb-28 md:pb-10" data-testid="tools-page">
      <div className="page-container max-w-3xl py-4 grid grid-cols-[minmax(0,1fr)]" style={{ gap: D.gap }}>
        <header>
          <p className="text-[13px] text-ink-muted">{t('tools_where')}</p>
          <h1 className="font-headings font-bold text-ink text-[26px] leading-tight tracking-[-.01em]">{t('nav_tools')}</h1>
        </header>

        {/* The links below work all the same, so the page stays. */}
        {data.failed && <LoadError compact error={data.failed} onRetry={retry} title={t('tools_load_failed')} />}

        {/* ── where the money sits ───────────────────────────────── */}
        <section className="grid rounded-[20px] text-paper"
                 style={{ gap: D.heroGap, background: NAVY_CARD, padding: D.hero, boxShadow: '0 12px 24px rgba(23,58,94,.22)' }}
                 data-testid="tools-hero">
          <div className="flex items-baseline justify-between gap-3 mb-1">
            <span className="text-[13px]" style={{ color: '#c8daed' }}>{t('tools_in_flow_gross')}</span>
            <b className="font-headings font-bold tabular-nums" style={{ fontSize: D.total }} data-testid="tools-total">{eur0(total)}</b>
          </div>
          <div className="grid gap-x-3" style={{ gridTemplateColumns: `repeat(${D.barGrid}, minmax(0,1fr))`, rowGap: D.heroGap }}>
          {bars.map((b) => (
            <div key={b.key} className={`grid gap-2 items-center text-[12px] ${D.barGrid > 1 ? 'grid-cols-[minmax(0,1fr)_auto] gap-y-1' : 'grid-cols-[76px_minmax(0,1fr)_auto]'}`}>
              <span className="truncate" style={{ color: '#c8daed' }}>{b.label}</span>
              <span className={`rounded-md overflow-hidden ${D.barGrid > 1 ? 'col-span-2 row-start-2' : ''}`} style={{ height: D.barH, background: 'rgba(255,255,255,.12)' }}>
                <i className="block h-full rounded-md"
                   style={{ width: `${b.v ? Math.max(3, (b.v / peak) * 100) : 0}%`, background: b.color }} />
              </span>
              <b className={`text-right text-[12.5px] tabular-nums whitespace-nowrap ${D.barGrid > 1 ? 'row-start-1 col-start-2' : 'min-w-[58px]'}`}>{eur0(b.v)}</b>
            </div>
          ))}
          </div>
          {hint && (
            <p className="mt-1 grid gap-2.5 items-center rounded-[12px] text-[12px] leading-snug"
               style={{ gridTemplateColumns: `${D.hintIcon}px minmax(0,1fr)`, padding: D.hintPad, background: 'rgba(255,255,255,.1)', color: '#dce8f4' }} data-testid="tools-hint">
              <span className="rounded-[8px] grid place-items-center" style={{ width: D.hintIcon, height: D.hintIcon, background: '#f5b452', color: '#3b2500' }}>
                <Euro size={Math.round(D.hintIcon * 0.55)} aria-hidden="true" />
              </span>
              <span><b className="text-paper">{hint.b}</b> {hint.s}</span>
            </p>
          )}
        </section>

        {/* ── the six steps, in three pairs ──────────────────────── */}
        <section className="grid grid-cols-[minmax(0,1fr)]" style={{ gap: D.groupGap }} data-testid="tools-steps">
          {groups.map((g, gi) => (
            <div key={g.title} className="grid grid-cols-[minmax(0,1fr)]" style={{ gap: D.cardGap + 2 }}>
              <h2 className="flex items-center gap-2 text-[13px] font-semibold text-ink mx-0.5">
                <i className="not-italic w-[20px] h-[20px] rounded-full grid place-items-center text-[12px] font-bold text-paper"
                   style={{ background: '#1a3a52' }}>{gi + 1}</i>
                {g.title}
              </h2>
              <div className="grid grid-cols-[minmax(0,1fr)]" style={{ gap: D.cardGap }}>
                {g.steps.map((s, i) => (
                  <React.Fragment key={s.key}>
                    <StepCard step={s} first={i === 0} t={t} />
                    {/* The card opens the list it counts; what is overdue
                        has its own line to the reminders. */}
                    {s.key === 'rechnungen' && data.overdue?.length > 0 && (
                      <Link to="/overdue" data-testid="tools-overdue"
                            className="flex items-center gap-2 min-h-[44px] rounded-[12px] px-3 text-[13px] font-semibold"
                            style={{ background: '#fdeef0', color: '#ab3c4a', border: '1px solid #efc3c9' }}>
                        <AlertTriangle size={16} className="shrink-0" aria-hidden="true" />
                        <span className="flex-1 min-w-0 truncate">
                          {t('h2_w_overdue')} · {t('h2_w_overdue_m', { n: data.overdue.length, v: fmtEur(data.overdueSum) })}
                        </span>
                        <ChevronRight size={16} className="shrink-0" aria-hidden="true" />
                      </Link>
                    )}
                  </React.Fragment>
                ))}
              </div>
            </div>
          ))}
          {/* Which basis each card is on, said once rather than guessed. */}
          <p className="text-[12px] text-ink-muted mx-0.5" data-testid="tools-basis-note">{t('tools_basis_note')}</p>
        </section>

        {/* ── the office ─────────────────────────────────────────── */}
        <section className="grid gap-2" data-testid="tools-office">
          <h2 className="font-headings font-bold text-[16px] text-ink">{t('tools_office')}</h2>
          <div className="grid grid-cols-2 min-[380px]:grid-cols-3 gap-2">
            {office.filter((tile) => tile.key !== 'prices' || (data.profile.enabled_trades || []).includes('folierung'))
              .map((tile) => <OfficeTile key={tile.key} tile={tile} />)}
          </div>
        </section>
      </div>
    </div>
  );
}
