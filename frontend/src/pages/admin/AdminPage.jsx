import React, { useState, useEffect, useCallback, useRef } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useLang } from '../../contexts/LangContext';
import { useAuth } from '../../contexts/AuthContext';
import api from '../../api/client';
import {
  Activity, ShieldCheck, Building2, BookOpen, Send, EyeOff, MessageSquare,
  Bell, Lock, Settings, Target, X, CreditCard, KeyRound, Bug, ScrollText, Wrench,
} from 'lucide-react';
import { useWide } from '../pro/arbeit/ui';
import { Loading } from './ui';
import { sectionFromTab, notifSection, ADMIN_NOTIF_KINDS, DEFAULT_SECTION } from './sections';
import { adminGate } from './security';
import { setupCount } from './setupView';
import './admin.css';

import AdminOverview from './tabs/AdminOverview';
import AdminUsers from './tabs/AdminUsers';
import AdminTrades from './tabs/AdminTrades';
import AdminFeedback from './tabs/AdminFeedback';
import AdminPrivacyRequests from './tabs/AdminPrivacyRequests';
import AdminPakete from './tabs/AdminPakete';
import AdminOutreach from './tabs/AdminOutreach';
import AdminPlans from './tabs/AdminPlans';
import AdminErrors from './tabs/AdminErrors';
import AdminSecurity, { MfaStepUp, MfaStatusError } from './tabs/AdminSecurity';
import AdminProtokoll from './tabs/AdminProtokoll';
import AdminSetup from './tabs/AdminSetup';

/* Admin-Einstellungen, in the "Baustelle mit Akte" design (screens 24–24d):
   inside the app shell, a section menu on the left and one section at a
   time on the right. `?tab=` still names the section, so the bell's
   /admin?tab=privacy and old bookmarks keep working (sections.js).

   Sections and where the former tabs went:
   - Übersicht (overview): the old overview's figures, chart and activity,
     plus the approvals banner and the newest businesses.
   - Gewerke & Freigaben (trades): trade-change requests with the
     Gewerbeschein, the document checks (the former "verifications" tab)
     and the per-business calculator switches.
   - Betriebe (users), Datenschutz (privacy), Rückmeldungen (feedback).
   - Fehler (errors): the platform's own error log, grouped (W2-ERRORS).
   - Pakete & Preise, Outreach-Regeln: read from the owner catalogue
     (/api/owner/catalog); prices are edited in Mein Katalog.
   The design's "Plattform" and "Team-Zugänge" have nothing behind them in
   the API, so they are not shown.

   Billing, payouts, invoicing, toolkits and pay-now stay hidden until there
   is a billing rail behind them: the API mounts none of /api/admin/billing*,
   /payouts, /toolkits or /paynow, so each tab opened on a 404. Heatmap,
   projects, support and insights stay hidden because what they showed
   belongs to the marketplace the migration removed (directory map and
   claims, homeowner job listings, disputes with contact fees, an LLM summary
   of reviews). Their components stay in tabs/ for when that changes. */

const NAV = [
  { key: 'overview', icon: Activity, label: 'rsa_nav_overview' },
  { key: 'trades', icon: ShieldCheck, label: 'rsa_nav_trades', badge: 'approvals' },
  { key: 'users', icon: Building2, label: 'rsa_nav_users' },
  { key: 'plans', icon: CreditCard, label: 'w1t_adm_nav', badge: 'plans' },
  { key: 'pakete', icon: BookOpen, label: 'rsa_nav_pakete' },
  { key: 'outreach', icon: Send, label: 'rsa_nav_outreach' },
  { key: 'privacy', icon: EyeOff, label: 'rsa_nav_privacy', badge: 'privacy' },
  { key: 'feedback', icon: MessageSquare, label: 'rsa_nav_feedback', badge: 'feedback' },
  { key: 'errors', icon: Bug, label: 'w2e_nav', badge: 'errors' },
  /* W3-ADMINSEC: the admin's own two-factor login, and the audit trail. */
  { key: 'security', icon: KeyRound, label: 'w3a_nav_security', badge: 'security' },
  { key: 'protokoll', icon: ScrollText, label: 'w3a_nav_log' },
  /* B4-SETUP: missing settings and jobs that do not run. */
  { key: 'setup', icon: Wrench, label: 'b4s_nav', badge: 'setup' },
];

export default function AdminPage() {
  const { user } = useAuth();
  const { t } = useLang();
  const wide = useWide();
  const [params, setParams] = useSearchParams();
  /* Two-factor (W3-ADMINSEC): with ADMIN_MFA_REQUIRED and no set-up, every
     admin route answers "Zwei-Faktor einrichten", so only Sicherheit is
     shown; a session not confirmed with a code gets the code prompt. */
  const [mfa, setMfa] = useState(null);
  const gate = adminGate(mfa);
  const section = gate === 'setup' ? 'security' : sectionFromTab(params.get('tab'));
  const [notice, setNotice] = useState(null);
  const [bellOpen, setBellOpen] = useState(false);
  const [adminNotifs, setAdminNotifs] = useState([]);
  const [counts, setCounts] = useState({});
  const bellRef = useRef(null);
  const flashTimer = useRef(null);
  const pro = user?.role === 'tradesperson';

  const go = useCallback((key) => {
    setParams(key === DEFAULT_SECTION ? {} : { tab: key });
    setBellOpen(false);
  }, [setParams]);

  useEffect(() => {
    if (window.scrollY > 120) window.scrollTo({ top: 0 });
  }, [section]);

  /* Phones: the menu scrolls sideways, so the open section is brought into
     view (only sideways: scrollIntoView would move the page too). */
  const navRef = useRef(null);
  useEffect(() => {
    const nav = navRef.current;
    const on = nav?.querySelector('a.on');
    if (on && nav.scrollWidth > nav.clientWidth) nav.scrollLeft = on.offsetLeft - nav.offsetLeft - (nav.clientWidth - on.offsetWidth) / 2;
  }, [section, counts]);

  /* What waits for the owner, for the badges in the section menu. */
  const loadCounts = useCallback(async () => {
    const [tr, ve, pr, st, pl, er, su] = await Promise.all([
      api.get('/api/admin/trade-requests?status=pending').catch(() => null),
      api.get('/api/admin/verifications').catch(() => null),
      api.get('/api/privacy/admin/requests', { params: { status: 'pending' } }).catch(() => null),
      api.get('/api/admin/stats').catch(() => null),
      api.get('/api/admin/plan-requests', { params: { status: 'open' } }).catch(() => null),
      api.get('/api/admin/errors', { params: { state: 'open', limit: 1 } }).catch(() => null),
      api.get('/api/admin/setup').catch(() => null),
    ]);
    setCounts({
      approvals: (tr ? Number(tr.data?.pending || 0) : 0) + (ve ? (ve.data?.pros || []).length : 0),
      privacy: pr ? Number(pr.data?.pending || 0) : 0,
      privacyOverdue: pr ? Number(pr.data?.overdue || 0) : 0,
      feedback: st ? Number(st.data?.open_feedback || 0) : 0,
      plans: pl ? (pl.data?.requests || []).length : 0,
      errors: er ? Number(er.data?.counts?.open || 0) : 0,
      setup: su ? setupCount(su.data) : 0,
    });
  }, []);

  /* Admin-targeted notifications: feedback_routes writes kind
     'feedback_new', privacy_pg_routes 'privacy_request'. */
  const fetchAdminNotifs = useCallback(async () => {
    try {
      const { data } = await api.get('/api/notifications');
      setAdminNotifs((data.notifications || []).filter((n) => ADMIN_NOTIF_KINDS.includes(n.kind)));
    } catch { /* noop */ }
  }, []);

  /* A failed status load is not "no two-factor": it is kept as an error,
     the sections stay closed and the admin can try again. */
  const loadMfa = useCallback(async () => {
    try {
      const { data } = await api.get('/api/auth/mfa/status');
      setMfa(data);
      return data;
    } catch { setMfa({ error: true }); return null; }
  }, []);
  const retryMfa = useCallback(() => { setMfa(null); loadMfa(); }, [loadMfa]);

  useEffect(() => { fetchAdminNotifs(); loadCounts(); loadMfa(); }, [fetchAdminNotifs, loadCounts, loadMfa]);

  /* After a code or a set-up the admin routes answer again: reload all. */
  const mfaChanged = useCallback(async () => {
    await loadMfa();
    loadCounts();
  }, [loadMfa, loadCounts]);

  const unreadAdminCount = adminNotifs.filter((n) => !n.is_read).length;

  const handleBellNotifClick = async (notif) => {
    try { await api.patch(`/api/notifications/${notif.id}/read`); } catch { /* noop */ }
    setBellOpen(false);
    go(notifSection(notif));
    fetchAdminNotifs();
  };

  useEffect(() => {
    if (!bellOpen) return undefined;
    const handler = (e) => { if (bellRef.current && !bellRef.current.contains(e.target)) setBellOpen(false); };
    const esc = (e) => { if (e.key === 'Escape') setBellOpen(false); };
    document.addEventListener('mousedown', handler);
    document.addEventListener('keydown', esc);
    return () => { document.removeEventListener('mousedown', handler); document.removeEventListener('keydown', esc); };
  }, [bellOpen]);

  /* Every action in a section reports through flash; the badges follow. */
  const flash = useCallback((msg) => {
    setNotice(msg);
    if (flashTimer.current) clearTimeout(flashTimer.current);
    flashTimer.current = setTimeout(() => setNotice(null), 3500);
    loadCounts();
  }, [loadCounts]);

  useEffect(() => () => { if (flashTimer.current) clearTimeout(flashTimer.current); }, []);

  return (
    <div className="rsa" data-testid="admin-page">
      <div className="page-h">
        <div className="min-w-0">
          <p className="meta">
            {t('rsa_scope')} · <span className="own-line"><Lock size={14} />{t('rsa_owner_only')}</span>
          </p>
          <h1>{t('side_admin')}</h1>
        </div>
        <div className="ph-actions" ref={bellRef}>
          {!wide && (
            <Link to="/prospector" className="btn secondary" data-testid="admin-prospector-link">
              <Target size={16} />Prospector
            </Link>
          )}
          <button type="button" className="btn secondary" onClick={() => setBellOpen((o) => !o)}
                  aria-expanded={bellOpen} aria-haspopup="true" data-testid="admin-bell-btn"
                  aria-label={t('adm_notifications')}>
            <Bell size={16} />{wide && t('rsa_alerts')}
            {unreadAdminCount > 0 && (
              <span className="nbadge bad" data-testid="admin-bell-count">
                {unreadAdminCount > 9 ? '9+' : unreadAdminCount}
              </span>
            )}
          </button>
          {pro && (
            <Link to="/settings" className="btn secondary" data-testid="admin-own-business">
              <Settings size={16} />{t('rsa_own_business')}
            </Link>
          )}
          {bellOpen && (
            <div className="apop" data-testid="admin-bell-dropdown">
              <div className="acard-h">
                <h3>{t('adm_alerts')}</h3>
                <button type="button" className="btn quiet sm" onClick={() => setBellOpen(false)}
                        aria-label={t('btn_close')}><X size={14} /></button>
              </div>
              {adminNotifs.length === 0 ? (
                <p className="loadbox">{t('adm_no_alerts')}</p>
              ) : (
                <ul>
                  {adminNotifs.map((n) => (
                    <li key={n.id}>
                      <button type="button" onClick={() => handleBellNotifClick(n)}
                              className={!n.is_read ? 'unread' : undefined} data-testid={`admin-notif-${n.id}`}>
                        {!n.is_read && <span className="dot" aria-hidden="true" />}
                        <span className="min-w-0"><b className="truncate">{n.title}</b><small className="line-clamp-2">{n.body}</small></span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      </div>

      <div className="adm-set">
        <nav ref={navRef} className="setnav" aria-label={t('rsa_sections')} data-testid="admin-nav">
          {NAV.map((n) => {
            const Icon = n.icon;
            const on = section === n.key;
            const c = n.badge === 'security' ? (gate ? 1 : 0) : n.badge ? Number(counts[n.badge] || 0) : 0;
            return (
              <a key={n.key} href={n.key === DEFAULT_SECTION ? '/admin' : `/admin?tab=${n.key}`}
                 className={on ? 'on' : undefined} aria-current={on ? 'page' : undefined}
                 onClick={(e) => { e.preventDefault(); go(n.key); }} data-testid={`admin-tab-${n.key}`}>
                <Icon size={18} strokeWidth={1.75} />{t(n.label)}
                {c > 0 && (
                  <span className={`nbadge ${n.badge === 'privacy' && counts.privacyOverdue ? 'bad' : ''}`}
                        data-testid={`admin-tab-count-${n.key}`}>{c > 99 ? '99+' : c}</span>
                )}
              </a>
            );
          })}
        </nav>

        <div className="adm-panel" data-testid={`admin-section-${section}`}>
          {mfa === null ? <Loading /> : gate === 'error' ? <MfaStatusError onRetry={retryMfa} t={t} />
            : gate === 'step_up' ? <MfaStepUp onDone={mfaChanged} t={t} /> : (
          <>
          {section === 'overview' && <AdminOverview flash={flash} go={go} />}
          {section === 'trades' && <AdminTrades flash={flash} focusDocs={params.get('tab') === 'verifications'} />}
          {section === 'users' && <AdminUsers flash={flash} />}
          {section === 'plans' && <AdminPlans flash={flash} />}
          {section === 'pakete' && <AdminPakete />}
          {section === 'outreach' && <AdminOutreach go={go} />}
          {section === 'privacy' && <AdminPrivacyRequests flash={flash} />}
          {section === 'feedback' && <AdminFeedback flash={flash} />}
          {section === 'errors' && <AdminErrors flash={flash} />}
          {section === 'security' && <AdminSecurity status={mfa} reload={mfaChanged} flash={flash} />}
          {section === 'protokoll' && <AdminProtokoll />}
          {section === 'setup' && <AdminSetup go={go} />}
          </>
          )}
        </div>
      </div>

      {notice && (
        <div className="admin-toast" role="status" data-testid="admin-toast">{notice}</div>
      )}
    </div>
  );
}
