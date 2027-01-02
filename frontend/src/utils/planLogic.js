/* Plans, trial and paywalls on the client (go-live package P5), kept free
   of React and imports so node can test them (planLogic.test.mjs).

   The server decides (backend/services/plans.py); the app only shows what
   GET /api/plan says and explains a 402 the server answered. Plan names,
   prices and terms come from GET /api/plan/catalog (the owner catalogue);
   nothing here names a price. */

export const PLAN_KEYS = ['explorer', 'solo', 'team', 'solo_plus', 'team_plus'];
export const PAID_PLAN_KEYS = ['solo', 'team', 'solo_plus', 'team_plus'];
export const SECTION_KEYS = ['kalkulationen', 'angebote', 'auftraege', 'projekte',
  'rechnungen', 'wartung', 'ausgaben', 'anfragen'];
export const PLAN_CODES = ['plan_limit', 'plan_feature', 'plan_required'];

/** Any plan, the trial included, unlocks what used to be "Pro". */
export const isPlanKey = (tier) => PLAN_KEYS.includes(tier);

/** The app-shell banner: the trial's days, or the read-only line once the
 *  trial or plan ended. Nothing on a running paid plan or for an admin. */
export function bannerState(plan) {
  if (!plan || plan.unlimited) return null;
  if (plan.status === 'trial') {
    const days = Math.max(0, Number(plan.days_left) || 0);
    return { kind: 'trial', days, urgent: days <= 7 };
  }
  if (plan.status === 'ended') return { kind: 'ended', planEnded: plan.ended_kind === 'plan' };
  return null;
}

/** The banner's text key once ended: a paid plan an admin ended is not a
 *  trial that ran out, and says so. */
export const endedBannerKey = (b) => (b?.planEnded ? 'w1t_banner_plan_ended' : 'w1t_banner_ended');

/** The paywall title for plan_required, by what ended (the refusal's own
 *  `ended`, else the plan's). */
export function requiredTitleKey(refusal, plan) {
  const ended = refusal?.ended || plan?.ended_kind;
  return ended === 'plan' ? 'w1t_pw_plan_ended_title' : 'w1t_pw_required_title';
}

/** "7 von 10" for one section, or null when the plan sets no limit. */
export function usageFor(plan, section) {
  if (!plan || plan.unlimited) return null;
  const u = plan.usage?.[section];
  if (!u || u.limit === null || u.limit === undefined) return null;
  const used = Number(u.used) || 0;
  const limit = Number(u.limit);
  return { used, limit, left: Math.max(0, limit - used), full: used >= limit };
}

/** The refusal in an axios error the server answered 402, or null. */
export function refusalFrom(error) {
  const res = error?.response;
  if (!res || res.status !== 402) return null;
  const d = res.data || {};
  if (!PLAN_CODES.includes(d.code)) return null;
  return {
    code: d.code,
    section: d.section || null,
    feature: d.feature || null,
    plans: Array.isArray(d.plans) ? d.plans : [],
    limit: d.limit ?? null,
    used: d.used ?? null,
    detail: typeof d.detail === 'string' ? d.detail : '',
    ended: d.ended || null,
  };
}

export const paywallKey = (r) => `${r?.code}:${r?.section || r?.feature || ''}`;

/** The dialog shows a refusal once; after it was closed, the same refusal
 *  stays quiet for `quietMs` (a page saving in the background would
 *  otherwise open it again and again). `tapped`: when a button was last
 *  pressed; a refusal right after that is the answer to it and is shown. */
export function shouldShowPaywall(refusal, dismissed, now, quietMs = 10 * 60 * 1000, tapped = 0) {
  if (!refusal) return false;
  const at = dismissed?.[paywallKey(refusal)];
  if (at && tapped > at && now - tapped < 15000) return true;
  return !(at && now - at < quietMs);
}

/** The catalogue's plans for "Plan wählen": the four paid plans, in order. */
export function paidPlans(items) {
  const by = {};
  (items || []).forEach((i) => { if (i && i.key) by[i.key] = i; });
  return PAID_PLAN_KEYS.map((k) => by[k]).filter(Boolean);
}

/** Euros as the catalogue page writes them: "€ 39", "€ 1.290", "€ 9,50". */
export function eur(n) {
  const v = Number(n);
  if (n === null || n === undefined || n === '' || !Number.isFinite(v)) return '';
  const whole = Math.round(v) === v;
  const [int, dec] = Math.abs(v).toFixed(whole ? 0 : 2).split('.');
  const grouped = int.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  return `€ ${v < 0 ? '-' : ''}${grouped}${dec ? `,${dec}` : ''}`;
}

/** Plan names joined for a sentence: "A", "A oder B", "A, B oder C". */
export function joinNames(names, or = 'oder') {
  const n = (names || []).filter(Boolean);
  if (n.length <= 1) return n[0] || '';
  return `${n.slice(0, -1).join(', ')} ${or} ${n[n.length - 1]}`;
}

/** The names of the plans that include a feature, from GET /api/plan. */
export function planNamesFor(plan, feature) {
  const list = feature === 'widget' ? plan?.widget_plans
    : feature === 'projects' ? plan?.projects_plans : null;
  return (list || []).map((p) => p.name || p.key);
}

/** The translation key of the trial banner (one day reads differently). */
export const trialBannerKey = (days) => (days === 1 ? 'w1t_banner_trial_one' : 'w1t_banner_trial');

/** Admin table: the one-line usage summary of a business ("Angebote 7/10"). */
export function usageSummary(usage, labels) {
  return SECTION_KEYS
    .filter((s) => usage?.[s] && (usage[s].used || 0) > 0)
    .map((s) => `${labels?.[s] || s} ${usage[s].used}${usage[s].limit != null ? `/${usage[s].limit}` : ''}`)
    .join(' · ');
}
