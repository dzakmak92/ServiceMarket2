/* The admin page's sections and the small rules around them, kept free of
   React so node can test them (sections.test.mjs).

   The design ("Admin-Einstellungen", screens 24–24d) shows one section at a
   time beside a section menu. The app keeps its `?tab=` parameter for that:
   bell links (/admin?tab=privacy) and old bookmarks still open the right
   section. `verifications` was a tab of its own and is now part of
   "Gewerke & Freigaben", so it opens that section. */

export const SECTIONS = ['overview', 'trades', 'users', 'plans', 'pakete', 'outreach', 'privacy', 'feedback', 'errors',
  /* W3-ADMINSEC: the admin's two-factor login and the audit trail. */
  'security', 'protokoll',
  /* B4-SETUP: what the server is missing and whether the nightly jobs run. */
  'setup'];

const ALIASES = { verifications: 'trades' };

export const DEFAULT_SECTION = 'overview';

/** The section a `?tab=` value opens; anything unknown opens the overview. */
export function sectionFromTab(tab) {
  if (SECTIONS.includes(tab)) return tab;
  return ALIASES[tab] || DEFAULT_SECTION;
}

/** The notification kinds the admin panel answers (plan requests: P5). */
export const ADMIN_NOTIF_KINDS = ['feedback_new', 'privacy_request', 'plan_request'];

/** Where an admin notification leads: data-rights requests to Datenschutz,
 *  plan requests to Pläne, everything else (new feedback) to Rückmeldungen. */
export function notifSection(n) {
  const to = String(n?.link_to || '');
  if (to.includes('privacy')) return 'privacy';
  if (to.includes('tab=plans')) return 'plans';
  return 'feedback';
}

/** Whole euros as the design writes them: "€ 39", "€ 1.290". */
export function eur(n) {
  const v = Number(n);
  if (n === null || n === undefined || n === '' || !Number.isFinite(v)) return '';
  /* By hand rather than toLocaleString: de-AT groups thousands with a
     narrow space in some engines and a dot in others. */
  const whole = Math.round(v) === v;
  const [int, dec] = Math.abs(v).toFixed(whole ? 0 : 2).split('.');
  const grouped = int.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  return `€ ${v < 0 ? '-' : ''}${grouped}${dec ? `,${dec}` : ''}`;
}

/** A catalogue item's price as shown in the package lists: the price, or
 *  the unit text ("1 Monat gratis") when it costs nothing, or '' when the
 *  item has no price yet. */
export function planPrice(item) {
  if (!item) return '';
  if (item.price === 0) return item.unit || eur(0);
  return eur(item.price);
}

/** The catalogue groups for "Pakete & Preise": software, visibility and the
 *  Plus bundles, in the file's order; other groups (add-ons, planned) stay
 *  out of the main column. */
export const PLAN_GROUPS = ['software', 'sichtbar', 'pakete'];

export function planGroups(catalog) {
  const groups = catalog?.groups || [];
  return PLAN_GROUPS.map((k) => groups.find((g) => g.key === k)).filter(Boolean);
}

export function catalogGroup(catalog, key) {
  return (catalog?.groups || []).find((g) => g.key === key) || null;
}

/** "Wartet auf Sie": open trade requests plus businesses with a document to
 *  check. Each business counts once however many documents it sent. */
export function waitingCount(tradeRequests, verifications) {
  return (tradeRequests?.length || 0) + (verifications?.length || 0);
}

/** The names behind the waiting count, for the one-line banner. */
export function waitingNames(tradeRequests, verifications, max = 3) {
  const names = [
    ...(tradeRequests || []).map((r) => r.business_name || r.user_name || r.user_email),
    ...(verifications || []).map((p) => p.business_name || p.user_name || p.user_email),
  ].filter(Boolean);
  const seen = [];
  names.forEach((n) => { if (!seen.includes(n)) seen.push(n); });
  return { shown: seen.slice(0, max), more: Math.max(0, seen.length - max) };
}

/** A business's state as one word for the tables. */
export function businessState(u) {
  if (u?.banned) return 'banned';
  if (!u?.onboarding_complete) return 'setup';
  return 'active';
}
