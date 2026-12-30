// Plan helpers for the places that only ask "has this business a plan?".
//
// Since go-live package P5 every business has a plan (backend migration
// 098): the 30-day trial ("explorer") or a paid one. The pilot shortcut that
// unlocked everything is gone; the server enforces limits and features
// (backend/services/plans.py) and the app reads the details from GET
// /api/plan (contexts/PlanContext.jsx). Names come from the owner catalogue,
// never from here.
import { isPlanKey } from './planLogic';

export const isPremiumTier = (tier) => isPlanKey(tier);

// The plan's name as the catalogue gives it (GET /api/plan's plan_name);
// without it, a neutral word rather than an invented name.
export const planLabel = (tier, t, name) => name || t('w1t_plan_generic');
