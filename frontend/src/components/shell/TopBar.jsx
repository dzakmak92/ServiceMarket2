import React, { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import api from '../../api/client';
import { useAuth } from '../../contexts/AuthContext';
import { useLang } from '../../contexts/LangContext';
import { elapsedLabel } from '../pro/JobTimer';
import NotificationBell from '../NotificationBell';
import OfflineQueueBadge from '../OfflineQueueBadge';
import { EXTRA_TITLES, MAIN, OWNER } from './navItems';
import { areaOf, isOfficeWork, isOwnWork } from '../../utils/staff';

/* The bar above every desktop page: where you are, the running clock if a
   job's timer is on (GET /api/timer, the same server-side clock the job
   screen starts and stops), the offline queue and the bell. The design also
   shows a global search; the app has none yet, so there is no field. */
export default function TopBar() {
  const { user } = useAuth();
  const { t, lang } = useLang();
  const { pathname, search } = useLocation();
  const pro = isOfficeWork(user);
  const [running, setRunning] = useState(null);
  const [now, setNow] = useState(Date.now());

  useEffect(() => {
    if (!pro) return undefined;
    let cancelled = false;
    api.get('/api/timer')
      .then((r) => { if (!cancelled) setRunning(r.data?.running || null); })
      .catch(() => { if (!cancelled) setRunning(null); });
    return () => { cancelled = true; };
  }, [pro, pathname]);

  useEffect(() => {
    if (!running) return undefined;
    setNow(Date.now());
    const i = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(i);
  }, [running]);

  const item = [...MAIN, ...OWNER].find((i) => i.match(pathname, search))
    || EXTRA_TITLES.find((i) => i.match(pathname, search));
  const title = item ? t(item.label) : '';
  /* A detail page under a menu entry reads "Angebote › …" with the way back. */
  const deep = item && item.to && pathname !== item.to.split('?')[0] && pathname.split('/').filter(Boolean).length > 1;

  const since = running?.started_at
    ? new Date(running.started_at).toLocaleTimeString(lang, { hour: '2-digit', minute: '2-digit' })
    : '';

  return (
    <header className="sms-top" data-testid="app-topbar">
      <span className="crumb" data-testid="topbar-title">
        {deep ? <Link to={item.to}>{title}</Link> : title}
      </span>
      <div className="tb-r">
        {running && (
          <Link to={`/projects/${running.job_id}`} className="sms-timer" data-testid="topbar-timer"
                title={t('side_timer_since', { time: since })}>
            <span className="pulse" aria-hidden="true" />
            <span className="num">{elapsedLabel(running.started_at, now)}</span>
            <span className="ttl">{running.job_title || running.job_number || ''}</span>
          </Link>
        )}
        {user && !isOwnWork(pathname) && <OfflineQueueBadge userId={user.id} t={t} />}
        {user && areaOf(user) !== 'worker' && <NotificationBell user={user} variant="topbar" />}
      </div>
    </header>
  );
}
