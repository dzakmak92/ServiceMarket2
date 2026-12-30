import React from 'react';
import { Link } from 'react-router-dom';
import { Clock, Lock, ArrowRight } from 'lucide-react';
import { useLang } from '../../contexts/LangContext';
import { usePlan } from '../../contexts/PlanContext';
import { bannerState, trialBannerKey } from '../../utils/planLogic';

/* One line under the app's top bar: "Testphase: noch N Tage" while the
   trial runs, and once it ended without a plan the read-only line. Nothing
   on a paid plan, for an admin, or on the plan page itself (which says it
   at length). */
export default function TrialBanner({ hidden }) {
  const { t } = useLang();
  const { plan } = usePlan();
  const b = bannerState(plan);
  if (!b || hidden) return null;
  const ended = b.kind === 'ended';
  const tone = ended || b.urgent
    ? 'bg-[#fbeee0] text-[#7a4a10] border-[#ecd2ad]'
    : 'bg-[#e6f0f2] text-teal-deep border-[#c9dde2]';
  return (
    <div className={`border-b ${tone}`} role="status" data-testid={ended ? 'plan-banner-ended' : 'plan-banner-trial'}>
      <div className="page-container py-2 flex items-center gap-2 flex-wrap text-[13px] leading-5">
        {ended ? <Lock size={15} aria-hidden="true" /> : <Clock size={15} aria-hidden="true" />}
        <span className="font-semibold">
          {ended ? t('w1t_banner_ended') : t(trialBannerKey(b.days), { days: b.days })}
        </span>
        <Link to="/billing" className="ml-auto inline-flex items-center gap-1 font-semibold underline underline-offset-2"
              data-testid="plan-banner-link">
          {t('w1t_choose_plan')} <ArrowRight size={14} aria-hidden="true" />
        </Link>
      </div>
    </div>
  );
}
