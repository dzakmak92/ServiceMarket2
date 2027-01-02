import { useEffect, useRef, useState, useCallback } from 'react';
import api from '../api/client';
import { toast } from 'sonner';
import { useNavigate } from 'react-router-dom';
import { useLang } from '../contexts/LangContext';
import { showError } from '../utils/showError';

const PAGE = 50;

/**
 * Real-time notification hook.
 *
 * Polls /api/notifications every 90 seconds (and whenever the bell opens). On
 * any new unread notification, fire a browser desktop Notification (when
 * permission is granted AND the tab is hidden) and an in-app toast.
 */
export function useNotifications(user) {
  const { t } = useLang();
  const go = useRef();
  const navigate = useNavigate();
  go.current = { t, navigate };
  const [notifications, setNotifications] = useState([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState(null);
  const [loaded, setLoaded] = useState(false);
  const limit = useRef(PAGE);
  const [unreadCount, setUnreadCount] = useState(0);
  const [permission, setPermission] = useState(
    typeof window !== 'undefined' && 'Notification' in window
      ? Notification.permission
      : 'default'
  );
  const seenIds = useRef(new Set());
  // The first load only records what is there; toasting a backlog on every
  // page load would be noise. A ref, not seenIds.size, so an empty first
  // list still counts as loaded.
  const loadedOnce = useRef(false);

  const requestPermission = async () => {
    if (!('Notification' in window)) return 'denied';
    const p = await Notification.requestPermission();
    setPermission(p);
    return p;
  };

  const showDesktopNotification = useCallback(
    (n) => {
      if (permission !== 'granted' || !('Notification' in window)) return;
      if (document.visibilityState === 'visible') return;
      try {
        const note = new Notification(n.title || 'ServiceMarket', {
          body: n.body || '',
          tag: n.id,
          icon: '/favicon.ico',
        });
        note.onclick = () => {
          window.focus();
          if (n.link_to) window.location.href = n.link_to;
        };
      } catch {
        /* iOS Safari may throw; ignore */
      }
    },
    [permission]
  );

  const ingest = useCallback(
    (list, { firstLoad = false, unread } = {}) => {
      setNotifications(list);
      setUnreadCount(unread ?? list.filter((x) => !x.is_read).length);

      if (firstLoad) {
        list.forEach((n) => seenIds.current.add(n.id));
        return;
      }
      list.forEach((n) => {
        if (!seenIds.current.has(n.id) && !n.is_read) {
          showDesktopNotification(n);
          // In-app toast pop-up — visible regardless of tab focus (iter45)
          try {
            const isImportant = ['support_resolved', 'support_closed', 'fee_cancelled', 'fee_adjusted', 'pay_link_shared'].includes(n.kind);
            const toastFn = isImportant ? toast.success : toast;
            toastFn(n.title || go.current.t('nav_notifications'), {
              description: (n.body || '').slice(0, 240),
              duration: isImportant ? 6500 : 4500,
              action: n.link_to ? { label: go.current.t('notif_open'), onClick: () => go.current.navigate(n.link_to) } : undefined,
            });
          } catch {
            /* sonner not mounted yet */
          }
        }
        seenIds.current.add(n.id);
      });
    },
    [showDesktopNotification]
  );

  /* `quiet`: older entries asked for with "Ältere anzeigen" are not news. */
  const refresh = useCallback(async ({ quiet = false } = {}) => {
    if (!user) return;
    try {
      const { data } = await api.get('/api/notifications', { params: { limit: limit.current } });
      ingest(data.notifications || [], { firstLoad: quiet || !loadedOnce.current, unread: data.unread });
      setTotal(data.total ?? (data.notifications || []).length);
      setError(null);
      setLoaded(true);
      loadedOnce.current = true;
    } catch (e) {
      setError(e);               // said in the panel, not as a toast every 90 s
    }
  }, [user, ingest]);

  const loadOlder = useCallback(() => {
    limit.current = Math.min(limit.current + PAGE, 500);
    return refresh({ quiet: true });
  }, [refresh]);

  useEffect(() => {
    if (!user) return;
    // 1) initial fetch + slow polling fallback (every 90s)
    refresh();
    const timer = setInterval(refresh, 90_000);

    // No stream: /api/notifications is served by a serverless function,
    // which cannot hold a connection open. The poll above is the channel.

    return () => clearInterval(timer);
  }, [user, refresh]);

  const markOneRead = async (id) => {
    try {
      await api.patch(`/api/notifications/${id}/read`);
      setNotifications((prev) =>
        prev.map((x) => (x.id === id ? { ...x, is_read: true } : x))
      );
      setUnreadCount((c) => Math.max(0, c - 1));
    } catch {
      /* it stays unread and the page it points to opens all the same */
    }
  };

  const markAllRead = async () => {
    try {
      await api.patch('/api/notifications/read-all');
      setUnreadCount(0);
      setNotifications((n) => n.map((x) => ({ ...x, is_read: true })));
    } catch (e) {
      showError(e, t('generic_error'));
    }
  };

  const clearAll = async () => {
    try {
      await api.delete('/api/notifications');
      setNotifications([]);
      setTotal(0);
      limit.current = PAGE;
      setUnreadCount(0);
      seenIds.current = new Set();
      loadedOnce.current = true;
    } catch (e) {
      showError(e, t('generic_error'));
    }
  };

  return {
    notifications,
    unreadCount,
    permission,
    requestPermission,
    refresh,
    total,
    error,
    loaded,
    loadOlder,
    markOneRead,
    markAllRead,
    clearAll,
  };
}
