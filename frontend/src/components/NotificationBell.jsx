import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Bell, BellRing, BellOff, Zap } from 'lucide-react';
import { useLang } from '../contexts/LangContext';
import { useNotifications } from '../hooks/useNotifications';
import { useWebPush } from '../hooks/useWebPush';
import { isPremiumTier } from '../utils/tier';
import { fmtDateTime } from '../utils/money';
import useBusy from '../hooks/useBusy';
import useEscapeKey from '../hooks/useEscapeKey';
import LoadError from './LoadError';

/* Web push stays off until the API has a /api/push router and VAPID keys.
   Neither exists, so "Enable" asked the browser for permission and then
   posted the subscription to a 404 — the pro saw it switched on and never
   received anything. The hook still registers the service worker. */
const WEB_PUSH_LIVE = false;

/* The bell and its panel. It lived inside the Header; the desktop shell's
   top bar shows the same bell, so it is one component used in both places
   (only one of the two is mounted at a time — see App.js). */
const BUTTON = {
  header: 'relative w-11 h-11 flex-none flex items-center justify-center rounded-full hover:bg-cream-deep transition-colors',
  topbar: 'relative w-10 h-10 flex-none grid place-items-center rounded-[10px] hover:bg-[#F7EAD2] transition-colors',
};
const BADGE = {
  header: 'absolute top-0.5 right-0.5 min-w-[18px] h-[18px] px-[3px] bg-red-warn text-paper text-[12px] leading-none font-bold rounded-full flex items-center justify-center',
  topbar: 'absolute top-1 right-[3px] min-w-[18px] h-[18px] px-1 rounded-full bg-teal text-paper text-[12px] font-semibold leading-[18px] text-center',
};
const PANEL = {
  header: 'fixed top-[4.5rem] left-2 right-2 sm:absolute sm:top-full sm:mt-2 sm:left-auto sm:right-0 sm:w-80',
  topbar: 'absolute top-full mt-2 right-0 w-80',
};

export default function NotificationBell({ user, variant = 'header' }) {
  const { t } = useLang();
  const navigate = useNavigate();
  const [notifOpen, setNotifOpen] = useState(false);
  const {
    notifications, unreadCount, permission, requestPermission, markOneRead, markAllRead, clearAll, refresh,
    total, error, loaded, loadOlder,
  } = useNotifications(user);
  const [busy, once] = useBusy();
  useEscapeKey(notifOpen, () => setNotifOpen(false), { lock: false });
  const push = useWebPush(user);
  const notifRef = useRef(null);

  useEffect(() => {
    const handleClick = (e) => {
      if (notifRef.current && !notifRef.current.contains(e.target)) setNotifOpen(false);
    };
    document.addEventListener('mousedown', handleClick);
    return () => document.removeEventListener('mousedown', handleClick);
  }, []);

  return (
    <div className="relative flex-none" ref={notifRef}>
      <button
        onClick={() => { setNotifOpen(!notifOpen); if (!notifOpen) refresh(); }}
        className={BUTTON[variant]}
        data-testid="notification-bell"
        aria-label={t('nav_notifications')}
      >
        <Bell size={20} className={variant === 'topbar' ? 'text-ink' : 'text-ink-soft'} />
        {unreadCount > 0 && (
          <span className={BADGE[variant]}>
            {unreadCount > 9 ? '9+' : unreadCount}
          </span>
        )}
      </button>
      {notifOpen && (
        <div className={`${PANEL[variant]} bg-paper border border-sm-border rounded-[18px] shadow-xl overflow-hidden animate-fade-in z-50`} data-testid="notification-panel">
          <div className="flex items-center justify-between px-4 py-3 border-b border-sm-border">
            <span className="font-headings font-bold text-ink text-sm">{t('notif_panel_title')}</span>
            <div className="flex items-center gap-3">
              {unreadCount > 0 && (
                <button onClick={() => once(markAllRead)} disabled={busy} className="tap-44 text-xs text-teal hover:underline" data-testid="notif-mark-all-read">
                  {t('notif_mark_all_read')}
                </button>
              )}
              {notifications.length > 0 && (
                <button onClick={() => { if (window.confirm(t('notif_clear_confirm', { n: total }))) once(clearAll); }} disabled={busy} className="tap-44 text-xs text-red-warn hover:underline" data-testid="notif-clear-all">
                  {t('notif_clear_all')}
                </button>
              )}
            </div>
          </div>
          <div className="px-4 py-2 border-b border-sm-border bg-cream-soft">
            {permission === 'granted' ? (
              <span className="text-xs text-green-text flex items-center gap-1.5">
                <BellRing size={12} /> {t('notif_browser_enabled')}
              </span>
            ) : permission === 'denied' ? (
              <span className="text-xs text-ink-muted flex items-center gap-1.5">
                <BellOff size={12} /> {t('notif_browser_denied')}
              </span>
            ) : (
              <button
                onClick={requestPermission}
                className="tap-44 text-xs text-teal font-medium flex items-center gap-1.5 hover:underline"
                data-testid="enable-browser-notif"
              >
                <BellRing size={12} /> {t('notif_browser_enable')}
              </button>
            )}
          </div>
          {WEB_PUSH_LIVE && user.role === 'tradesperson' && push.supported && (
            <div className="px-4 py-2.5 border-b border-sm-border bg-amber/5 flex items-center justify-between gap-2">
              <div className="flex-1 min-w-0">
                <p className="text-xs font-semibold text-amber-deep flex items-center gap-1.5">
                  <Zap size={11} /> {t('push_instant_alerts')}
                  {!isPremiumTier(user.plan_tier) && (
                    <span className="ml-1 inline-flex items-center px-1.5 py-[1px] rounded-full bg-amber text-paper text-[9px] font-bold uppercase tracking-wide">
                      Pro
                    </span>
                  )}
                </p>
                <p className="text-[11px] text-ink-muted truncate">
                  {isPremiumTier(user.plan_tier)
                    ? t('push_instant_alerts_help')
                    : t('push_instant_alerts_pro_locked')}
                </p>
              </div>
              {!isPremiumTier(user.plan_tier) ? (
                <Link
                  to="/billing"
                  onClick={() => setNotifOpen(false)}
                  className="tap-44 text-[11px] text-paper font-medium px-2.5 py-1 rounded-full bg-amber hover:bg-amber-deep transition-colors whitespace-nowrap flex-shrink-0"
                  data-testid="push-upgrade-cta"
                >
                  {t('btn_upgrade')}
                </Link>
              ) : push.enabled ? (
                <button
                  onClick={push.unsubscribe}
                  disabled={push.busy}
                  className="tap-44 text-[11px] text-ink-soft font-medium px-2 py-1 rounded-full border border-sm-border hover:bg-cream-soft transition-colors"
                  data-testid="push-disable"
                >
                  {t('push_disable')}
                </button>
              ) : (
                <button
                  onClick={push.subscribe}
                  disabled={push.busy}
                  className="tap-44 text-[11px] text-paper font-medium px-2.5 py-1 rounded-full bg-amber hover:bg-amber-deep transition-colors"
                  data-testid="push-enable"
                >
                  {t('push_enable')}
                </button>
              )}
            </div>
          )}
          <div className="max-h-[max(9rem,min(24rem,calc(100dvh-12rem)))] overflow-y-auto overscroll-contain">
            {error && <div className="px-4"><LoadError compact error={error} onRetry={() => refresh()} title={t('notif_load_failed')} /></div>}
            {notifications.length === 0 ? loaded && !error && (
              <p className="text-center py-6 text-ink-muted text-sm">{t('notif_none')}</p>
            ) : notifications.map(n => (
              <button
                key={n.id}
                type="button"
                data-testid="notif-row"
                onClick={() => {
                  if (!n.is_read) markOneRead(n.id);
                  setNotifOpen(false);
                  navigate(n.link_to || '/dashboard');
                }}
                className={`block w-full text-left px-4 py-3 border-b border-sm-border cursor-pointer hover:bg-cream-soft transition-colors
                  ${!n.is_read ? 'bg-teal/5' : ''}`}
              >
                <p className={`text-sm ${!n.is_read ? 'font-semibold text-ink' : 'text-ink-soft'}`}>{n.title}</p>
                <p className="text-xs text-ink-muted mt-0.5">{n.body}</p>
                <time className="block text-xs text-ink-muted mt-0.5 tabular-nums" dateTime={n.created_at}>{fmtDateTime(n.created_at)}</time>
              </button>
            ))}
            {total > notifications.length && notifications.length < 500 && (
              <button type="button" disabled={busy} onClick={() => once(loadOlder)} data-testid="notif-older"
                      className="w-full min-h-[44px] text-sm font-semibold text-teal hover:bg-cream-soft disabled:opacity-60">
                {t('notif_older')}
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
