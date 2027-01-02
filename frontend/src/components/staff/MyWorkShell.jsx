import React, { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Link, Outlet, useLocation } from 'react-router-dom';
import { ChevronDown, ChevronUp, Clock, CloudOff, LogIn, Play, Settings, Square, Sun, TriangleAlert, X } from 'lucide-react';
import { toast } from 'sonner';
import { formatError, goToLogin } from '../../api/client';
import { useAuth } from '../../contexts/AuthContext';
import { useLang } from '../../contexts/LangContext';
import useIsDesktop from '../../hooks/useIsDesktop';
import useDockHeight from '../../hooks/useDockHeight';
import useSheetModal from '../../hooks/useSheetModal';
import { keepApp } from '../../offline/keepApp';
import { jobsToPick } from '../../offline/myWorkLogic';
import { keepAhead, MyWorkContext, useMyWorkActions, usePlan } from '../../offline/useMyWork';
import { areaOf, clockOf, hoursLabel, WORKER } from '../../utils/staff';
import { useOfflineQueue } from '../OfflineQueueBadge';
import { waitsForSignIn } from '../../offline/queue';
import { elapsedLabel } from '../pro/JobTimer';
import QueueList from '../QueueList';

/* The pages of "Meine Arbeit", loaded ahead so they open without a connection. */
const loadPages = () => Promise.all([
  import('../../pages/staff/MeineArbeitPage'),
  import('../../pages/staff/MeinAuftragPage'),
  import('../../pages/staff/MeineZeitenPage'),
  import('../../pages/staff/MeinKontoPage'),
]);

/**
 * Around every page of an employee's own work (App.js): the entries that wait
 * on this phone at the top, and at the bottom, where the thumb is, the one
 * button for the clock and the worker's three tabs. The clock stays on screen
 * on all of them while it runs.
 */
export default function MyWorkShell() {
  const { user } = useAuth();
  const { t } = useLang();
  const { entries, refresh } = useOfflineQueue(user?.id);
  useEffect(() => {
    const id = setTimeout(() => keepApp(loadPages), 1500);
    return () => clearTimeout(id);
  }, []);
  const value = useMemo(() => ({ entries, user }), [entries, user]);
  return (
    <MyWorkContext.Provider value={value}>
      <Frame entries={entries} refresh={refresh} user={user} t={t} />
    </MyWorkContext.Provider>
  );
}

function useOnline() {
  const [online, setOnline] = useState(() => navigator.onLine !== false);
  useEffect(() => {
    const on = () => setOnline(navigator.onLine !== false);
    window.addEventListener('online', on);
    window.addEventListener('offline', on);
    return () => { window.removeEventListener('online', on); window.removeEventListener('offline', on); };
  }, []);
  return online;
}

function Frame({ entries, refresh, user, t }) {
  const plan = usePlan();
  const actions = useMyWorkActions(t);
  const online = useOnline();
  const { data } = plan;
  /* Only after a fresh answer: `at` changes with every one. */
  const freshAt = plan.loading || plan.error ? null : plan.at;
  useEffect(() => {
    if (!freshAt || !data) return undefined;
    const id = setTimeout(() => keepAhead(data), 800);
    return () => clearTimeout(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [freshAt]);

  return (
    <>
      <QueueStrip entries={entries} online={online && !plan.offline} userId={user.id} t={t} onDone={refresh} />
      <Outlet context={{ plan, actions }} />
      <BottomBar plan={plan} actions={actions} user={user} t={t} />
    </>
  );
}

/** "3 warten auf Verbindung", and what the server did not take. */
function QueueStrip({ entries, online, userId, t, onDone }) {
  const [open, setOpen] = useState(false);
  const refused = entries.filter((e) => e.rejected).length;
  const waiting = entries.length - refused;
  // A new answer of the queue also renews `entries`, so this is read again.
  const signIn = waiting > 0 && online && waitsForSignIn();
  const { pathname } = useLocation();
  useEffect(() => { setOpen(false); }, [pathname]);
  useEffect(() => { if (!entries.length) setOpen(false); }, [entries.length]);
  if (!entries.length) {
    return online ? null : (
      <p className="page-container max-w-2xl !mt-3 flex items-start gap-2 text-[14px] text-ink" role="status" data-testid="my-offline">
        <CloudOff size={17} className="flex-none mt-0.5" aria-hidden="true" />{t('b5wo_offline')}
      </p>
    );
  }
  /* The window over the page (components/SessionEnded.jsx); nobody there: the
     sign-in page. */
  const signInNow = () => {
    if (window.dispatchEvent(new CustomEvent('sm:session-ended', { cancelable: true }))) goToLogin();
  };
  const waitText = signIn ? (waiting === 1 ? 'b5wo_signin_1' : 'b5wo_signin_n') : (waiting === 1 ? 'b5wo_waiting_1' : 'b5wo_waiting_n');
  const Chev = open ? ChevronUp : ChevronDown;
  return (
    <div className="page-container max-w-2xl !mt-3" data-testid="my-queue">
      <div className={`rounded-[14px] border-2 bg-paper ${refused ? 'border-red-warn' : 'border-amber'}`}>
        <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open} data-testid="my-queue-toggle"
                className="w-full min-h-[52px] px-3.5 py-2 flex items-center gap-2.5 text-left">
          {refused ? <TriangleAlert size={20} className="flex-none text-red-warn" aria-hidden="true" />
            : <CloudOff size={20} className="flex-none text-amber-text" aria-hidden="true" />}
          <span className="flex-1 min-w-0 text-[15px] font-semibold text-ink" role="status">
            {waiting > 0 && <span className="block" data-testid="my-queue-waiting">{t(waitText, { n: waiting })}</span>}
            {refused > 0 && <span className="block" data-testid="my-queue-rejected">{t(refused === 1 ? 'b5wo_rejected_1' : 'b5wo_rejected_n', { n: refused })}</span>}
          </span>
          <Chev size={20} className="flex-none text-ink-muted" aria-hidden="true" />
        </button>
        {signIn && (
          <div className="px-3.5 pb-3">
            <button type="button" className="btn-primary w-full !min-h-[48px]" onClick={signInNow} data-testid="my-queue-signin">
              <LogIn size={17} aria-hidden="true" />{t('auth_sign_in')}
            </button>
          </div>
        )}
        {open && <div className="px-3.5 pb-3.5"><QueueList entries={entries} userId={userId} t={t} onDone={onDone} /></div>}
      </div>
    </div>
  );
}

const TABS = [
  { to: '/meine-arbeit', icon: Sun, label: 'b5st_today', on: (p) => p.startsWith('/meine-arbeit') && p !== '/meine-arbeit/zeiten' },
  { to: '/meine-arbeit/zeiten', icon: Clock, label: 'b5wo_times', on: (p) => p === '/meine-arbeit/zeiten' },
  { to: '/mein-konto', icon: Settings, label: 'b5st_account', on: (p) => p === '/mein-konto' },
];

/* A worker on a phone or tablet has the tabs under the clock; office staff
   has the app's own menu there (MobileNav, --tabbar-h). On a desk the clock
   floats at the bottom of the column and the sidebar has the pages. */
function BottomBar({ plan, actions, user, t }) {
  const dock = useDockHeight();
  const { pathname } = useLocation();
  const desktop = useIsDesktop();
  const worker = areaOf(user) === WORKER;
  const tabs = worker && !desktop;
  const running = plan.data?.running;
  const jobId = pathname.startsWith('/meine-arbeit/') && pathname !== '/meine-arbeit/zeiten' ? pathname.split('/')[2] : null;
  const showClock = !!plan.data && (!!running || pathname.startsWith('/meine-arbeit'));
  if (!showClock && !tabs) return null;
  const place = desktop ? 'sticky bottom-4 page-container max-w-2xl' : 'fixed inset-x-0 z-40';
  return (
    <div ref={dock} className={place} data-testid="my-bottom"
         style={desktop ? undefined : { bottom: worker ? 0 : 'var(--tabbar-h, 0px)' }}>
      {showClock && <ClockBar plan={plan.data} jobId={jobId} actions={actions} desktop={desktop} t={t} />}
      {tabs && (
        <nav className="flex bg-paper border-t border-sm-border pb-safe" aria-label={t('b5st_my_work')} data-testid="worker-nav">
          {TABS.map(({ to, icon: Icon, label, on }) => (
            <Link key={to} to={to} aria-current={on(pathname) ? 'page' : undefined} data-testid={`worker-nav-${to.split('/').pop()}`}
                  className={`flex-1 min-h-[62px] px-1 flex flex-col items-center justify-center gap-0.5 text-[12.5px] font-semibold border-t-[3px]
                    ${on(pathname) ? 'text-teal border-teal' : 'text-ink border-transparent'}`}>
              <Icon size={24} aria-hidden="true" />{t(label)}
            </Link>
          ))}
        </nav>
      )}
    </div>
  );
}

/** The one button for the own time: start, or the running clock and stop. */
function ClockBar({ plan, jobId, actions, desktop, t }) {
  const run = plan.running;
  const [now, setNow] = useState(Date.now());
  const [err, setErr] = useState('');
  const lock = useRef(false);
  const [picking, setPicking] = useState(false);
  useEffect(() => {
    if (!run) return undefined;
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, [run]);

  const jobs = jobsToPick(plan);
  const here = jobId && jobs.find((j) => j.id === jobId);
  const today = jobs.filter((j) => j.today);
  const only = here || (today.length === 1 && today[0]) || (jobs.length === 1 && jobs[0]) || null;

  /* The screen changes as soon as the phone has kept the tap, so nobody waits
     for a slow connection to stop what was just started. Only a double tap is
     held off. */
  const act = async (fn) => {
    if (lock.current) return;
    lock.current = true;
    setTimeout(() => { lock.current = false; }, 700);
    setErr('');
    try { await fn(); } catch (e) { setErr(formatError(e)); }
  };
  const start = (j) => { setPicking(false); act(() => actions.start(j)); };
  const stop = () => act(async () => {
    const secs = (Date.now() - new Date(run.started_at)) / 1000;
    const r = await actions.stop(run);
    toast.success(t('b5wo_stopped', { h: hoursLabel(r.data?.seconds ?? secs) }));
  });
  const box = `bg-ink text-paper ${desktop ? 'rounded-[16px] shadow-lg' : ''} px-4 py-2.5`;
  const label = 'min-h-[60px] rounded-[14px] font-bold text-[18px] inline-flex items-center justify-center gap-2.5';

  return (
    <div className={box} data-testid="my-clock">
      {err && <p className="rounded-lg bg-paper text-red-text text-[14px] px-3 py-2 mb-2" role="alert" data-testid="my-clock-error">{err}</p>}
      {run ? (
        <div className="flex items-center gap-3 max-w-2xl mx-auto" data-testid="my-running">
          <Link to={`/meine-arbeit/${run.job_id}`} className="min-w-0 flex-1 min-h-[60px] flex flex-col justify-center">
            <span className="text-[28px] leading-8 font-bold tabular-nums" data-testid="my-running-time">{elapsedLabel(run.started_at, now)}</span>
            <span className="text-[13px] leading-[17px] truncate">
              {t('b5wo_since', { time: clockOf(new Date(run.started_at)) })} · {run.title}
            </span>
          </Link>
          <button type="button" onClick={stop} className={`${label} px-6 bg-paper text-ink`} data-testid="my-timer-stop">
            <Square size={19} fill="currentColor" aria-hidden="true" />{t('b5st_stop')}
          </button>
        </div>
      ) : (
        <button type="button" disabled={!jobs.length} data-testid="my-timer-start"
                onClick={() => (only ? start(only) : setPicking(true))}
                className={`${label} w-full max-w-2xl mx-auto flex flex-col !gap-0 bg-amber text-on-amber disabled:opacity-70 px-3`}>
          <span className="inline-flex items-center gap-2.5">
            <Play size={20} fill="currentColor" aria-hidden="true" />{t('b5st_start')}
          </span>
          <span className="block max-w-full truncate text-[13px] font-semibold" data-testid="my-timer-for">
            {jobs.length ? (only ? only.title : t('b5wo_which_job')) : t('b5wo_no_jobs')}
          </span>
        </button>
      )}
      {picking && <PickJob jobs={jobs} t={t} onPick={start} onClose={() => setPicking(false)} />}
    </div>
  );
}

function PickJob({ jobs, t, onPick, onClose }) {
  const { panel, dialogProps } = useSheetModal(true, onClose, { label: t('b5wo_which_job') });
  return createPortal(
    <div className="fixed inset-0 z-[90] bg-[rgba(16,34,48,.6)] flex items-end sm:items-center sm:justify-center" {...dialogProps}
         onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }} data-testid="my-pick">
      <div ref={panel} className="w-full sm:max-w-lg max-h-[85dvh] overflow-y-auto bg-paper rounded-t-[20px] sm:rounded-[20px] p-4 pb-8">
        <div className="flex items-center justify-between gap-2 mb-2">
          <h2 className="font-headings font-bold text-ink text-[18px]">{t('b5wo_which_job')}</h2>
          <button type="button" onClick={onClose} aria-label={t('ui_close')} className="w-12 h-12 grid place-items-center text-ink"><X size={22} /></button>
        </div>
        <ul className="m-0 p-0 list-none grid gap-2">
          {jobs.map((j) => (
            <li key={j.id}>
              <button type="button" onClick={() => onPick(j)} data-testid={`my-pick-${j.id}`}
                      className="w-full min-h-[64px] rounded-[14px] border-2 border-[#9c8866] bg-paper px-4 py-2.5 text-left">
                <span className="block text-[16px] font-bold text-ink break-words">{j.title}</span>
                <span className="block text-[13.5px] text-ink-soft break-words">
                  {[j.today && t('b5st_today'), j.customer_name].filter(Boolean).join(' · ')}</span>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>,
    document.body);
}
