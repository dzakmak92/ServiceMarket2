import React from 'react';
import { useLang } from '../../contexts/LangContext';
import { usePlan } from '../../contexts/PlanContext';
import { usageFor } from '../../utils/planLogic';
import OwnerLink from '../OwnerLink';

/* "7 von 10 Angeboten" beside a section's create button while the trial
   limits it. Nothing on a plan without limits. Full, it links to the plan
   page. */
export default function PlanUsage({ section, className = '' }) {
  const { t } = useLang();
  const { plan } = usePlan();
  const u = usageFor(plan, section);
  if (!u) return null;
  const label = t('w1t_usage', { used: u.used, limit: u.limit, section: t(`w1t_sec_${section}`) });
  const tone = u.full ? 'bg-[#fbeee0] text-[#7a4a10] border-[#ecd2ad]'
    : 'bg-[#eef3f4] text-ink-soft border-sm-border';
  const cls = `tap-44 inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[12px] font-semibold whitespace-nowrap ${tone} ${className}`;
  return u.full ? (
    <OwnerLink keep to="/billing" className={cls} data-testid={`plan-usage-${section}`} title={t('w1t_choose_plan')}>
      {label}
    </OwnerLink>
  ) : (
    <span className={cls} data-testid={`plan-usage-${section}`}>{label}</span>
  );
}
