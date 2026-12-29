/* The small decisions behind the Prospector's desk layout: which colour a
   pin gets, what the legend above the map counts, what a filter pill says,
   which column header sorts by what, and the website findings the business
   panel lists. Kept free of React so `prospectorLogic.test.mjs` runs it
   under plain node. Labels come back as translation keys (rsp_…), never as
   text. */

/** Pins carry the stage, in the design's four colours, plus two quiet
 *  ones: "not interested" (grey pin) and an objection (hollow circle). */
export const PIN_GROUPS = ['new', 'kon', 'demo', 'kunde', 'off', 'dnc'];
const GROUP_OF = {
  new: 'new', researched: 'new',
  contacted: 'kon', replied: 'kon',
  demo: 'demo', trial: 'demo',
  customer: 'kunde',
  not_interested: 'off',
  do_not_contact: 'dnc',
};
export function pinGroup(status, doNotContact) {
  if (doNotContact) return 'dnc';
  return GROUP_OF[status] || 'new';
}

export const PIN_COLOR = {
  new: '#2D6A7F', kon: '#E8930C', demo: '#7A5BB5', kunde: '#4A8B3F', off: '#8A9BAA', dnc: '#FFFFFF',
};

/** How many of the businesses on the map fall into each pin group. */
export function legendCounts(points) {
  const out = Object.fromEntries(PIN_GROUPS.map((g) => [g, 0]));
  (points || []).forEach((p) => { out[pinGroup(p.status, p.do_not_contact)] += 1; });
  return out;
}

/** Column header → sort key of GET /api/prospector/list (SORTS there).
 *  Headers that have no sort of their own are left out. */
export const HEADER_SORT = {
  fit: 'fit', name: 'name', city: 'city', web: 'web', rating: 'rating', contact: 'activity', follow: 'follow_up',
};

export const WEAK = ['none', 'bad', 'lacking'];

/** What a filter pill shows after its name: "alle", the one value, the
 *  weak-website shorthand, or how many are picked. Returns [key, vars]. */
export function pillValue(values, labelOf) {
  const v = Array.isArray(values) ? values : (values ? String(values).split(',').filter(Boolean) : []);
  if (!v.length) return ['rsp_all', {}];
  if (v.length === WEAK.length && WEAK.every((k) => v.includes(k))) return ['rsp_web_weak_short', {}];
  if (v.length === 1) return [null, { text: labelOf ? labelOf(v[0]) : v[0] }];
  return ['rsp_n_picked', { n: v.length }];
}

/** How many of the "More" filters are set (the pill's badge). */
export function moreCount(f) {
  return ['has_phone', 'has_email', 'has_website', 'sole'].filter((k) => f[k] !== null && f[k] !== undefined).length
    + (f.min_fit ? 1 : 0) + (f.min_rating ? 1 : 0) + (f.max_reviews ? 1 : 0)
    + (f.follow_up ? 1 : 0) + (f.include_dnc ? 1 : 0) + (f.city ? 1 : 0) + (f.source ? 1 : 0);
}

/** The website check, as findings for the panel: what is wrong (no) and
 *  what they already have (yes). Each entry is [kind, key, vars]. */
export function webFindings(label, checks, year = new Date().getFullYear()) {
  const c = checks || {};
  const rated = ['bad', 'lacking', 'good'].includes(label);
  const no = [
    [c.parked, 'rsp_f_parked'], [rated && !c.https, 'rsp_f_no_https'], [rated && !c.viewport, 'rsp_f_no_mobile'],
    [c.table_layout || c.frames || c.font_tags, 'rsp_f_old_markup'], [c.flash, 'rsp_f_flash'],
    [c.tls_invalid, 'rsp_f_tls'], [c.copyright_year && c.copyright_year < year - 3, 'rsp_f_copyright', { year: c.copyright_year }],
    [rated && !c.impressum, 'rsp_f_no_imprint'], [rated && !c.datenschutz, 'rsp_f_no_privacy'],
    [rated && !c.form && !c.booking, 'rsp_f_no_form'], [c.blocked, 'rsp_f_blocked'],
    [c.error, 'rsp_f_error', { error: c.error }], [c.http_status >= 400, 'rsp_f_http', { code: c.http_status }],
    [c.social_only, 'rsp_f_social_only'],
  ].filter(([on]) => on).map(([, key, vars]) => ['no', key, vars || {}]);
  const yes = [
    [c.booking, 'rsp_f_booking'], [c.messenger, 'rsp_f_messenger'], [c.analytics, 'rsp_f_analytics'],
    [c.reviews_widget, 'rsp_f_reviews'], [c.builder, 'rsp_f_builder', { name: c.builder }], [c.js_shell, 'rsp_f_js_app'],
    [rated && c.https, 'rsp_f_https'], [rated && c.viewport, 'rsp_f_mobile'],
  ].filter(([on]) => on).map(([, key, vars]) => ['yes', key, vars || {}]);
  return { no, yes };
}

/** The names of the ticked businesses for the selection bar, in the order
 *  they were ticked; ids whose row is not known (another page) are counted
 *  but not named. */
export function pickedNames(ids, nameOf) {
  const names = [];
  let unknown = 0;
  (ids || []).forEach((id) => { const n = nameOf[id]; if (n) names.push(n); else unknown += 1; });
  return { names, unknown };
}

/** Short German-style day of a timestamp: "18.11." (this year) or "18.11.25". */
export function shortDay(iso, now = new Date()) {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  const dd = String(d.getDate()).padStart(2, '0');
  const mm = String(d.getMonth() + 1).padStart(2, '0');
  return d.getFullYear() === now.getFullYear() ? `${dd}.${mm}.` : `${dd}.${mm}.${String(d.getFullYear()).slice(2)}`;
}
