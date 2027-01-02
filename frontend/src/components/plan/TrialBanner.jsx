import React from 'react';
import { Clock, Lock, ArrowRight, AlertTriangle } from 'lucide-react';
import { useLang } from '../../contexts/LangContext';
import { usePlan } from '../../contexts/PlanContext';
import { bannerState, endedBannerKey, trialBannerKey } from '../../utils/planLogic';
import OwnerLink from '../OwnerLink';

/* One line under the app's top bar: "Testphase: noch N Tage" while the
   trial runs, and once it ended without a plan the read-only line. Nothing
   on a paid plan, for an admin, or on the plan page itself (which says it
   at length). */
export default function TrialBanner({ hidden }) {
  const { t } = useLang();
  const { plan, error, loading, refresh } = usePlan();
  if (hidden) return null;
  if (error && !plan) {
    // Not knowing the plan must not look like having no limits: say so,
    // with a retry (the server still enforces either way).
    return (
      <div className="border-b bg-[#f4f1ea] text-ink-soft border-sm-border" role="status" data-testid="plan-banner-error">
        <div className="page-container py-2 flex items-center gap-2 flex-wrap text-[13px] leading-5">
          <AlertTriangle size={15} aria-hidden="true" />
          <span>{t('w1t_status_error')}</span>
          <button type="button" onClick={refresh} disabled={loading}
                  className="min-h-[44px] -my-2 lg:min-h-0 lg:my-0 ml-auto font-semibold underline underline-offset-2 disabled:opacity-60"
                  data-testid="plan-banner-retry">
            {loading ? t('w1t_loading') : t('w1t_retry')}
          </button>
        </div>
      </div>
    );
  }
  const b = bannerState(plan);
  if (!b) return null;
  const ended = b.kind === 'ended';
  const tone = ended || b.urgent
    ? 'bg-[#fbeee0] text-[#7a4a10] border-[#ecd2ad]'
    : 'bg-[#e6f0f2] text-teal-deep border-[#c9dde2]';
  return (
    <div className={`border-b ${tone}`} role="status" data-testid={ended ? 'plan-banner-ended' : 'plan-banner-trial'}>
      <div className="page-container py-2 flex items-center gap-2 flex-wrap text-[13px] leading-5">
        {ended ? <Lock size={15} aria-hidden="true" /> : <Clock size={15} aria-hidden="true" />}
        <span className="font-semibold">
          {ended ? t(endedBannerKey(b)) : t(trialBannerKey(b.days), { days: b.days })}
        </span>
        <OwnerLink to="/billing" className="min-h-[44px] -my-2 lg:min-h-0 lg:my-0 ml-auto inline-flex items-center gap-1 font-semibold underline underline-offset-2"
              data-testid="plan-banner-link">
          {t('w1t_choose_plan')} <ArrowRight size={14} aria-hidden="true" />
        </OwnerLink>
      </div>
    </div>
  );
}
