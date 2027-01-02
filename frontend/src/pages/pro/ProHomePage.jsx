import React, { useCallback, useEffect, useMemo, useRef } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useAuth } from '../../contexts/AuthContext';
import { isStaff } from '../../utils/staff';
import { useLang } from '../../contexts/LangContext';
import api from '../../api/client';
import { moneyLocale } from '../../utils/money';
import useJobAction from '../../hooks/useJobAction';
import SkeletonList from '../../components/motion/SkeletonList';
import { SKINS } from '../../components/pro/JobOverview';
import { WeekStrip, DayPanel, DayCard, EmptyDay, WaitRow } from '../../components/pro/HomeDay';
import LoadError from '../../components/LoadError';
import useLoad from '../../hooks/useLoad';
import useMinWidth from '../../hooks/useMinWidth';
import useScrollMemory from '../../hooks/useScrollMemory';
import useToday from '../../hooks/useToday';
import useWaits from '../../hooks/useWaits';
import useWeather from '../../hooks/useWeather';
import { hhmm, jobsOn, lateBefore, weekOf, withoutDate } from '../../utils/dayPlan';
import { onAccountChange } from '../../utils/userScope';
import HeuteDesk from './heute/HeuteDesk';
import ReadyToInvoiceCard from './heute/ReadyToInvoiceCard';
import FollowupsCard from '../../components/pro/FollowupsCard';

/**
 * Startseite, design D1 (H1c base, only the chosen day framed).
 *
 *   date and profile → this week, Mon to Sun → the chosen day (today by default)
 *   opens like a tab into its schedule → one slim card per appointment.
 *
 * Tapping another day swaps the schedule and the cards. The six steps of the
 * work live on Werkzeuge, the second tab of the bottom bar.
 */

/* The name stays when the profile cannot be loaded: offline it changed from
   the business to the person. */
let lastName = '';
onAccountChange(() => { lastName = ''; });

export default function ProHomePage() {
  const { user } = useAuth();
  const { t, lang } = useLang();

  const jobs = useLoad(() => api.get('/api/jobs', { params: { limit: 200 } }).then((r) => r.data?.jobs || []), []);
  const profile = useLoad(() => api.get('/api/profile/pro').then((r) => r.data), []);
  /* Open enquiries (/api/jobs/leads/counts): the phone's way into Anfragen. */
  const leads = useLoad(() => api.get('/api/jobs/leads/counts').then((r) => r.data), []);
  const todayKey = useToday(() => { jobs.reload(); profile.reload(); leads.reload(); });
  const { waits, error: waitsError, reload: reloadWaits } = useWaits(jobs.data, todayKey);
  /* On a desk, Heute is the design's two-column page (heute/HeuteDesk); the
     phone keeps the layout below, unchanged. */
  const desk = useMinWidth(1024);
  const { weather, status: wx } = useWeather(7);
  const act = useJobAction({ t, onChanged: jobs.reload });
  useScrollMemory(!!jobs.data);

  /* When the list on screen was loaded, for the line that says it is old. */
  const loadedAt = useRef(null);
  useEffect(() => { if (jobs.data) loadedAt.current = new Date(); }, [jobs.data]);

  /* The chosen day is in the address (?d=), so going back from an
     appointment returns to it; "Startseite" itself always opens on today. */
  const [params, setParams] = useSearchParams();
  const keys = useMemo(() => weekOf(todayKey), [todayKey]);
  const selKey = keys.some((k) => k.key === params.get('d')) ? params.get('d') : todayKey;
  const pick = useCallback((key) => setParams((p) => {
    if (key === todayKey) p.delete('d'); else p.set('d', key);
    return p;
  }, { replace: true }), [setParams, todayKey]);

  /* The week, Monday first, each day with its appointments in time order. */
  const list = jobs.data;
  const week = useMemo(() => {
    const loc = moneyLocale();
    return keys.map(({ d, key }) => {
      const on = jobsOn(list || [], key, todayKey);
      return {
        key, n: d.getDate(), count: on.length, list: on, today: key === todayKey, past: key < todayKey,
        lbl: d.toLocaleDateString(loc, { weekday: 'short' }).replace('.', ''),
        long: d.toLocaleDateString(loc, { weekday: 'long' }),
      };
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps -- moneyLocale() follows the language
  }, [list, keys, todayKey, lang]);
  const late = useMemo(() => lateBefore(list || [], todayKey), [list, todayKey]);
  const unplanned = useMemo(() => withoutDate(list || []).length, [list]);

  if (!list) {
    return (
      <div className="min-h-screen bg-paper pb-28">
        <div className="page-container max-w-3xl py-6">
          {jobs.error
            ? <LoadError error={jobs.error} onRetry={jobs.reload} title={t('home_load_failed')} />
            : <SkeletonList rows={5} />}
        </div>
      </div>
    );
  }

  const stale = jobs.error && !jobs.loading ? (
    <LoadError compact error={jobs.error} onRetry={jobs.reload}
               title={t('home_stale', { t: hhmm(loadedAt.current || new Date()) })} />
  ) : null;
  const waitsFailed = waitsError
    ? <LoadError compact error={waitsError} onRetry={reloadWaits} title={t('home_waits_failed')} /> : null;

  if (desk) {
    return <HeuteDesk jobs={list} t={t} act={act} todayKey={todayKey} week={keys} selDay={selKey} onPickDay={pick}
                      waits={waits} late={late} unplanned={unplanned} stale={stale} waitsFailed={waitsFailed} />;
  }

  const business = profile.data?.business_name;
  if (business) lastName = business;
  const name = business || (profile.error ? lastName : '') || user?.name || '';
  const sel = keys.findIndex((k) => k.key === selKey);
  const day = week[sel];
  const isToday = selKey === todayKey;
  const cards = day.list;
  const temp = wx === 'ok' && weather?.current?.temp != null
    ? [weather.place, `${Math.round(weather.current.temp)} °C`].filter(Boolean).join(' ') : '';
  const overdue = waits.find((w) => w.key === 'overdue');
  /* The enquiries have their own row, with the unread ones. */
  const later = waits.filter((w) => w.key !== 'overdue' && w.key !== 'leads');
  const leadCounts = leads.data;

  return (
    <div className="min-h-screen bg-paper pb-28 md:pb-10">
      <div className="page-container max-w-3xl py-4 grid gap-4">
        {/* ── date and profile ─────────────────────────────────
            No greeting: the date is what a pro looks for first thing,
            and the profile is one tap away from here. */}
        <header className="flex items-center gap-3">
          <Link to={isStaff(user) ? '/mein-konto' : '/settings'} data-testid="home-profile" aria-label={name || t('nav_settings')}
                className="w-11 h-11 rounded-[15px] grid place-items-center text-paper font-headings font-bold text-[18px] shrink-0"
                style={{ background: SKINS.jobs.grad, boxShadow: '0 6px 14px rgba(30,84,144,.3)' }}>
            {(name || '?').trim().charAt(0).toUpperCase()}
          </Link>
          <div className="min-w-0 flex-1">
            <h1 className="font-headings font-bold text-ink text-[21px] leading-tight truncate" data-testid="home-date">
              {new Date().toLocaleDateString(moneyLocale(), { weekday: 'long', day: 'numeric', month: 'long' })}
            </h1>
            {(name || temp) && (
              <p className="text-[12.5px] text-ink-muted flex min-w-0">
                <span className="truncate" data-testid="home-name">{name}</span>
                {temp && <span className="shrink-0 whitespace-nowrap font-semibold text-sky-deep" data-testid="home-weather">{name ? '\u00a0· ' : ''}{temp}</span>}
              </p>
            )}
          </div>
        </header>

        {stale}

        {/* ── enquiries waiting, and money that is overdue ──────── */}
        {leadCounts?.open > 0 && (
          <WaitRow icon="leads" testid="home-anfragen" tone={leadCounts.new > 0 ? 'hot' : 'calm'}
                   to={leadCounts.new > 0 ? '/anfragen?filter=new' : '/anfragen'} title={t('side_requests')}
                   meta={leadCounts.new > 0 ? t('home_enq_new', { n: leadCounts.new, m: leadCounts.open })
                     : t('home_enq_open', { m: leadCounts.open })} />
        )}
        {overdue && (
          <WaitRow icon="overdue" testid="home-wait-overdue" tone="bad" to={overdue.to} title={overdue.title} meta={overdue.meta} />
        )}

        {/* ── ready to invoice: only what is still missing ──────── */}
        <ReadyToInvoiceCard t={t} />
        <FollowupsCard t={t} stamp={list} />

        {/* ── the week, the chosen day opening into its schedule ─ */}
        <section className="grid" data-testid="home-weekday">
          <WeekStrip days={week} sel={sel} onPick={(i) => pick(keys[i].key)} t={t} />
          <DayPanel day={day} jobs={day.list} sel={sel} isToday={isToday} t={t} />
        </section>

        {/* ── the day's appointments ───────────────────────────── */}
        <section className="grid gap-2" data-testid="home-day-list">
          <div className="flex items-center justify-between gap-3">
            <h2 className="flex items-baseline gap-2 font-headings font-bold text-[16px] text-ink min-w-0">
              {isToday ? t('home_day_list_today') : t('home_day_list', { d: day.long })}
              {cards.length > 0 && <span className="text-[13px] font-semibold text-ink-muted tabular-nums">{cards.length}</span>}
            </h2>
            {/* Appointments from earlier days that never started: they no
                longer sit under any day you would look at, so say so here. */}
            {late.length > 0 && (
              <Link to="/projects?mode=simple" data-testid="home-late"
                    className="tap-44 text-[12px] font-bold rounded-full px-2.5 py-1 whitespace-nowrap shrink-0"
                    style={{ background: '#fdeef0', color: '#c14655', border: '1px solid #efc3c9' }}>
                {t('home_late_before', { n: late.length })}
              </Link>
            )}
          </div>
          {cards.length ? (
            <div className="grid gap-2">
              {cards.map((j) => <DayCard key={j.id} j={j} day={selKey} t={t} act={act} />)}
            </div>
          ) : (
            <EmptyDay isToday={isToday} unplanned={unplanned} t={t} />
          )}
        </section>

        {/* ── what else waits, under the day: the day comes first ── */}
        {(later.length > 0 || waitsFailed) && (
          <section className="grid gap-2" data-testid="home-wait">
            <h2 className="font-headings font-bold text-[16px] text-ink">{t('h2_wait')}</h2>
            {later.map((w) => <WaitRow key={w.key} icon={w.key} testid={`home-wait-${w.key}`} to={w.to} title={w.title} meta={w.meta} />)}
            {waitsFailed}
          </section>
        )}
      </div>
    </div>
  );
}
