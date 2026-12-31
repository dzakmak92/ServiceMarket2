import {
  Sun, Inbox, Calculator, FileText, ClipboardList, Layers, Repeat, Receipt, Users,
  CalendarDays, Clock, Target, BookOpen, ShieldCheck, Megaphone, Globe, HardHat,
} from 'lucide-react';

/* The sidebar's menu, in the design's order, mapped onto the app's routes.

   `match` decides which entry is lit for the page on screen. Anfragen is the
   inbox (/anfragen, pages/pro/anfragen/); the capture form /leads/new lights
   it too. Aufträge is /auftraege (pages/pro/AuftraegePage.jsx); the old
   /projects?mode=simple still lights it. `badge` names the key of
   /api/jobs/counts the entry shows; `anfragen_new` is the unopened leads
   from /api/jobs/leads/counts (AppSidebar). */
const q = (search, key) => new URLSearchParams(search).get(key);

export const MAIN = [
  { key: 'heute', to: '/', icon: Sun, label: 'side_today', match: (p) => p === '/' },
  { key: 'anfragen', to: '/anfragen', icon: Inbox, label: 'side_requests', badge: 'anfragen_new', act: true,
    badgeTitle: 'anf_n_new', match: (p) => p === '/anfragen' || p.startsWith('/anfragen/') || p.startsWith('/leads') },
  { key: 'kalkulation', to: '/estimate', icon: Calculator, label: 'side_calc', match: (p) => p.startsWith('/estimate') },
  { key: 'angebote', to: '/quotes', icon: FileText, label: 'side_quotes', badge: 'angebot',
    match: (p) => p.startsWith('/quotes') },
  { key: 'auftraege', to: '/auftraege', icon: ClipboardList, label: 'side_jobs', badge: 'auftrag',
    match: (p, s) => p.startsWith('/auftraege') || (p === '/projects' && q(s, 'mode') === 'simple') },
  { key: 'projekte', to: '/projects?mode=project', icon: Layers, label: 'side_projects', badge: 'projekt',
    match: (p, s) => (p.startsWith('/projects') && !(p === '/projects' && q(s, 'mode') === 'simple'))
      || p.startsWith('/invoice-from-project') },
  { key: 'wartung', to: '/recurring', icon: Repeat, label: 'side_maintenance', badge: 'wartung',
    match: (p) => p.startsWith('/recurring') },
  { key: 'rechnungen', to: '/my-invoices', icon: Receipt, label: 'side_invoices', badge: 'overdue', bad: true,
    match: (p) => p.startsWith('/my-invoices') || p.startsWith('/invoices') || p.startsWith('/overdue')
      || /^\/jobs\/[^/]+\/invoice/.test(p) },
  { key: 'kunden', to: '/customers', icon: Users, label: 'side_customers', match: (p) => p.startsWith('/customers') },
  { key: 'kalender', to: '/schedule', icon: CalendarDays, label: 'side_calendar', match: (p) => p.startsWith('/schedule') },
];

/* An employee's own work: all there is for a worker, two more for the office. */
export const STAFF_NAV = [
  { key: 'meine-arbeit', to: '/meine-arbeit', icon: HardHat, label: 'b5st_my_work',
    match: (p) => p.startsWith('/meine-arbeit') && p !== '/meine-arbeit/zeiten' },
  { key: 'meine-zeiten', to: '/meine-arbeit/zeiten', icon: Clock, label: 'b5wo_times', match: (p) => p === '/meine-arbeit/zeiten' },
];

export const OWNER = [
  { key: 'prospector', to: '/prospector', icon: Target, label: 'side_prospector', match: (p) => p.startsWith('/prospector') },
  { key: 'kampagnen', to: '/owner/kampagnen', icon: Megaphone, label: 'side_campaigns', match: (p) => p.startsWith('/owner/kampagnen') },
  { key: 'websites', to: '/owner/websites', icon: Globe, label: 'w2s_side_websites', match: (p) => p.startsWith('/owner/websites') },
  { key: 'katalog', to: '/owner/katalog', icon: BookOpen, label: 'side_catalog', match: (p) => p.startsWith('/owner/katalog') },
  { key: 'admin', to: '/admin', icon: ShieldCheck, label: 'side_admin', match: (p) => p.startsWith('/admin') },
];

/* Page titles for the top bar, for the pages that are not in the menu. */
export const EXTRA_TITLES = [
  { match: (p) => p === '/meine-arbeit/zeiten', label: 'b5wo_times' },
  { match: (p) => p.startsWith('/meine-arbeit'), to: '/meine-arbeit', label: 'b5st_my_work' },
  { match: (p) => p.startsWith('/mein-konto'), label: 'b5st_account' },
  { match: (p) => p.startsWith('/settings'), label: 'side_settings' },
  { match: (p) => p.startsWith('/tools'), label: 'side_tools' },
  { match: (p) => p.startsWith('/dashboard'), label: 'side_reports' },
  { match: (p) => p.startsWith('/tax'), label: 'side_tax' },
  { match: (p) => p.startsWith('/billing'), label: 'side_plan' },
  { match: (p) => p.startsWith('/feedback'), label: 'side_feedback' },
];

export const isOwner = (user) => !!user && (user.role === 'admin' || !!user.is_admin);
