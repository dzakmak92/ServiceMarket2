import React, { useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import useEscapeKey from '../hooks/useEscapeKey';
import { useAuth } from '../contexts/AuthContext';
import { useLang } from '../contexts/LangContext';
import { STAGES } from '../utils/workflow';
import { isBusinessOwner, isOfficeWork } from '../utils/staff';
import { OWNER, isOwner } from './shell/navItems';
import { BarChart3, Calculator, CalendarDays, ClipboardList, CreditCard, FileText, HardHat, Home, Inbox, Layers,
  LayoutGrid, MoreHorizontal, Plus, Receipt, Repeat, Settings as SettingsIcon, Users, X } from 'lucide-react';
import AppVersion from './AppVersion';

/**
 * Mobile bottom nav — four anchors and a "More" sheet.
 *
 * Neither the bar nor the sheet repeats the home screen's stage tiles. Those
 * are the job's lifecycle: large, counted and colour-coded on Start. A second
 * smaller copy of them here is navigation competing with itself, and it gives
 * every destination two routes.
 *
 * The exclusion is computed from STAGES rather than maintained by hand. That
 * is the whole point — this list has drifted out of agreement with the tiles
 * twice already, and a derived rule cannot drift. Add or remove a tile and
 * the menu follows on its own.
 */
const STAGE_ROUTES = new Set(STAGES.map((s) => s.to).filter(Boolean));
const notAStage = (link) => !STAGE_ROUTES.has(link.to);

export default function MobileNav() {
  const { user } = useAuth();
  const { t } = useLang();
  const location = useLocation();
  const [moreOpen, setMoreOpen] = useState(false);

  // Close the More sheet whenever the route changes.
  useEffect(() => { setMoreOpen(false); }, [location.pathname]);

  /* Publish the bar's real height, so anything docked above it (the
     Folierung price bar) sits flush on it instead of guessing. */
  const navRef = useRef(null);
  useEffect(() => {
    const el = navRef.current;
    if (!el || typeof ResizeObserver === 'undefined') return undefined;
    const set = () => document.documentElement.style.setProperty('--tabbar-h', `${el.getBoundingClientRect().height}px`);
    set();
    const ro = new ResizeObserver(set);
    ro.observe(el);
    return () => { ro.disconnect(); document.documentElement.style.removeProperty('--tabbar-h'); };
  });
  /* Escape closes the sheet — it only closed on a backdrop tap. */
  useEscapeKey(moreOpen, () => setMoreOpen(false));

  if (!user) return null;
  const isActive = (path) => location.pathname === path;

  // What a tile cannot be: the way back to the grid, the two records you look
  // things up in, and the one thing you create from nothing. `Neu` is the only
  // verb here, which is why it is the only entry that carries colour.
  const primaryPro = [
    { to: '/', icon: Home, label: t('nav_home') },
    { to: '/tools', icon: LayoutGrid, label: t('nav_tools') },
    { to: '/leads/new', icon: Plus, label: t('nav_new'), accent: true },
    { to: '/dashboard', icon: BarChart3, label: t('nav_dashboard') },
  ];
  // What is left once the tiles are taken out. Overdue is gone from here: the
  // home screen already surfaces the worst unpaid invoice in its focus card
  // and again in the Überfällig row, so a third route to the same money was
  // the menu repeating the front page.
  //
  // Customers and tax now live on Werkzeuge with the rest of the office, so
  // the sheet keeps only what a pro reaches for from anywhere: the calendar
  // (it left the bar for Werkzeuge), settings and the plan.
  const morePro = [
    /* The enquiry inbox (/anfragen). The home screen shows it as a row when
       something is open; here it is reachable when nothing is. */
    { to: '/anfragen', icon: Inbox, label: t('side_requests') },
    { to: '/schedule', icon: CalendarDays, label: t('nav_schedule') },
    { to: '/settings', icon: SettingsIcon, label: t('nav_settings') },
    { to: '/billing', icon: CreditCard, label: t('nav_billing') },
  ].filter(notAStage);

  /* Office staff has no Werkzeuge and no Auswertung (both are the owner's
     figures): the calendar and the own work take their places, and the
     sheet lists what the owner reaches through Werkzeuge. */
  const primaryOffice = [
    primaryPro[0],
    { to: '/schedule', icon: CalendarDays, label: t('nav_schedule') },
    primaryPro[2],
    { to: '/meine-arbeit', icon: HardHat, label: t('b5st_my_work') },
  ];
  const moreOffice = [
    { to: '/anfragen', icon: Inbox, label: t('side_requests') },
    { to: '/customers', icon: Users, label: t('nav_customers') },
    { to: '/estimate', icon: Calculator, label: t('side_calc') },
    { to: '/quotes', icon: FileText, label: t('side_quotes') },
    { to: '/projects?mode=simple', icon: ClipboardList, label: t('side_jobs') },
    { to: '/projects?mode=project', icon: Layers, label: t('side_projects') },
    { to: '/recurring', icon: Repeat, label: t('side_maintenance') },
    { to: '/my-invoices', icon: Receipt, label: t('side_invoices') },
    { to: '/mein-konto', icon: SettingsIcon, label: t('b5st_account') },
  ];

  const boss = isBusinessOwner(user);
  const office = isOfficeWork(user);
  /* The platform owner's pages, the same list as in the desktop sidebar. An
     admin without a business has nothing else, so three are in the bar. */
  const owner = isOwner(user) ? OWNER.map((o) => ({ to: o.to, icon: o.icon, label: t(o.label) })) : [];
  const primary = boss ? primaryPro.filter(notAStage) : office ? primaryOffice
    : owner.filter((o) => ['/admin', '/prospector', '/owner/kampagnen'].includes(o.to));
  const more = boss ? morePro : office ? moreOffice : [];
  if (!primary.length && !more.length) return null;

  const tile = (link) => {
    const Icon = link.icon;
    return (
      <Link
        key={link.to}
        to={link.to}
        onClick={() => setMoreOpen(false)}
        className="flex flex-col items-center gap-1.5 p-3 rounded-[12px] bg-cream-soft hover:bg-cream-deep transition-colors"
        data-testid={`mobile-more-${link.to.replace(/[/?=]/g, '')}`}
      >
        <Icon size={20} className="text-teal" />
        <span className="text-[12px] font-medium text-ink text-center leading-tight">{link.label}</span>
      </Link>
    );
  };

  return (
    <>
      <nav
        ref={navRef}
        className="md:hidden fixed bottom-0 left-0 right-0 bg-paper border-t border-sm-border z-40 pb-safe"
        data-testid="mobile-nav"
      >
        <div className="flex items-stretch justify-around">
          {primary.map((link) => {
            const Icon = link.icon;
            const active = isActive(link.to);
            return (
              <Link
                key={link.to}
                to={link.to}
                className={`flex-1 flex flex-col items-center justify-center gap-1 min-h-[56px] py-2.5 px-1
                  transition-colors focus-visible:outline-none focus-visible:ring-4
                  focus-visible:ring-teal/30 ${active ? 'text-teal' : 'text-ink-muted'}`}
                data-testid={`mobile-nav-${link.to.replace(/\//g, '') || 'home'}`}
              >
                {link.accent ? (
                  <span className="w-9 h-9 -mt-1 rounded-full bg-amber text-on-amber
                                   grid place-items-center shadow-sm">
                    <Icon size={20} strokeWidth={2.4} />
                  </span>
                ) : (
                  <Icon size={20} />
                )}
                <span className={`text-[12px] leading-[14px] -mx-1 whitespace-nowrap font-semibold
                  ${link.accent ? 'text-ink' : ''}`}>{link.label}</span>
              </Link>
            );
          })}
          <button
            type="button"
            onClick={() => setMoreOpen(true)}
            className={`flex-1 flex flex-col items-center justify-center gap-1 min-h-[56px] py-2.5 px-1
              transition-colors focus-visible:outline-none focus-visible:ring-4
              focus-visible:ring-teal/30 ${moreOpen ? 'text-teal' : 'text-ink-muted'}`}
            data-testid="mobile-nav-more"
            aria-haspopup="dialog"
          >
            <MoreHorizontal size={20} />
            <span className="text-[12px] leading-[14px] whitespace-nowrap font-semibold">{t('nav_more')}</span>
          </button>
        </div>
      </nav>

      {/* Slide-up "More" sheet — z-60 sits above the cookie banner */}
      {moreOpen && (
        <div
          className="md:hidden fixed inset-0 z-[200] bg-black/40 flex items-end"
          onClick={() => setMoreOpen(false)}
          data-testid="mobile-nav-more-sheet"
        >
          <div
            className="w-full bg-paper rounded-t-[20px] p-5 shadow-2xl" role="dialog" aria-modal="true" aria-label={t('nav_more')}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between mb-3">
              <p className="font-headings font-bold text-ink">{t('nav_more')}</p>
              <button onClick={() => setMoreOpen(false)} className="tap-44 p-1 text-ink-muted" aria-label={t('ui_close')}>
                <X size={18} />
              </button>
            </div>
            {more.length > 0 && <div className="grid grid-cols-3 gap-3">{more.map(tile)}</div>}
            {owner.length > 0 && (
              <div data-testid="mobile-more-owner">
                <p className={`text-[13px] font-semibold text-ink-soft mb-2 ${more.length ? 'mt-4' : ''}`}>{t('side_owner')}</p>
                <div className="grid grid-cols-3 gap-3">{owner.map(tile)}</div>
              </div>
            )}
            {/* The build, at the foot of the sheet: two taps from anywhere,
                and beside nothing it could be mistaken for a setting. */}
            <AppVersion />
            <div className="h-2" />
          </div>
        </div>
      )}
    </>
  );
}
