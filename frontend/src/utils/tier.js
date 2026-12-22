// Plan-tier helpers.
//
// PILOT: there is no billing rail yet (no /api/billing route is mounted, no
// Stripe webhook writes plan_tier), so nobody could buy Pro and every
// Pro-gated panel was locked for good. During the pilot every account gets
// every feature and pays by invoice, as agreed with each pilot business.
// Set this to false once checkout exists and plan_tier is written by it.
export const PILOT = true;

// Explorer is the €1/month, 3-month intro plan that unlocks every toolkit and
// shows the Pro badge — so for badge/feature gating it counts as "premium".
export const PREMIUM_TIERS = ['pro', 'explorer'];

export const isPremiumTier = (tier) => PILOT || PREMIUM_TIERS.includes(tier);

// Human-readable plan name for the current tier (translated).
export const planLabel = (tier, t) => {
  if (PILOT) return t('plan_pilot_name');
  if (tier === 'explorer') return t('explorer_plan_name');
  if (tier === 'pro') return t('pro_plan_pro');
  return t('pro_plan_standard');
};
