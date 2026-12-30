import React from 'react';
import { Link } from 'react-router-dom';
import { AppWindow, ArrowRight, CreditCard } from 'lucide-react';
import { planLabel } from '../../../utils/tier';
import { usePlan } from '../../../contexts/PlanContext';
import { bannerState, joinNames, planNamesFor, trialBannerKey } from '../../../utils/planLogic';
import { SetBox, LINE } from './ui';

/**
 * Abo & Paket: the package card and the Anfragen-Rechner card. The plan's
 * name comes from the owner catalogue through GET /api/plan, with its state
 * in one line (trial days, active, or read-only after the trial); the plan
 * page has the prices. The widget card says which plans include it while
 * the current one does not (go-live package P5).
 */
export default function PlanSection({ t, proProfile, showRechner }) {
  const { plan: state } = usePlan();
  const plan = planLabel(proProfile?.plan_tier, t, state?.plan_name);
  const b = bannerState(state);
  const line = !state ? ''
    : b?.kind === 'trial' ? t(trialBannerKey(b.days), { days: b.days })
      : b?.kind === 'ended' ? t('w1t_banner_ended_short')
        : t('w1t_status_active_short');
  const noWidget = state && !state.features?.widget;
  return (
    <div className="space-y-4">
      <SetBox title={t('pro_plan_current')} testid="settings-plan-card">
        <div className="flex flex-wrap items-center gap-4">
          <span className="w-[52px] h-[52px] rounded-xl bg-[#d9e7eb] text-teal-deep grid place-items-center shrink-0" aria-hidden="true">
            <CreditCard size={24} />
          </span>
          <div className="flex-1 min-w-[180px]">
            <p className="font-headings font-semibold text-[19px] leading-6 text-ink">{plan}</p>
            <p className="text-[13px] leading-[18px] text-ink-muted mt-0.5">
              {line}
            </p>
          </div>
          <Link to="/billing" className="btn-ghost" data-testid="settings-manage-billing">
            {t('pa_plan_view')} <ArrowRight size={15} aria-hidden="true" />
          </Link>
        </div>
      </SetBox>

      {/* Anfragen-Rechner: the price calculator for the business's own website. */}
      {showRechner && (
        <SetBox title={t('rch_settings_card_title')} testid="settings-rechner-card">
          <div className="flex flex-wrap items-center gap-4">
            <span className="w-[52px] h-[52px] rounded-xl grid place-items-center shrink-0 text-teal-deep"
                  style={{ background: '#f7ead2', border: `1px solid ${LINE}` }} aria-hidden="true">
              <AppWindow size={24} />
            </span>
            <div className="flex-1 min-w-[180px]">
              <p className="text-[14px] leading-5 text-ink">{t('rch_settings_card_text')}</p>
              {noWidget && (
                <p className="text-[13px] leading-[18px] text-[#7a4a10] mt-1" data-testid="settings-widget-plan-note">
                  {t('w1t_widget_note', { plans: joinNames(planNamesFor(state, 'widget'), t('w1t_or')) })}
                </p>
              )}
            </div>
            <Link to="/settings/anfragen-rechner" className="btn-primary" data-testid="settings-open-rechner">
              {t('rch_settings_card_open')} <ArrowRight size={15} aria-hidden="true" />
            </Link>
          </div>
        </SetBox>
      )}
    </div>
  );
}
