import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  AppWindow, BarChart3, ChevronRight, CreditCard, Globe, Hammer, LayoutGrid, Lock, LogOut, MessageSquare,
  MoreHorizontal, Percent, Plus, Settings,
} from 'lucide-react';
import api from '../../api/client';
import { useAuth } from '../../contexts/AuthContext';
import { useLang } from '../../contexts/LangContext';
import useEscapeKey from '../../hooks/useEscapeKey';
import { count as queuedCount } from '../../offline/queue';
import { APP_VERSION } from '../../utils/build';
import { LANGUAGES } from '../Header';
import { MAIN, OWNER, STAFF_NAV, isOwner } from './navItems';
import { isBusinessOwner, isOfficeWork, isStaff } from '../../utils/staff';
import { LEADS_EVENT } from '../../pages/pro/anfragen/anfragenLogic';

/* Counts come from /api/jobs/counts (one query for every tile on the home
   screen) and the overdue list; refreshed on navigation, at most every 30 s. */
const REFRESH_MS = 30 * 1000;

const initials = (s) => (s || '').split(/\s+/).filter(Boolean).slice(0, 2)
  .map((w) => w[0]).join('').toUpperCase() || '·';

const typing = (el) => !!el && (el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName));

export default function AppSidebar() {
  const { user, logout } = useAuth();
  const { t, lang, changeLang } = useLang();
  const location = useLocation();
  const navigate = useNavigate();
  const owner = isOwner(user);
  /* `pro`: whoever does the office work, the owner or office staff. The
     settings, plan and evaluations are the owner's alone. */
  const pro = isOfficeWork(user);
  const boss = isBusinessOwner(user);
  const staff = isStaff(user);

  const [profile, setProfile] = useState(null);
  const [counts, setCounts] = useState({});
  const [moreOpen, setMoreOpen] = useState(false);
  const lastLoad = useRef(0);
  const footRef = useRef(null);

  useEffect(() => {
    if (!pro) return undefined;
    let cancelled = false;
    api.get('/api/profile/pro').then((r) => { if (!cancelled) setProfile(r.data || null); }).catch(() => {});
    return () => { cancelled = true; };
  }, [pro, user?.id]);

  const loadCounts = useCallback(async () => {
    if (!pro) return;
    lastLoad.current = Date.now();
    const [c, o, l] = await Promise.all([
      api.get('/api/jobs/counts').catch(() => null),
      api.get('/api/invoices/overdue').catch(() => null),
      api.get('/api/jobs/leads/counts').catch(() => null),
    ]);
    setCounts({ ...(c?.data || {}), overdue: (o?.data?.invoices || []).length,
                anfragen_new: Number(l?.data?.new || 0) });
  }, [pro]);

  /* An enquiry opened, declined or merged in the inbox: the badge counts
     again at once rather than on the next navigation 30 s later. */
  useEffect(() => {
    const on = () => { loadCounts(); };
    window.addEventListener(LEADS_EVENT, on);
    return () => window.removeEventListener(LEADS_EVENT, on);
  }, [loadCounts]);

  useEffect(() => {
    if (Date.now() - lastLoad.current >= REFRESH_MS) loadCounts();
  }, [location.pathname, loadCounts]);

  useEffect(() => { setMoreOpen(false); }, [location.pathname]);
  useEscapeKey(moreOpen, () => setMoreOpen(false), { lock: false });
  useEffect(() => {
    if (!moreOpen) return undefined;
    const close = (e) => { if (footRef.current && !footRef.current.contains(e.target)) setMoreOpen(false); };
    document.addEventListener('mousedown', close);
    return () => document.removeEventListener('mousedown', close);
  }, [moreOpen]);

  /* "N" opens a new enquiry from anywhere, as the key on the button says. */
  useEffect(() => {
    if (!pro) return undefined;
    const onKey = (e) => {
      if (e.key !== 'n' && e.key !== 'N') return;
      if (e.metaKey || e.ctrlKey || e.altKey || typing(e.target) || typing(document.activeElement)) return;
      if (document.querySelector('[role="dialog"]')) return;
      e.preventDefault();
      navigate('/leads/new');
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [pro, navigate]);

  const handleLogout = async () => {
    const waiting = await queuedCount(user?.id);
    if (waiting > 0 && !window.confirm(t('offline_logout_confirm', { n: waiting }))) return;
    await logout();
    navigate('/auth');
  };

  const { pathname, search } = location;
  const bizName = profile?.business_name || user?.staff?.business_name || user?.name || '';
  const person = (staff ? '' : profile?.contact_person) || user?.name || '';

  const link = (item) => {
    const Icon = item.icon;
    const on = item.match(pathname, search);
    const n = item.badge ? Number(counts[item.badge] || 0) : 0;
    return (
      <Link key={item.key} to={item.to} className={on ? 'on' : undefined}
            aria-current={on ? 'page' : undefined} data-testid={`side-${item.key}`}>
        <Icon size={20} strokeWidth={1.75} />
        {t(item.label)}
        {n > 0 && (
          <span className={`cnt ${item.act ? 'act' : ''} ${item.bad ? 'bad' : ''}`}
                title={item.bad ? t('side_n_overdue', { n }) : t(item.badgeTitle || 'side_n_open', { n })}>
            {n > 99 ? '99+' : n}
          </span>
        )}
      </Link>
    );
  };

  return (
    <aside className="sms-side" data-testid="app-sidebar">
      <Link to="/" className="sms-brand" aria-label="ServiceMarket">
        <span className="mk"><Hammer size={18} strokeWidth={1.75} /></span>
        <span className="min-w-0">
          <b>ServiceMarket</b>
          {bizName && <small>{bizName}</small>}
        </span>
      </Link>

      {(pro || staff) && (
        <div className="sms-biz" data-testid="side-business">
          <div className="bz">
            <span className="bav" aria-hidden="true">{initials(bizName)}</span>
            <span className="bn">
              <b>{bizName}</b>
              {person && person !== bizName && <small>{person}</small>}
            </span>
          </div>
          <Link to={staff ? '/mein-konto' : '/settings'}
                className={`bset ${pathname.startsWith(staff ? '/mein-konto' : '/settings') ? 'on' : ''}`}
                data-testid={staff ? 'side-account' : 'side-settings'}>
            <Settings size={16} strokeWidth={1.75} />{t(staff ? 'b5st_account' : 'side_settings')}
            <ChevronRight size={14} className="chv" />
          </Link>
        </div>
      )}

      {pro && (
        <Link to="/leads/new" className="sms-new" title={t('side_capture_hint')} data-testid="side-capture">
          <Plus size={18} strokeWidth={2} />{t('side_capture')}
          <kbd className="sms-kbd">N</kbd>
        </Link>
      )}

      {pro && <nav className="sms-nav" aria-label={t('side_menu')}>{MAIN.map(link)}</nav>}
      {staff && <nav className="sms-nav" aria-label={t('b5st_my_work')}>{STAFF_NAV.map(link)}</nav>}

      {owner && (
        <>
          <div className="sms-own" title={t('side_owner_title')} data-testid="side-owner">
            <Lock size={13} strokeWidth={2} />{t('side_owner')}<span>{t('side_owner_only')}</span>
          </div>
          <nav className="sms-nav own" aria-label={t('side_owner_menu')}>{OWNER.map(link)}</nav>
        </>
      )}

      <div className="sms-foot" ref={footRef}>
        {moreOpen && (
          <div className="sms-pop" role="menu" data-testid="side-more-menu">
            {boss && (
              <>
                <Link to="/tools" role="menuitem"><LayoutGrid size={16} />{t('side_tools')}</Link>
                <Link to="/dashboard" role="menuitem"><BarChart3 size={16} />{t('side_reports')}</Link>
                <Link to="/tax" role="menuitem"><Percent size={16} />{t('side_tax')}</Link>
                <Link to="/billing" role="menuitem"><CreditCard size={16} />{t('side_plan')}</Link>
                <Link to="/settings/anfragen-rechner" role="menuitem" data-testid="side-rechner"><AppWindow size={16} />{t('side_rechner')}</Link>
              </>
            )}
            {!staff && <Link to="/feedback" role="menuitem"><MessageSquare size={16} />{t('side_feedback')}</Link>}
            {!pro && !staff && <Link to="/settings" role="menuitem"><Settings size={16} />{t('side_settings')}</Link>}
            {!staff && <hr />}
            <div className="flex items-center gap-[10px] px-[10px] h-[28px] text-[13.5px] text-[color:var(--d-ink)]">
              <Globe size={16} className="text-[color:var(--d-ink-2)]" />{t('side_language')}
            </div>
            <div className="langs">
              {LANGUAGES.map((l) => (
                <button key={l.code} type="button" className={lang === l.code ? 'on' : undefined}
                        aria-pressed={lang === l.code} title={l.name}
                        onClick={() => changeLang(l.code)} data-testid={`side-lang-${l.code}`}>
                  {l.label}
                </button>
              ))}
            </div>
            <hr />
            <button type="button" role="menuitem" className="out" onClick={handleLogout} data-testid="side-sign-out">
              <LogOut size={16} />{t('side_sign_out')}
            </button>
            <p className="sms-ver">{APP_VERSION}</p>
          </div>
        )}
        <button type="button" onClick={() => setMoreOpen((o) => !o)} aria-haspopup="menu"
                aria-expanded={moreOpen} data-testid="side-more">
          <MoreHorizontal size={18} />{t('side_more')}
          {user?.name && <span className="ml-auto truncate max-w-[110px] text-[12px]">{user.name}</span>}
        </button>
      </div>
    </aside>
  );
}
