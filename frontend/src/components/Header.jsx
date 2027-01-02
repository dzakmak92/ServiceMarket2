import React, { useState, useEffect, useRef } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { useLang } from '../contexts/LangContext';
import OfflineQueueBadge from './OfflineQueueBadge';
import NotificationBell from './NotificationBell';
import useEscapeKey from '../hooks/useEscapeKey';
import useRunningTimer from '../hooks/useRunningTimer';
import { elapsedLabel } from './pro/JobTimer';
import { OWNER, isOwner } from './shell/navItems';
import { count as queuedCount } from '../offline/queue';
import { areaOf, isBusinessOwner, isOfficeWork, isOwnWork, isStaff } from '../utils/staff';
import {
  ChevronDown, Hammer, HardHat, LogOut, Settings, LayoutDashboard, MessageSquare, Globe, Check,
} from 'lucide-react';

export const LANGUAGES = [
  { code: 'en', label: 'EN', name: 'English' },
  { code: 'de', label: 'DE', name: 'Deutsch' },
  { code: 'tr', label: 'TR', name: 'Türkçe' },
  { code: 'es', label: 'ES', name: 'Español' },
];

export default function Header() {
  const { user, logout } = useAuth();
  const { t, lang, changeLang } = useLang();
  const navigate = useNavigate();
  const location = useLocation();
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const [langSubOpen, setLangSubOpen] = useState(false);

  const userMenuRef = useRef(null);
  const moreMenuRef = useRef(null);
  const [moreOpen, setMoreOpen] = useState(false);
  const [hasToolkit, setHasToolkit] = useState(false);
  const [hasTaxToolkit, setHasTaxToolkit] = useState(false);
  const [hasPmToolkit, setHasPmToolkit] = useState(false);
  const area = areaOf(user);
  const office = isOfficeWork(user);
  const boss = isBusinessOwner(user);
  const staff = isStaff(user);

  // Fetch pro_profile when a tradesperson signs in so we can show toolkit pages in nav.
  useEffect(() => {
    if (!office) {
      setHasToolkit(false); setHasTaxToolkit(false); setHasPmToolkit(false); return;
    }
    let cancelled = false;
    import('../api/client').then(({ default: api }) => {
      api.get('/api/profile/pro')
        .then((r) => {
          if (cancelled) return;
          setHasToolkit(!!r.data?.has_invoice_toolkit);
          setHasTaxToolkit(!!r.data?.has_tax_toolkit);
          setHasPmToolkit(!!r.data?.has_pm_toolkit);
        })
        .catch(() => { /* noop */ });
    });
    return () => { cancelled = true; };
  }, [user?.id, office]);

  // Close pop-overs on outside click
  useEffect(() => {
    const handleClick = (e) => {
      if (userMenuRef.current && !userMenuRef.current.contains(e.target)) {
        setUserMenuOpen(false);
        setLangSubOpen(false);
      }
      if (moreMenuRef.current && !moreMenuRef.current.contains(e.target)) setMoreOpen(false);
    };
    document.addEventListener('mousedown', handleClick);
    return () => document.removeEventListener('mousedown', handleClick);
  }, []);

  useEscapeKey(userMenuOpen, () => { setUserMenuOpen(false); setLangSubOpen(false); }, { lock: false });
  useEscapeKey(moreOpen, () => setMoreOpen(false), { lock: false });

  /* The clock of the job being worked on: a forgotten one ran on unseen. */
  const { running, now } = useRunningTimer(office);

  const handleLogout = async () => {
    // Unsent offline entries stay on this device for this account and go out
    // when it signs in again; say so before the pro signs out.
    const waiting = await queuedCount(user?.id);
    if (waiting > 0 && !window.confirm(t('offline_logout_confirm', { n: waiting }))) return;
    await logout();
    navigate('/auth');
  };

  const isActive = (path) => location.pathname === path;

  // Desktop-only horizontal nav. Less-used pro links (My Quotes, My Invoices,
  // Billing) are collapsed under a "More" dropdown in DesktopHeaderMore.jsx so
  // the bar doesn't keep growing as we ship more toolkits.
  const navLinks = office
    ? [
        { to: '/', label: t('nav_home') },
        ...(boss ? [{ to: '/tools', label: t('nav_tools') }, { to: '/dashboard', label: t('nav_dashboard') }] : []),
        ...(hasPmToolkit ? [{ to: '/projects', label: t('nav_projects') }] : []),
        ...(staff ? [{ to: '/meine-arbeit', label: t('b5st_my_work') }] : []),
      ]
    : (staff ? [{ to: '/meine-arbeit', label: t('b5st_my_work') }] : []);

  // Customers, Quotes, lead capture, Recurring, the Estimator and the
  // Schedule are routed, working pages that appeared only in MobileNav —
  // which is `md:hidden`. On a laptop they were reachable only by typing the
  // URL, which for six of the product's core screens is the same as not
  // shipping them.
  const moreLinks = office
    ? [
        { to: '/anfragen', label: t('side_requests') },
        { to: '/leads/new', label: t('nav_capture_lead') },
        { to: '/customers', label: t('nav_customers') },
        { to: '/quotes', label: t('nav_quotes') },
        { to: '/estimate', label: t('nav_estimate') },
        ...(hasToolkit ? [{ to: '/my-invoices', label: t('nav_my_invoices') }] : []),
        ...(hasToolkit ? [{ to: '/overdue', label: t('nav_overdue') }] : []),
        ...(boss && hasTaxToolkit ? [{ to: '/tax', label: t('nav_tax') }] : []),
        { to: '/recurring', label: t('nav_recurring') },
        { to: '/schedule', label: t('nav_schedule') },
        // /pro-calendar is the marketplace booking calendar. Every endpoint
        // it calls — /api/bookings, /api/availability — belongs to a router
        // that is not mounted, so the page loads and does nothing. Unlinked
        // rather than deleted: the route still exists, and the scheduling it
        // was meant to do is now /schedule.
        ...(boss ? [{ to: '/billing', label: t('nav_billing') }] : []),
      ]
    : [];
  /* The platform owner's pages were only in the desktop sidebar. */
  if (isOwner(user)) OWNER.forEach((o) => moreLinks.push({ to: o.to, label: t(o.label) }));

  const currentLang = LANGUAGES.find((l) => l.code === lang) || LANGUAGES[0];

  return (
    <header className="sticky top-0 z-50 w-full backdrop-blur-xl bg-cream/90 border-b border-sm-border transition-all duration-300">
      <div className="page-container">
        <div className="flex h-16 items-center justify-between gap-2">
          {/* Logo + brand — visible on BOTH mobile and desktop.
              Allowed to shrink: with `flex-shrink-0` and a nowrap wordmark it
              held its full width at 200% text and pushed the bell and avatar
              129 px off the right of the screen, which made every page in the
              app scroll sideways. The mark never shrinks; the word does. */}
          <Link to="/" className="tap-44 flex items-center gap-2 min-w-0" data-testid="logo">
            <div className="w-8 h-8 flex-none bg-teal rounded-[14px] flex items-center justify-center">
              <Hammer size={16} className="text-paper" strokeWidth={1.5} />
            </div>
            <span className={`font-headings font-bold text-base sm:text-lg text-ink truncate ${running ? 'max-sm:hidden' : ''}`}>
              Service<span className="text-teal">Market</span>
            </span>
          </Link>

          {/* Desktop inline nav (≥ md) */}
          <nav className="hidden md:flex items-center gap-1 flex-1 justify-center" data-testid="desktop-nav">
            {navLinks.map((link) => (
              <Link
                key={link.to}
                to={link.to}
                className={`px-3 py-2 rounded-full text-sm font-medium transition-colors
                  ${isActive(link.to) ? 'bg-teal/10 text-teal' : 'text-ink-soft hover:text-ink hover:bg-cream-deep'}`}
              >
                {link.label}
              </Link>
            ))}
            {moreLinks.length > 0 && (
              <div className="relative" ref={moreMenuRef}>
                <button
                  onClick={() => setMoreOpen(!moreOpen)}
                  className={`flex items-center gap-1 px-3 py-2 rounded-full text-sm font-medium transition-colors
                    ${moreLinks.some((l) => isActive(l.to)) ? 'bg-teal/10 text-teal' : 'text-ink-soft hover:text-ink hover:bg-cream-deep'}`}
                  data-testid="desktop-nav-more"
                  aria-haspopup="menu"
                  aria-expanded={moreOpen}
                >
                  {t('nav_more')} <ChevronDown size={12} className={`transition-transform ${moreOpen ? 'rotate-180' : ''}`} />
                </button>
                {moreOpen && (
                  <div className="absolute right-0 top-full mt-1 min-w-[160px] max-h-[calc(100dvh-72px)] overflow-y-auto overscroll-contain bg-paper border border-sm-border rounded-[12px] shadow-lg py-1.5 z-50" data-testid="desktop-more-menu">
                    {moreLinks.map((l) => (
                      <Link
                        key={l.to}
                        to={l.to}
                        onClick={() => setMoreOpen(false)}
                        className={`flex items-center min-h-[40px] px-3 py-2 text-sm transition-colors
                          ${isActive(l.to) ? 'bg-teal/10 text-teal' : 'text-ink-soft hover:bg-cream-deep'}`}
                        data-testid={`desktop-more-link-${l.to.replace(/\//g, '')}`}
                      >
                        {l.label}
                      </Link>
                    ))}
                  </div>
                )}
              </div>
            )}
          </nav>

          {/* Right side: bell + avatar only.
              These are icons and they do not shrink — squeezing this block
              only made its contents spill out of it. What gives instead is
              the wordmark on the left, which is text and can truncate. Before
              either change, this row pushed 129 px past the viewport at 200%
              text and every screen in the app scrolled sideways. */}
          <div className="flex items-center gap-1.5 flex-none">
            {user && (
              <>
                {running && (
                  <Link to={`/projects/${running.job_id}`} data-testid="header-timer"
                        aria-label={t('home_timer_aria', { job: running.job_title || running.job_number || '' })}
                        className="inline-flex items-center gap-2 h-11 px-3 rounded-full bg-amber text-on-amber min-w-0 max-w-[240px]">
                    <span className="w-2 h-2 rounded-full bg-current shrink-0 animate-pulse motion-reduce:animate-none" aria-hidden="true" />
                    <b className="text-[14px] tabular-nums shrink-0">{elapsedLabel(running.started_at, now)}</b>
                    <span className="text-[13px] font-semibold truncate hidden sm:inline">{running.job_title || running.job_number || ''}</span>
                  </Link>
                )}
                {/* "Meine Arbeit" shows them itself, larger (MyWorkShell). */}
                {!isOwnWork(location.pathname) && <OfflineQueueBadge userId={user.id} t={t} />}
                {area !== 'worker' && <NotificationBell user={user} />}

                {/* User menu (avatar) — language now lives inside this dropdown */}
                <div className="relative flex-none" ref={userMenuRef}>
                  <button
                    onClick={() => { setUserMenuOpen(!userMenuOpen); setLangSubOpen(false); }}
                    className="tap-44 flex items-center gap-2 pl-1 pr-2 py-1 rounded-full border border-sm-border bg-paper hover:bg-cream-soft transition-colors flex-none"
                    data-testid="user-menu-button"
                    aria-label={t('ui_user_menu')}
                  >
                    <div className="w-7 h-7 flex-none bg-teal/10 rounded-full flex items-center justify-center">
                      <span className="text-teal text-xs font-bold">{user.name?.[0]?.toUpperCase()}</span>
                    </div>
                    <ChevronDown size={12} className="text-ink-muted flex-none" />
                  </button>
                  {userMenuOpen && (
                    <div className="absolute right-0 mt-2 w-56 max-h-[calc(100dvh-72px)] overflow-y-auto overscroll-contain bg-paper border border-sm-border rounded-[14px] shadow-lg animate-fade-in" data-testid="user-dropdown">
                      {/* Identity row */}
                      <div className="px-4 py-3 border-b border-sm-border">
                        <p className="text-sm font-bold text-ink truncate">{user.name}</p>
                        <p className="text-[12px] text-ink-muted truncate">{user.email}</p>
                        <span className="inline-block mt-1 text-[12px] leading-[16px] font-semibold uppercase tracking-wider bg-cream-deep text-ink-soft px-2 py-0.5 rounded-full">
                          {staff ? t(`b5st_role_${area}`) : t(user.role === 'admin' ? 'side_owner' : 'acct_business')}
                        </span>
                      </div>

                      {(user.role === 'admin' || user.is_admin) && (
                        <Link to="/admin" onClick={() => setUserMenuOpen(false)} className="flex items-center gap-2 px-4 py-2.5 min-h-[44px] text-sm text-ink hover:bg-cream-soft">
                          <LayoutDashboard size={14} /> {t('header_admin_panel')}
                        </Link>
                      )}
                      {staff && (
                        <Link to="/meine-arbeit" onClick={() => setUserMenuOpen(false)} className="flex items-center gap-2 px-4 py-2.5 min-h-[44px] text-sm text-ink hover:bg-cream-soft" data-testid="user-menu-my-work">
                          <HardHat size={14} /> {t('b5st_my_work')}
                        </Link>
                      )}
                      <Link to={staff ? '/mein-konto' : '/settings'} onClick={() => setUserMenuOpen(false)} className="flex items-center gap-2 px-4 py-2.5 min-h-[44px] text-sm text-ink hover:bg-cream-soft" data-testid="user-menu-settings">
                        <Settings size={14} /> {t(staff ? 'b5st_account' : 'nav_settings')}
                      </Link>
                      {!staff && <Link to="/feedback" onClick={() => setUserMenuOpen(false)} className="flex items-center gap-2 px-4 py-2.5 min-h-[44px] text-sm text-ink hover:bg-cream-soft" data-testid="user-menu-feedback">
                        <MessageSquare size={14} /> {t('nav_feedback') || 'Feedback & support'}
                      </Link>}

                      {/* Language submenu */}
                      <button
                        onClick={() => setLangSubOpen((o) => !o)}
                        className="flex items-center justify-between w-full px-4 py-2.5 min-h-[44px] text-sm text-ink hover:bg-cream-soft transition-colors"
                        data-testid="user-menu-language"
                      >
                        <span className="flex items-center gap-2">
                          <Globe size={14} /> {t('lang_label') || 'Language'}
                        </span>
                        <span className="flex items-center gap-1 text-xs text-ink-muted">
                          {currentLang.label}
                          <ChevronDown size={12} className={`transition-transform ${langSubOpen ? 'rotate-180' : ''}`} />
                        </span>
                      </button>
                      {langSubOpen && (
                        <div className="bg-cream-soft border-t border-sm-border" data-testid="user-menu-language-submenu">
                          {LANGUAGES.map((l) => (
                            <button
                              key={l.code}
                              onClick={() => { changeLang(l.code); setLangSubOpen(false); setUserMenuOpen(false); }}
                              className={`flex items-center justify-between w-full px-6 py-2 min-h-[44px] text-sm transition-colors hover:bg-paper
                                ${lang === l.code ? 'text-teal font-semibold' : 'text-ink'}`}
                              data-testid={`lang-${l.code}`}
                            >
                              <span>{l.name}</span>
                              {lang === l.code && <Check size={12} />}
                            </button>
                          ))}
                        </div>
                      )}

                      <div className="border-t border-sm-border" />
                      <button onClick={handleLogout} className="flex items-center gap-2 w-full text-left px-4 py-2.5 min-h-[44px] text-sm text-red-warn hover:bg-red-50 transition-colors" data-testid="sign-out-btn">
                        <LogOut size={14} /> {t('nav_sign_out')}
                      </button>
                    </div>
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    </header>
  );
}
