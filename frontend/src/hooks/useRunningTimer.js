import { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import api from '../api/client';

/** Sent by JobTimer after the clock was started or stopped. */
export const TIMER_EVENT = 'sm:timer';

/**
 * The running work clock, for the bar above every page: the phone's header
 * and the desk's top bar. Asked again on each page, when the app comes back
 * to the front, and when a job starts or stops its clock.
 * @returns { running, now }   running: null when no clock is on
 */
export default function useRunningTimer(enabled) {
  const { pathname } = useLocation();
  const [running, setRunning] = useState(null);
  const [now, setNow] = useState(Date.now());

  useEffect(() => {
    if (!enabled) { setRunning(null); return undefined; }
    let alive = true;
    const ask = () => api.get('/api/timer')
      .then((r) => { if (alive) setRunning(r.data?.running || null); })
      .catch(() => { /* without signal the last known clock stays */ });
    const back = () => { if (document.visibilityState === 'visible') ask(); };
    ask();
    window.addEventListener(TIMER_EVENT, ask);
    document.addEventListener('visibilitychange', back);
    return () => {
      alive = false;
      window.removeEventListener(TIMER_EVENT, ask);
      document.removeEventListener('visibilitychange', back);
    };
  }, [enabled, pathname]);

  useEffect(() => {
    if (!running) return undefined;
    setNow(Date.now());
    const i = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(i);
  }, [running]);

  return { running, now };
}
