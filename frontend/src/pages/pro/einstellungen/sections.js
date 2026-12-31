/* The sections of Einstellungen and the ?tab= words that open them.

   The keys are the old tab keys, unchanged, because other pages link to
   them (/settings?tab=services_areas from the Rechner and the Kalkulation,
   /settings?tab=invoice_details from invoices, Overdue and Billing). "plan"
   is new: the package card that used to sit in the left column. "team" is
   the list of employees (migration 113), saved per person.

   Kept free of React so `sections.test.mjs` runs it under plain node. */

export const SECTIONS = [
  'about_me', 'services_areas', 'invoice_details', 'team', 'notifications', 'plan', 'account', 'privacy',
];

/** Sections whose fields come from GET /api/profile/pro: locked until it loaded. */
export const PROFILE_SECTIONS = ['about_me', 'services_areas', 'invoice_details', 'notifications'];

/** Sections saved with the page's one Save (saveProfile). */
export const SAVE_SECTIONS = ['about_me', 'services_areas', 'invoice_details', 'notifications', 'account'];

/** The old testid of each section's Save button, so it survives on the header button. */
export const SAVE_TESTID = {
  about_me: 'pro-save-btn',
  invoice_details: 'invoice-details-save',
  notifications: 'notif-save-btn',
};

const ALIAS = {
  services: 'services_areas',
  area: 'services_areas',
  trade: 'services_areas',
  gewerk: 'services_areas',
  invoice: 'invoice_details',
  bank: 'invoice_details',
  abo: 'plan',
  billing: 'plan',
  betrieb: 'about_me',
  mitarbeiter: 'team',
  staff: 'team',
};

/** The section a ?tab= value opens, or null when it names none. */
export function resolveTab(raw) {
  if (!raw) return null;
  if (SECTIONS.includes(raw)) return raw;
  return Object.prototype.hasOwnProperty.call(ALIAS, raw) ? ALIAS[raw] : null;
}

/** An in-app path to return to (?return=), or '' — never another origin. */
export function safeReturn(raw) {
  const r = raw || '';
  return r.startsWith('/') && !r.startsWith('//') && !r.startsWith('/\\') ? r : '';
}

/** The search string with ?tab= set to `tab`, every other parameter kept. */
export function withTab(search, tab) {
  const p = new URLSearchParams(search || '');
  p.set('tab', tab);
  return `?${p.toString()}`;
}
